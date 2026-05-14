"""
SRE War Room — entry point.

Usage:
  python main.py                         # run first incident (INC-AZ-001)
  python main.py INC-AZ-003              # run a specific incident
  python main.py --all                   # run all incidents sequentially
  python main.py --severity P1           # run all P1 incidents sequentially
  python main.py --parallel              # P1s first, then P2/P3/P4 concurrently
  python main.py --parallel --severity P2  # run all P2s in parallel
"""
import sys
import os
import uuid
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(__file__))

from graph import war_room
from incidents import INCIDENTS, get_incident, get_incidents_by_severity
from observability import setup_observability, make_handler, shutdown_observability

DIVIDER = "=" * 72


def run_incident(incident: dict, sigil_client=None) -> dict:
    conversation_id = f"{incident['incident_id']}-{uuid.uuid4().hex[:8]}"

    initial_state = {
        "incident": incident,
        "triage": None,
        "runbook_plan": None,
        "execution_log": None,
        "postmortem": None,
        "cost_report": None,
        "token_usage": {},
        "conversation_id": conversation_id,
    }

    print(f"\n{DIVIDER}")
    print(f"WAR ROOM  |  {incident['incident_id']}  |  {incident['severity_hint']}")
    print(f"Title: {incident['title']}")
    print(DIVIDER)

    # Build a Sigil LangGraph callback handler for this incident.
    # If Grafana is not configured it returns None and LangGraph ignores it.
    handler = make_handler(incident, sigil_client) if sigil_client else None
    invoke_config = {"callbacks": [handler]} if handler else {}

    final_state = war_room.invoke(initial_state, config=invoke_config)

    print(f"\n{'─'*72}")
    print("POST-MORTEM")
    print('─'*72)
    print(final_state["postmortem"])

    print(f"\n{'─'*72}")
    print("COST REPORT")
    print('─'*72)
    print(final_state["cost_report"])
    print(DIVIDER)

    return final_state


def main() -> None:
    args = sys.argv[1:]

    sigil_client, tp, mp = setup_observability()

    try:
        if "--all" in args:
            for inc in INCIDENTS:
                run_incident(inc, sigil_client)

        elif "--parallel" in args:
            import asyncio
            from run_parallel import run_all, run_severity as _run_sev_parallel
            if "--severity" in args:
                idx = args.index("--severity")
                asyncio.run(_run_sev_parallel(args[idx + 1], sigil_client))
            else:
                asyncio.run(run_all(sigil_client))

        elif "--severity" in args:
            idx = args.index("--severity")
            sev = args[idx + 1].upper()
            matching = get_incidents_by_severity(sev)
            if not matching:
                print(f"No incidents with severity {sev}")
                sys.exit(1)
            for inc in matching:
                run_incident(inc, sigil_client)

        elif args and not args[0].startswith("--"):
            inc = get_incident(args[0])
            run_incident(inc, sigil_client)

        else:
            run_incident(INCIDENTS[0], sigil_client)

    finally:
        # Always flush telemetry before exit, even on error
        shutdown_observability(sigil_client, tp, mp)


if __name__ == "__main__":
    main()
