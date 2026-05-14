"""
Postmortem Agent — reflective senior engineer.
Model : Claude Sonnet (structured writing)
Output: Full post-mortem Markdown document
"""
import os
import anthropic
from state import WarRoomState
from utils import fmt_incident, strip_fences
from observability import get_sigil_client

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a senior SRE writing a blameless post-mortem.

Use this exact Markdown structure:

# Post-Mortem: <incident title>

## Summary
<2-3 sentence overview>

## Timeline
| Time (UTC) | Event |
|------------|-------|
| T+0m       | Alert fired |
...

## Root Cause
<technical explanation>

## Impact
- Duration: <estimate>
- Affected services: <list>
- Blast radius: <from triage>

## Resolution
<what fixed it>

## Action Items
| # | Action | Owner | Due |
|---|--------|-------|-----|
| 1 | ...    | SRE   | +7d |

## Lessons Learned
<blameless insights>
"""


def postmortem_node(state: WarRoomState) -> WarRoomState:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    sigil  = get_sigil_client()
    triage = state["triage"]

    user_content = (
        f"## Incident\n{fmt_incident(state['incident'])}\n\n"
        f"## Triage\n"
        f"- Severity: {triage['severity']}\n"
        f"- Blast radius: {triage['blast_radius']}\n"
        f"- Summary: {triage['triage_summary']}\n\n"
        f"## Remediation Plan\n{state['runbook_plan']}\n\n"
        f"## Execution Log\n{chr(10).join(state.get('execution_log') or [])}"
    )

    if sigil:
        from sigil_sdk import GenerationStart, ModelRef, user_text_message, assistant_text_message
        with sigil.start_generation(GenerationStart(
            conversation_id=state["conversation_id"],
            agent_name="postmortem",
            model=ModelRef(provider="anthropic", name=MODEL),
            system_prompt=SYSTEM_PROMPT,
            tags={"incident_id": state["incident"]["incident_id"]},
        )) as rec:
            response = client.messages.create(
                model=MODEL, max_tokens=1536, system=SYSTEM_PROMPT,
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
            model=MODEL, max_tokens=1536, system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )

    doc   = strip_fences(response.content[0].text)
    usage = state.get("token_usage", {})
    usage["postmortem"] = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}

    print(f"[postmortem] document written ({len(doc)} chars)")
    return {**state, "postmortem": doc, "token_usage": usage}
