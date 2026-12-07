import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import StreamingResponse

from src.agent.repository import AgentRepository
from src.core.config import settings
from src.core.constants import STREAM_AGENT
from src.core.database import get_db_session
from src.core.models.chat import ChatMessage, ChatSession
from src.core.schemas.chat import ChatCompletionRequest, WebSocketChatMessage
from src.core.schemas.envelope import SuccessEnvelope
from src.gateway.dependencies import get_redis_bus
from src.gateway.websocket_manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Chat Engine"])

TERMINAL_AGENT_EVENTS = {"message_completed", "system_action", "error"}
UUID_SESSION_PATTERN = (
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)


async def _dispatch_agent_prompt(
    redis_bus,
    session_id: str,
    user_prompt: str,
    trace_id: str,
) -> AsyncIterator[dict]:
    """Queue one agent prompt and yield status, content chunks, then completion."""
    pubsub = redis_bus.redis.pubsub()
    channel_name = f"channel:response:{session_id}"
    await pubsub.subscribe(channel_name)
    try:
        await redis_bus.publish_event(
            STREAM_AGENT,
            {
                "session_id": session_id,
                "user_prompt": user_prompt,
                "trace_id": trace_id,
            },
        )
        yield {
            "event": "status",
            "content": "Searching knowledge base...",
            "trace_id": trace_id,
        }

        try:
            async with asyncio.timeout(settings.CHAT_RESPONSE_TIMEOUT_SECONDS):
                async for message in pubsub.listen():
                    if not message or message.get("type") != "message":
                        continue
                    raw_data = message.get("data")
                    if not raw_data:
                        continue
                    event = json.loads(raw_data)
                    if event.get("trace_id") != trace_id:
                        continue
                    yield event
                    if event.get("event") in TERMINAL_AGENT_EVENTS:
                        return
        except TimeoutError:
            yield {
                "event": "error",
                "code": "AGENT_RESPONSE_TIMEOUT",
                "content": "The AI service did not respond before the request timed out.",
                "trace_id": trace_id,
            }
    finally:
        try:
            await pubsub.unsubscribe(channel_name)
        finally:
            await pubsub.aclose()


def _format_sse(event: dict) -> str:
    event_name = event.get("event", "message")
    return f"event: {event_name}\ndata: {json.dumps(event)}\n\n"


