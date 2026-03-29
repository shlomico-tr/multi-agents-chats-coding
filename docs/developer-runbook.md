# Developer Runbook

## Local Setup

### Prerequisites

- Python 3.11+
- [Meridian proxy](http://localhost:3456) running locally (LLM proxy, OpenAI-compatible)
- `claude` CLI installed and authenticated (used for Dev/QA code execution)

### Install

```bash
git clone <repo-url> && cd multi-agents-chats-coding
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If no `requirements.txt` exists yet, install dependencies manually:

```bash
pip install fastapi uvicorn pyyaml aiofiles httpx
pip install pytest pytest-asyncio  # for tests
```

### Start the Server

```bash
uvicorn app.main:app --port 8000 --reload
```

Open `http://localhost:8000` for the workflow dashboard UI.

---

## Creating and Running a Workflow

### 1. Create a workflow

```bash
curl -X POST http://localhost:8000/api/workflow \
  -H "Content-Type: application/json" \
  -d '{"title": "My Feature", "description": "Build a REST API for user management"}'
```

Returns `{ "workflow_id": "<uuid>", "title": "My Feature", "stage": "spec_in_progress" }`.

### 2. Run the full pipeline

```bash
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/run
```

This launches the SDLC pipeline in a background thread. The workflow progresses through all stages automatically, pausing at approval gates.

### 3. Approve or reject at gates

```bash
# Approve
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/approve

# Reject (bounces back to the previous generation stage)
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/reject
```

---

## Inspecting a Workflow

### Overview (stage, active lane, pending approval, counts)

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/overview
```

### Conversation (all agent messages in order)

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/conversation
```

### Phase and task tree

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/tree
```

Returns nested phases with their tasks and statuses.

### Event log (full audit trail)

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/events
```

Events include: `WORKFLOW_CREATED`, `STAGE_CHANGED`, `LEASE_OPENED`, `LEASE_CLOSED`, `MESSAGE_EMITTED`, `ARTIFACT_CREATED`, `APPROVAL_REQUESTED`, `APPROVAL_RESOLVED`, `TASK_STATUS_CHANGED`, and more.

### Artifacts (spec, plan, tasks with content and versions)

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/artifacts
```

Artifacts are also stored on disk at `artifacts/<workflow_id>/spec.md`, `plan.md`, etc.

### List all workflows

```bash
curl http://localhost:8000/api/workflows
```

---

## Running Tests

```bash
pytest tests/
```

Key test files:

| File | What it covers |
|------|----------------|
| `test_e2e_golden_path.py` | Full workflow from creation to DONE with mocked LLM callbacks |
| `test_state_machine.py` | Transition guard enforcement for workflow, phase, and task |
| `test_workflow_transitions.py` | Stage routing and rejection loops |
| `test_checkpoint_resume.py` | Snapshot capture, restore, and crash recovery |
| `test_discussion_engine.py` | Paired and multi-agent review protocols |
| `test_pm_control.py` | Lease management and speaking guards |
| `test_memory.py` | Tiered memory (lane, role, workflow, semantic) |
| `test_storage.py` | SQLite CRUD operations |
| `test_approval.py` | Approval gate lifecycle |
| `test_artifacts.py` | Artifact versioning |
| `test_replay.py` | Event replay idempotency |
| `test_stale_detection.py` | Stale lease detection |

All tests use mocked LLM backends. No running Meridian proxy or Claude CLI is required for the test suite.

---

## Architecture Overview

### Directory Layout

```
app/
  main.py              # FastAPI endpoints, WebSocket, background pipeline runner
  config.py            # YAML config loader
  chat_engine.py       # Legacy multi-agent free-form chat
  agent.py             # Agent wrapper
  core/
    models.py          # Domain models and enums (WorkflowRun, PhaseRun, TaskNode, etc.)
    state_machine.py   # Transition guards for workflow, phase, and task state machines
    pm_control.py      # PM Control Plane: stage advancement, lane/lease management, speaking guards
    discussion_engine.py  # Paired and multi-agent review protocols with approval detection
    orchestrator.py    # Top-level orchestration: wires PM, artifacts, discussion, approval, checkpoint
    storage.py         # SQLite persistence (WAL mode) for all domain objects
    events.py          # Append-only event log with 14 event types
    checkpoint.py      # Snapshot capture and restore for crash recovery
    approval.py        # Approval gate service (request, resolve, query)
    artifacts.py       # Spec/plan file versioning on disk + metadata in DB
    agent_handlers.py  # LLM callback factory (Meridian HTTP + Claude CLI subprocess)
    agent_prompts.py   # Prompt builder from agent configs and skills
    memory.py          # Tiered agent memory with semantic promotion
    cli_runner.py      # Claude CLI subprocess wrapper with role-based tool restrictions
workflow-config.yaml   # Full pipeline definition: agents, phases, stages, reviews, tools
agents.yaml            # Chat agent configuration (legacy free-form discussion)
```

### Data Flow

```
User (API) ─→ FastAPI (main.py)
                 │
                 ├─→ Orchestrator
                 │     ├─→ PM Control Plane (stage transitions, leases, guards)
                 │     ├─→ Discussion Engine (paired/multi-agent reviews)
                 │     ├─→ Agent Handlers (LLM calls via Meridian or Claude CLI)
                 │     ├─→ Artifact Manager (disk + DB versioning)
                 │     ├─→ Approval Service (human approval gates)
                 │     ├─→ Checkpoint Manager (snapshot/restore)
                 │     └─→ Memory Manager (lane/role/workflow/semantic)
                 │
                 └─→ SQLite Storage (workflows, phases, tasks, events, leases, checkpoints)
```

---

## Key Design Decisions

### Meridian Proxy vs Claude CLI

The system uses two LLM backends for different purposes:

- **Meridian proxy** (`http://localhost:3456/v1`): OpenAI-compatible HTTP API used for text generation and review tasks. All agents (Product, Architect, PM, Dev, QA) use Meridian for thinking, reviewing, and planning.
- **Claude CLI** (`claude -p`): Subprocess invocation used exclusively for code execution tasks (Dev implementation, QA testing). The CLI provides file I/O tools (`Read`, `Write`, `Edit`, `Bash`) scoped by agent role:
  - **Dev**: Read, Write, Edit, Bash
  - **QA**: Read, Bash (read-only + test execution)

This separation keeps text-heavy reasoning on a fast HTTP proxy while giving code agents direct filesystem access through the CLI's tool system.

### Paired Discussions

Reviews use a structured turn-taking protocol rather than free-form conversation:

- **Paired discussion** (spec review, plan review, finalization): One reviewer and one defender alternate. The reviewer critiques; the defender revises and responds. The loop ends when the reviewer's message starts with `APPROVED`. Maximum 10 rounds.
- **Multi-agent review** (task breakdown): All reviewers speak each round. Consensus requires every reviewer to output `APPROVED`. Maximum 5 rounds.

This bounded protocol prevents infinite review loops and guarantees forward progress.

### State Machines

Three interlocking state machines enforce valid transitions:

- **Workflow** (13 stages): Guards prevent skipping stages or making illegal transitions. Rejection at a review gate bounces back to the prior generation stage.
- **Phase** (4 statuses): PENDING → ACTIVE → COMPLETED/FAILED. Phases execute in order.
- **Task** (6 statuses): PENDING → IN_PROGRESS → READY_FOR_QA → PASSED/QA_FAILED. QA failure triggers a fix loop (up to `max_fix_attempts`), after which the task is marked BLOCKED.

### Lanes and Leases

A **lane** (internally `ActiveDialogueLease`) is a temporary scope for a structured conversation. Only agents listed as participants in the current lane (plus PM, who always has access) may emit messages. This prevents agents from speaking out of turn.

Leases track:
- `lane_type` (e.g., `spec_review`, `dev_implement`, `qa_test`)
- `participants` (list of agent roles)
- `round_count` (incremented each turn)
- `opened_at` / `closed_at` timestamps

### Checkpoint and Recovery

On every stage transition, the system captures a full snapshot: workflow metadata, all phases, all tasks, active lease, and latest event timestamp. On crash recovery, `resume_active_workflows()` finds all non-terminal workflows and restores them from the latest checkpoint.
