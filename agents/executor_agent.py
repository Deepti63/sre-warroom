"""
Executor Agent — dry-run command simulator.
Model : Claude Haiku (fast)
Output: Ordered list of simulated step results
"""
import os
import anthropic
from state import WarRoomState
from utils import strip_fences
from observability import get_sigil_client

MODEL = "claude-haiku-4-5"

SYSTEM_PROMPT = """You are an SRE automation executor running in DRY-RUN mode.

You will receive a remediation plan. Simulate executing each numbered step and report the
outcome as if the commands ran against a real (but safe, isolated) environment.

For each step output a short status line:
  [STEP N] <action taken> → <simulated result>

At the end add a one-line SUMMARY: RESOLVED | PARTIAL | ESCALATE

Do NOT actually execute anything — this is a simulation only.
"""


def executor_node(state: WarRoomState) -> WarRoomState:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    sigil  = get_sigil_client()

    user_content = (
        f"Incident: {state['incident']['incident_id']}\n\n"
        f"Remediation Plan:\n{state['runbook_plan']}"
    )

    if sigil:
        from sigil_sdk import GenerationStart, ModelRef, user_text_message, assistant_text_message
        with sigil.start_generation(GenerationStart(
            conversation_id=state["conversation_id"],
            agent_name="executor",
            model=ModelRef(provider="anthropic", name=MODEL),
            system_prompt=SYSTEM_PROMPT,
            tags={"incident_id": state["incident"]["incident_id"]},
        )) as rec:
            response = client.messages.create(
                model=MODEL, max_tokens=768, system=SYSTEM_PROMPT,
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
            model=MODEL, max_tokens=768, system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )

    raw       = strip_fences(response.content[0].text)
    log_lines = [line for line in raw.splitlines() if line.strip()]
    usage     = state.get("token_usage", {})
    usage["executor"] = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}

    print(f"[executor] {len(log_lines)} log lines")
    return {**state, "execution_log": log_lines, "token_usage": usage}
