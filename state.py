from typing import Any, Optional
from typing_extensions import TypedDict


class WarRoomState(TypedDict):
    # Incoming incident
    incident: dict[str, Any]

    # Triage output
    triage: Optional[dict[str, Any]]

    # Runbook agent output
    runbook_plan: Optional[str]

    # Executor output
    execution_log: Optional[list[str]]

    # Post-mortem document
    postmortem: Optional[str]

    # Cost-cop analysis
    cost_report: Optional[str]

    # Accumulated token usage per agent: {"agent": {"input": N, "output": N}}
    token_usage: dict[str, dict[str, int]]

    # Running conversation thread id (one per incident)
    conversation_id: str
