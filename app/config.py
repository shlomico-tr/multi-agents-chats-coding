import os
import yaml
from dataclasses import dataclass, field


@dataclass
class AgentConfig:
    name: str
    system_prompt: str
    avatar: str = "?"
    color: str = "#888888"


@dataclass
class ProxyConfig:
    base_url: str = "http://meridian:3456"
    model: str = "claude-sonnet-4-20250514"


@dataclass
class ChatConfig:
    topic: str = "Discuss an interesting topic."
    max_rounds: int = 10
    delay_between_messages: float = 2.0


@dataclass
class AppConfig:
    chat: ChatConfig = field(default_factory=ChatConfig)
    proxy: ProxyConfig = field(default_factory=ProxyConfig)
    agents: list[AgentConfig] = field(default_factory=list)


def load_config(path: str | None = None) -> AppConfig:
    path = path or os.environ.get("AGENTS_CONFIG", "agents.yaml")
    with open(path) as f:
        raw = yaml.safe_load(f)

    chat_raw = raw.get("chat", {})
    chat = ChatConfig(
        topic=chat_raw.get("topic", ChatConfig.topic),
        max_rounds=chat_raw.get("max_rounds", ChatConfig.max_rounds),
        delay_between_messages=chat_raw.get("delay_between_messages", ChatConfig.delay_between_messages),
    )

    proxy_raw = raw.get("proxy", {})
    proxy = ProxyConfig(
        base_url=proxy_raw.get("base_url", ProxyConfig.base_url),
        model=proxy_raw.get("model", ProxyConfig.model),
    )

    agents = []
    for a in raw.get("agents", []):
        agents.append(AgentConfig(
            name=a["name"],
            system_prompt=a["system_prompt"],
            avatar=a.get("avatar", a["name"][0]),
            color=a.get("color", "#888888"),
        ))

    return AppConfig(chat=chat, proxy=proxy, agents=agents)
