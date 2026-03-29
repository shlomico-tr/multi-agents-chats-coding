# Operator Checklist

## Approving and Rejecting Workflow Stages

Workflows pause at approval gates after review discussions. The operator must approve or reject to continue.

### Check for pending approvals

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/overview
```

Look for `"pending_approval"` in the response. If non-null, the workflow is waiting for a human decision.

### Approve

```bash
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/approve
```

The workflow advances to the next stage (e.g., SPEC_UNDER_REVIEW → PLAN_IN_PROGRESS).

### Reject

```bash
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/reject
```

The workflow bounces back to the prior generation stage for rework:

| Current stage | Bounces back to |
|---|---|
| SPEC_UNDER_REVIEW | SPEC_IN_PROGRESS |
| PLAN_UNDER_REVIEW | PLAN_IN_PROGRESS |
| TASKS_UNDER_REVIEW | TASKS_GENERATED |
| FINALIZATION | EXECUTION_IN_PROGRESS |

### Before approving, review the artifacts

```bash
# Read the spec
curl http://localhost:8000/api/workflow/<workflow_id>/artifacts

# Read the review conversation
curl http://localhost:8000/api/workflow/<workflow_id>/conversation
```

Check that the review discussion reached genuine consensus, not just a premature `APPROVED` keyword.

---

## Handling Blocked Workflows

A workflow enters `BLOCKED` status when a task exhausts its fix attempts (default: 5). The Dev-QA loop failed to produce passing code.

### Identify blocked tasks

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/tree
```

Look for tasks with `"status": "blocked"`.

### Investigate

1. Check the conversation for the blocked task's Dev and QA messages:
   ```bash
   curl http://localhost:8000/api/workflow/<workflow_id>/conversation
   ```

2. Check the event log for `TASK_STATUS_CHANGED` and `AGENT_ERROR` events:
   ```bash
   curl http://localhost:8000/api/workflow/<workflow_id>/events
   ```

3. Inspect the task output and QA feedback in the task tree to understand why the loop failed.

### Resolution options

- **Manual fix**: Fix the code yourself, then update the task status via the database or a future admin API.
- **Restart from checkpoint**: Restore the workflow to a prior stage (see "Recovering from Crashes" below) and re-run.
- **Cancel**: If the task is unrecoverable, consider cancelling the workflow.

---

## Recovering from Crashes

The checkpoint system captures a full snapshot on every stage transition.

### On server restart

Non-terminal workflows are automatically detected by `resume_active_workflows()`. The server logs which workflows were found in a non-terminal state.

### Manual checkpoint restore

If a workflow is stuck mid-stage (e.g., the server crashed during execution), restore it from the latest checkpoint:

1. Check what checkpoints exist in the database:
   ```bash
   sqlite3 workflow.db "SELECT id, workflow_id, stage, created_at FROM checkpoints ORDER BY created_at DESC LIMIT 10;"
   ```

2. The checkpoint contains the full workflow snapshot (stage, phases, tasks, active lease). On restore, the system reloads this state and the pipeline can be re-triggered.

3. Re-run the workflow pipeline:
   ```bash
   curl -X POST http://localhost:8000/api/workflow/<workflow_id>/run
   ```

### What the checkpoint captures

- Workflow metadata (id, title, stage)
- All phases (id, title, order, status)
- All tasks (id, title, status, assigned_to, fix_attempts)
- Active lease (if any)
- Latest event timestamp

---

## Inspecting and Resuming Stale Workflows

### List all workflows

```bash
curl http://localhost:8000/api/workflows
```

### Identify stale workflows

A workflow is stale if it is not in a terminal state (`DONE`, `CANCELLED`) and has not progressed recently.

```bash
# Check the last event timestamp
curl http://localhost:8000/api/workflow/<workflow_id>/events
```

Look at the most recent event's `timestamp`. If it is significantly old, the workflow may be stale.

### Check for an active lease

```bash
curl http://localhost:8000/api/workflow/<workflow_id>/overview
```

If `"active_lane"` is non-null but the workflow hasn't progressed, the lease may be stale (e.g., the LLM call timed out or the server restarted mid-conversation).

### Resume a stale workflow

```bash
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/run
```

The pipeline runner checks the current stage and picks up from where it left off. If a lease is still open, it will be cleaned up on the next stage transition.

---

## Common Issues and Troubleshooting

### Meridian proxy not running

**Symptom**: Workflow starts but immediately errors. Event log shows `AGENT_ERROR` events.

**Fix**: Start the Meridian proxy at `http://localhost:3456`. Verify with:
```bash
curl http://localhost:3456/v1/models
```

### Claude CLI not installed or not authenticated

**Symptom**: Execution phase fails. Dev and QA tasks error out.

**Fix**: Install the Claude CLI and authenticate:
```bash
claude --version    # verify installed
claude auth status  # verify authenticated
```

### Workflow stuck at an approval gate

**Symptom**: Workflow stage is `*_UNDER_REVIEW` or `FINALIZATION` and not progressing.

**Fix**: This is expected. The workflow is waiting for human approval. Approve or reject:
```bash
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/approve
# or
curl -X POST http://localhost:8000/api/workflow/<workflow_id>/reject
```

### Task stuck in QA_FAILED loop

**Symptom**: A task keeps cycling between IN_PROGRESS and QA_FAILED.

**Fix**: Check the `fix_attempts` count in the task tree. If it reaches `max_fix_attempts` (default 5), the task will be marked BLOCKED. See "Handling Blocked Workflows" above.

### Database locked errors

**Symptom**: SQLite "database is locked" errors in logs.

**Fix**: The database uses WAL journal mode for concurrent access. If you see lock errors:
1. Ensure only one server process is running.
2. Check for stale `workflow.db-wal` and `workflow.db-shm` files. These are normal WAL artifacts and should not be deleted while the server is running.
3. Restart the server if needed.

### WebSocket connection drops

**Symptom**: Real-time updates stop in the UI.

**Fix**: Refresh the browser page to reconnect. The WebSocket endpoint is at `ws://localhost:8000/ws`.

### Artifacts directory missing

**Symptom**: Artifact save errors.

**Fix**: The artifact manager creates directories automatically at `artifacts/<workflow_id>/`. If permissions are wrong, check that the server process can write to the project directory.
