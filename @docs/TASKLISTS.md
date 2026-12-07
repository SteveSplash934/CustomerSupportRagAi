### Phase 1: Ingestion Engine & Backend API Extensions

#### 1.1 Extended File Extraction Support (11 Additional Formats)
Expand `src/ingestion/parser/extractors.py` and `IngestionWorker` to support 11 new document formats (bringing the system total to 20 supported formats):

- [x] **`.xml` (Extensible Markup Language)**:
  - Parse tag trees, attributes, and text nodes using built-in `xml.etree.ElementTree`.
  - Format into clean, indented Markdown while stripping XML namespace boilerplate.
- [x] **`.yaml` / `.yml` (YAML Ain't Markup Language)**:
  - Add `pyyaml` dependency.
  - Parse and flatten nested key-value mappings into hierarchical Markdown lists.
- [x] **`.jsonl` (JSON Lines)**:
  - Parse line-delimited JSON objects into formatted records using built-in `json`.
- [x] **`.eml` (Electronic Mail Format)**:
  - Extract email headers (`Subject`, `From`, `To`, `Date`) and text/HTML payload bodies using built-in `email` package.
- [x] **`.msg` (Outlook Mail Message)**:
  - Add `extract-msg` dependency.
  - Extract email headers, body text, and embedded metadata.
- [x] **`.mbox` (Mailbox Storage)**:
  - Iterate and parse stored mailbox messages into chronological conversation blocks using built-in `mailbox`.
- [x] **`.sql` (Structured Query Language)**:
  - Parse table definitions, DDL/DML comments, and schemas into Markdown code blocks with inline semantic descriptions.
- [x] **`.xls` (Legacy Microsoft Excel)**:
  - Add `xlrd` dependency.
  - Extract legacy binary spreadsheet sheets into Markdown tables.
- [x] **`.pptx` (Microsoft PowerPoint)**:
  - Add `python-pptx` dependency.
  - Extract text slide-by-slide, preserving slide titles (`## Slide N: Title`) and bullet structures.
- [x] **Parser Sanitization & Unit Testing**:
  - Enforce UTF-8 NULL-byte (`\x00`) stripping across all new parsers prior to database persistence.
  - Implement unit test suites and sample file fixtures in `tests/unit/test_document_extractors.py` for all 11 formats.

#### 1.2 Core Gateway Enhancements
- [x] **Bulk Repository Synchronization (`POST /api/v1/github/sync`)**:
  - Implement a recursive repository crawler using the GitHub Git Trees API (`/git/trees/{branch}?recursive=1`).
  - Batch-queue discovered documentation files into `stream:ingestion` for initial repository onboarding without requiring a `git push`.
- [x] **HTTP REST Chat Completion Endpoint (`POST /api/v1/chat/completions`)**:
  - Implement a standard REST fallback endpoint supporting Server-Sent Events (SSE) streaming alongside the WebSocket interface.

---

### Phase 2: Frontend Ecosystem (Client Widget & Admin UI)

**Stack**: **ReactJS + Vite + Bun + Tailwind CSS + ShadcnUI**

#### 2.1 Project Setup & Foundation
- [x] Initialize frontend application in `frontend/` using `bun create vite` with React and strict TypeScript.
- [x] Configure Tailwind CSS v4 through the official Vite plugin and initialize the `@shadcn/ui` component library.
- [x] Install core ShadcnUI primitives: `Button`, `Dialog`, `ScrollArea`, `Badge`, `Table`, `Tabs`, `Input`, `Card`, `DropdownMenu`, `Sheet`.
- Established typed environment/API boundaries, TanStack Query hooks, responsive routing/layout, Google Fonts, Lucide icons, tests, linting, formatting, and production builds.

#### 2.2 Customer-Facing Web Chat Widget
- [x] Embeddable, responsive WebSocket chat window connecting to `/ws/v1/chat/{session_id}`.
- [x] Real-time token streaming with Markdown rendering, code block syntax highlighting, and auto-scrolling.
- [x] Connection state management: automatic reconnection, session cache restoration, and animated typing indicators.
- [x] System action banners to visually distinguish AI responses from live human escalation events.

#### 2.3 Admin Knowledge Base & Document Manager
- [ ] Drag-and-drop multi-file upload dropzone mapped to `POST /api/v1/files/upload` with live processing badges (`Queued`, `Embedding`, `Indexed`, `Failed`).
- [ ] Searchable, paginated data table to inspect and delete indexed vector chunks using `GET /api/v1/files/list`.
- [ ] GitOps repository manager displaying active webhook delivery logs and a manual "Sync Repository" trigger.

#### 2.4 Live Support Agent Escalation Queue
- [ ] Agent dashboard listing active sessions in `human_escalated` status.
- [ ] Live takeover interface allowing human operators to intercept sessions and communicate directly over the active client socket.

---

### Phase 3: Documentation & System Alignment (`README.md`)

- [ ] Update `README.md` to document all 20 supported file formats, updated port mappings (`5433`, `6380`, `9010`), and the `HALFVEC(2048)` HNSW database schema.
- [ ] Document the multi-process Redis PubSub streaming architecture and GitOps HMAC webhook configuration.
- [ ] Document Docker Compose service orchestration, environment variables, frontend setup via Bun, and test execution procedures.

---

### Phase 4: Advanced Retrieval Optimization & Enterprise Compliance

#### 4.1 Retrieval Augmentation
- [ ] **Hybrid Search (BM25 + pgvector)**:
  - Combine PostgreSQL full-text search (`tsvector` / `tsquery`) with `pgvector` dense vector search using Reciprocal Rank Fusion (RRF) to improve exact-keyword and acronym retrieval.
- [ ] **Cross-Encoder Context Re-Ranking**:
  - Integrate a lightweight re-ranking step (e.g., Cohere Rerank or BAAI/bge-reranker) to score the top-10 retrieved chunks before prompt assembly.
- [ ] **Autonomous Agentic Tools (Account Actions)**:
  - Implement multi-agent tool execution for verified support operations (e.g., ticket creation via Zendesk/Jira, subscription status verification, and password reset dispatches).

#### 4.2 Data Privacy & Compliance
- [ ] **PII Redaction Pipeline (GDPR)**:
  - Implement automated regex/NER sanitization in `DocumentExtractor` to detect and redact sensitive personal identifiers (emails, credit cards, SSNs, phone numbers) before vector embedding and database persistence.

---

### Phase 5: Enterprise Observability & Multi-Channel Integrations

#### 5.1 Telemetry & Monitoring
- [ ] **Prometheus Metrics Exporter**:
  - Track p99 vector search latency, Redis stream queue backlog depth, and Circuit Breaker state transitions (`CLOSED`, `OPEN`, `HALF_OPEN`).
- [ ] **Distributed Tracing (OpenTelemetry)**:
  - Correlate `trace_id` headers across the FastAPI perimeter, Redis Streams, PostgreSQL transactions, and background workers.

#### 5.2 Multi-Channel Gateway Adapters
- [ ] **Slack Bot Adapter**:
  - Gateway listener subscribing to the Slack Events API and dispatching queries to `stream:agent`.
- [ ] **Microsoft Teams Bot Integration**:
  - Azure Bot Framework adapter for internal enterprise IT and customer service communication.
- [ ] **WhatsApp & SMS Gateway**:
  - Twilio / Meta WhatsApp Business webhook adapter for asynchronous customer support messaging.


Cross-cutting requirements:
- Enforce UTF-8 \x00 NULL-byte stripping across all new parsers before DB persistence (the existing extract_text() blanket .replace("\x00", "") must keep covering every new branch).
- Full unit-test + sample-fixture coverage for all 11 formats in tests/unit/test_document_extractors.py.
- Add 4 dependencies to pyproject.toml.
- Post-approval: sync README.md (currently untracked in git), update the three tracking files, mark TASKLISTS.md 1.1 complete, provide conventional commit block.
Key risk noted: .zip recursion needs a depth/entry guard to prevent zip-bomb & infinite recursion; .xls/.pptx/.msg are third-party binary parsers that need graceful failure (the extractor's try/except → return "" contract already exists — new code must not bypass it).
- remove zip file support for now.

### Phase 6: LLM Evaluation & Anti-Sycophancy Harness

#### 6.1 Golden Evaluation Dataset & Rubrics
- [ ] **Curated Ground-Truth Dataset (`evals/datasets/`)**:
  - Build structured test suites covering context faithfulness, multi-turn memory recall, out-of-scope abstention, and adversarial false-premise scenarios.
- [ ] **Anti-Sycophancy & Behavioral Grading Rubrics**:
  - Define LLM-as-a-judge rubrics enforcing candid, evidence-grounded pushback when user queries assert false policies or unverified assumptions instead of agreeable hallucinations.
- [ ] **OWASP LLM Security & Isolation Suites**:
  - Implement adversarial prompt-injection, system-prompt extraction, and cross-tenant context leakage test cases.

#### 6.2 Automated Regression & CI Quality Gates
- [ ] **Deterministic & Rubric Assertion Engine**:
  - Enforce pass/fail thresholds across faithfulness, anti-sycophancy (`threshold >= 0.85`), latency, and zero-leakage assertions prior to prompt or retrieval changes.
- [ ] **GitHub Actions Evaluation Pipeline (`.github/workflows/llm-eval.yml`)**:
  - Trigger automated evaluation runs on pull requests modifying prompts, chunking logic, retrieval weights, or model configurations, blocking merges on regression.

---

### Phase 7: Promptfoo & LangSmith Observability & Evaluation Integrations

#### 7.1 Promptfoo Local & CI Evaluation Harness
- [ ] **Promptfoo Configuration & Python Provider (`evals/promptfooconfig.yaml`)**:
  - Wire a custom Python provider bridge invoking the RAG retrieval and generation pipeline directly without bypassing production guardrails.
- [ ] **Red-Teaming & Model Matrix Benchmarking**:
  - Configure Promptfoo red-team plugins and multi-model comparison matrices to benchmark prompt revisions and embedding strategies side-by-side.

#### 7.2 LangSmith Runtime Tracing & Cost Telemetry
- [ ] **End-to-End Trace Instrumentation (`langsmith`)**:
  - Instrument retrieval (`pgvector` / hybrid search), re-ranking, and LLM generation spans with `@traceable` decorators and run metadata (`session_id`, `tenant_id`, `prompt_version`).
- [ ] **Token Usage, Latency & Cost Monitoring**:
  - Configure `LANGSMITH_TRACING` and project dashboards to track per-request token consumption, p95/p99 generation latency, and per-tenant AI spend.
- [ ] **Human-in-the-Loop Feedback & Dataset Sync**:
  - Expose an API feedback hook (`POST /api/v1/chat/feedback`) logging user/operator ratings to LangSmith runs and exporting flagged failures into regression datasets.



what is Letta memgpt
Promptfoo vs LangSmith
