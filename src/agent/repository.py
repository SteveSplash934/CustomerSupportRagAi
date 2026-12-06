import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.constants import MessageRole, SessionStatus
from src.core.models.chat import ChatMessage, ChatSession

logger = logging.getLogger(__name__)


class AgentRepository:
    """Read/Write repository for chat sessions and history in PostgreSQL."""

    def __init__(self, db_session: AsyncSession) -> None:
        self.db = db_session

    async def get_or_create_session(self, session_id: str) -> ChatSession:
        """Retrieves an existing chat session or creates a new one."""
        stmt = select(ChatSession).where(ChatSession.session_id == session_id)
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if not session:
            session = ChatSession(
                session_id=session_id,
                status=SessionStatus.AI_MANAGED,
            )
            self.db.add(session)
            await self.db.commit()
            await self.db.refresh(session)
            logger.info(f"Created new chat session: {session_id}")

        return session

    async def update_session_status(
        self, session_id: str, new_status: SessionStatus
    ) -> None:
        """Updates chat session status (e.g., ai_managed -> human_escalated)."""
        session = await self.get_or_create_session(session_id)
        session.status = new_status
        await self.db.commit()
        logger.info(f"Updated session '{session_id}' status to {new_status.value}")

    async def get_recent_messages(
        self, session_id: str, limit: int = 10
    ) -> list[ChatMessage]:
        """Retrieves recent conversation history for context windows."""
        session = await self.get_or_create_session(session_id)
        stmt = (
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()
        return messages

    async def append_message(
        self,
        session_id: str,
        role: MessageRole,
        content: str,
        tool_call_id: str | None = None,
        trace_id: uuid.UUID | None = None,
    ) -> ChatMessage:
        """Appends a new interaction turn to chat_messages."""
        session = await self.get_or_create_session(session_id)
        message = ChatMessage(
            session_id=session.id,
            role=role,
            content=content,
            tool_call_id=tool_call_id,
            trace_id=trace_id,
        )
        self.db.add(message)
        await self.db.commit()
        await self.db.refresh(message)
        return message

    async def append_message_once(
        self,
        session_id: str,
        role: MessageRole,
        content: str,
        trace_id: uuid.UUID,
    ) -> ChatMessage:
        """Persist one role per traced turn, making stream retries idempotent."""
        session = await self.get_or_create_session(session_id)
        stmt = select(ChatMessage).where(
            ChatMessage.session_id == session.id,
            ChatMessage.trace_id == trace_id,
            ChatMessage.role == role,
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()
        if existing:
            return existing
        return await self.append_message(session_id, role, content, trace_id=trace_id)
