import asyncio
import time
from typing import Callable, Awaitable

from app.agent import Agent
from app.config import AppConfig


class ChatEngine:
    """Orchestrates a multi-agent conversation with optional human participation."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.agents = [Agent(ac, config.proxy) for ac in config.agents]
        self.chat_history: list[dict] = []
        self.running = False
        self._task: asyncio.Task | None = None
        self._on_message: Callable[[dict], Awaitable[None]] | None = None
        self._human_message_event = asyncio.Event()
        self._pending_human_message: str | None = None

    def on_message(self, callback: Callable[[dict], Awaitable[None]]):
        """Register a callback for new messages."""
        self._on_message = callback

    async def _emit(self, message: dict):
        if self._on_message:
            await self._on_message(message)

    async def add_human_message(self, name: str, content: str):
        """Add a human message to the conversation."""
        msg = {
            "agent": name,
            "content": content,
            "timestamp": time.time(),
            "type": "message",
            "round": None,
            "avatar": name[0].upper(),
            "color": "#FFD93D",
            "is_human": True,
        }
        self.chat_history.append(msg)
        await self._emit(msg)

        # If we're in a waiting-for-human pause, signal to continue
        self._human_message_event.set()

    async def run(self, topic: str | None = None):
        """Run the multi-agent conversation."""
        self.running = True
        topic = topic or self.config.chat.topic

        # Kick off with the topic
        system_msg = {
            "agent": "System",
            "content": topic,
            "timestamp": time.time(),
            "type": "system",
        }
        self.chat_history.append(system_msg)
        await self._emit(system_msg)

        for round_num in range(self.config.chat.max_rounds):
            if not self.running:
                break

            for agent in self.agents:
                if not self.running:
                    break

                # Emit a "typing" indicator
                typing_msg = {
                    "agent": agent.name,
                    "type": "typing",
                    "timestamp": time.time(),
                }
                await self._emit(typing_msg)

                try:
                    response = await agent.generate_response(self.chat_history)
                except Exception as e:
                    response = f"[Error generating response: {e}]"

                msg = {
                    "agent": agent.name,
                    "content": response,
                    "timestamp": time.time(),
                    "type": "message",
                    "round": round_num + 1,
                    "avatar": agent.config.avatar,
                    "color": agent.config.color,
                }
                self.chat_history.append(msg)
                await self._emit(msg)

                # Delay to avoid rate limiting
                await asyncio.sleep(self.config.chat.delay_between_messages)

        # Signal completion
        done_msg = {
            "agent": "System",
            "content": f"Conversation completed after {min(round_num + 1, self.config.chat.max_rounds)} rounds.",
            "timestamp": time.time(),
            "type": "system",
        }
        self.chat_history.append(done_msg)
        await self._emit(done_msg)
        self.running = False

    def start(self, topic: str | None = None):
        """Start the conversation in the background."""
        self._task = asyncio.create_task(self.run(topic))
        return self._task

    def stop(self):
        """Stop the conversation."""
        self.running = False
        if self._task:
            self._task.cancel()
