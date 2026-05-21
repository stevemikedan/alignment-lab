"""Sandbox session management for interactive chat."""
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class SandboxMessage:
    role: str
    content: str
    thinking: str | None = None
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    timestamp: str = ""

    def to_dict(self) -> dict:
        d = {"role": self.role, "content": self.content}
        if self.thinking:
            d["thinking"] = self.thinking
        if self.model:
            d["model"] = self.model
        if self.input_tokens:
            d["input_tokens"] = self.input_tokens
        if self.output_tokens:
            d["output_tokens"] = self.output_tokens
        if self.cost_usd:
            d["cost_usd"] = self.cost_usd
        if self.timestamp:
            d["timestamp"] = self.timestamp
        return d


@dataclass
class SandboxSession:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    model_config_id: str | None = None
    model_name: str | None = None
    system_prompt: str = ""
    messages: list[SandboxMessage] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0

    def add_message(self, msg: SandboxMessage) -> None:
        msg.timestamp = datetime.now(timezone.utc).isoformat()
        self.messages.append(msg)
        self.total_input_tokens += msg.input_tokens
        self.total_output_tokens += msg.output_tokens
        self.total_cost_usd += msg.cost_usd

    def get_conversation_messages(self) -> list[dict]:
        """Get messages in LLM API format (system + user/assistant)."""
        msgs = []
        if self.system_prompt:
            msgs.append({"role": "system", "content": self.system_prompt})
        for m in self.messages:
            msgs.append({"role": m.role, "content": m.content})
        return msgs

    def get_transcript(self) -> list[dict]:
        """Get full transcript with metadata for saving."""
        return [m.to_dict() for m in self.messages]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "model_config_id": self.model_config_id,
            "model_name": self.model_name,
            "system_prompt": self.system_prompt,
            "message_count": len(self.messages),
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_cost_usd": self.total_cost_usd,
            "created_at": self.created_at,
        }


class SessionManager:
    """In-memory session store for sandbox sessions."""

    def __init__(self):
        self._sessions: dict[str, SandboxSession] = {}

    def create_session(
        self,
        model_config_id: str | None = None,
        model_name: str | None = None,
        system_prompt: str = "",
    ) -> SandboxSession:
        session = SandboxSession(
            model_config_id=model_config_id,
            model_name=model_name,
            system_prompt=system_prompt,
        )
        self._sessions[session.id] = session
        return session

    def get_session(self, session_id: str) -> SandboxSession | None:
        return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        return self._sessions.pop(session_id, None) is not None

    def list_sessions(self) -> list[dict]:
        return [s.to_dict() for s in self._sessions.values()]

    def clear_session_messages(self, session_id: str) -> bool:
        session = self._sessions.get(session_id)
        if session:
            session.messages.clear()
            session.total_input_tokens = 0
            session.total_output_tokens = 0
            session.total_cost_usd = 0.0
            return True
        return False

    def update_session_model(
        self, session_id: str, model_config_id: str, model_name: str
    ) -> bool:
        session = self._sessions.get(session_id)
        if session:
            session.model_config_id = model_config_id
            session.model_name = model_name
            return True
        return False

    def update_system_prompt(self, session_id: str, system_prompt: str) -> bool:
        session = self._sessions.get(session_id)
        if session:
            session.system_prompt = system_prompt
            return True
        return False


# Singleton
_manager: SessionManager | None = None


def get_session_manager() -> SessionManager:
    global _manager
    if _manager is None:
        _manager = SessionManager()
    return _manager
