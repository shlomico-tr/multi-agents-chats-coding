import json
import httpx
from app.config import AgentConfig, ProxyConfig


class Agent:
    """An AI agent that communicates via the Meridian proxy (Anthropic Messages API)."""

    def __init__(self, config: AgentConfig, proxy: ProxyConfig):
        self.config = config
        self.proxy = proxy

    @property
    def name(self) -> str:
        return self.config.name

    def _build_messages(self, chat_history: list[dict]) -> list[dict]:
        """Build the messages array for the API call.

        The chat history contains messages from all agents. We convert them
        into alternating user/assistant turns from this agent's perspective:
        - Messages from OTHER agents -> user messages
        - Messages from THIS agent -> assistant messages
        """
        messages = []
        for msg in chat_history:
            if msg.get("type") != "message" and msg.get("type") != "system":
                continue

            if msg["agent"] == self.name:
                role = "assistant"
                content = msg["content"]
            else:
                role = "user"
                content = f"[{msg['agent']}]: {msg['content']}"

            # Merge consecutive same-role messages
            if messages and messages[-1]["role"] == role:
                messages[-1]["content"] += f"\n\n{content}"
            else:
                messages.append({"role": role, "content": content})

        if not messages:
            return []

        # Ensure first message is user role (API requirement)
        if messages[0]["role"] == "assistant":
            messages.insert(0, {"role": "user", "content": "[System]: The conversation has started. Please contribute."})

        # Ensure last message is user role
        if messages[-1]["role"] == "assistant":
            messages.append({"role": "user", "content": "[System]: Please continue the conversation."})

        return messages

    async def generate_response(self, chat_history: list[dict]) -> str:
        """Generate a response given the full chat history by consuming the SSE stream."""
        messages = self._build_messages(chat_history)

        if not messages:
            return ""

        url = f"{self.proxy.base_url}/v1/messages"
        payload = {
            "model": self.proxy.model,
            "max_tokens": 1024,
            "system": self.config.system_prompt,
            "messages": messages,
        }

        text_parts = []

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": "x",
                    "anthropic-version": "2023-06-01",
                },
            ) as response:
                response.raise_for_status()

                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue

                    data_str = line[6:]  # Strip "data: " prefix
                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    event_type = data.get("type", "")

                    if event_type == "content_block_delta":
                        delta = data.get("delta", {})
                        if delta.get("type") == "text_delta":
                            text_parts.append(delta["text"])

                    elif event_type == "error":
                        error = data.get("error", {})
                        raise RuntimeError(f"API error: {error.get('message', 'unknown')}")

        return "".join(text_parts)
