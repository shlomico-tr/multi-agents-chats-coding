# Implementation Checklist

Every item in this checklist should fit within at most one person-week.
Recommended target: 2-5 working days per item.

Status legend:

- `[ ]` not started
- `[~]` in progress
- `[x]` done

## 0. Foundations

- [x] `CHK-001` Define core domain models for `WorkflowRun`, `PhaseRun`, `TaskNode`, `ApprovalGate`, `ActiveDialogueLease`, and `ArtifactRecord`.
  Estimate: 3 days
  Depends on: none
  Exit criteria: models compile, fixtures exist, invalid enum values rejected.

- [x] `CHK-002` Define workflow, phase, task, and artifact state machines with backend-enforced transition guards.
  Estimate: 4 days
  Depends on: `CHK-001`
  Exit criteria: transition tests cover allowed and forbidden moves.

- [x] `CHK-003` Introduce structured event schema and append-only event log abstraction.
  Estimate: 3 days
  Depends on: `CHK-001`
  Exit criteria: all core actions can emit typed events.

## 1. Persistence and checkpoints

- [x] `CHK-004` Add SQLite-backed storage for workflows, phases, tasks, approvals, leases, and events.
  Estimate: 5 days
  Depends on: `CHK-001`, `CHK-003`
  Exit criteria: workflow state survives restart.

- [x] `CHK-005` Implement checkpoint snapshots after meaningful super-steps.
  Estimate: 4 days
  Depends on: `CHK-004`
  Exit criteria: checkpoint history can be stored and loaded by `workflow_id`.

- [x] `CHK-006` Add restore/resume bootstrap so the app can resume active workflows and leases on startup.
  Estimate: 3 days
  Depends on: `CHK-004`, `CHK-005`
  Exit criteria: restart resumes the latest active workflow state without corruption.

## 2. PM control plane and lane enforcement

- [x] `CHK-007` Implement PM control-plane service that owns workflow creation, stage advancement, and task assignment.
  Estimate: 4 days
  Depends on: `CHK-002`, `CHK-004`
  Exit criteria: only PM code path can advance main workflow stage.

- [x] `CHK-008` Implement `ActiveDialogueLease` service with open/close/update operations.
  Estimate: 4 days
  Depends on: `CHK-004`, `CHK-007`
  Exit criteria: exactly one active lease per workflow is enforced.

- [x] `CHK-009` Add speaking guards so only lease participants and PM can emit work messages.
  Estimate: 3 days
  Depends on: `CHK-008`
  Exit criteria: non-participant work messages are rejected and logged.

- [x] `CHK-010` Add lease handoff events and next-lane announcements from PM.
  Estimate: 2 days
  Depends on: `CHK-008`, `CHK-009`
  Exit criteria: closing one lane and opening the next creates a visible handoff trail.

## 3. Spec, plan, and tasks artifact flow

- [x] `CHK-011` Implement `product <-> human` lane flow that creates and updates `spec.md`.
  Estimate: 5 days
  Depends on: `CHK-008`, `CHK-009`
  Exit criteria: `spec.md` is created on disk and linked to workflow state.

- [x] `CHK-012` Implement spec approval gate with approve/reject loop back to product.
  Estimate: 3 days
  Depends on: `CHK-011`
  Exit criteria: rejected spec reopens the correct lane and stage.

- [x] `CHK-013` Implement `architect <-> human` lane flow that creates and updates `plan.md`.
  Estimate: 5 days
  Depends on: `CHK-012`
  Exit criteria: `plan.md` is created on disk and linked to workflow state.

- [x] `CHK-014` Implement plan approval gate with approve/reject loop back to architect.
  Estimate: 3 days
  Depends on: `CHK-013`
  Exit criteria: rejected plan reopens the correct lane and stage.

- [x] `CHK-015` Implement PM task generation flow that creates `tasks.md` from approved plan.
  Estimate: 4 days
  Depends on: `CHK-014`
  Exit criteria: `tasks.md` exists and phase/task records are created.

