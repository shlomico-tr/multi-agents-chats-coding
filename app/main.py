import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import load_config
from app.chat_engine import ChatEngine


config = load_config()
engine: ChatEngine | None = None
connected_clients: set[WebSocket] = set()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # Cleanup
    if engine:
        engine.stop()


app = FastAPI(title="Multi-Agent Chat", lifespan=lifespan)
templates = Jinja2Templates(directory="app/templates")


async def broadcast(message: dict):
    """Send a message to all connected WebSocket clients."""
    data = json.dumps(message, default=str)
    disconnected = set()
    for ws in connected_clients:
        try:
            await ws.send_text(data)
        except Exception:
            disconnected.add(ws)
    connected_clients.difference_update(disconnected)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "agents": config.agents,
        "chat_config": config.chat,
    })


@app.get("/api/config")
async def get_config():
    return {
        "agents": [
            {"name": a.name, "avatar": a.avatar, "color": a.color}
            for a in config.agents
        ],
        "chat": {
            "topic": config.chat.topic,
            "max_rounds": config.chat.max_rounds,
        },
    }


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


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)

    # Send existing history
    if engine:
        for msg in engine.chat_history:
            await websocket.send_text(json.dumps(msg, default=str))

    try:
        while True:
            # Keep connection alive; handle client messages if needed
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("action") == "start":
                topic = msg.get("topic", config.chat.topic)
                await start_chat_internal(topic)
            elif msg.get("action") == "stop":
                if engine:
                    engine.stop()
            elif msg.get("action") == "human_message":
                if engine:
                    name = msg.get("name", "Human")
                    content = msg.get("content", "")
                    if content.strip():
                        await engine.add_human_message(name, content)
    except WebSocketDisconnect:
        connected_clients.discard(websocket)


async def start_chat_internal(topic: str):
    global engine
    if engine and engine.running:
        return

    engine = ChatEngine(config)
    engine.on_message(broadcast)
    engine.start(topic)
