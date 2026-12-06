import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.core.config import settings
from src.core.schemas.envelope import ErrorDetail, ErrorEnvelope
from src.gateway.middlewares.trace_id import TraceIDMiddleware
from src.gateway.routers import chat, files, github, health, webhooks

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("gateway")

app = FastAPI(
    title="Customer Support RAG AI - Gateway Service",
    version="1.0.0",
    description="Stateless perimeter gateway for REST endpoints, webhooks, and real-time WebSockets.",
)

# Cross-Origin Resource Sharing (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom Trace ID Middleware
app.add_middleware(TraceIDMiddleware)

# Include Service Routers
app.include_router(health.router)
app.include_router(webhooks.router)
app.include_router(files.router)
app.include_router(chat.router)
app.include_router(github.router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler converting unhandled exceptions into ErrorEnvelope."""
    trace_id = getattr(request.state, "trace_id", "unknown")
    logger.error(f"Unhandled Exception [Trace ID: {trace_id}]: {exc}", exc_info=True)

    error_payload = ErrorEnvelope(
        error=ErrorDetail(
            code="INTERNAL_SERVER_ERROR",
            message=f"Unable to process request. Reference ID: [{trace_id}]",
            trace_id=trace_id,
        )
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_payload.model_dump(mode="json"),
    )
