# SRE War Room — Multi-Agent Incident Response System

A 5-agent AI pipeline that automatically triages, remediates, and writes post-mortems for infrastructure incidents — end to end, no human in the loop.

Built with Python, LangGraph, Anthropic Claude, and Grafana AI Observability.

---

## Architecture

```
Incident Alert
      │
      ▼
 [triage-agent]      → Claude Haiku  → severity P1-P4, blast radius
      │
      ▼
 [runbook-agent]     → Claude Sonnet → remediation plan from playbooks
      │
      ▼
 [executor-agent]    → Claude Haiku  → dry-run simulation of each step
      │
      ▼
 [postmortem-agent]  → Claude Sonnet → blameless post-mortem document
      │
      ▼
 [cost-cop-agent]    → Claude Haiku  → token usage audit + cost report
```

Each incident runs as one LangGraph state machine. All 5 agent calls are threaded into a single Grafana AI Observability conversation — one incident = one conversation.

---

## Features

- **Priority-aware parallel processing** — P1 incidents run first and alone; P2/P3/P4 run concurrently via `asyncio`
- **Full LLM observability** — every prompt, response, token count, and latency tracked in Grafana
- **Runbook matching** — agents load relevant playbooks from `/runbooks` based on affected services
- **Graceful degradation** — runs without Grafana configured; observability is opt-in
- **8 realistic Azure DevOps incidents** — P1 through P4 scenarios for testing

---

## Stack

| Component | Tool |
|-----------|------|
| Agent orchestration | LangGraph |
| LLM provider | Anthropic Claude (Haiku + Sonnet) |
| Observability | Grafana AI Observability (Sigil SDK) |
| Language | Python 3.12+ |

---

## Project Structure

```
sre-warroom/
├── agents/
│   ├── triage_agent.py       # P1-P4 classification
│   ├── runbook_agent.py      # remediation plan
│   ├── executor_agent.py     # dry-run simulation
│   ├── postmortem_agent.py   # blameless post-mortem
│   └── cost_cop_agent.py     # token cost audit
├── runbooks/                 # markdown playbooks per service
├── incidents.py              # 8 fake Azure DevOps alerts
├── graph.py                  # LangGraph state machine
├── state.py                  # shared WarRoomState schema
├── observability.py          # Grafana Sigil + OTel setup
├── main.py                   # CLI entry point
├── run_parallel.py           # async parallel runner
└── utils.py                  # shared helpers
```

---

## Quickstart

### 1. Clone and set up environment

```bash
git clone https://github.com/YOUR-USERNAME/sre-warroom.git
cd sre-warroom
python -m venv sre-env
source sre-env/bin/activate        # Windows: sre-env\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

```
ANTHROPIC_API_KEY=sk-ant-...

# Optional: Grafana AI Observability
SIGIL_ENDPOINT=https://sigil-prod-xx.grafana.net
SIGIL_PROTOCOL=http
SIGIL_AUTH_MODE=basic
SIGIL_AUTH_TENANT_ID=your-instance-id
SIGIL_AUTH_TOKEN=glc_...
```

### 3. Run

```bash
# Single incident
python main.py INC-AZ-001

# All P1 incidents
python main.py --severity P1

# All incidents sequentially
python main.py --all

# P1s first, then P2/P3/P4 in parallel
python main.py --parallel
```

---

## Grafana AI Observability

When `SIGIL_ENDPOINT` is configured, every run appears in Grafana as a conversation with 5 linked LLM calls:

- Agent name, model, prompt, response
- Token usage per agent
- Latency per step
- Full incident thread under one `conversation_id`

Sign up free at [grafana.com](https://grafana.com/auth/sign-up/create-user).

---

## Incidents

8 realistic Azure DevOps pipeline failure scenarios across P1-P4:

| ID | Severity | Scenario |
|----|----------|----------|
| INC-AZ-001 | P1 | Agent pool exhausted — prod release blocked |
| INC-AZ-002 | P1 | OOM-killed build, artifact never published |
| INC-AZ-003 | P2 | Integration tests 503 (crashloop, bad readinessProbe) |
| INC-AZ-004 | P2 | Terraform apply timeout, stale state lock |
| INC-AZ-005 | P2 | ACR 429 throttle from concurrent builds |
| INC-AZ-006 | P3 | Coverage gate blocking PR |
| INC-AZ-007 | P3 | SAST found hardcoded SAS token in build log |
| INC-AZ-008 | P4 | Scheduled pipeline skipped (noisy alert) |

---

## Inspired by

[SRE War Room — Grafana AI Observability](https://kraghavan.ca/llm-infrastructure/observability/grafana/2026/04/25/sre-war-room-grafana-observbility.html) by Karthik Raghavan.

Built as a learning project with the assistance of [Claude Code](https://claude.ai/code).
