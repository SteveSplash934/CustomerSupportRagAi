from enum import Enum

# Redis Stream Keys
STREAM_INGESTION = "stream:ingestion"
STREAM_AGENT = "stream:agent"
STREAM_INGESTION_DLQ = "stream:ingestion:dlq"
STREAM_AGENT_DLQ = "stream:agent:dlq"

# Consumer Group Names
INGESTION_CONSUMER_GROUP = "group:ingestion"
AGENT_CONSUMER_GROUP = "group:agent"

# Vector Configuration
VECTOR_EMBEDDING_DIMENSION = 2048

# Circuit Breaker Defaults
CIRCUIT_BREAKER_FAILURE_THRESHOLD = 5
CIRCUIT_BREAKER_FAILURE_RATE_THRESHOLD = 0.5  # 50%
CIRCUIT_BREAKER_WINDOW_SECONDS = 30


class SessionStatus(str, Enum):
    AI_MANAGED = "ai_managed"
    HUMAN_ESCALATED = "human_escalated"


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class IngestionStatus(str, Enum):
    QUEUED = "Queued"
    EMBEDDING = "Embedding"
    INDEXED = "Indexed"
    FAILED = "Failed"
