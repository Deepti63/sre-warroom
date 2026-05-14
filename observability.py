"""
Grafana Sigil observability setup for the SRE War Room.

Initializes:
  1. OpenTelemetry TracerProvider + MeterProvider  (only if OTEL_EXPORTER_OTLP_ENDPOINT is set)
  2. Sigil SDK client                              (reads SIGIL_* env vars)
  3. SigilLangGraphHandler                         (callback for graph.invoke)

Graceful degradation:
    - If SIGIL_ENDPOINT is not set: returns no-op stubs, pipeline runs normally.
    - If OTEL_EXPORTER_OTLP_ENDPOINT is not set: skips OTel spans/metrics,
      Sigil generation recording still works via its own HTTP ingest channel.
"""

import os
import logging

logger = logging.getLogger(__name__)


class _NoopClient:
    def shutdown(self): pass

class _NoopProvider:
    def shutdown(self): pass


_sigil_client = None  # set by setup_observability(), read by agents


def get_sigil_client():
    """Return the live Sigil client, or None if not configured."""
    return _sigil_client


def _sigil_available() -> bool:
    return bool(os.environ.get("SIGIL_ENDPOINT"))


def setup_observability(service_name: str = "sre-war-room"):
    """
    Initialize OTel providers (if configured) and Sigil client.
    Returns (sigil_client, tracer_provider, meter_provider).
    Call once at process startup, before any graph.invoke().
    """
    if not _sigil_available():
        logger.info("[observability] SIGIL_ENDPOINT not set — running without Grafana tracing")
        return _NoopClient(), _NoopProvider(), _NoopProvider()

    otlp_endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")

    if otlp_endpoint:
        # Full OTel setup — sends spans + metrics to Grafana Cloud.
        # Exporters read OTEL_EXPORTER_OTLP_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS from env.
        from opentelemetry import trace, metrics
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter

        resource = Resource.create({"service.name": service_name})

        tp = TracerProvider(resource=resource)
        tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(tp)

        mp = MeterProvider(
            resource=resource,
            metric_readers=[PeriodicExportingMetricReader(OTLPMetricExporter())],
        )
        metrics.set_meter_provider(mp)
        logger.info(f"[observability] OTel spans+metrics → {otlp_endpoint}")
    else:
        # No OTLP endpoint — skip OTel. Sigil generation/workflow recording
        # still works via its own ingest channel.
        tp = _NoopProvider()
        mp = _NoopProvider()
        logger.info("[observability] OTEL_EXPORTER_OTLP_ENDPOINT not set — skipping OTel")

    # Sigil client reads SIGIL_ENDPOINT, SIGIL_PROTOCOL, SIGIL_AUTH_MODE,
    # SIGIL_AUTH_TENANT_ID, SIGIL_AUTH_TOKEN from env automatically.
    global _sigil_client
    from sigil_sdk import Client
    sigil_client = Client()
    _sigil_client = sigil_client  # expose for agents via get_sigil_client()
    logger.info(f"[observability] Sigil client → {os.environ['SIGIL_ENDPOINT']}")

    return sigil_client, tp, mp


def make_handler(incident: dict, sigil_client, capture_workflow_steps: bool = True):
    """
    Build a SigilLangGraphHandler for one incident run.
    Returns None if Grafana is not configured (LangGraph ignores None callbacks).
    """
    if not _sigil_available() or isinstance(sigil_client, _NoopClient):
        return None

    from sigil_sdk_langgraph import SigilLangGraphHandler

    inc_id = incident["incident_id"]
    sev    = incident.get("severity_hint", "")

    return SigilLangGraphHandler(
        client=sigil_client,
        agent_name="sre-war-room",
        conversation_title=f"[{sev}] {inc_id} — {incident['title'][:60]}",
        capture_workflow_steps=False,  # workflow-steps endpoint returns 401 on free tier
    )


def shutdown_observability(sigil_client, tp, mp) -> None:
    """Flush all pending telemetry and shut down providers. Call at process exit."""
    for obj in (sigil_client, mp, tp):
        try:
            obj.shutdown()
        except Exception:
            pass
    logger.info("[observability] shutdown complete")
