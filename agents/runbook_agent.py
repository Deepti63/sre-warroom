"""
Runbook Agent — senior engineer.
Model : Claude Sonnet (deeper reasoning)
Output: Markdown remediation plan with numbered steps
"""
import os
import pathlib
import anthropic
from state import WarRoomState
from utils import fmt_incident, strip_fences
from observability import get_sigil_client

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a senior SRE with deep knowledge of CI/CD pipelines, Azure DevOps,
Kubernetes, and cloud infrastructure.

Given a triaged incident and any matching runbook excerpts, produce a clear, numbered
remediation plan. Be specific: include CLI commands, API calls, or config changes where
relevant. Flag any steps that require human approval before execution.

Format your response as Markdown. Start with a one-line "## Remediation Plan" heading.
"""

RUNBOOKS_DIR = pathlib.Path(__file__).parent.parent / "runbooks"


def _load_runbook(services: list[str]) -> str:
    for service in services:
        for rb_file in RUNBOOKS_DIR.glob("*.md"):
            if service.lower().replace("-", "_") in rb_file.stem.lower():
                return rb_file.read_text(encoding="utf-8")
    generic = RUNBOOKS_DIR / "generic_pipeline.md"
    if generic.exists():
        return generic.read_text(encoding="utf-8")
    return "No matching runbook found. Apply general triage principles."


def runbook_node(state: WarRoomState) -> WarRoomState:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    sigil  = get_sigil_client()
    triage = state["triage"]

    user_content = (
        f"## Incident\n{fmt_incident(state['incident'])}\n\n"
        f"## Triage Output\n"
        f"- Severity: {triage['severity']}\n"
        f"- Blast radius: {triage['blast_radius']}\n"
        f"- Summary: {triage['triage_summary']}\n\n"
        f"## Runbook Reference\n{_load_runbook(triage.get('affected_services', []))}"
    )

    if sigil:
        from sigil_sdk import GenerationStart, ModelRef, user_text_message, assistant_text_message
        with sigil.start_generation(GenerationStart(
            conversation_id=state["conversation_id"],
            agent_name="runbook",
            model=ModelRef(provider="anthropic", name=MODEL),
            system_prompt=SYSTEM_PROMPT,
            tags={"incident_id": state["incident"]["incident_id"]},
        )) as rec:
            response = client.messages.create(
                model=MODEL, max_tokens=1024, system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_content}],
            )
            rec.set_result(
                input=[user_text_message(user_content)],
                output=[assistant_text_message(response.content[0].text)],
                response_model=response.model,
                stop_reason=response.stop_reason,
            )
    else:
        response = client.messages.create(
            model=MODEL, max_tokens=1024, system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )

    plan  = strip_fences(response.content[0].text)
    usage = state.get("token_usage", {})
    usage["runbook"] = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}

    print(f"[runbook] plan generated ({len(plan)} chars)")
    return {**state, "runbook_plan": plan, "token_usage": usage}
