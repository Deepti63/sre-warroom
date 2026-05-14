"""
Cost-Cop Agent — FinOps auditor.
Model : Claude Haiku (cheap meta-analysis)
Output: Token usage report + cost estimate + flags
"""
import os
import anthropic
from state import WarRoomState
from utils import strip_fences
from observability import get_sigil_client

MODEL = "claude-haiku-4-5"

COSTS = {
    "claude-haiku-4-5":  {"input": 0.80,  "output": 4.00},
    "claude-sonnet-4-6": {"input": 3.00,  "output": 15.00},
}

SYSTEM_PROMPT = """You are a FinOps auditor reviewing LLM token consumption for an SRE pipeline.

Given a token usage breakdown per agent, compute:
1. Cost per agent (USD)
2. Total pipeline cost
3. Which agent is most expensive
4. A recommendation to reduce cost if total > $0.05 per incident

Respond in Markdown with a cost table and a short "## Verdict" section.
"""


def _estimate_cost(agent_name: str, usage: dict[str, int]) -> float:
    model_map = {
        "triage": "claude-haiku-4-5", "executor": "claude-haiku-4-5",
        "runbook": "claude-sonnet-4-6", "postmortem": "claude-sonnet-4-6",
    }
    rates = COSTS[model_map.get(agent_name, "claude-haiku-4-5")]
    return (usage["input"] * rates["input"] + usage["output"] * rates["output"]) / 1_000_000


def cost_cop_node(state: WarRoomState) -> WarRoomState:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    sigil  = get_sigil_client()

    token_usage = state.get("token_usage", {})
    model_label = {"triage": "haiku", "executor": "haiku", "runbook": "sonnet", "postmortem": "sonnet"}

    lines = ["Agent | Model | Input tokens | Output tokens | Est. cost (USD)",
             "------|-------|-------------|---------------|----------------"]
    for agent, usage in token_usage.items():
        lines.append(
            f"{agent} | {model_label.get(agent,'haiku')} | "
            f"{usage['input']} | {usage['output']} | ${_estimate_cost(agent, usage):.5f}"
        )
    user_content = f"Incident: {state['incident']['incident_id']}\n\nToken usage:\n" + "\n".join(lines)

    if sigil:
        from sigil_sdk import GenerationStart, ModelRef, user_text_message, assistant_text_message
        with sigil.start_generation(GenerationStart(
            conversation_id=state["conversation_id"],
            agent_name="cost-cop",
            model=ModelRef(provider="anthropic", name=MODEL),
            system_prompt=SYSTEM_PROMPT,
            tags={"incident_id": state["incident"]["incident_id"]},
        )) as rec:
            response = client.messages.create(
                model=MODEL, max_tokens=512, system=SYSTEM_PROMPT,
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
            model=MODEL, max_tokens=512, system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )

    report = strip_fences(response.content[0].text)
    token_usage["cost_cop"] = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}

    print(f"[cost-cop] report ready")
    return {**state, "cost_report": report, "token_usage": token_usage}
