"""
Parallel incident runner.

Strategy:
  - P1 incidents run first, one at a time  (they're critical, get full resources)
  - P2 / P3 / P4 incidents run concurrently (lower blast radius, can share)

Key concept — asyncio.to_thread():
  The LangGraph pipeline and Anthropic API calls are "blocking" — they sit and
  wait for a network response. asyncio.to_thread() moves each blocking call into
  a background thread so the event loop can start other incidents while waiting.
  No code inside the agents needs to change.

Output:
  Each incident writes its post-mortem + cost report to output/<incident_id>.md
  so parallel terminal output doesn't get jumbled.
"""

import asyncio
import os
import time
import uuid
import pathlib
from dotenv import load_dotenv

load_dotenv()

# Local imports
import sys
sys.path.insert(0, os.path.dirname(__file__))

from graph import war_room
from incidents import INCIDENTS, get_incidents_by_severity
from observability import make_handler

OUTPUT_DIR = pathlib.Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

DIVIDER = "=" * 72


# ── helpers ───────────────────────────────────────────────────────────────────

def _build_initial_state(incident: dict) -> dict:
    return {
        "incident": incident,
        "triage": None,
        "runbook_plan": None,
        "execution_log": None,
        "postmortem": None,
        "cost_report": None,
        "token_usage": {},
        "conversation_id": f"{incident['incident_id']}-{uuid.uuid4().hex[:8]}",
    }


def _save_output(state: dict) -> pathlib.Path:
    """Write post-mortem + cost report to output/<incident_id>.md"""
    inc_id = state["incident"]["incident_id"]
    path = OUTPUT_DIR / f"{inc_id}.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# War Room Report — {inc_id}\n\n")
        f.write(f"**Severity:** {state['triage']['severity']}  \n")
        f.write(f"**Blast radius:** {state['triage']['blast_radius']}  \n\n")
        f.write("---\n\n")
        f.write(state["postmortem"] or "")
        f.write("\n\n---\n\n")
        f.write("## Cost Report\n\n")
        f.write(state["cost_report"] or "")
    return path


# ── core async runner ─────────────────────────────────────────────────────────

async def run_incident_async(incident: dict, label: str = "", sigil_client=None) -> dict:
    """
    Run one incident through the full 5-agent pipeline.

    asyncio.to_thread() is the magic here:
      - It moves the blocking war_room.invoke() call into a thread pool worker.
      - While that thread waits for the Anthropic API, the event loop is free
        to start or continue other incidents.
      - When the API responds, the thread finishes and we get the result back.
    """
    t0 = time.perf_counter()
    inc_id = incident["incident_id"]
    sev    = incident["severity_hint"]

    print(f"  → [{label}] {inc_id} ({sev}) starting...")

    initial_state = _build_initial_state(incident)

    # Attach Sigil handler so each incident threads into its own Grafana conversation
    handler = make_handler(incident, sigil_client) if sigil_client else None
    invoke_config = {"callbacks": [handler]} if handler else {}

    # Run the blocking LangGraph pipeline in a thread pool worker
    final_state = await asyncio.to_thread(war_room.invoke, initial_state, invoke_config)

    elapsed = time.perf_counter() - t0
    triage  = final_state["triage"]
    out_path = _save_output(final_state)

    print(
        f"  ✓ [{label}] {inc_id} done in {elapsed:.1f}s "
        f"| {triage['severity']} {triage['blast_radius']} "
        f"| saved → {out_path.name}"
    )
    return final_state


# ── orchestration ──────────────────────────────────────────────────────────────

async def run_all(sigil_client=None) -> None:
    """
    Orchestrate all incidents with priority-aware parallelism.

    Phase 1 — P1s run sequentially (one at a time, full attention)
    Phase 2 — P2/P3/P4 run concurrently (asyncio.gather fires them all at once)
    """
    p1_incidents    = get_incidents_by_severity("P1")
    other_incidents = [i for i in INCIDENTS if i["severity_hint"] != "P1"]

    total_start = time.perf_counter()

    # ── Phase 1: P1s ──────────────────────────────────────────────────────────
    if p1_incidents:
        print(f"\n{DIVIDER}")
        print(f"PHASE 1 — {len(p1_incidents)} P1 incident(s) — running sequentially")
        print(DIVIDER)
        for inc in p1_incidents:
            await run_incident_async(inc, label="P1", sigil_client=sigil_client)

    # ── Phase 2: P2/P3/P4 concurrently ────────────────────────────────────────
    if other_incidents:
        print(f"\n{DIVIDER}")
        print(f"PHASE 2 — {len(other_incidents)} lower-severity incidents — running in parallel")
        print(DIVIDER)

        # asyncio.gather() fires all coroutines at the same time and waits
        # until every single one finishes before moving on.
        # Think of it as: "start all of these, then meet back here when done."
        tasks = [
            run_incident_async(inc, label=inc["severity_hint"], sigil_client=sigil_client)
            for inc in other_incidents
        ]
        await asyncio.gather(*tasks)

    total_elapsed = time.perf_counter() - total_start
    print(f"\n{DIVIDER}")
    print(f"ALL DONE — {len(INCIDENTS)} incidents in {total_elapsed:.1f}s")
    print(f"Reports saved to: {OUTPUT_DIR}")
    print(DIVIDER)


async def run_severity(severity: str, sigil_client=None) -> None:
    """Run all incidents of a given severity in parallel."""
    incidents = get_incidents_by_severity(severity.upper())
    if not incidents:
        print(f"No incidents with severity {severity.upper()}")
        return

    print(f"\n{DIVIDER}")
    print(f"Running {len(incidents)} {severity.upper()} incidents in parallel")
    print(DIVIDER)

    tasks = [run_incident_async(inc, label=severity.upper(), sigil_client=sigil_client) for inc in incidents]
    await asyncio.gather(*tasks)


# ── entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Parallel SRE War Room runner")
    parser.add_argument("--severity", help="Run only this severity (P1/P2/P3/P4) in parallel")
    args = parser.parse_args()

    if args.severity:
        asyncio.run(run_severity(args.severity))
    else:
        asyncio.run(run_all())
