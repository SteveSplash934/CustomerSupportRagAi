import asyncio
import json
import logging
import signal
from typing import Any

from src.agent.circuit_breaker import CircuitBreakerOpenException, DistributedCircuitBreaker
from src.agent.prompts import build_system_prompt
from src.agent.repository import AgentRepository
from src.agent.tools.escalate_tool import ESCALATE_TO_HUMAN_SCHEMA
from src.agent.vector_search import VectorSearchEngine
from src.core.adapters.openrouter_adapter import OpenRouterAdapter
from src.core.adapters.redis_bus_adapter import RedisBusAdapter
from src.core.constants import AGENT_CONSUMER_GROUP, STREAM_AGENT, MessageRole, SessionStatus
from src.core.database import AsyncSessionLocal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent_worker")


class AgentWorker:
    """Async Background Worker executing RAG context generation, LLM reasoning, and tool calling."""

    def __init__(self) -> None:
        self.redis_bus = RedisBusAdapter()
        self.openrouter_adapter = OpenRouterAdapter()
        self.circuit_breaker = DistributedCircuitBreaker()
        self.running = False
        self.consumer_name = "agent_worker_1"

    async def start(self) -> None:
        self.running = True
        await self.redis_bus.connect()
        await self.redis_bus.ensure_consumer_group(STREAM_AGENT, AGENT_CONSUMER_GROUP)
        logger.info(f"Agent Worker listening on stream '{STREAM_AGENT}'")

        while self.running:
            try:
                response = await self.redis_bus.redis.xreadgroup(  # type: ignore
                    groupname=AGENT_CONSUMER_GROUP,
                    consumername=self.consumer_name,
                    streams={STREAM_AGENT: ">"},
                    count=5,
                    block=2000,
                )

                if not response:
                    await asyncio.sleep(0.1)
                    continue

                for stream_name, messages in response:
                    for message_id, message_data in messages:
                        await self.process_prompt(message_id, message_data)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in Agent Worker loop: {e}", exc_info=True)
                await asyncio.sleep(1.0)

    async def process_prompt(self, message_id: str, message_data: dict) -> None:
        session_id = ""
        try:
            raw_payload = message_data.get("data", "{}")
            event = json.loads(raw_payload)
            session_id = event.get("session_id")
            user_prompt = event.get("user_prompt", "")
            trace_id = event.get("trace_id", "unknown")

            logger.info(f"Processing prompt for session '{session_id}' (Trace ID: {trace_id})")

            async with AsyncSessionLocal() as session:
                agent_repo = AgentRepository(session)
                vector_engine = VectorSearchEngine(session)

                # Save User Prompt to Database
                await agent_repo.append_message(session_id, MessageRole.USER, user_prompt)

                # 1. Embed Prompt & Perform Vector Search (Top-10 Chunks)
                prompt_embedding = await self.openrouter_adapter.generate_embedding(user_prompt)
                retrieved_items = await vector_engine.search_similar_chunks(
                    prompt_embedding, limit=10
                )
                rag_context = vector_engine.build_rag_context(retrieved_items)

                # 2. Build Refined System Prompt & Conversation History
                system_instruction = build_system_prompt(rag_context)
                recent_history = await agent_repo.get_recent_messages(session_id, limit=6)

                llm_messages: list[dict[str, Any]] = [
                    {
                        "role": "system",
                        "content": system_instruction,
                    }
                ]

                for msg in recent_history[:-1]:
                    llm_messages.append({"role": msg.role.value, "content": msg.content})

                llm_messages.append({"role": "user", "content": user_prompt})

                # 3. Call OpenRouter API wrapped in Circuit Breaker
                try:
                    completion = await self.circuit_breaker.call(
                        self.openrouter_adapter.generate_completion,
                        messages=llm_messages,
                        tools=[ESCALATE_TO_HUMAN_SCHEMA],
                    )

                    choice = completion["choices"][0]["message"]
                    tool_calls = choice.get("tool_calls")

                    if tool_calls:
                        tool_call = tool_calls[0]
                        tool_name = tool_call["function"]["name"]
                        if tool_name == "escalate_to_human":
                            await self._handle_escalation(
                                session_id,
                                agent_repo,
                                reason="User requested human assistance or mandatory escalation",
                            )
                    else:
                        ai_content = choice.get("content", "")
                        await agent_repo.append_message(
                            session_id, MessageRole.ASSISTANT, ai_content
                        )
                        await self.redis_bus.redis.publish(  # type: ignore
                            f"channel:response:{session_id}",
                            json.dumps({"event": "message_delta", "content": ai_content}),
                        )

                except (CircuitBreakerOpenException, Exception) as llm_err:
                    logger.error(f"External LLM call failed or Circuit Breaker OPEN: {llm_err}")
                    await self._handle_escalation(
                        session_id,
                        agent_repo,
                        reason="External AI failure or Circuit Breaker OPEN state",
                    )

            # Acknowledge Redis Message
            await self.redis_bus.redis.xack(  # type: ignore
                STREAM_AGENT, AGENT_CONSUMER_GROUP, message_id
            )

        except Exception:
            logger.exception(f"Failed to process agent prompt {message_id}")
            if session_id:
                await self._publish_failure(
                    session_id,
                    "I couldn't process your request because the AI service is unavailable. Please try again shortly.",
                )

    async def _publish_failure(self, session_id: str, message: str) -> None:
        """Publish a terminal error so WebSocket clients never wait indefinitely."""
        await self.redis_bus.redis.publish(  # type: ignore
            f"channel:response:{session_id}",
            json.dumps(
                {
                    "event": "error",
                    "code": "AGENT_PROCESSING_FAILED",
                    "content": message,
                }
            ),
        )

    async def _handle_escalation(
        self, session_id: str, agent_repo: AgentRepository, reason: str
    ) -> None:
        await agent_repo.update_session_status(session_id, SessionStatus.HUMAN_ESCALATED)
        await agent_repo.append_message(
            session_id,
            MessageRole.SYSTEM,
            f"Transferred to Support Queue: {reason}",
        )
        await self.redis_bus.redis.publish(  # type: ignore
            f"channel:response:{session_id}",
            json.dumps(
                {
                    "event": "system_action",
                    "action": "escalate_to_human",
                    "message": f"ΓÇö System: Transferred to Support Queue ({reason}) ΓÇö",
                }
            ),
        )

    async def stop(self) -> None:
        self.running = False
        await self.redis_bus.close()
        logger.info("Agent Worker stopped.")


async def main() -> None:
    worker = AgentWorker()

    def signal_handler() -> None:
        asyncio.create_task(worker.stop())

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop = asyncio.get_running_loop()
            loop.add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            pass

    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())