- [x] `CHK-016` Implement human approval gate for `tasks.md`.
  Estimate: 2 days
  Depends on: `CHK-015`
  Exit criteria: tasks approval blocks phase execution until resolved.

## 4. Phase orchestration and TDD

- [x] `CHK-017` Implement `PhaseRun` orchestration and enforce exactly one active phase.
  Estimate: 4 days
  Depends on: `CHK-015`, `CHK-016`
  Exit criteria: next phase cannot start before current phase completes.

- [x] `CHK-018` Implement `dev <-> qa` test-design lane and phase test artifact generation.
  Estimate: 5 days
  Depends on: `CHK-017`
  Exit criteria: current phase gets a durable test artifact before implementation starts.

- [x] `CHK-019` Enforce failing-first TDD checkpoint before implementation is allowed.
  Estimate: 3 days
  Depends on: `CHK-018`
  Exit criteria: implementation lane cannot open until failing baseline is recorded.

- [x] `CHK-020` Implement `dev <-> qa` implementation lane for current phase tasks.
  Estimate: 5 days
  Depends on: `CHK-019`
  Exit criteria: dev can work only on current phase tasks and QA can comment only within the active lane.

- [x] `CHK-021` Implement `dev <-> architect` phase review lane and architect pass/change-request outcomes.
  Estimate: 4 days
  Depends on: `CHK-020`
  Exit criteria: current phase cannot complete without architect review outcome.

- [x] `CHK-022` Implement bounce-back flow from architect review to phase implementation.
  Estimate: 2 days
  Depends on: `CHK-021`
  Exit criteria: review-requested changes reopen the correct phase state and lane.

## 5. Final QA and signoff

- [x] `CHK-023` Implement final `qa <-> dev` regression loop after all phases complete.
  Estimate: 4 days
  Depends on: `CHK-021`, `CHK-022`
  Exit criteria: final QA loop cannot start early and can reopen fixes when needed.

- [x] `CHK-024` Implement `product <-> qa` final signoff lane.
  Estimate: 3 days
  Depends on: `CHK-023`
  Exit criteria: workflow can end only after explicit product+QA signoff.

- [x] `CHK-025` Implement done/blocked/cancelled workflow termination semantics.
  Estimate: 2 days
  Depends on: `CHK-024`
  Exit criteria: terminal workflow states are durable and visible.

## 6. Agent memory

- [x] `CHK-026` Implement role memory and workflow-scoped memory layout under `memory/`.
  Estimate: 4 days
  Depends on: `CHK-004`
  Exit criteria: per-role and per-workflow memory files are created and readable.

- [x] `CHK-027` Implement lane-scoped short-lived memory with close-lane summarization.
  Estimate: 4 days
  Depends on: `CHK-008`, `CHK-026`
  Exit criteria: each lease gets local memory and summary promotion on close.

- [x] `CHK-028` Implement retrieval bundles for agent wake-up context.
  Estimate: 4 days
  Depends on: `CHK-026`, `CHK-027`
  Exit criteria: wake-up context includes only relevant identity, workflow, lane, and semantic context.

- [x] `CHK-029` Implement semantic memory promotion policy and dedupe.
  Estimate: 3 days
  Depends on: `CHK-028`
  Exit criteria: durable memories can be promoted without noisy duplication.

## 7. Runtime and agent execution

- [x] `CHK-030` Replace naive round-robin with event-driven runtime using per-agent cursors and inbox batching.
  Estimate: 5 days
  Depends on: `CHK-003`, `CHK-004`
  Exit criteria: runtime is no longer chat turn-based.

- [x] `CHK-031` Add deterministic routing and classification pipeline before any agent action.
  Estimate: 4 days
  Depends on: `CHK-030`, `CHK-009`
  Exit criteria: irrelevant agents no-op and only lane participants are actionable.

- [x] `CHK-032` Add safe Claude Code CLI runner abstraction with structured result capture.
  Estimate: 4 days
  Depends on: `CHK-031`
  Exit criteria: CLI executions are logged, correlated, and failure-aware.

- [x] `CHK-033` Enforce single active implementation task for dev and correct QA gating.
  Estimate: 3 days
  Depends on: `CHK-020`, `CHK-031`
  Exit criteria: dev cannot hold multiple active tasks and QA cannot validate too early.

