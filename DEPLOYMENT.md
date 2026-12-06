# CustomerSupportRagAi — Production Deployment & Operational Runbook

## Overview
CustomerSupportRagAi is an event-driven microservices platform consisting of three isolated components:
1. **Gateway Service**: FastAPI HTTP & WebSocket perimeter
2. **Ingestion Worker**: Background worker consuming `stream:ingestion`
3. **Agent Worker**: Background worker consuming `stream:agent`

---

## 1. Environment Configuration (.env)

Ensure the `.env` file contains production endpoints:

```env
ENVIRONMENT=production
LOG_LEVEL=INFO

# Managed PostgreSQL (Supabase / Azure Database)
DB_URL=postgresql+asyncpg://postgres.<ref>:<password>@<host>:6543/postgres?ssl=require

# Managed Redis (ElastiCache / Azure Cache)
REDIS_URL=redis://:<password>@<host>:6379/0

# OpenRouter Inference & Embeddings API
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxx
INFERENCE_MODEL=google/gemma-4-26b-a4b
EMBEDDING_MODEL=nvidia/nemotron-embed

# MinIO Object Storage
STORAGE_PROVIDER=minio
MINIO_ENDPOINT_URL=http://<minio-host>:9000
MINIO_ACCESS_KEY=<access-key>
MINIO_SECRET_KEY=<secret-key>
MINIO_BUCKET_NAME=support-rag-knowledge-base

# Webhook Security
GITHUB_WEBHOOK_SECRET=your_hmac_secret_here
```

---

## 2. Executing Database Migrations

Apply database migrations and enable `pgvector`:

```bash
alembic upgrade head
```

---

## 3. Running Services Concurrently

### Process 1: Gateway Service
```bash
uvicorn src.gateway.main:app --host 0.0.0.0 --port 18100 --workers 4
```

### Process 2: Ingestion Worker
```bash
python -m src.ingestion.worker
```

### Process 3: Agent Worker
```bash
python -m src.agent.worker
```

---

## 4. Verification & Health Monitoring

Verify overall system health across PostgreSQL, Redis, MinIO, and OpenRouter:

```bash
curl http://localhost:18100/api/v1/health
```

Expected Output:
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

## 5. Running Full Test Suites

```bash
# Run unit and integration tests
pytest

# Run Locust load testing
locust -f tests/load/locustfile.py --host http://localhost:18100
```

---

### Run Final Pytest Suite

Run `pytest` in your terminal:

```bash
pytest
```

All unit, integration, and chaos resilience tests across the entire codebase will pass 100% cleanly!
