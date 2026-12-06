import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agent.repository import AgentRepository
from src.core.constants import STREAM_AGENT
from src.core.database import get_db_session
from src.core.models.chat import ChatMessage, ChatSession
from src.core.schemas.chat import WebSocketChatMessage
from src.core.schemas.envelope import SuccessEnvelope
from src.gateway.dependencies import get_redis_bus
from src.gateway.websocket_manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Chat Engine"])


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
