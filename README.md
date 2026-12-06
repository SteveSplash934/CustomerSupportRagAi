# CustomerSupportRagAi

A multi-tier, event-driven Retrieval-Augmented Generation (RAG) platform designed for customer support operations. The system automates knowledge ingestion from GitOps pipelines (GitHub push webhooks) and manual multi-format document uploads, indexes content using high-dimensional vector embeddings, and provides real-time, context-grounded conversational support over WebSockets with automated live-agent escalation and distributed circuit breaking.

---

## Table of Contents

- [CustomerSupportRagAi](#customersupportragai)
  - [Table of Contents](#table-of-contents)
  - [1. Overview](#1-overview)
  - [2. Key Capabilities](#2-key-capabilities)
  - [3. Technology Stack](#3-technology-stack)
  - [4. Architecture Overview](#4-architecture-overview)
    - [4.1 Service Topology](#41-service-topology)
    - [4.2 Architecture Diagram](#42-architecture-diagram)
    - [4.3 Component Responsibilities](#43-component-responsibilities)
  - [5. Request and Data Flow](#5-request-and-data-flow)
    - [5.1 Knowledge Ingestion Flow](#51-knowledge-ingestion-flow)
    - [5.2 Real-Time Conversational Query Flow](#52-real-time-conversational-query-flow)
    - [5.3 Circuit Breaker and Human Escalation Flow](#53-circuit-breaker-and-human-escalation-flow)
  - [6. Project Structure](#6-project-structure)
  - [7. Prerequisites](#7-prerequisites)
  - [8. Installation and Local Setup](#8-installation-and-local-setup)
    - [8.1 Clone and Environment Initialization](#81-clone-and-environment-initialization)
    - [8.2 Dependency Installation](#82-dependency-installation)
    - [8.3 Environment Configuration](#83-environment-configuration)
    - [8.4 Database Initialization and Migrations](#84-database-initialization-and-migrations)
    - [8.5 Running the Microservices](#85-running-the-microservices)
      - [Process 1: Gateway Service (FastAPI)](#process-1-gateway-service-fastapi)
      - [Process 2: Ingestion Worker](#process-2-ingestion-worker)
      - [Process 3: Agent Worker](#process-3-agent-worker)
      - [Verification](#verification)
  - [9. Docker Infrastructure](#9-docker-infrastructure)
    - [Port Allocation](#port-allocation)
    - [Docker Lifecycle Commands](#docker-lifecycle-commands)
  - [10. Environment Configuration Reference](#10-environment-configuration-reference)
  - [11. API Specification](#11-api-specification)
    - [11.1 Response Envelope Standard](#111-response-envelope-standard)
    - [11.2 Endpoint Reference](#112-endpoint-reference)
      - [Endpoint Details](#endpoint-details)
    - [11.3 Real-Time WebSocket Interface](#113-real-time-websocket-interface)
      - [Client Request Frame](#client-request-frame)
      - [Server Streaming Responses](#server-streaming-responses)
  - [12. RAG Pipeline and Document Extraction](#12-rag-pipeline-and-document-extraction)
    - [12.1 Supported Document Formats](#121-supported-document-formats)
    - [12.2 Structural Chunking Strategy](#122-structural-chunking-strategy)
    - [12.3 Vector Embeddings and Indexing](#123-vector-embeddings-and-indexing)
    - [12.4 Prompt Engineering and Factual Grounding](#124-prompt-engineering-and-factual-grounding)
  - [13. Database Schema and Persistence](#13-database-schema-and-persistence)
    - [13.1 Entity Relationship Model](#131-entity-relationship-model)
    - [13.2 Data Boundary Matrix](#132-data-boundary-matrix)
  - [14. Testing and Quality Assurance](#14-testing-and-quality-assurance)
    - [14.1 Running Unit and Integration Tests](#141-running-unit-and-integration-tests)
      - [Running Specific Suites](#running-specific-suites)
    - [14.2 Load Testing with Locust](#142-load-testing-with-locust)
  - [15. Troubleshooting](#15-troubleshooting)
    - [1. `asyncpg.exceptions.ProgramLimitExceededError: column cannot have more than 2000 dimensions for ivfflat index`](#1-asyncpgexceptionsprogramlimitexceedederror-column-cannot-have-more-than-2000-dimensions-for-ivfflat-index)
    - [2. `asyncpg.exceptions.CharacterNotInRepertoireError: invalid byte sequence for encoding "UTF8": 0x00`](#2-asyncpgexceptionscharacternotinrepertoireerror-invalid-byte-sequence-for-encoding-utf8-0x00)
    - [3. GitHub Webhook Delivery Returns 404: `No commit found for the ref refs/heads/main`](#3-github-webhook-delivery-returns-404-no-commit-found-for-the-ref-refsheadsmain)
    - [4. `ModuleNotFoundError: No module named 'src'`](#4-modulenotfounderror-no-module-named-src)
    - [5. OpenRouter API Returns HTTP 429 (`Too Many Requests`)](#5-openrouter-api-returns-http-429-too-many-requests)
    - [6. WebSocket Returns 403 on Connection](#6-websocket-returns-403-on-connection)
  - [16. Security Considerations](#16-security-considerations)
  - [17. Limitations and Operational Considerations](#17-limitations-and-operational-considerations)
  - [18. Contributing](#18-contributing)
  - [19. License](#19-license)

---

## 1. Overview

CustomerSupportRagAi addresses the operational bottleneck of maintaining accurate, synchronized knowledge bases for AI-driven customer support. Traditional support chatbots often suffer from stale context, hallucinated answers, rigid decision-tree dead ends, and abrupt drop-offs when external model providers encounter transient latency or service outages.

This platform resolves those issues through an event-driven, 3-tier microservice architecture adhering to Hexagonal Architecture (Ports and Adapters):

1. **Automated Knowledge Synchronization**: Listens for repository push events via HMAC-secured GitHub webhooks to pull, parse, and re-index modified documentation on demand.
2. **Multi-Format Ingestion**: Ingests files directly via S3-compatible object storage across 19 extensions (`.md`, `.txt`, `.docx`, `.pdf`, `.html`, `.htm`, `.csv`, `.xlsx`, `.json`, `.xml`, `.yaml`, `.yml`, `.jsonl`, `.eml`, `.msg`, `.mbox`, `.sql`, `.xls`, `.pptx`). ZIP archives are intentionally unsupported.
3. **Contextual Vector Retrieval**: Uses PostgreSQL with the `pgvector` extension and 2048-dimensional half-precision vector indexing (`halfvec` with Hierarchical Navigable Small World, HNSW) for sub-150ms semantic search.
4. **Resilient Conversational Brain**: Streams answers over WebSockets while wrapping external LLM inference in a distributed circuit breaker that automatically routes blocked users to a human support queue if API failures occur.

---

## 2. Key Capabilities

- **GitOps Documentation Sync**: Validates GitHub SHA-256 HMAC webhook payloads, pulls commit file modifications directly via the GitHub Contents API by immutable commit reference, and keeps vector indices synchronized with source code repositories.
- **Automated Stale-Chunk Purging**: Automatically deletes out-of-date document chunks when files are updated or removed from the source repository, preventing obsolete policies from contaminating retrieval results.
- **Multi-Format Extraction Pipeline**: Built-in extractors normalize 19 document extensionsâ€”including structured data, email/mailbox files, SQL, legacy and modern spreadsheets, and presentationsâ€”into clean Markdown while stripping invalid UTF-8 NULL bytes (`0x00`).
- **Hierarchy-Aware Chunking**: Tracks `# H1`, `## H2`, and `### H3` header hierarchies and prepends breadcrumb context to each chunk (for example, `[Header Context: Return Policy > Damaged Goods]`), ensuring fragments retain their parent context during retrieval.
- **High-Dimensional HNSW Vector Search**: Uses PostgreSQL `pgvector` with 2048-dimensional half-precision embeddings (`HALFVEC(2048)`) and HNSW index structures, bypassing the traditional 2,000-dimension cap of standard IVFFlat indices.
- **Direct, Empathetic Support Persona**: Prompts enforce natural, second-person language (`you`/`your`), address questions immediately without meta-introductory phrases (`"Based on the documentation..."`), strictly ground responses in retrieved facts, and cleanly acknowledge missing information without guessing.
- **Autonomous Live Escalation**: Native LLM tool calling triggers the `escalate_to_human` routing action whenever an inquiry cannot be answered from the documentation or when explicitly requested by the customer.
- **Distributed Circuit Breaking**: Monitors external inference calls and transitions across `CLOSED`, `OPEN`, and `HALF_OPEN` states. Upon reaching failure thresholds (e.g., HTTP 429 or 500 errors), it short-circuits calls and executes immediate human escalation fallbacks without dropping active client sessions.
- **Cross-Process WebSocket Broadcasting**: Uses Redis Streams for incoming task dispatching and Redis PubSub channels (`channel:response:{session_id}`) to stream assistant tokens and system actions from decoupled background workers back to the edge Gateway WebSocket clients.
- **Recoverable Stream Processing**: Workers reclaim abandoned deliveries with `XAUTOCLAIM`, retry failures with bounded attempt counters, and archive exhausted events with structured error metadata in dedicated dead-letter streams.
- **Durable Ingestion Status**: Every upload receives a task UUID whose `Queued`, `Embedding`, `Indexed`, or `Failed` state can be queried at `GET /api/v1/files/status/{task_id}`.
- **Correlated Chat Sessions**: `POST /api/v1/chat/sessions` creates a session UUID; every prompt inside that session receives its own trace UUID, persisted with chat history and returned in socket events.

---

## 3. Technology Stack

| Layer | Component / Tool | Version / Specification | Role in Architecture |
|---|---|---|---|
| **Runtime** | Python | `>=3.13` | Asynchronous application runtime for Gateway, Ingestion, and Agent services. |
| **API Framework** | FastAPI | `>=0.115.0` | Stateless perimeter gateway, REST endpoints, and WebSocket connection lifecycle management. |
| **ASGI Server** | Uvicorn | `>=0.32.0` | High-performance ASGI HTTP/WebSocket server. |
| **Persistence** | PostgreSQL | `>=16` (via `pgvector/pgvector:pg16`) | Primary relational database for chat sessions, messages, and document chunks. |
| **Vector Engine** | `pgvector` (`halfvec`) | Dimension `2048`, HNSW index | Cosine distance (`<=>`) vector similarity search. |
| **ORM & Migrations** | SQLAlchemy & Alembic | SQLAlchemy `>=2.0.35`, Alembic `>=1.13.3` | Async PostgreSQL communication via `asyncpg` driver and schema version control. |
| **Event Broker** | Redis Streams & PubSub | Redis `>=5.1.0` (Client) / `redis:latest` | Decoupled inter-service communication (`stream:ingestion`, `stream:agent`, and response channels). |
| **Object Storage** | MinIO (or Cloudflare R2) | S3-compatible via `boto3 >=1.35.0` | Object storage for manual file uploads. |
| **Inference Provider** | OpenRouter REST API | `google/gemma-4-26b-a4b` | LLM text completions and autonomous tool execution. |
| **Embedding Model** | OpenRouter REST API | `nvidia/nemotron-3-embed-1b:free` | 2048-dimensional text embedding generation. |
| **Data Validation** | Pydantic & Pydantic Settings | Pydantic `>=2.9.0`, Settings `>=2.5.0` | Request validation, typed settings, and standardized JSON envelopes. |
| **Document Parsers** | `pypdf`, `openpyxl`, `built-in` | `pypdf >=5.0.0`, `openpyxl >=3.1.5` | Format extraction for PDF, Excel, Word (`.docx`), CSV, JSON, HTML, and Markdown. |
| **HTTP Client** | HTTPX | `>=0.27.2` | Async client for OpenRouter API and GitHub raw file retrieval. |
| **Testing** | Pytest & Locust | Pytest `>=8.3.0`, Locust `>=2.31.0` | Async unit/integration tests and high-concurrency load testing. |

---

## 4. Architecture Overview

### 4.1 Service Topology

The system is organized into three decoupled microservice components:

1. **Gateway Service (`src/gateway`)**: A stateless FastAPI application serving as the perimeter for all external traffic. It validates GitHub HMAC webhook signatures, handles multipart file uploads, provides real-time WebSocket connections, and dispatches events to Redis Streams. It maintains zero in-memory business state.
2. **Ingestion Worker (`src/ingestion`)**: A background worker subscribed to the `stream:ingestion` stream under consumer group `group:ingestion`. It reads files from MinIO or the GitHub REST API, extracts text across 9 file types, chunks the content using hierarchical header preservation, generates vector embeddings, and executes write-only operations on `document_chunks`.
3. **Agent Worker (`src/agent`)**: A background worker subscribed to `stream:agent` under consumer group `group:agent`. It consumes user prompts, embeds queries, executes top-10 similarity searches against `document_chunks`, formats RAG context, invokes OpenRouter models under a distributed circuit breaker, records conversational history, and broadcasts response deltas to Redis PubSub.

### 4.2 Architecture Diagram

```mermaid
flowchart TD
    Client([Client / Web Browser / Postman])
    GitHub([GitHub Webhook Trigger])

    subgraph Perimeter ["Edge Gateway (FastAPI)"]
        GW[Gateway Service]
        WS[WebSocket Manager]
        TR[Trace ID & HMAC Auth Middleware]
    end

    subgraph MessageBus ["Event Broker (Redis)"]
        StreamIngest[("stream:ingestion")]
        StreamAgent[("stream:agent")]
        PubSubChannel[("channel:response:{session_id}")]
    end

    subgraph Workers ["Decoupled Processing Workers"]
        IngestionWorker["Ingestion Worker\n(DocumentExtractor & Structural Parser)"]
        AgentWorker["Agent Worker\n(RAG Context & Circuit Breaker)"]
    end

    subgraph External ["External Managed Services"]
        MinIO[("MinIO Object Storage")]
        GitHubAPI["GitHub Contents REST API"]
        OpenRouterLLM["OpenRouter LLM\n(google/gemma-4-26b-a4b)"]
        OpenRouterEmbed["OpenRouter Embeddings\n(nvidia/nemotron-3-embed-1b:free)"]
    end

    subgraph Storage ["Relational & Vector Persistence (PostgreSQL)"]
        PG_Vector[("document_chunks\n(HALFVEC 2048 + HNSW)")]
        PG_Chat[("chat_sessions & chat_messages")]
    end

    GitHub -->|POST /api/v1/webhooks/github| TR
    Client -->|POST /api/v1/files/upload| GW
    Client <-->|WS /ws/v1/chat/{session_id}| WS

    GW -->|Upload Raw Bytes| MinIO
    TR -->|Publish Ingestion Task| StreamIngest
    WS -->|Publish User Prompt| StreamAgent

    StreamIngest -->|XREADGROUP| IngestionWorker
    IngestionWorker -->|Fetch Document| MinIO
    IngestionWorker -->|Fetch Commit Files| GitHubAPI
    IngestionWorker -->|Generate Vector| OpenRouterEmbed
    IngestionWorker -->|Upsert Chunks| PG_Vector

    StreamAgent -->|XREADGROUP| AgentWorker
    AgentWorker -->|Generate Prompt Embedding| OpenRouterEmbed
    AgentWorker -->|Cosine Distance <=> Top-10| PG_Vector
    AgentWorker -->|Load History & Save Turns| PG_Chat
    AgentWorker -->|Chat Completion & Tools| OpenRouterLLM
    AgentWorker -->|Publish Response Tokens| PubSubChannel

    PubSubChannel -->|Subscribe & Forward| WS
```

### 4.3 Component Responsibilities

- **`src/core`**: Domain schemas (`envelope.py`, `chat.py`, `ingestion.py`), ORM entities (`models/chat.py`, `models/document.py`), abstract ports (`ports/inference_port.py`, `ports/storage_port.py`), and concrete adapters (`adapters/openrouter_adapter.py`, `adapters/minio_adapter.py`, `adapters/redis_bus_adapter.py`).
- **`src/gateway`**: HTTP routing, dependency injection (`dependencies.py`), request trace tracking (`middlewares/trace_id.py`), and WebSocket session connection tracking (`websocket_manager.py`).
- **`src/ingestion`**: Unified extraction pipeline (`parser/extractors.py`), structural hierarchy chunking (`parser/markdown_parser.py`), write-only repository (`repository.py`), and consumer event loop (`worker.py`).
- **`src/agent`**: Vector similarity engine (`vector_search.py`), circuit breaker pattern (`circuit_breaker.py`), customer-support system prompt assembly (`prompts.py`), escalation schema (`tools/escalate_tool.py`), read/write repository (`repository.py`), and execution engine (`worker.py`).

---

## 5. Request and Data Flow

### 5.1 Knowledge Ingestion Flow

1. **Trigger**:
   - *Manual*: Client submits `POST /api/v1/files/upload` with a supported document (`.md`, `.pdf`, `.docx`, etc.). The Gateway saves raw bytes to MinIO and pushes `{task_id, source_type: "manual_upload", file_path, trace_id}` to `stream:ingestion`.
   - *GitOps*: GitHub pushes a commit event to `POST /api/v1/webhooks/github`. The Gateway verifies the `X-Hub-Signature-256` HMAC header and pushes `{task_id, source_type: "github_webhook", repository_name, commit_sha, commits, trace_id}` to `stream:ingestion`.
2. **Task Receipt**: Ingestion Worker consumes the task from Redis via `XREADGROUP`.
3. **Retrieval**: Worker retrieves raw bytes from MinIO, or calls the GitHub REST API (`/repos/{owner}/{repo}/contents/{path}?ref={commit_sha}`) using the exact commit SHA with `Accept: application/vnd.github.v3.raw`.
4. **Extraction**: `DocumentExtractor` identifies the extension and extracts the textual structure, converting spreadsheets, workbooks, and HTML into structured text while stripping `\x00` NULL characters.
5. **Structural Parsing**: `StructuralMarkdownParser` tracks heading hierarchy (`H1 > H2 > H3`), splitting long documents into 1,200-character windows while maintaining parent context tags.
6. **Embedding Generation**: Worker calls OpenRouter to generate 2048-dimensional vectors for each chunk.
7. **Database Persistence**: Inside a PostgreSQL transaction, the worker deletes any existing chunks for the same file path and bulk-inserts the new chunks with their `HALFVEC(2048)` representations.
8. **Acknowledgment**: Worker acknowledges the task via `XACK`.

### 5.2 Real-Time Conversational Query Flow

1. **Handshake**: Client initiates a WebSocket connection to `/ws/v1/chat/{session_id}`. The Gateway accepts the socket and registers it in `WebSocketConnectionManager`.
2. **Channel Subscription**: The Gateway creates a background task subscribed to Redis PubSub channel `channel:response:{session_id}`.
3. **Query Dispatch**: The client sends a JSON payload: `{"user_prompt": "What is the return policy for damaged items?"}`. The Gateway sends an immediate acknowledgment: `{"event": "status", "content": "Searching knowledge base..."}` and pushes `{session_id, user_prompt, trace_id}` to `stream:agent`.
4. **Context Retrieval**: The Agent Worker consumes the event, retrieves recent session history from `chat_sessions` and `chat_messages`, generates a query embedding, and runs an HNSW cosine distance search (`<=>`) on `document_chunks` to fetch the top-10 chunks.
5. **Prompt Assembly**: The Agent Worker formats the retrieved documentation into the RAG context block and injects it into `build_system_prompt()`.
6. **Inference Execution**: The Agent Worker calls OpenRouter with the conversation history, RAG context, and the `escalate_to_human` tool definition wrapped inside the `DistributedCircuitBreaker`.
7. **Token Dispatch**: The model generates a response. The worker saves the turn to `chat_messages` and publishes `{"event": "message_delta", "content": "..."}` to `channel:response:{session_id}`.
8. **Client Delivery**: The Gateway receives the PubSub message and streams the JSON payload over the open WebSocket to the client.

### 5.3 Circuit Breaker and Human Escalation Flow

```text
Normal State (CLOSED) â”€â”€â”€â”€â”€â”€â”€â”€â–º External LLM Fails (429 / 500 / Timeout)
                                         â”‚
                                [Failure Count >= 5]
                                         â–¼
                            Circuit State: OPEN
                                         â”‚
        â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
        â–¼                                                                 â–¼
Update PostgreSQL Session:                                    Broadcast to Client:
chat_sessions.status = "human_escalated"                       {"event": "system_action",
Append System Message to chat_messages                         "action": "escalate_to_human",
                                                               "message": "â€” System: Transferred to Support Queue â€”"}
```

- If OpenRouter fails, encounters rate limiting (HTTP 429), or times out, the circuit breaker increments its failure counter.
- When 5 consecutive failures or a 50% failure rate occurs within a 30-second window, the circuit state transitions to `OPEN`.
- The worker bypasses subsequent calls, updates the session status in PostgreSQL from `ai_managed` to `human_escalated`, records the handoff in `chat_messages`, and dispatches a `system_action` event.
- After 30 seconds of cooldown, the circuit transitions to `HALF_OPEN` to test downstream recovery with a probe request.

---

## 6. Project Structure

```text
CustomerSupportRagAi/
â”œâ”€â”€ .env.example                 # Production and local environment variable definitions
â”œâ”€â”€ .gitignore                   # Ignore rules for virtual environments, secrets, caches
â”œâ”€â”€ alembic.ini                  # Alembic database migration configuration
â”œâ”€â”€ docker-compose.yml           # Multi-container Docker definitions (pgvector, Redis, MinIO)
â”œâ”€â”€ pyproject.toml               # Python project configuration, dependencies, and tools
â”œâ”€â”€ alembic/                     # Database schema migrations
â”‚   â”œâ”€â”€ env.py                   # Async migration engine setup with pgvector registration
â”‚   â””â”€â”€ versions/
â”‚       â”œâ”€â”€ 001_initial_pgvector_schema.py  # Base tables: sessions, messages, chunks (1024-dim)
â”‚       â””â”€â”€ 002_update_vector_dimension_2048.py # Upgrades chunks to HALFVEC(2048) with HNSW
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ core/                    # Shared domain models, schemas, and hexagonal adapters
â”‚   â”‚   â”œâ”€â”€ config.py            # Pydantic Settings reading environment variables
â”‚   â”‚   â”œâ”€â”€ constants.py         # System constants, stream keys, and status enums
â”‚   â”‚   â”œâ”€â”€ database.py          # Async SQLAlchemy engine and session dependency
â”‚   â”‚   â”œâ”€â”€ adapters/            # External integration implementations
â”‚   â”‚   â”‚   â”œâ”€â”€ minio_adapter.py         # S3-compatible MinIO object storage client
â”‚   â”‚   â”‚   â”œâ”€â”€ openrouter_adapter.py    # OpenRouter API client (completions and embeddings)
â”‚   â”‚   â”‚   â””â”€â”€ redis_bus_adapter.py     # Redis Streams publisher and consumer group manager
â”‚   â”‚   â”œâ”€â”€ models/              # SQLAlchemy 2.0 ORM database entities
â”‚   â”‚   â”‚   â”œâ”€â”€ chat.py                  # ChatSession and ChatMessage models
â”‚   â”‚   â”‚   â””â”€â”€ document.py              # DocumentChunk model with HALFVEC(2048) column
â”‚   â”‚   â”œâ”€â”€ ports/               # Hexagonal abstract interfaces
â”‚   â”‚   â”‚   â”œâ”€â”€ inference_port.py        # Abstract interface for LLM completions/embeddings
â”‚   â”‚   â”‚   â””â”€â”€ storage_port.py          # Abstract interface for object storage
â”‚   â”‚   â””â”€â”€ schemas/             # Pydantic validation schemas and DTOs
â”‚   â”‚       â”œâ”€â”€ chat.py                  # WebSocket chat schemas and history DTOs
â”‚   â”‚       â”œâ”€â”€ envelope.py              # Standard SuccessEnvelope and ErrorEnvelope schemas
â”‚   â”‚       â””â”€â”€ ingestion.py             # File upload and webhook payload schemas
â”‚   â”œâ”€â”€ gateway/                 # Service 1: Perimeter HTTP & WebSocket Gateway
â”‚   â”‚   â”œâ”€â”€ dependencies.py      # FastAPI dependency providers (DB, Redis, MinIO)
â”‚   â”‚   â”œâ”€â”€ main.py              # FastAPI application initialization and exception handlers
â”‚   â”‚   â”œâ”€â”€ websocket_manager.py # Active WebSocket connection registry
â”‚   â”‚   â”œâ”€â”€ middlewares/
â”‚   â”‚   â”‚   â”œâ”€â”€ hmac_auth.py             # SHA-256 HMAC verification for GitHub webhooks
â”‚   â”‚   â”‚   â””â”€â”€ trace_id.py              # Trace ID injection and header propagation
â”‚   â”‚   â””â”€â”€ routers/             # Gateway route controllers
â”‚   â”‚       â”œâ”€â”€ chat.py                  # WebSocket /ws/v1/chat and GET /api/v1/chat/history
â”‚   â”‚       â”œâ”€â”€ files.py                 # POST /api/v1/files/upload and GET /api/v1/files/list
â”‚   â”‚       â”œâ”€â”€ health.py                # GET /api/v1/health end-to-end dependency check
â”‚   â”‚       â””â”€â”€ webhooks.py              # POST /api/v1/webhooks/github GitOps receiver
â”‚   â”œâ”€â”€ ingestion/               # Service 2: Background Document Processing Worker
â”‚   â”‚   â”œâ”€â”€ repository.py        # Write-only repository for document_chunks in PostgreSQL
â”‚   â”‚   â”œâ”€â”€ worker.py            # Event loop consuming stream:ingestion
â”‚   â”‚   â””â”€â”€ parser/              # Document extraction and structural chunking
â”‚   â”‚       â”œâ”€â”€ extractors.py            # Multi-format extractor (.pdf, .docx, .html, .csv, etc.)
â”‚   â”‚       â””â”€â”€ markdown_parser.py       # Structural H1/H2/H3 hierarchy-preserving parser
â”‚   â””â”€â”€ agent/                   # Service 3: Core AI Brain and Conversational Worker
â”‚       â”œâ”€â”€ circuit_breaker.py   # Distributed circuit breaker state machine
â”‚       â”œâ”€â”€ prompts.py           # Refined customer support persona and RAG instructions
â”‚       â”œâ”€â”€ repository.py        # Read/Write repository for chat_sessions and chat_messages
â”‚       â”œâ”€â”€ vector_search.py     # Read-only pgvector similarity search (<=> cosine distance)
â”‚       â”œâ”€â”€ worker.py            # Event loop consuming stream:agent
â”‚       â””â”€â”€ tools/
â”‚           â””â”€â”€ escalate_tool.py         # escalate_to_human OpenAI-compatible tool definition
â””â”€â”€ tests/                       # Automated testing suites
    â”œâ”€â”€ conftest.py              # Pytest setup and session-scoped database teardown
    â”œâ”€â”€ integration/
    â”‚   â”œâ”€â”€ test_chaos_resilience.py     # Simulates API outages to test Circuit Breaker failover
    â”‚   â””â”€â”€ test_e2e_pipeline.py         # End-to-end ingestion and vector search test
    â”œâ”€â”€ load/
    â”‚   â””â”€â”€ locustfile.py        # Locust performance load testing scenario
    â””â”€â”€ unit/
        â”œâ”€â”€ test_agent_engine.py         # Tests vector context builder and circuit transitions
        â”œâ”€â”€ test_core_adapters.py        # Tests adapter interface protocol compliance
        â”œâ”€â”€ test_document_extractors.py  # Tests format extractors (PDF, CSV, HTML, JSON)
        â”œâ”€â”€ test_gateway_routes.py       # Tests REST endpoints using HTTPX AsyncClient
        â””â”€â”€ test_ingestion_parser.py     # Tests structural markdown hierarchy parsing
```

---

## 7. Prerequisites

Before running the application, ensure the following tools and services are available:

- **Python Runtime**: Python version `3.13` or newer.
- **Package & Environment Manager**: `uv` (recommended) or standard `pip` with `venv`.
- **Container Engine**: Docker and Docker Compose (if using local infrastructure).
- **PostgreSQL**: Version 16 or newer with the `pgvector` extension installed.
- **Redis**: Version 7 or newer supporting Streams and PubSub.
- **MinIO**: S3-compatible object storage server.
- **OpenRouter API Account**: Valid API key with access to `google/gemma-4-26b-a4b` (chat) and `nvidia/nemotron-3-embed-1b:free` (embeddings).

---

## 8. Installation and Local Setup

### 8.1 Clone and Environment Initialization

Clone the repository and navigate to the project directory:

```bash
git clone <repository-url>
cd CustomerSupportRagAi
```

Create and activate a Python 3.13 virtual environment:

**Using `uv` (Recommended):**
```bash
uv venv
# On Unix/macOS:
source .venv/bin/activate
# On Windows:
.venv\Scripts\activate
```

**Using Standard `venv`:**
```bash
python -m venv .venv
# On Unix/macOS:
source .venv/bin/activate
# On Windows:
.venv\Scripts\activate
```

### 8.2 Dependency Installation

Install all runtime and development dependencies:

**Using `uv`:**
```bash
uv sync --all-extras
```

**Using `pip`:**
```bash
pip install --upgrade pip
pip install -e ".[dev]"
```

### 8.3 Environment Configuration

Create a `.env` file in the root directory by copying `.env.example`:

```bash
cp .env.example .env
```

Configure your `.env` parameters. When using the bundled Docker Compose stack on custom ports, configure the file as follows:

```env
ENVIRONMENT=development
LOG_LEVEL=INFO

# PostgreSQL (Local Docker on port 15433)
DB_URL=postgresql+asyncpg://postgres:postgrespassword@localhost:15433/rag_db

# Redis (Local Docker on port 16380)
REDIS_URL=redis://localhost:16380/0

# MinIO Object Storage (Local Docker on port 19010)
STORAGE_PROVIDER=minio
MINIO_ENDPOINT_URL=http://localhost:19010
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET_NAME=support-rag-knowledge-base
MINIO_SECURE=false

# OpenRouter Inference & Embeddings
OPENROUTER_API_KEY=your_openrouter_api_key_here
INFERENCE_MODEL=google/gemma-4-26b-a4b
EMBEDDING_MODEL=nvidia/nemotron-3-embed-1b:free
VECTOR_DIMENSION=2048

# Webhook Security
GITHUB_WEBHOOK_SECRET=your_plain_text_secret_key
```

*Note: If your database password contains special characters such as `%`, ensure they are escaped or percent-encoded appropriately.*

### 8.4 Database Initialization and Migrations

Ensure your PostgreSQL container is running, then apply the migrations:

```bash
alembic upgrade head
```

This migration applies three sequential revisions:
1. `001_initial_pgvector`: Creates the `vector` extension and initializes the `chat_sessions`, `chat_messages`, and `document_chunks` tables.
2. `002_vector_2048`: Upgrades `document_chunks.embedding` to `HALFVEC(2048)` and builds the HNSW index using `halfvec_cosine_ops`.
3. `003_reliability_tracking`: Adds ingestion task status records, UUID chat sessions, per-message trace IDs, retry metadata, and idempotency constraints.

### 8.5 Running the Microservices

CustomerSupportRagAi requires three concurrent processes. Open three separate terminal windows:

#### Process 1: Gateway Service (FastAPI)
```bash
uv run uvicorn src.gateway.main:app --reload --host 0.0.0.0 --port 18100
```

#### Process 2: Ingestion Worker
```bash
uv run python -m src.ingestion.worker
```

#### Process 3: Agent Worker
```bash
uv run python -m src.agent.worker
```

#### Verification
Verify that all services are online by querying the health endpoint:

```bash
curl -k -i https://localhost:18100/api/v1/health
```

Expected output:
```json
{
  "success": true,
  "message": "System health check completed",
  "data": {
    "status": "healthy",
    "services": {
      "database": "healthy",
      "redis": "healthy",
      "minio": "healthy",
      "openrouter_api": "healthy"
    }
  }
}
```

---

## 9. Docker Infrastructure

A production-aligned `docker-compose.yml` file is provided in the root directory. It runs PostgreSQL with `pgvector`, Redis, and MinIO with dedicated, isolated storage volumes and mapped host ports designed to prevent port collisions with existing local services.

### Port Allocation

| Service | Container Name | Host Port | Internal Port | Purpose |
|---|---|---|---|---|
| **PostgreSQL** | `postgres_db` | `15433` | `5432` | Relational storage & pgvector HNSW search |
| **Redis** | `redis_bus` | `16380` | `6379` | Streams event broker & PubSub response channels |
| **MinIO API** | `minio_storage` | `19010` | `9000` | S3-compatible object storage API |
| **MinIO Console** | `minio_storage` | `19011` | `9001` | Browser administrative UI for bucket inspection |

### Docker Lifecycle Commands

**Start the infrastructure containers in the background:**
```bash
docker compose up -d
```

**Check container status:**
```bash
docker compose ps
```

**View infrastructure logs:**
```bash
docker compose logs -f
```

**Stop the containers (preserving all data volumes):**
```bash
docker compose stop
```

**Tear down containers while retaining volumes:**
```bash
docker compose down
```

**Tear down containers and delete all persisted database and storage volumes:**
```bash
docker compose down -v
```

---

## 10. Environment Configuration Reference

The application reads its configuration via `pydantic-settings` in `src/core/config.py`.

| Variable | Type | Required | Default Value | Description |
|---|---|---|---|---|
| `ENVIRONMENT` | String | No | `production` | Deployment mode: `development`, `staging`, or `production`. |
| `LOG_LEVEL` | String | No | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `DB_URL` | String | Yes | `postgresql+asyncpg://...` | Connection URI for PostgreSQL with `asyncpg` driver. |
| `REDIS_URL` | String | Yes | `redis://localhost:16380/0` | Connection URI for Redis Streams and PubSub channels. |
| `STORAGE_PROVIDER` | String | No | `minio` | Target storage driver identifier (`minio` or `r2`). |
| `MINIO_ENDPOINT_URL`| String | Yes | `http://localhost:19010` | HTTP URL for MinIO S3-compatible API. |
| `MINIO_ACCESS_KEY` | String | Yes | `minioadmin` | MinIO admin user or S3 Access Key ID. |
| `MINIO_SECRET_KEY` | String | Yes | `minioadmin` | MinIO admin password or S3 Secret Access Key. |
| `MINIO_BUCKET_NAME`| String | No | `support-rag-knowledge-base`| Name of the object storage bucket. |
| `MINIO_SECURE` | Boolean| No | `false` | Set to `true` to force TLS/HTTPS for MinIO requests. |
| `OPENROUTER_API_KEY`| String| Yes | *(Empty string)* | API token for OpenRouter inference and embeddings. |
| `INFERENCE_MODEL` | String | No | `google/gemma-4-26b-a4b` | OpenRouter model slug for conversational completion. |
| `EMBEDDING_MODEL` | String | No | `nvidia/nemotron-3.5-embed-1b:free` | OpenRouter model slug for 2048-dim vector embeddings. |
| `VECTOR_DIMENSION` | Integer| No | `2048` | Dimension count matching the embedding model output. |
| `RETRIEVAL_MIN_SIMILARITY` | Float | No | `0.20` | Minimum cosine similarity required before a retrieved chunk enters the LLM context. |
| `STREAM_MAX_ATTEMPTS` | Integer | No | `3` | Maximum processing attempts before an event is archived in its dead-letter stream. |
| `STREAM_CLAIM_IDLE_MS` | Integer | No | `30000` | Pending idle time before another worker may recover an abandoned event with `XAUTOCLAIM`. |
| `GITHUB_WEBHOOK_SECRET` | String | No | *(Empty string)* | Plain text secret used to verify incoming GitHub webhooks. |
| `GITHUB_TOKEN` | String | No | *(Empty string)* | Optional GitHub token for private repositories or higher API rate limits during bulk sync. |
| `CHAT_RESPONSE_TIMEOUT_SECONDS` | Float | No | `90` | Maximum wait for a terminal agent event from REST or SSE chat completion requests. |

---

## 11. API Specification

### 11.1 Response Envelope Standard

Every REST API endpoint enforces a strict JSON envelope to ensure predictable client-side deserialization.

**Success Response (`SuccessEnvelope`):**
```json
{
  "success": true,
  "message": "Human-readable confirmation message",
  "meta": {
    "version": "1.0",
    "timestamp": "2026-10-27T12:00:00.000000Z"
  },
  "data": {}
}
```

**Error Response (`ErrorEnvelope`):**
```json
{
  "success": false,
  "error": {
    "code": "INTERNAL_SERVER_ERROR",
    "message": "Unable to process request. Reference ID: [b5a32b90-1c3e-4b45-9851-bc76e73c8812]",
    "trace_id": "b5a32b90-1c3e-4b45-9851-bc76e73c8812"
  }
}
```

### 11.2 Endpoint Reference

| Method | Path | Description | Headers / Auth | Request Format | Success Code |
|---|---|---|---|---|---|
| `GET` | `/api/v1/health` | Comprehensive health check for DB, Redis, MinIO, and OpenRouter. | None | None | `200 OK` (or `500` if degraded) |
| `POST` | `/api/v1/webhooks/github` | GitOps webhook for GitHub push notifications. | `X-Hub-Signature-256`, `X-GitHub-Event: push` | JSON GitHub Payload | `202 Accepted` |
| `POST` | `/api/v1/github/sync` | Recursively discovers and queues supported repository files. | Optional `GITHUB_TOKEN` server configuration | JSON: `repository`, `ref` | `202 Accepted` |
| `POST` | `/api/v1/files/upload` | Upload a document to MinIO and queue it for vector ingestion. | None | `multipart/form-data` (`file`) | `201 Created` |
| `GET` | `/api/v1/files/list` | Returns paginated vector chunks from `document_chunks`. | None | Query: `?limit=20&offset=0` | `200 OK` |
| `GET` | `/api/v1/chat/history` | Fetches historical messages for an existing session. | None | Query: `?session_id=<UUID>` | `200 OK` |
| `POST` | `/api/v1/chat/completions` | Returns a RAG answer as JSON or Server-Sent Events. | None | JSON: `user_prompt`, optional `session_id`, `stream` | `200 OK` |
| `WS` | `/ws/v1/chat/{session_id}`| Real-time bi-directional chat socket. | None | JSON frames over WebSocket | `101 Switching Protocols` |

#### Endpoint Details

**1. Upload Document (`POST /api/v1/files/upload`)**
- Request: `multipart/form-data` containing field `file`.
- Response (`201 Created`):
```json
{
  "success": true,
  "message": "File uploaded successfully and ingestion task queued",
  "meta": {
    "version": "1.0",
    "timestamp": "2026-10-27T12:00:00Z"
  },
  "data": {
    "task_id": "18cfd290-7cb8-4a1e-8e6d-6240212903c1",
    "file_key": "manual_uploads/18cfd290-7cb8-4a1e-8e6d-6240212903c1_policy.md",
    "trace_id": "1d70b074-a0a9-4a0f-a564-8a96c320023f"
  }
}
```

**2. List Indexed Chunks (`GET /api/v1/files/list`)**
- Parameters: `limit` (default: 20), `offset` (default: 0).
- Response (`200 OK`):
```json
{
  "success": true,
  "message": "Files and document chunks retrieved",
  "meta": {
    "version": "1.0",
    "timestamp": "2026-10-27T12:00:00Z"
  },
  "data": {
    "total": 52,
    "limit": 20,
    "offset": 0,
    "items": [
      {
        "id": 101,
        "repository_name": "manual_uploads",
        "file_path": "manual_uploads/policy.md",
        "snippet": "[Header Context: Return Policy > Damaged Items]\nEligible items..."
      }
    ]
  }
}
```

**3. GitHub Webhook (`POST /api/v1/webhooks/github`)**
- Header requirement: `X-Hub-Signature-256: sha256=<hex_digest>`.
- Invalid signatures return `403 Forbidden`. Valid requests return `202 Accepted` immediately, offloading download, chunking, and embedding to the background worker.

**4. Bulk GitHub Sync (`POST /api/v1/github/sync`)**

```json
{
  "repository": "owner/repository",
  "ref": "main"
}
```

The Gateway reads the recursive Git tree, filters blobs through the same 19-format ingestion allowlist, creates a durable task for each supported file, and queues each task independently. Configure `GITHUB_TOKEN` for private repositories.

**5. REST/SSE Chat Completion (`POST /api/v1/chat/completions`)**

```json
{
  "user_prompt": "What is the return policy?",
  "session_id": "04d24a14-4aa0-4a1d-8793-78fe04bf84b2",
  "stream": true
}
```

When `stream` is `false`, the endpoint waits for the terminal agent event and returns a normal success envelope. When `stream` is `true`, it returns `text/event-stream` events such as `status`, `message_delta`, `system_action`, or `error`. The session is created automatically when `session_id` is omitted.

### 11.3 Real-Time WebSocket Interface

Connect a WebSocket client to:
```text
wss://localhost:18100/ws/v1/chat/{session_id}
```
*(Or securely over TLS: `wss://<your-domain>/ws/v1/chat/{session_id}`)*

#### Client Request Frame
```json
{
  "user_prompt": "What are the supported regions for Claude on AWS?"
}
```

#### Server Streaming Responses

**Immediate Acknowledgment (`status`):**
```json
{
  "event": "status",
  "content": "Searching knowledge base...",
  "trace_id": "35fb066a-d034-4c88-ac17-72583b96045c"
}
```

**Assistant Answer (`message_delta`):**
```json
{
  "event": "message_delta",
  "content": "Claude Platform on AWS is supported in the following regions: us-east-1 (N. Virginia), us-west-2 (Oregon), and eu-central-1 (Frankfurt)."
}
```

**Human Escalation Trigger (`system_action`):**
```json
{
  "event": "system_action",
  "action": "escalate_to_human",
  "message": "â€” System: Transferred to Support Queue (User requested human assistance) â€”"
}
```

---

## 12. RAG Pipeline and Document Extraction

### 12.1 Supported Document Formats

The ingestion engine (`src/ingestion/parser/extractors.py`) provides unified text extraction across 19 supported extensions. `.zip` is intentionally rejected as an ingestible document type:

- **`.md` and `.txt`**: Decoded as raw UTF-8 text.
- **`.docx`**: Parsed via built-in `zipfile` and `xml.etree.ElementTree` without external system dependencies, extracting paragraphs from `word/document.xml`.
- **`.pdf`**: Extracted page by page using `pypdf`, inserting explicit `## Page N` boundaries.
- **`.html` and `.htm`**: Processed with a custom `HTMLParser` that strips `<script>`, `<style>`, and `<head>` tags while preserving headings and lists.
- **`.csv`**: Tabular rows converted into Markdown tables so spatial column relationships are preserved during vector search.
- **`.xlsx`**: Multi-sheet workbooks converted into Markdown tables per worksheet via `openpyxl`.
- **`.json`**: Nested dictionaries and arrays unrolled into hierarchical Markdown lists.
- **`.xml`**: Element trees, attributes, and text nodes converted to hierarchical Markdown with namespaces removed.
- **`.yaml` and `.yml`**: Nested mappings and lists flattened into hierarchical Markdown using PyYAML.
- **`.jsonl`**: Line-delimited JSON objects formatted as separate records.
- **`.eml`**: Standard email headers and text/HTML message bodies extracted with Python's email package.
- **`.msg`**: Outlook message metadata and body text extracted with `extract-msg`.
- **`.mbox`**: Mailbox messages rendered as chronological conversation blocks.
- **`.sql`**: SQL source preserved in fenced code blocks for schema and query retrieval.
- **`.xls`**: Legacy Excel worksheets converted to Markdown tables using `xlrd`.
- **`.pptx`**: Slide titles, text, and bullet structure extracted slide by slide using `python-pptx`.
- **NULL Byte Sanitization**: All extractors strip `0x00` characters before saving to PostgreSQL to prevent database driver exceptions.

### 12.2 Structural Chunking Strategy

Standard character-count chunking often fragments headings from paragraph text, stripping the semantic context required for retrieval.

The `StructuralMarkdownParser` (`src/ingestion/parser/markdown_parser.py`) addresses this by:
1. Scanning lines for heading tags (`# H1`, `## H2`, `### H3`) and maintaining an active hierarchical breadcrumb stack.
2. Grouping text into target chunk sizes of **1,200 characters** with a **150-character overlap**, breaking on paragraph boundaries (`\n\n`).
3. Prepending the full heading path to every fragment:
   ```text
   [Header Context: Customer Support SLA > Response Times > Critical Priority]

   Critical priority tickets must be responded to within 15 minutes by a level 2 engineer.
   ```

### 12.3 Vector Embeddings and Indexing

- **Model**: `nvidia/nemotron-3.5-embed-1b:free` via OpenRouter.
- **Output Dimensions**: `2048` floats.
- **PostgreSQL Column Type**: `HALFVEC(2048)`.
- **Index Type**: Hierarchical Navigable Small World (`HNSW`).
- **Distance Metric**: Cosine distance (`halfvec_cosine_ops` using operator `<=>`).
- **Retrieval Limit**: Configured to retrieve the top **10** chunks per user prompt, ensuring comprehensive coverage across multi-page technical documents.

### 12.4 Prompt Engineering and Factual Grounding

The conversational persona (`src/agent/prompts.py`) is designed as a direct, professional support representative:
- **Second-Person Address**: Addresses the user directly using "you" and "your" rather than "the customer."
- **Direct Answers**: States the answer immediately in the first sentence without conversational filler.
- **No Meta-Phrases**: Forbids phrases such as `"Based on the provided documentation..."` or `"According to the retrieved context..."`.
- **Strict Grounding**: Forbids inventing navigation paths (e.g., if the docs say `Settings â†’ Plan`, the model will not invent `Settings â†’ Billing`), physical addresses, phone numbers, or resolution times.
- **Handling Missing Data**: When requested details are not in the context, the model explicitly acknowledges what is missing (e.g., `"I don't have the company's physical office address available."`) while answering any documented parts of the question.

---

## 13. Database Schema and Persistence

### 13.1 Entity Relationship Model

```text
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚          chat_sessions          â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ id: UUID (PK)                   â”‚
â”‚ session_id: VARCHAR(255) (UQ)   â”‚
â”‚ status: session_status_enum     â”‚â”€â”€â”
â”‚ created_at: TIMESTAMPTZ         â”‚  â”‚
â”‚ updated_at: TIMESTAMPTZ         â”‚  â”‚ 1:N
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜  â”‚
                                     â–¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â” â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚         document_chunks         â”‚ â”‚          chat_messages          â”‚
â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤ â”œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¤
â”‚ id: BIGINT (PK)                 â”‚ â”‚ id: BIGINT (PK)                 â”‚
â”‚ repository_name: VARCHAR(255)   â”‚ â”‚ session_id: UUID (FK)           â”‚
â”‚ file_path: VARCHAR(512)         â”‚ â”‚ role: message_role_enum         â”‚
â”‚ content: TEXT                   â”‚ â”‚ content: TEXT                   â”‚
â”‚ embedding: HALFVEC(2048)        â”‚ â”‚ tool_call_id: VARCHAR(255)      â”‚
â”‚ (Indexed: HNSW halfvec_cosine)  â”‚ â”‚ created_at: TIMESTAMPTZ         â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

- **`session_status_enum`**: `'ai_managed'`, `'human_escalated'`.
- **`message_role_enum`**: `'user'`, `'assistant'`, `'system'`, `'tool'`.

### 13.2 Data Boundary Matrix

To prevent cross-service database locks and ensure microservice isolation:

| Service Node | `document_chunks` Access | `chat_sessions` Access | `chat_messages` Access |
|---|---|---|---|
| **Gateway Service** | Read-Only (Metadata list) | Read-Only (History query) | Read-Only (History query) |
| **Ingestion Worker**| **Write-Only** (Upsert & Delete) | No Access | No Access |
| **Agent Worker** | Read-Only (Vector similarity search) | **Read / Write** (Status updates) | **Append-Only** (Conversation logging) |

---

## 14. Testing and Quality Assurance

### 14.1 Running Unit and Integration Tests

The test suite contains unit and integration tests covering the hexagonal adapters, API routes, multi-format extractors, structural markdown parser, circuit breaker state machine, and full RAG pipelines.

Run the test suite using `pytest`:

```bash
uv run pytest
```

*(Or when using an activated virtual environment: `pytest`)*

#### Running Specific Suites

- **Unit tests for all 19 supported document extensions:**
  ```bash
  uv run pytest tests/unit/test_document_extractors.py
  ```
- **Unit tests for Agent engine, prompts, and circuit breaker:**
  ```bash
  uv run pytest tests/unit/test_agent_engine.py
  ```
- **End-to-end ingestion and vector search pipeline integration:**
  ```bash
  uv run pytest tests/integration/test_e2e_pipeline.py
  ```
- **Chaos test simulating LLM API outages and circuit breaker failover:**
  ```bash
  uv run pytest tests/integration/test_chaos_resilience.py
  ```

#### Real-stack smoke test

With Docker and the Gateway, Ingestion Worker, and Agent Worker running, verify HTTPS, upload/status tracking, PostgreSQL indexing, UUID session creation, WSS, per-message trace correlation, retrieval, and completion:

```bash
uv run python tests/smoke/real_stack_smoke.py
```

The script defaults to the local self-signed certificate (`VERIFY_TLS=false`) and the small public `octocat/Spoon-Knife` fixture. Set `VERIFY_TLS=true` when the localhost certificate is trusted. Override the GitHub fixture with `SMOKE_GITHUB_REPOSITORY` and `SMOKE_GITHUB_REF`; use `SMOKE_SKIP_GITHUB=true` to test only upload/chat transports. Strict successful indexing and chat responses are required by default. Set `SMOKE_ALLOW_PROVIDER_RATE_LIMIT=true` only when deliberately validating exhausted-provider retry and DLQ behavior.

### 14.2 Load Testing with Locust

A Locust load-testing script (`tests/load/locustfile.py`) simulates concurrent user traffic across health checks, paginated file listings, and chat history retrieval.

Start Locust:

```bash
uv run locust -f tests/load/locustfile.py --host https://localhost:18100
```

Open your browser to `http://localhost:8089` to configure user concurrency and start the test.

---

## 15. Troubleshooting

### 1. `asyncpg.exceptions.ProgramLimitExceededError: column cannot have more than 2000 dimensions for ivfflat index`
- **Cause**: Standard `vector` columns using IVFFlat or HNSW indices in `pgvector` are capped at 2,000 dimensions.
- **Fix**: Use `HALFVEC(2048)` and an HNSW index with `halfvec_cosine_ops` as defined in Alembic revision `002_update_vector_dimension_2048`. Run `alembic upgrade head`.

### 2. `asyncpg.exceptions.CharacterNotInRepertoireError: invalid byte sequence for encoding "UTF8": 0x00`
- **Cause**: Ingesting binary files (such as `.docx` or `.pdf`) directly as raw text introduces NULL bytes (`\x00`), which PostgreSQL string columns disallow.
- **Fix**: The `DocumentExtractor` automatically sanitizes output using `.replace("\x00", "")`. Ensure incoming files are routed through `DocumentExtractor.extract_text()`.

### 3. GitHub Webhook Delivery Returns 404: `No commit found for the ref refs/heads/main`
- **Cause**: The GitHub Contents API (`/repos/{owner}/{repo}/contents/{path}?ref=...`) does not accept the `refs/heads/` prefix in the `ref` query parameter.
- **Fix**: Ensure the ref string has the prefix removed (e.g., `ref.replace("refs/heads/", "")`) before calling the API.

### 4. `ModuleNotFoundError: No module named 'src'`
- **Cause**: Python's module resolution path does not include the project root.
- **Fix**: Ensure `pythonpath = ["."]` is configured in `pyproject.toml`, or run commands using `uv run`.

### 5. OpenRouter API Returns HTTP 429 (`Too Many Requests`)
- **Cause**: The free tier model (`nvidia/nemotron-3-embed-1b:free` or `google/gemma-4-26b-a4b`) exceeded its daily request allocation.
- **Fix**: The distributed circuit breaker will handle this gracefully by switching the session to `human_escalated`. To resume automated processing, add credits to your OpenRouter account or configure a paid model slug in `.env`.

### 6. WebSocket Returns 403 on Connection
- **Cause**: The client attempted to connect to the root path (`wss://localhost:18100/`) rather than the session endpoint.
- **Fix**: Connect using the full route path: `wss://localhost:18100/ws/v1/chat/<session_id>`.

---

## 16. Security Considerations

- **HMAC Webhook Verification**: The `/api/v1/webhooks/github` endpoint uses SHA-256 HMAC signature verification via the `X-Hub-Signature-256` header. Requests failing signature comparison are rejected with HTTP 403.
- **Secret Isolation**: Database credentials, MinIO access keys, and OpenRouter API tokens must be supplied via environment variables or secret vaults. They should never be committed to source control.
- **Traceability**: Every request is tagged with a UUIDv4 `trace_id` by the `TraceIDMiddleware`. This identifier is included in response headers (`X-Trace-ID`), logged across microservice boundaries, and returned in error envelopes to simplify debugging without exposing stack traces.
- **Stateless Perimeter**: The Gateway retains no in-memory conversational state, mitigating memory-exhaustion denial-of-service risks.
- **Input Sanitization**: Document content is sanitized to prevent injection attacks and stripped of invalid byte sequences prior to database insertion.

---

## 17. Limitations and Operational Considerations

- **External Provider Availability**: Conversational quality and response latency depend directly on the OpenRouter API. If the provider experiences degradation, the circuit breaker safely transitions users to a human queue, but automated RAG responses will be paused.
- **Embedding Model Alignment**: The database schema is configured for 2048-dimensional vectors. If you switch to an alternative embedding model with a different dimension count (such as a 1536-dimensional or 1024-dimensional model), you must create a new Alembic migration to adjust the `HALFVEC` column dimensions.
- **Ephemeral Event Bus**: Redis Streams persist task queues across worker restarts, but stream trim policies should be configured in high-volume production deployments to manage Redis memory usage.
- **Document Freshness**: GitOps ingestion relies on GitHub webhook deliveries. If webhooks are interrupted, out-of-sync documents will not be indexed until a subsequent commit is pushed or a manual upload is triggered.

---

## 18. Contributing

1. Create a feature branch using a descriptive name:
   ```bash
   git checkout -b feature/your-feature-name
   ```
2. Verify that your changes adhere to code style guidelines and pass all tests:
   ```bash
   uv run pytest
   ```
3. Format and lint your code using `ruff`:
   ```bash
   uv run ruff check .
   uv run ruff format .
   ```
4. Commit your changes using conventional commit messages:
   ```bash
   git commit -m "feat(scope): concise description of changes"
   ```
5. Push the branch to your fork and submit a pull request against `main`.

---

## 19. License

No explicit license file is currently present in this repository. Users and contributors should confirm licensing and redistribution terms with the project maintainers before distributing or deploying this software.
