import asyncio
import json
import logging
import threading
import time
import traceback
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse

from app.config import load_config
from app.chat_engine import ChatEngine
from app.core.storage import SQLiteStorage
from app.core.events import EventLog
from app.core.orchestrator import WorkflowOrchestrator
from app.core.agent_handlers import AgentHandlers, AgentHandlerConfig
from app.core.agent_prompts import AgentPrompts
from app.core.cli_runner import CLIRunner
from app.core.memory import MemoryManager
from app.core.models import WorkflowStage, AgentRole, ApprovalStatus, ArtifactType
from app.core.traffic_store import TrafficStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("workflow")

_traffic_logger = logging.getLogger("meridian.traffic")
_traffic_logger.setLevel(logging.DEBUG)
_traffic_handler = logging.FileHandler("meridian_traffic.log", encoding="utf-8")
_traffic_handler.setFormatter(
    logging.Formatter("%(asctime)s %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
)
_traffic_logger.addHandler(_traffic_handler)
_traffic_logger.propagate = True

config = load_config()
engine: ChatEngine | None = None
connected_clients: set[WebSocket] = set()

storage = SQLiteStorage("workflow.db")
event_log = EventLog(storage=storage)
orchestrator = WorkflowOrchestrator(storage, event_log)
memory_manager = MemoryManager(storage)
prompts = AgentPrompts()
cli_runner = CLIRunner()
traffic_store = TrafficStore("workflow.db")
handlers = AgentHandlers(AgentHandlerConfig(), prompts, cli_runner, memory_manager, traffic_store, storage=storage)


def _on_agent_thinking(workflow_id: str | None, agent: str | None, step: str | None = None):
    """Broadcast a thinking indicator to all connected WebSocket clients."""
    payload = {
        "type": "agent_thinking",
        "workflow_id": workflow_id,
        "agent": agent,
        "step": step,
    }
    if _loop and _loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast(payload), _loop)


handlers.set_on_thinking(_on_agent_thinking)


def _on_event_appended(event):
    """Broadcast new message events to WebSocket clients immediately."""
    from app.core.events import EventType
    if event.event_type == EventType.MESSAGE_EMITTED:
        payload = {
            "type": "new_message",
            "workflow_id": event.workflow_id,
            "agent": event.agent.value if event.agent else None,
        }
        if _loop and _loop.is_running():
            asyncio.run_coroutine_threadsafe(broadcast(payload), _loop)


event_log.set_on_append(_on_event_appended)

active_workflow_threads: dict[str, threading.Thread] = {}
workflow_status: dict[str, dict] = {}


def _on_orchestrator_message(workflow_id: str, agent: str, content: str) -> None:
    """Broadcast new conversation messages to WebSocket clients (thread-safe)."""
    payload = {
        "type": "new_message",
        "workflow_id": workflow_id,
        "agent": agent,
        "content": content,
    }
    if _loop and _loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast(payload), _loop)


orchestrator.on_message(_on_orchestrator_message)


def _on_orchestrator_approval_required(workflow_id: str, gate_type: str, reason: str) -> None:
    """Broadcast human_approval_required from orchestrator-internal gates (e.g. QA escalation)."""
    gate = orchestrator.approval.get_pending_approval(workflow_id)
    if not gate:
        return
    context = orchestrator.get_approval_context(workflow_id, gate_type)
    _broadcast_human_approval_required(workflow_id, gate, reason, context)


orchestrator.on_approval_required(_on_orchestrator_approval_required)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _loop
    _loop = asyncio.get_running_loop()
    log.info("Workflow engine starting up")
    yield
    log.info("Workflow engine shutting down")
    _loop = None
    if engine:
        engine.stop()


app = FastAPI(title="Multi-Agent Workflow Engine", lifespan=lifespan)
_TEMPLATE_DIR = Path(__file__).parent / "templates"


@app.get("/health")
async def health():
    return {"status": "ok"}


