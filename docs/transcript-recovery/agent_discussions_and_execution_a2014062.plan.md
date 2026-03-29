---
name: Agent discussions and execution
overview: Add agent-to-agent review discussions before human approval at each gate (spec, plan, tasks), and implement the full execution phase where Dev codes via Claude CLI and QA tests via Claude CLI with bug-fix loops.
todos:
  - id: stages-events
    content: Add new stages (spec_under_review, plan_under_review, tasks_under_review) to models.py, events.py, workflow.py
    status: pending
  - id: lane-patterns
    content: Add product-architect and pm-product lane patterns to dialogue.py
    status: pending
  - id: discussion-engine
    content: Create app/core/discussion.py with DiscussionEngine for multi-turn agent conversations
    status: pending
  - id: prompts
    content: Add review and execution prompts to agent_prompts.py
    status: pending
  - id: classifier
    content: Update classifier.py with routing rules for review stages and execution
    status: pending
  - id: orchestrator
    content: Add review lifecycle and execution methods to orchestrator.py
    status: pending
  - id: handlers
    content: Rewrite agent_handlers.py with review triggers and execution logic
    status: pending
  - id: dashboard
    content: Update dashboard.html with review and execution stage hints
    status: pending
  - id: e2e-test
    content: "Test full flow: spec review discussion, plan review, tasks review, execution with Claude CLI"
    status: pending
isProject: false
---

# Agent-to-Agent Discussions and Execution Phase

## Problem

Agents work in isolation -- no cross-review, no discussions. Execution phase is a dead stub.

## Solution

Insert review discussion stages between artifact creation and human approval. Build a `DiscussionEngine` for multi-turn agent conversations. Implement execution via Claude CLI.

## New Workflow Flow

- **Spec**: Product drafts -> Architect reviews with Product (discussion) -> Human approves
- **Plan**: Architect drafts -> Dev reviews with Architect (discussion) -> Human approves
- **Tasks**: PM generates -> Product + Architect + Dev review (discussion) -> Human approves
- **Execution**: Dev implements (Claude CLI) -> QA tests (Claude CLI) -> Bug-fix loop if needed

## File Changes

### 1. New stages + events (`app/core/models.py`, `app/core/events.py`)

- Add `spec_under_review`, `plan_under_review`, `tasks_under_review` to `WorkflowStage`
- Add event types: `discussion_started`, `discussion_completed`, `task_implementation_started`, `task_implementation_completed`, `task_qa_started`, `task_qa_completed`

### 2. State machine transitions (`app/core/workflow.py`)

- `spec_in_progress` -> `{spec_under_review}` (was `spec_ready`)
- `spec_under_review` -> `{spec_ready, spec_in_progress}` (new)
- `plan_in_progress` -> `{plan_under_review}` (was `plan_ready`)
- `plan_under_review` -> `{plan_ready, plan_in_progress}` (new)
- `tasks_generated` -> `{tasks_under_review}` (was `waiting_for_tasks_approval`)
- `tasks_under_review` -> `{waiting_for_tasks_approval, tasks_generated}` (new)

### 3. Allowed lane patterns (`app/core/dialogue.py`)

- Add `frozenset({AgentRole.product, AgentRole.architect})`
- Add `frozenset({AgentRole.pm, AgentRole.product})`

### 4. Discussion engine (NEW: `app/core/discussion.py`)

- `DiscussionEngine` class with `run_two_agent_discussion()` and `run_multi_agent_review()`
- Alternates Meridian calls between agents, emitting `agent_message` events each turn
- Consensus detection via "APPROVED" marker in responses
- Max 10 rounds safety cap
- Broadcasts to UI after each message for real-time updates

### 5. Review + execution prompts (`app/core/agent_prompts.py`)

- `ARCHITECT_REVIEW_SPEC_SYSTEM` -- review spec for technical feasibility
- `DEV_REVIEW_PLAN_SYSTEM` -- review plan for implementability
- `*_REVIEW_TASKS_SYSTEM` -- task review prompts for each role
- `DEV_IMPLEMENT_SYSTEM`, `QA_TEST_SYSTEM` -- Claude CLI prompts
- `DEV_FIX_BUG_SYSTEM`, `QA_BUG_REPORT_SYSTEM` -- bug-fix loop prompts

### 6. Agent handlers rewrite (`app/core/agent_handlers.py`)

- Product handler: after spec draft, trigger review discussion with Architect
- Architect handler: after plan draft, trigger review discussion with Dev
- PM handler: after task generation, trigger multi-agent review
- New execution handler: Dev implements tasks via Claude CLI, QA tests, bug-fix loop

### 7. Classifier updates (`app/core/classifier.py`)

- Route `spec_under_review` -> architect
- Route `plan_under_review` -> dev
- Route `tasks_under_review` -> product/architect/dev
- Route `execution_in_progress` -> dev (pick next task)
- Route `task_status_changed` with `ready_for_qa` -> qa
- Route `task_status_changed` with `qa_failed` -> dev

### 8. Orchestrator updates (`app/core/orchestrator.py`)

- `start_spec_review()`, `complete_spec_review()`
- `start_plan_review()`, `complete_plan_review()`
- `start_tasks_review()`, `complete_tasks_review()`
- `execute_next_task()`, `run_qa_for_task()`

### 9. Dashboard updates (`app/templates/dashboard.html`)

- Stage hints for review stages showing "agents are discussing..."
- Execution stage shows task-level progress

### Execution Order

1. Models + events + state machine (stages, transitions, event types)
2. Dialogue patterns
3. Discussion engine (new file)
4. Agent prompts (review + execution)
5. Classifier rules
6. Orchestrator methods
7. Agent handlers rewrite
8. Dashboard UI updates
9. End-to-end test
