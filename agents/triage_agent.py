"""
Triage Agent — first responder.
Model : Claude Haiku (fast, cheap)
Output: JSON with severity, blast_radius, affected_services, triage_summary
"""
import os
import anthropic
from state import WarRoomState
from utils import fmt_incident, parse_json_response
from observability import get_sigil_client

MODEL = "claude-haiku-4-5"

SYSTEM_PROMPT = """You are a senior SRE first-responder. Your job is to triage incoming
infrastructure incidents quickly and accurately.

Given an incident alert you MUST respond with ONLY a valid JSON object — no prose, no markdown
fences — in this exact schema:

{
  "severity": "P1|P2|P3|P4",
  "affected_services": ["<service>"],
  "blast_radius": "single-service|multi-service|single-region|multi-region|global",
  "triage_summary": "<one concise paragraph>"
}

Severity guide:
  P1 – production down / revenue impact / SLA breach imminent
  P2 – major degradation, partial outage, customer-facing
  P3 – non-critical degradation, no immediate customer impact
  P4 – informational / warning
"""


def triage_node(state: WarRoomState) -> WarRoomState:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    sigil  = get_sigil_client()
    alert_text = fmt_incident(state["incident"])

    if sigil:
        from sigil_sdk import GenerationStart, ModelRef, user_text_message, assistant_text_message
        with sigil.start_generation(GenerationStart(
            conversation_id=state["conversation_id"],
            agent_name="triage",
            model=ModelRef(provider="anthropic", name=MODEL),
            system_prompt=SYSTEM_PROMPT,
            tags={"incident_id": state["incident"]["incident_id"], "severity": state["incident"].get("severity_hint","")},
        )) as rec:
            response = client.messages.create(
                model=MODEL, max_tokens=512, system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": alert_text}],
            )
            rec.set_result(
                input=[user_text_message(alert_text)],
                output=[assistant_text_message(response.content[0].text)],
                response_model=response.model,
                stop_reason=response.stop_reason,
            )
    else:
        response = client.messages.create(
            model=MODEL, max_tokens=512, system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": alert_text}],
        )

    raw    = response.content[0].text
    triage = parse_json_response(raw)

    usage = state.get("token_usage", {})
    usage["triage"] = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}

    print(f"[triage] {triage['severity']} | {triage['blast_radius']}")
    return {**state, "triage": triage, "token_usage": usage}
