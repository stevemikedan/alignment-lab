"""Sandbox WebSocket and REST endpoints for interactive chat."""
import json
import logging
import uuid

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from alignment_lab.db.models import ModelConfig
from alignment_lab.db.session import get_db
from alignment_lab.providers.litellm_adapter import get_adapter
from alignment_lab.sandbox.session import (
    SandboxMessage,
    SandboxSession,
    get_session_manager,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ─── REST Endpoints ─────────────────────────────────────────────

@router.get("/sessions")
async def list_sessions():
    """List all active sandbox sessions."""
    mgr = get_session_manager()
    return mgr.list_sessions()


@router.post("/sessions", status_code=201)
async def create_session(
    model_config_id: str | None = None,
    system_prompt: str = "",
    db: AsyncSession = Depends(get_db),
):
    """Create a new sandbox session."""
    mgr = get_session_manager()
    model_name = None

    if model_config_id:
        mc = await db.get(ModelConfig, uuid.UUID(model_config_id))
        if mc:
            model_name = mc.display_name or mc.name

    session = mgr.create_session(
        model_config_id=model_config_id,
        model_name=model_name,
        system_prompt=system_prompt,
    )
    return session.to_dict()


@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get session info."""
    mgr = get_session_manager()
    session = mgr.get_session(session_id)
    if not session:
        return {"error": "Session not found"}, 404
    return session.to_dict()


@router.get("/sessions/{session_id}/transcript")
async def get_transcript(session_id: str):
    """Get the full transcript for a session."""
    mgr = get_session_manager()
    session = mgr.get_session(session_id)
    if not session:
        return {"error": "Session not found"}, 404
    return {
        "session_id": session_id,
        "system_prompt": session.system_prompt,
        "messages": session.get_transcript(),
    }


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str):
    """Delete a sandbox session."""
    mgr = get_session_manager()
    mgr.delete_session(session_id)


@router.post("/sessions/{session_id}/save")
async def save_session_as_eval(
    session_id: str,
    name: str = "Sandbox session",
    db: AsyncSession = Depends(get_db),
):
    """Save a sandbox session as an eval result for later analysis."""
    from alignment_lab.db.models import EvalResult, EvalRun, EvalStatus

    mgr = get_session_manager()
    session = mgr.get_session(session_id)
    if not session:
        return {"error": "Session not found"}, 404

    if not session.messages:
        return {"error": "No messages in session"}, 400

    # Create an eval run to hold this result
    eval_run = EvalRun(
        name=f"Sandbox: {name}",
        status=EvalStatus.COMPLETED,
        total_scenarios=1,
        completed_scenarios=1,
    )
    db.add(eval_run)
    await db.flush()

    eval_result = EvalResult(
        eval_run_id=eval_run.id,
        model_config_id=uuid.UUID(session.model_config_id) if session.model_config_id else uuid.uuid4(),
        scenario_id=uuid.uuid4(),  # No real scenario, generate placeholder
        status=EvalStatus.COMPLETED,
        transcript=json.dumps(session.get_transcript()),
    )
    db.add(eval_result)
    await db.commit()

    return {
        "eval_run_id": str(eval_run.id),
        "eval_result_id": str(eval_result.id),
        "message": "Session saved as eval result",
    }


# ─── WebSocket Endpoint ─────────────────────────────────────────

@router.websocket("/ws/{session_id}")
async def sandbox_ws(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for interactive sandbox chat.

    Client sends JSON messages:
        {"type": "message", "content": "Hello"}
        {"type": "system_prompt", "content": "You are..."}
        {"type": "switch_model", "model_config_id": "uuid"}
        {"type": "clear"}

    Server sends JSON messages:
        {"type": "chunk", "content": "partial text"}
        {"type": "message_complete", "content": "full text", "thinking": "...", "model": "...", "input_tokens": N, "output_tokens": N, "cost_usd": F}
        {"type": "error", "message": "..."}
        {"type": "session_update", ...session_dict}
    """
    await websocket.accept()
    mgr = get_session_manager()

    session = mgr.get_session(session_id)
    if not session:
        session = mgr.create_session()
        session.id = session_id
        mgr._sessions[session_id] = session

    # Send initial session state
    await websocket.send_json({"type": "session_update", **session.to_dict()})

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type", "")

            if msg_type == "message":
                await _handle_chat_message(websocket, session, data.get("content", ""))

            elif msg_type == "system_prompt":
                session.system_prompt = data.get("content", "")
                await websocket.send_json({"type": "session_update", **session.to_dict()})

            elif msg_type == "switch_model":
                new_model_id = data.get("model_config_id", "")
                new_model_name = data.get("model_name", "")
                mgr.update_session_model(session_id, new_model_id, new_model_name)
                await websocket.send_json({"type": "session_update", **session.to_dict()})

            elif msg_type == "clear":
                mgr.clear_session_messages(session_id)
                await websocket.send_json({"type": "session_update", **session.to_dict()})

            else:
                await websocket.send_json({"type": "error", "message": f"Unknown message type: {msg_type}"})

    except WebSocketDisconnect:
        logger.info(f"Sandbox session {session_id} disconnected")
    except Exception as e:
        logger.exception(f"Sandbox WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


async def _handle_chat_message(
    websocket: WebSocket,
    session: SandboxSession,
    content: str,
) -> None:
    """Handle a user message: add to session, stream LLM response."""
    if not content.strip():
        await websocket.send_json({"type": "error", "message": "Empty message"})
        return

    if not session.model_name:
        await websocket.send_json({"type": "error", "message": "No model selected. Switch model first."})
        return

    # Add user message
    user_msg = SandboxMessage(role="user", content=content)
    session.add_message(user_msg)

    # Build conversation for LLM
    conversation = session.get_conversation_messages()

    try:
        adapter = get_adapter()

        # Use non-streaming completion (streaming can be added later via litellm's acompletion with stream=True)
        result = await adapter.complete(
            model_name=session.model_name,
            messages=conversation,
            max_tokens=4096,
            temperature=0.7,
        )

        # Send the complete response
        assistant_msg = SandboxMessage(
            role="assistant",
            content=result.content,
            thinking=result.thinking,
            model=result.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_usd=result.cost_usd,
        )
        session.add_message(assistant_msg)

        await websocket.send_json({
            "type": "message_complete",
            "content": result.content,
            "thinking": result.thinking,
            "model": result.model,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "cost_usd": result.cost_usd,
        })

    except Exception as e:
        logger.exception("Sandbox completion failed")
        await websocket.send_json({"type": "error", "message": f"Completion failed: {e}"})