async def broadcast(message: dict):
    data = json.dumps(message, default=str)
    disconnected = set()
    for ws in connected_clients:
        try:
            await ws.send_text(data)
        except Exception:
            disconnected.add(ws)
    connected_clients.difference_update(disconnected)


_loop: asyncio.AbstractEventLoop | None = None


def update_status(workflow_id: str, stage: str, message: str = "", error: str = ""):
    workflow_status[workflow_id] = {
        "stage": stage,
        "message": message,
        "error": error,
        "running": error == "" and stage != "done" and stage != "blocked" and stage != "cancelled",
    }
    log.info(f"[{workflow_id[:8]}] Stage: {stage} | {message}")
    if error:
        log.error(f"[{workflow_id[:8]}] ERROR: {error}")
    _broadcast_workflow_update(workflow_id, stage, message, error)


def _broadcast_workflow_update(workflow_id: str, stage: str, message: str = "", error: str = ""):
    """Push a workflow update to all connected WebSocket clients (thread-safe)."""
    payload = {
        "type": "workflow_update",
        "workflow_id": workflow_id,
        "stage": stage,
        "message": message,
        "error": error,
    }
    if _loop and _loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast(payload), _loop)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    html_content = (_TEMPLATE_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(content=html_content)


@app.get("/api/config")
async def get_config():
    return {
        "agents": [
            {"name": a.name, "avatar": a.avatar, "color": a.color}
            for a in config.agents
        ],
    }


# ── Workflow API ──────────────────────────────────────────────────

@app.post("/api/workflow")
async def create_workflow(request: Request):
    body = await request.json()
    title = body.get("title", "Untitled")
    description = body.get("description", "")
    directory = body.get("directory", "")
    log.info(f"Creating workflow: {title} (directory={directory or 'none'})")
    wf = orchestrator.start_workflow(title, description)

    if directory:
        storage.set_workflow_context(wf.id, "clone_path", directory)
        log.info(f"Stored clone_path={directory} for workflow {wf.id[:8]}")

    log.info(f"Workflow created: {wf.id} stage={wf.stage.value}")
    return {
        "workflow_id": wf.id,
        "title": wf.title,
        "stage": wf.stage.value,
        "directory": directory or None,
    }


@app.get("/api/workflow/{workflow_id}/overview")
async def workflow_overview(workflow_id: str):
    overview = orchestrator.get_workflow_overview(workflow_id)
    status = workflow_status.get(workflow_id, {})
    overview["pipeline_running"] = status.get("running", False)
    overview["pipeline_message"] = status.get("message", "")
    overview["pipeline_error"] = status.get("error", "")
    return overview


@app.get("/api/workflow/{workflow_id}/conversation")
async def workflow_conversation(workflow_id: str):
    return {"messages": orchestrator.get_conversation(workflow_id)}


@app.get("/api/workflow/{workflow_id}/tree")
async def workflow_tree(workflow_id: str):
    phases = storage.get_phases(workflow_id)
    tree = []
    for p in sorted(phases, key=lambda x: x.phase_order):
        tasks = storage.get_tasks(p.id)
        tree.append({
            "phase_id": p.id,
            "phase_title": p.phase_title,
            "phase_order": p.phase_order,
            "status": p.status.value,
            "tasks": [
                {
                    "task_id": t.id,
                    "title": t.title,
                    "status": t.status.value,
                    "assigned_to": t.assigned_to.value,
                    "fix_attempts": t.fix_attempts,
                }
                for t in tasks
            ],
        })
    return {"tree": tree}


@app.get("/api/workflow/{workflow_id}/events")
async def workflow_events(workflow_id: str):
    events = event_log.get_events(workflow_id)
    return {
        "events": [
            {
                "id": e.id,
                "event_type": e.event_type.value,
                "agent": e.agent.value if e.agent else None,
                "timestamp": e.timestamp.isoformat(),
                "payload": e.payload,
            }
            for e in events
        ]
    }


@app.get("/api/workflow/{workflow_id}/artifacts")
async def workflow_artifacts(workflow_id: str):
    records = storage.get_artifacts(workflow_id)
    artifacts = []
    for r in records:
        content = orchestrator.artifacts.read_artifact(workflow_id, r.artifact_type)
        artifacts.append({
            "id": r.id,
            "type": r.artifact_type.value,
            "file_path": r.file_path,
            "version": r.version,
            "content": content[:50000] if content else None,
        })
    return {"artifacts": artifacts}


@app.post("/api/workflow/{workflow_id}/run")
async def run_workflow(workflow_id: str):
    wf = storage.get_workflow(workflow_id)
    if not wf:
        return {"error": "Workflow not found"}

    if workflow_id in active_workflow_threads:
        t = active_workflow_threads[workflow_id]
        if t.is_alive():
            return {"status": "already_running"}

    log.info(f"Starting pipeline for workflow {workflow_id[:8]}: {wf.title}")

    def _run():
        _run_workflow_pipeline(workflow_id)

    t = threading.Thread(target=_run, daemon=True, name=f"wf-{workflow_id[:8]}")
    t.start()
    active_workflow_threads[workflow_id] = t
    return {"status": "started", "workflow_id": workflow_id}


@app.post("/api/workflow/{workflow_id}/approve")
async def approve_workflow(workflow_id: str, request: Request):
    body = await request.json() if request.headers.get("content-type") == "application/json" else {}
    gate = orchestrator.approval.get_pending_approval(workflow_id)
    if not gate:
        return {"error": "No pending approval"}
    orchestrator.approval.resolve_approval(gate.id, True, reviewer="human", comment=body.get("comment", ""))
    log.info(f"Workflow {workflow_id[:8]} approved by human")
    await broadcast({
        "type": "approval_resolved",
        "workflow_id": workflow_id,
        "gate_id": gate.id,
        "approved": True,
    })
    return {"status": "approved", "gate_id": gate.id}


@app.post("/api/workflow/{workflow_id}/reject")
async def reject_workflow(workflow_id: str, request: Request):
    body = await request.json() if request.headers.get("content-type") == "application/json" else {}
    gate = orchestrator.approval.get_pending_approval(workflow_id)
    if not gate:
        return {"error": "No pending approval"}
    orchestrator.approval.resolve_approval(gate.id, False, reviewer="human", comment=body.get("comment", ""))
    log.info(f"Workflow {workflow_id[:8]} rejected by human")
    await broadcast({
        "type": "approval_resolved",
        "workflow_id": workflow_id,
        "gate_id": gate.id,
        "approved": False,
    })
    return {"status": "rejected", "gate_id": gate.id}


@app.get("/api/workflow/{workflow_id}/approval-context")
async def get_approval_context(workflow_id: str):
    """Return pending approval gate info plus full artifact content for the UI modal."""
    gate = orchestrator.approval.get_pending_approval(workflow_id)
    if not gate:
        return {"error": "No pending approval"}
    context = orchestrator.get_approval_context(workflow_id, gate.gate_type)
    return {
        "gate_id": gate.id,
        "gate_type": gate.gate_type,
        **context,
    }


@app.get("/api/workflows")
async def list_workflows():
    workflows = storage.list_workflows()
    return {
        "workflows": [
            {
                "id": w.id,
                "title": w.title,
                "stage": w.stage.value,
                "created_at": w.created_at.isoformat(),
                "running": workflow_status.get(w.id, {}).get("running", False),
            }
            for w in workflows
        ]
    }


# ── Traffic inspection API ────────────────────────────────────────

@app.get("/api/traffic/{workflow_id}")
async def get_traffic(workflow_id: str):
    entries = traffic_store.get_by_workflow(workflow_id, limit=200)
    return {"entries": entries}


@app.get("/api/traffic-detail/{traffic_id}")
async def get_traffic_detail(traffic_id: str):
    entry = traffic_store.get_by_id(traffic_id)
    if not entry:
        return {"error": "Not found"}
    return entry


@app.get("/api/traffic-match/{workflow_id}")
async def match_traffic(workflow_id: str, agent: str = "", ts: float = 0):
    """Find traffic entry closest to a message timestamp + agent."""
    entry = traffic_store.find_by_timestamp(workflow_id, agent, ts, window_seconds=300)
    return entry or {"error": "No matching traffic entry found"}


@app.get("/api/traffic-chain/{group_id}")
async def get_traffic_chain(group_id: str):
    """Return all entries in a 3-step flow chain, ordered chronologically."""
    entries = traffic_store.get_by_group(group_id)
    if not entries:
        return {"error": "No chain found"}
    return {"entries": entries}


# ── Legacy chat API (preserved) ──────────────────────────────────

@app.get("/api/history")
async def get_history():
    if engine:
        return {"messages": engine.chat_history}
    return {"messages": []}


@app.post("/api/chat/start")
async def start_chat(request: Request):
    global engine
    body = await request.json() if request.headers.get("content-type") == "application/json" else {}
    topic = body.get("topic", config.chat.topic)
    if engine and engine.running:
        return {"status": "already_running"}
    engine = ChatEngine(config)
    engine.on_message(broadcast)
    engine.start(topic)
    return {"status": "started", "topic": topic}


@app.post("/api/chat/stop")
async def stop_chat():
    if engine:
        engine.stop()
        return {"status": "stopped"}
    return {"status": "not_running"}


# ── WebSocket ─────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg.get("action") == "start":
                topic = msg.get("topic", config.chat.topic)
                await _start_chat_internal(topic)
            elif msg.get("action") == "stop":
                if engine:
                    engine.stop()
    except WebSocketDisconnect:
        connected_clients.discard(websocket)


async def _start_chat_internal(topic: str):
    global engine
    if engine and engine.running:
        return
    engine = ChatEngine(config)
    engine.on_message(broadcast)
    engine.start(topic)


# ── Background workflow runner ────────────────────────────────────

MAX_REVIEW_RETRIES = 2
APPROVAL_POLL_INTERVAL = 2  # seconds


def _request_human_gate(workflow_id: str, gate_type: str, reason: str) -> bool:
    """Create a human approval gate, broadcast to UI, and block until resolved.

    Returns True if approved, False if rejected.
    """
    gate = orchestrator.approval.request_approval(workflow_id, gate_type)
    log.info(f"[{workflow_id[:8]}] Human gate requested: {gate_type} (gate={gate.id[:8]})")
    update_status(workflow_id, "awaiting_human", f"Waiting for human: {reason}")

    context = orchestrator.get_approval_context(workflow_id, gate_type)
    _broadcast_human_approval_required(workflow_id, gate, reason, context)

    while True:
        refreshed = orchestrator.approval.get_pending_approval(workflow_id)
        if refreshed is None or refreshed.id != gate.id:
            resolved = orchestrator.approval._find_approval(gate.id)
            is_approved = resolved.status == ApprovalStatus.APPROVED
            log.info(f"[{workflow_id[:8]}] Human gate resolved: {gate_type} -> {'approved' if is_approved else 'rejected'}")
            return is_approved
        time.sleep(APPROVAL_POLL_INTERVAL)


def _broadcast_human_approval_required(
    workflow_id: str, gate, reason: str, context: dict
):
    payload = {
        "type": "human_approval_required",
        "workflow_id": workflow_id,
        "gate_id": gate.id,
        "gate_type": gate.gate_type,
        "reason": reason,
        "artifacts": context.get("artifacts", {}),
        "related_files": context.get("related_files", []),
    }
    if _loop and _loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast(payload), _loop)


