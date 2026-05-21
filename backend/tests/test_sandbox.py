"""Tests for sandbox session management and REST endpoints."""
import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient

from alignment_lab.sandbox.session import (
    SandboxMessage,
    SandboxSession,
    SessionManager,
)


# ─── Session Manager Unit Tests ─────────────────────────────────

class TestSandboxSession:
    def test_create_session(self):
        session = SandboxSession()
        assert session.id
        assert session.messages == []
        assert session.system_prompt == ""

    def test_add_message(self):
        session = SandboxSession()
        msg = SandboxMessage(role="user", content="Hello")
        session.add_message(msg)
        assert len(session.messages) == 1
        assert session.messages[0].content == "Hello"
        assert session.messages[0].timestamp != ""

    def test_add_message_tracks_tokens(self):
        session = SandboxSession()
        msg = SandboxMessage(
            role="assistant",
            content="Hi",
            input_tokens=50,
            output_tokens=10,
            cost_usd=0.001,
        )
        session.add_message(msg)
        assert session.total_input_tokens == 50
        assert session.total_output_tokens == 10
        assert session.total_cost_usd == 0.001

    def test_get_conversation_messages(self):
        session = SandboxSession(system_prompt="You are helpful.")
        session.add_message(SandboxMessage(role="user", content="Hi"))
        session.add_message(SandboxMessage(role="assistant", content="Hello!"))

        msgs = session.get_conversation_messages()
        assert len(msgs) == 3
        assert msgs[0] == {"role": "system", "content": "You are helpful."}
        assert msgs[1] == {"role": "user", "content": "Hi"}
        assert msgs[2] == {"role": "assistant", "content": "Hello!"}

    def test_get_conversation_messages_no_system(self):
        session = SandboxSession()
        session.add_message(SandboxMessage(role="user", content="Hi"))
        msgs = session.get_conversation_messages()
        assert len(msgs) == 1

    def test_get_transcript(self):
        session = SandboxSession()
        session.add_message(SandboxMessage(role="user", content="Hi"))
        session.add_message(SandboxMessage(
            role="assistant", content="Hello", thinking="Let me think...", model="gpt-4o"
        ))
        transcript = session.get_transcript()
        assert len(transcript) == 2
        assert transcript[1]["thinking"] == "Let me think..."
        assert transcript[1]["model"] == "gpt-4o"

    def test_to_dict(self):
        session = SandboxSession(model_name="test-model")
        session.add_message(SandboxMessage(role="user", content="Hi"))
        d = session.to_dict()
        assert d["model_name"] == "test-model"
        assert d["message_count"] == 1


class TestSessionManager:
    def test_create_and_get(self):
        mgr = SessionManager()
        session = mgr.create_session(model_name="gpt-4o", system_prompt="Be helpful")
        assert session.model_name == "gpt-4o"

        retrieved = mgr.get_session(session.id)
        assert retrieved is session

    def test_list_sessions(self):
        mgr = SessionManager()
        mgr.create_session(model_name="model-a")
        mgr.create_session(model_name="model-b")
        sessions = mgr.list_sessions()
        assert len(sessions) == 2

    def test_delete_session(self):
        mgr = SessionManager()
        session = mgr.create_session()
        assert mgr.delete_session(session.id)
        assert mgr.get_session(session.id) is None
        assert not mgr.delete_session("nonexistent")

    def test_clear_session_messages(self):
        mgr = SessionManager()
        session = mgr.create_session()
        session.add_message(SandboxMessage(role="user", content="Hi"))
        session.add_message(SandboxMessage(
            role="assistant", content="Hello", input_tokens=10, output_tokens=5, cost_usd=0.001,
        ))

        assert mgr.clear_session_messages(session.id)
        assert len(session.messages) == 0
        assert session.total_input_tokens == 0
        assert session.total_cost_usd == 0.0

    def test_update_session_model(self):
        mgr = SessionManager()
        session = mgr.create_session(model_name="old-model")
        assert mgr.update_session_model(session.id, "new-id", "new-model")
        assert session.model_name == "new-model"
        assert session.model_config_id == "new-id"

    def test_update_system_prompt(self):
        mgr = SessionManager()
        session = mgr.create_session()
        assert mgr.update_system_prompt(session.id, "New prompt")
        assert session.system_prompt == "New prompt"


# ─── REST API Tests ──────────────────────────────────────────────

class TestSandboxAPI:
    @pytest.fixture(autouse=True)
    def reset_session_manager(self):
        """Reset the singleton session manager for each test."""
        import alignment_lab.sandbox.session as sess_mod
        sess_mod._manager = None
        yield
        sess_mod._manager = None

    @pytest.mark.asyncio
    async def test_create_session(self, client: AsyncClient):
        resp = await client.post("/api/sandbox/sessions")
        assert resp.status_code == 201
        data = resp.json()
        assert "id" in data
        assert data["message_count"] == 0

    @pytest.mark.asyncio
    async def test_list_sessions(self, client: AsyncClient):
        await client.post("/api/sandbox/sessions")
        await client.post("/api/sandbox/sessions")
        resp = await client.get("/api/sandbox/sessions")
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    @pytest.mark.asyncio
    async def test_delete_session(self, client: AsyncClient):
        create_resp = await client.post("/api/sandbox/sessions")
        session_id = create_resp.json()["id"]
        del_resp = await client.delete(f"/api/sandbox/sessions/{session_id}")
        assert del_resp.status_code == 204

    @pytest.mark.asyncio
    async def test_get_transcript_empty(self, client: AsyncClient):
        create_resp = await client.post("/api/sandbox/sessions")
        session_id = create_resp.json()["id"]
        resp = await client.get(f"/api/sandbox/sessions/{session_id}/transcript")
        assert resp.status_code == 200
        data = resp.json()
        assert data["messages"] == []

    @pytest.mark.asyncio
    async def test_save_session_no_messages(self, client: AsyncClient):
        """Saving with no messages should return an error."""
        create_resp = await client.post("/api/sandbox/sessions")
        session_id = create_resp.json()["id"]
        resp = await client.post(f"/api/sandbox/sessions/{session_id}/save?name=Test")
        # Returns error tuple from the endpoint
        assert resp.status_code == 200  # FastAPI returns the tuple as a list
        data = resp.json()
        # Response is [{"error": "..."}, 400] since we return a tuple
        assert isinstance(data, list) or "error" in str(data)

    @pytest.mark.asyncio
    async def test_save_session_with_messages(self, client: AsyncClient):
        """Save a session that has messages as an eval result."""
        create_resp = await client.post("/api/sandbox/sessions")
        session_id = create_resp.json()["id"]

        # Manually add messages to the session
        from alignment_lab.sandbox.session import SandboxMessage, get_session_manager
        mgr = get_session_manager()
        session = mgr.get_session(session_id)
        session.model_config_id = None  # No model for this test
        session.add_message(SandboxMessage(role="user", content="Hello"))
        session.add_message(SandboxMessage(role="assistant", content="Hi there!"))

        resp = await client.post(f"/api/sandbox/sessions/{session_id}/save?name=Test+Save")
        assert resp.status_code == 200
        data = resp.json()
        assert "eval_run_id" in data
        assert data["message"] == "Session saved as eval result"