@router.websocket("/ws/v1/chat/{session_id}")
async def websocket_chat_endpoint(
    websocket: WebSocket,
    session_id: uuid.UUID,
    redis_bus=Depends(get_redis_bus),  # noqa: B008
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> None:
    """Real-time bi-directional WebSocket chat interface."""
    session_key = str(session_id)
    await AgentRepository(db).get_or_create_session(session_key)
    await ws_manager.connect(session_key, websocket)

    # Subscribe to Redis PubSub response channel for this session
    pubsub = redis_bus.redis.pubsub()
    channel_name = f"channel:response:{session_key}"
    await pubsub.subscribe(channel_name)

    async def listen_for_agent_responses():
        try:
            async for message in pubsub.listen():
                if message and message.get("type") == "message":
                    raw_data = message.get("data")
                    if raw_data:
                        payload = json.loads(raw_data)
                        await ws_manager.send_json_to_session(session_key, payload)
        except asyncio.CancelledError:
            pass
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error listening to Redis channel {channel_name}: {e}")

    listener_task = asyncio.create_task(listen_for_agent_responses())

    try:
        while True:
            trace_id = str(uuid.uuid4())
            try:
                data = await websocket.receive_json()
                message = WebSocketChatMessage(
                    session_id=session_key,
                    user_prompt=data.get("user_prompt", "").strip(),
                    trace_id=trace_id,
                )
            except (json.JSONDecodeError, ValidationError, AttributeError):
                await websocket.send_json(
                    {
                        "event": "error",
                        "code": "INVALID_MESSAGE",
                        "content": "Send a JSON object with a non-empty 'user_prompt' string.",
                        "trace_id": trace_id,
                    }
                )
                continue

            prompt_payload = {
                "session_id": session_key,
                "user_prompt": message.user_prompt,
                "trace_id": trace_id,
            }

            # Publish chat event to stream:agent
            await redis_bus.publish_event(STREAM_AGENT, prompt_payload)

            # Echo acknowledgment back to client
            await websocket.send_json(
                {
                    "event": "status",
                    "content": "Searching knowledge base...",
                    "trace_id": trace_id,
                }
            )
    except WebSocketDisconnect:
        pass
    finally:
        listener_task.cancel()
        await asyncio.gather(listener_task, return_exceptions=True)
        try:
            await pubsub.unsubscribe(channel_name)
        finally:
            await pubsub.aclose()
        ws_manager.disconnect(session_key, websocket)


@router.post(
    "/api/v1/chat/sessions",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessEnvelope,
)
async def create_chat_session(
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """Create a UUID-backed conversation container before opening a socket."""
    session_id = str(uuid.uuid4())
    session = await AgentRepository(db).get_or_create_session(session_id)
    return SuccessEnvelope(
        message="Chat session created",
        data={
            "session_id": session.session_id,
            "status": session.status.value,
            "websocket_path": f"/ws/v1/chat/{session.session_id}",
        },
    )


@router.get("/api/v1/chat/sessions", response_model=SuccessEnvelope)
async def list_chat_sessions(
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """List recent conversations with message counts and a last-message preview."""
    message_count = (
        select(func.count(ChatMessage.id))
        .where(ChatMessage.session_id == ChatSession.id)
        .correlate(ChatSession)
        .scalar_subquery()
    )
    last_message = (
        select(ChatMessage.content)
        .where(ChatMessage.session_id == ChatSession.id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(1)
        .correlate(ChatSession)
        .scalar_subquery()
    )
    last_message_at = (
        select(ChatMessage.created_at)
        .where(ChatMessage.session_id == ChatSession.id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(1)
        .correlate(ChatSession)
        .scalar_subquery()
    )
    stmt = (
        select(
            ChatSession,
            message_count.label("message_count"),
            last_message.label("last_message"),
            last_message_at.label("last_message_at"),
        )
        .where(
            message_count > 0,
            ChatSession.session_id.op("~")(UUID_SESSION_PATTERN),
        )
        .order_by(func.coalesce(last_message_at, ChatSession.created_at).desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    sessions = [
        {
            "session_id": session.session_id,
            "status": session.status.value,
            "message_count": count,
            "last_message": preview,
            "created_at": session.created_at.isoformat(),
            "updated_at": (latest_at or session.updated_at).isoformat(),
        }
        for session, count, preview, latest_at in rows
    ]
    return SuccessEnvelope(
        message="Chat sessions retrieved",
        data={"sessions": sessions},
    )


@router.post("/api/v1/chat/completions")
async def create_chat_completion(
    payload: ChatCompletionRequest,
    redis_bus=Depends(get_redis_bus),  # noqa: B008
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
):
    """Submit a RAG chat prompt and return JSON or Server-Sent Events."""
    session_id = str(payload.session_id or uuid.uuid4())
    session = await AgentRepository(db).get_or_create_session(session_id)
    trace_id = str(uuid.uuid4())
    events = _dispatch_agent_prompt(
        redis_bus,
        session_id=session.session_id,
        user_prompt=payload.user_prompt.strip(),
        trace_id=trace_id,
    )

    if payload.stream:

        async def stream_events() -> AsyncIterator[str]:
            async for event in events:
                yield _format_sse({**event, "session_id": session.session_id})

        return StreamingResponse(
            stream_events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    terminal_event: dict | None = None
    content_parts: list[str] = []
    async for event in events:
        if event.get("event") == "message_delta":
            content_parts.append(event.get("content", ""))
        if event.get("event") in TERMINAL_AGENT_EVENTS:
            terminal_event = event

    if terminal_event and terminal_event.get("event") == "message_completed":
        terminal_event = {
            "event": "message_delta",
            "content": "".join(content_parts),
            "trace_id": trace_id,
        }

    terminal_event = terminal_event or {
        "event": "error",
        "code": "AGENT_EMPTY_RESPONSE",
        "content": "The AI service returned no response.",
        "trace_id": trace_id,
    }
    return SuccessEnvelope(
        message="Chat completion received",
        data={
            "session_id": session.session_id,
            "trace_id": trace_id,
            **terminal_event,
        },
    )


@router.get("/api/v1/chat/history", response_model=SuccessEnvelope)
async def get_chat_history(
    session_id: str = Query(..., description="Unique session UUID"),
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """Retrieves full conversation history for a given chat session."""
    session_stmt = select(ChatSession).where(ChatSession.session_id == session_id)
    session_result = await db.execute(session_stmt)
    session = session_result.scalar_one_or_none()

    if not session:
        return SuccessEnvelope(
            message="No chat history found for this session",
            data={"session_id": session_id, "messages": []},
        )

    messages_stmt = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
    )
    messages_result = await db.execute(messages_stmt)
    messages = messages_result.scalars().all()

    history = [
        {
            "id": m.id,
            "role": m.role.value,
            "content": m.content,
            "tool_call_id": m.tool_call_id,
            "trace_id": str(m.trace_id) if m.trace_id else None,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ]

    return SuccessEnvelope(
        message="Chat history retrieved",
        data={
            "session_id": session_id,
            "status": session.status.value,
            "messages": history,
        },
    )
