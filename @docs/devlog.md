# Developer Log & Content Pipeline

<!--
  ENTRY TEMPLATE (copy per completed task, append below, never remove this header):

## [Date] - [Feature / Bug Fix Headline]

### [ Raw Dev Note ]
- Detailed engineering log of what was built or refactored.
- Key technical decisions, trade-offs, and failure points.

### Content Generation Pipeline:
├──> X / Threads: Short technical takeaway, code snippet screenshot, or "hot take" on a tool/pattern.
├──> LinkedIn: Problem ➔ Solution breakdown (focusing on engineering trade-offs and lessons learned).
├──> TikTok / Instagram Reels: 15-30s screen recording of your terminal/code with voiceover explaining the bug or feature.
└──> Medium: Expand 3-4 related notes from the week into a deep-dive technical article or architecture breakdown.
-->

## 2026-12-05 - Extended File Ingestion and Runtime Recovery

### [ Raw Dev Note ]
- Expanded document extraction from 9 to 19 supported extensions: XML, YAML/YML, JSONL, EML, MSG, MBOX, SQL, XLS, and PPTX joined the existing formats; ZIP remains intentionally unsupported.
- Added `pyyaml`, `extract-msg`, `xlrd`, and `python-pptx`, centralized NULL-byte sanitization, binary-parser cleanup, and focused fixtures for every added extension.
- Moved local services to conflict-free host ports, synchronized Compose/config/scripts/Postman, and brought PostgreSQL, Redis, and MinIO online.
- Diagnosed a status-only WebSocket hang to an OpenRouter embedding model retired with HTTP 410. Replaced it with `nvidia/nemotron-3.5-embed-1b:free`, verified 2048-dimensional output, and added explicit dimension validation.
- Added WebSocket malformed-input handling, deterministic PubSub cleanup, and terminal agent error events so clients no longer wait indefinitely after worker failures.
- Verified a real XLSX upload produced two indexed vector chunks and correctly answered grounded compatibility questions over live WSS. Final approved gate: 30 tests passing plus Ruff/Black and live-stack validation.

### Content Generation Pipeline:
├──> X / Threads: A WebSocket stuck on “Searching…” was not a socket bug—the embedding model had been retired. Trace the full async pipeline before blaming the edge connection.
├──> LinkedIn: Problem ➔ queued uploads returned 201 while downstream embeddings failed; solution ➔ inspect each event boundary, validate vector dimensions, publish terminal errors, and test the real cross-process path.
├──> TikTok / Instagram Reels: Show XLSX upload → two OpenRouter embedding 200s → PostgreSQL chunks → grounded WSS answer, then contrast it with the original HTTP 410 log.
└──> Medium: Deep dive on debugging event-driven RAG systems: accepted versus indexed semantics, Redis Streams/PubSub boundaries, retired model failures, and full-path WebSocket regression testing.

## 2026-12-06 - Reliability Hardening Before Gateway Expansion

### [ Raw Dev Note ]
- Added bounded retry attempts and `XAUTOCLAIM` recovery to ingestion and agent Redis Stream workers, with exhausted events retained in dedicated dead-letter streams and structured error metadata.
- Added durable ingestion task states (`Queued`, `Embedding`, `Indexed`, and `Failed`) exposed through a status endpoint, plus idempotent chat writes for safe message retries.
- Introduced server-created UUID chat sessions and unique trace UUIDs per prompt, persisted across user and assistant messages and propagated through WebSocket status, response, escalation, and failure events.
- Added configurable retrieval similarity filtering and expanded unit, integration, migration, Postman, and real-stack smoke coverage.
- Kept Task 1.2 unstarted until this reliability package was reviewed and approved.

### Content Generation Pipeline:
├──> X / Threads: Redis consumer groups are not reliable by default if abandoned pending messages are never reclaimed—pair bounded retries with `XAUTOCLAIM` and a DLQ.
├──> LinkedIn: Problem ➔ accepted events could become invisible after worker failure; solution ➔ durable states, reclaimable deliveries, idempotency keys, and terminal error events.
├──> TikTok / Instagram Reels: Show an abandoned Redis event being reclaimed, retried, and either completed or archived with its error metadata.
└──> Medium: Reliability patterns for event-driven RAG: delivery recovery, bounded retries, status models, trace correlation, idempotency, and real-stack verification.

## 2026-12-06 - Bulk GitHub Sync and REST/SSE Chat Completion

### [ Raw Dev Note ]
- Added `POST /api/v1/github/sync` using GitHub's recursive Git Trees API, the shared 19-format allowlist, optional token authentication, one durable task per supported blob, and compensation that marks unpublished tasks failed if Redis becomes unavailable during batch dispatch.
- Added `github_sync` ingestion worker handling through GitHub's raw Contents API, preserving the existing extraction, chunking, embedding, idempotent replacement, retry, status, and DLQ mechanisms.
- Added `POST /api/v1/chat/completions` with ordinary JSON and SSE modes over the existing `stream:agent` and per-session response channels, including automatic UUID sessions, strict per-prompt trace filtering, configurable timeout errors, and deterministic PubSub cleanup.
- Expanded unit and real-stack smoke coverage. The authenticated live test recursively discovered and indexed `README.md` plus four multilingual PDFs from `jonasclaes/test-data`, all with zero retries, then returned grounded 14-day policy answers over HTTPS JSON, SSE, and WSS.
- Final validation passed the complete automated suite, targeted lint/format checks, OpenAPI generation, Postman/Compose parsing, secret scanning, Redis pending-message checks, and live GitHub/OpenRouter integration.

