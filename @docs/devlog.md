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