## 8. Dashboard and UX

- [x] `CHK-034` Replace the current chat-first shell with a workflow-first layout.
  Estimate: 5 days
  Depends on: `CHK-004`, `CHK-008`
  Exit criteria: top header, left tree, center workspace, right rail, bottom drawer exist.

- [x] `CHK-035` Implement workflow tree projection and live status coloring.
  Estimate: 4 days
  Depends on: `CHK-034`, `CHK-017`
  Exit criteria: tree reflects phases, tasks, statuses, and owners from backend projections.

- [x] `CHK-036` Implement active dialogue lane card and silent-agents display.
  Estimate: 3 days
  Depends on: `CHK-034`, `CHK-008`
  Exit criteria: UI always shows who may currently talk and who is waiting.

- [x] `CHK-037` Implement next-actions, blockers, and active-work projections.
  Estimate: 4 days
  Depends on: `CHK-034`, `CHK-017`, `CHK-020`
  Exit criteria: user can identify the next move without reading raw events.

- [x] `CHK-038` Implement bottom drawer with events, lane transcript, raw messages, and checkpoints.
  Estimate: 3 days
  Depends on: `CHK-034`, `CHK-005`
  Exit criteria: audit surfaces are available but secondary.

- [x] `CHK-039` Apply clean Figma-style visual pass: spacing, color tokens, typography, sticky header, interaction polish.
  Estimate: 4 days
  Depends on: `CHK-035`, `CHK-036`, `CHK-037`, `CHK-038`
  Exit criteria: dashboard matches the clean workflow-first design language.

## 9. Testing, replay, and hardening

- [x] `CHK-040` Add backend tests for workflow transitions, approvals, lane enforcement, phase gating, and task gating.
  Estimate: 5 days
  Depends on: `CHK-025`, `CHK-033`
  Exit criteria: major control-plane invariants are covered.

- [x] `CHK-041` Add tests for checkpoint save/load and startup resume behavior.
  Estimate: 3 days
  Depends on: `CHK-005`, `CHK-006`
  Exit criteria: interrupted runs can resume without state drift.

- [x] `CHK-042` Add replay and audit helpers for workflow debugging.
  Estimate: 4 days
  Depends on: `CHK-041`
  Exit criteria: engineers can inspect prior workflow state and lane history.

- [x] `CHK-043` Add stale lease / stalled phase detection and visible surfacing in projections.
  Estimate: 3 days
  Depends on: `CHK-008`, `CHK-037`
  Exit criteria: inactive work is surfaced as stalled instead of silently hanging.

- [x] `CHK-044` Add end-to-end golden-path test: request -> spec -> plan -> tasks -> one phase -> final QA -> signoff.
  Estimate: 5 days
  Depends on: `CHK-024`, `CHK-033`, `CHK-040`
  Exit criteria: one complete workflow passes in automated integration tests.

## 10. Documentation and rollout

- [x] `CHK-045` Write implementation notes and developer runbook for local usage, workflow replay, and artifact inspection.
  Estimate: 3 days
  Depends on: `CHK-044`
  Exit criteria: another engineer can run and inspect the system locally.

- [x] `CHK-046` Write operator checklist for PM lane changes, approvals, recovery, and blocked workflow handling.
  Estimate: 2 days
  Depends on: `CHK-045`
  Exit criteria: operational handling is documented for non-authors.

- [x] `CHK-047` Run final polish pass on names, status vocab, and UI copy for consistency.
  Estimate: 2 days
  Depends on: `CHK-039`, `CHK-045`
  Exit criteria: terminology is consistent across backend, UI, and docs.

## Recommended milestone grouping

- Milestone A: `CHK-001` to `CHK-010`
- Milestone B: `CHK-011` to `CHK-016`
- Milestone C: `CHK-017` to `CHK-022`
- Milestone D: `CHK-023` to `CHK-029`
- Milestone E: `CHK-030` to `CHK-039`
- Milestone F: `CHK-040` to `CHK-047`