### Content Generation Pipeline:
├──> X / Threads: A REST/SSE endpoint can reuse a Redis-backed WebSocket agent pipeline—subscribe before publishing, correlate every event by trace ID, and always close PubSub resources.
├──> LinkedIn: Problem ➔ repository onboarding required a push event; solution ➔ recursive Git tree discovery, durable per-file tasks, authenticated raw downloads, and the same reliable ingestion stream.
├──> TikTok / Instagram Reels: Show one GitHub sync discovering five files, four multilingual PDFs reaching Indexed, then the same grounded answer arriving over JSON, SSE, and WSS.
└──> Medium: Designing transport-independent RAG gateways: durable bulk ingestion, partial-publish compensation, Redis correlation, SSE lifecycle management, and real-stack validation.

## 2026-12-06 - Mature Frontend Foundation and Responsive Operations Shell

### [ Raw Dev Note ]
- Created the frontend entirely under `frontend/` with React, strict TypeScript, Vite, and Bun; configured Tailwind CSS v4 using its native Vite integration and initialized Shadcn/UI with all required primitives.
- Replaced the generated demo with a mobile-responsive operations console, accessible desktop/mobile navigation, product-area route boundaries, a live platform-health dashboard, Lucide icons, and self-hosted Manrope/DM Sans fonts from the Google Fonts catalog.
- Added typed and validated browser configuration, API envelope contracts, a reusable timeout/error-aware HTTP client, Gateway service modules, TanStack Query providers/hooks, and degraded-health response support.
- Established Vitest/Testing Library, Oxlint, Prettier with Tailwind class ordering, strict production type-checking, and documented local commands and architecture boundaries for Tasks 2.2–2.4.

### Content Generation Pipeline:
├──> X / Threads: A frontend foundation is more than a Vite scaffold—define typed API boundaries, server-state ownership, route modules, accessibility, and quality gates before feature velocity creates coupling.
├──> LinkedIn: Problem ➔ starter templates become difficult to evolve; solution ➔ feature boundaries, validated configuration, reusable clients/hooks, responsive primitives, and explicit test/build contracts from day one.
├──> TikTok / Instagram Reels: Show the generated starter transforming into a responsive support operations shell, then run the build, test, lint, and format gates.
└──> Medium: Building a maintainable React foundation for an event-driven RAG platform with Tailwind v4, Shadcn/UI, TanStack Query, typed API contracts, and mobile-first layout architecture.

## 2026-12-06 - Streaming Customer Support Chat Widget

### [ Raw Dev Note ]
- Replaced the conversations placeholder with a reusable responsive chat panel and floating customer launcher, including mobile full-screen behavior, connection feedback, multiline composition, persistent UUID sessions, history restoration, and bounded WebSocket reconnection.
- Added Zod-validated socket event contracts, trace-aware reducer state, safe GitHub-flavored Markdown, syntax-highlighted code blocks with copy controls, controlled auto-scroll, escalation banners, and a feature error boundary.
- Added a recent-conversation API and workspace selector backed by PostgreSQL; moved the floating launcher to non-conversation routes and deferred session creation until a customer actually opens it.
- Diagnosed failed chat replies as OpenRouter's exhausted free daily quota. Rate-limit failures now skip futile retries and immediately return a specific `AI_PROVIDER_RATE_LIMITED` event with actionable reset/credit guidance.
- Upgraded OpenRouter inference from one complete response event to genuine SSE chunk consumption. The worker now publishes ordered `message_delta` events and a terminal `message_completed` event while persisting the reconstructed assistant response once.
- Added frontend storage/schema/reducer/URL tests and backend streaming parser/protocol tests. The full backend suite passes 45 tests, the frontend passes 11 tests, and live WSS produced 23 content chunks followed by completion.

### Content Generation Pipeline:
├──> X / Threads: A field named `message_delta` does not make a system streaming—verify that the provider, worker, broker, gateway, and UI all preserve real chunks end to end.
├──> LinkedIn: Problem ➔ the UI required token streaming but the worker published one full answer; solution ➔ stream OpenRouter SSE, rebuild tool calls, correlate chunks by trace ID, persist once, and terminate explicitly.
├──> TikTok / Instagram Reels: Show one prompt producing 23 live WebSocket deltas, then refresh the browser and restore the same conversation from PostgreSQL.
└──> Medium: End-to-end streaming architecture for RAG chat: provider SSE parsing, Redis PubSub fan-out, explicit completion events, resilient React state, and accessible rendering.
