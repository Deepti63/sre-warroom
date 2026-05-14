"""
LangGraph state machine wiring all five SRE agents into a sequential pipeline.

Flow: triage → runbook → executor → postmortem → cost_cop → END
"""
import sys
import os

# Make sure agents/ and project root are importable
sys.path.insert(0, os.path.dirname(__file__))

from langgraph.graph import StateGraph, END
from state import WarRoomState
from agents.triage_agent import triage_node
from agents.runbook_agent import runbook_node
from agents.executor_agent import executor_node
from agents.postmortem_agent import postmortem_node
from agents.cost_cop_agent import cost_cop_node


def build_graph() -> StateGraph:
    graph = StateGraph(WarRoomState)

    graph.add_node("triage",    triage_node)
    graph.add_node("runbook",   runbook_node)
    graph.add_node("executor",  executor_node)
    graph.add_node("postmortem", postmortem_node)
    graph.add_node("cost_cop",  cost_cop_node)

    graph.set_entry_point("triage")
    graph.add_edge("triage",     "runbook")
    graph.add_edge("runbook",    "executor")
    graph.add_edge("executor",   "postmortem")
    graph.add_edge("postmortem", "cost_cop")
    graph.add_edge("cost_cop",   END)

    return graph.compile()


war_room = build_graph()