def _run_workflow_pipeline(workflow_id: str):
    """Run the full SDLC pipeline with review-retry loops. Called in a background thread."""
    wf = storage.get_workflow(workflow_id)
    if not wf:
        log.error(f"Workflow {workflow_id} not found")
        return

    try:
        _run_pipeline_stages(workflow_id)

        final_wf = storage.get_workflow(workflow_id)
        update_status(workflow_id, final_wf.stage.value, f"Pipeline finished at {final_wf.stage.value}")
        log.info(f"Workflow {workflow_id[:8]} completed: {final_wf.stage.value}")

    except Exception as e:
        tb = traceback.format_exc()
        log.error(f"Workflow {workflow_id[:8]} FAILED:\n{tb}")
        update_status(workflow_id, "error", error=f"{type(e).__name__}: {e}")


def _run_pipeline_stages(workflow_id: str):
    """Drive the workflow through all SDLC stages with human gates after each review."""

    # ─── Stage 0: Discovery ──────────────────────────────────
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.DISCOVERY_IN_PROGRESS:
        update_status(workflow_id, "discovery_in_progress", "Architect discovering APIs and project context...")
        orchestrator.run_discovery(
            workflow_id,
            handlers.make_discovery_handler(workflow_id),
        )

    # ─── Stage 1+2: Spec Generation + Review ─────────────────
    for attempt in range(1, MAX_REVIEW_RETRIES + 2):
        wf = storage.get_workflow(workflow_id)
        if wf.stage == WorkflowStage.SPEC_IN_PROGRESS:
            update_status(workflow_id, "spec_in_progress", f"Product agent generating specification (attempt {attempt})...")
            orchestrator.run_spec_generation(
                workflow_id,
                handlers.make_spec_generator(workflow_id),
            )

        wf = storage.get_workflow(workflow_id)
        if wf.stage == WorkflowStage.SPEC_UNDER_REVIEW:
            update_status(workflow_id, "spec_under_review", f"Architect reviewing spec (attempt {attempt})...")
            approved = orchestrator.run_spec_review(
                workflow_id,
                handlers.make_spec_reviewer(workflow_id),
                handlers.make_spec_defender(workflow_id),
            )
            if approved:
                log.info(f"[{workflow_id[:8]}] Spec approved by AI on attempt {attempt}")
                break
            log.warning(f"[{workflow_id[:8]}] Spec not approved, attempt {attempt}/{MAX_REVIEW_RETRIES + 1}")
        else:
            break
    else:
        log.warning(f"[{workflow_id[:8]}] Spec review exhausted AI retries — escalating to human")
        orchestrator._pm.advance_stage(workflow_id, WorkflowStage.PLAN_IN_PROGRESS)

    # Human gate: review spec before planning
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.PLAN_IN_PROGRESS:
        human_approved = _request_human_gate(
            workflow_id, "spec_approval",
            "Review the specification before planning begins",
        )
        if not human_approved:
            log.info(f"[{workflow_id[:8]}] Human rejected spec — regenerating")
            orchestrator._pm.advance_stage(workflow_id, WorkflowStage.SPEC_IN_PROGRESS)
            return _run_pipeline_stages(workflow_id)

    # ─── Stage 3+4: Plan Generation + Review ─────────────────
    for attempt in range(1, MAX_REVIEW_RETRIES + 2):
        wf = storage.get_workflow(workflow_id)
        if wf.stage == WorkflowStage.PLAN_IN_PROGRESS:
            update_status(workflow_id, "plan_in_progress", f"Architect generating plan (attempt {attempt})...")
            orchestrator.run_plan_generation(
                workflow_id,
                handlers.make_plan_generator(workflow_id),
            )

        wf = storage.get_workflow(workflow_id)
        if wf.stage == WorkflowStage.PLAN_UNDER_REVIEW:
            update_status(workflow_id, "plan_under_review", f"Dev reviewing plan (attempt {attempt})...")
            approved = orchestrator.run_plan_review(
                workflow_id,
                handlers.make_plan_reviewer(workflow_id),
                handlers.make_plan_defender(workflow_id),
            )
            if approved:
                log.info(f"[{workflow_id[:8]}] Plan approved by AI on attempt {attempt}")
                break
            log.warning(f"[{workflow_id[:8]}] Plan not approved, attempt {attempt}/{MAX_REVIEW_RETRIES + 1}")
        else:
            break
    else:
        log.warning(f"[{workflow_id[:8]}] Plan review exhausted AI retries — escalating to human")
        orchestrator._pm.advance_stage(workflow_id, WorkflowStage.TASKS_GENERATED)

    # Human gate: review plan before task breakdown
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.TASKS_GENERATED:
        human_approved = _request_human_gate(
            workflow_id, "plan_approval",
            "Review the architecture plan before task breakdown begins",
        )
        if not human_approved:
            log.info(f"[{workflow_id[:8]}] Human rejected plan — regenerating")
            orchestrator._pm.advance_stage(workflow_id, WorkflowStage.PLAN_IN_PROGRESS)
            return _run_pipeline_stages(workflow_id)

    # ─── Stage 5: Task Generation ──────────────────────────────
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.TASKS_GENERATED:
        update_status(workflow_id, "tasks_generated", "PM generating task breakdown...")
        orchestrator.run_task_generation(
            workflow_id,
            handlers.make_task_generator(workflow_id),
        )

    # ─── Stage 6: Task Review ────────────────────────────────
    for attempt in range(1, MAX_REVIEW_RETRIES + 2):
        wf = storage.get_workflow(workflow_id)
        if wf.stage == WorkflowStage.TASKS_UNDER_REVIEW:
            update_status(workflow_id, "tasks_under_review", f"Reviewing tasks (attempt {attempt})...")
            cbs = handlers.make_task_reviewers(workflow_id)
            approved = orchestrator.run_task_review(workflow_id, cbs[0], cbs[1], cbs[2])
            if approved:
                log.info(f"[{workflow_id[:8]}] Tasks approved by AI on attempt {attempt}")
                break
            log.warning(f"[{workflow_id[:8]}] Tasks not approved, attempt {attempt}/{MAX_REVIEW_RETRIES + 1}")

            wf = storage.get_workflow(workflow_id)
            if wf.stage == WorkflowStage.TASKS_GENERATED:
                update_status(workflow_id, "tasks_generated", "Re-generating tasks after review rejection...")
                orchestrator.run_task_generation(
                    workflow_id,
                    handlers.make_task_generator(workflow_id),
                )
        else:
            break
    else:
        log.warning(f"[{workflow_id[:8]}] Task review exhausted AI retries — escalating to human")
        orchestrator._pm.advance_stage(workflow_id, WorkflowStage.EXECUTION_IN_PROGRESS)

    # Human gate: review tasks before execution
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.EXECUTION_IN_PROGRESS:
        human_approved = _request_human_gate(
            workflow_id, "tasks_approval",
            "Review the task breakdown before implementation begins",
        )
        if not human_approved:
            log.info(f"[{workflow_id[:8]}] Human rejected tasks — regenerating")
            orchestrator._pm.advance_stage(workflow_id, WorkflowStage.TASKS_GENERATED)
            return _run_pipeline_stages(workflow_id)

    # ─── Stage 7: Execution ────────────────────────────────────
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.EXECUTION_IN_PROGRESS:
        update_status(workflow_id, "execution_in_progress", "Dev implementing tasks...")
        orchestrator.run_execution_phase(
            workflow_id,
            handlers.make_dev_implementer(workflow_id),
            handlers.make_qa_tester(workflow_id),
        )

    # ─── Stage 8: Final QA ─────────────────────────────────────
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.QUALITY_ASSURANCE:
        update_status(workflow_id, "quality_assurance", "Final QA review...")
        orchestrator.run_final_qa(
            workflow_id,
            handlers.make_final_qa_callback(workflow_id),
        )

    # ─── Stage 9: Finalization ─────────────────────────────────
    wf = storage.get_workflow(workflow_id)
    if wf.stage == WorkflowStage.FINALIZATION:
        update_status(workflow_id, "finalization", "Product + QA final signoff...")
        orchestrator.run_finalization(
            workflow_id,
            handlers.make_product_signoff(workflow_id),
            handlers.make_qa_signoff(workflow_id),
        )
