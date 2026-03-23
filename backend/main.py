"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import json
import logging

import httpx
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings
from backend.db.connection import dispose_engines
from backend.agents.orchestrator import Orchestrator
from backend.middleware import RateLimitMiddleware, RequestLoggingMiddleware
from backend.models.schemas import (
    QueryRequest,
    QueryResponse,
    ErrorResponse,
    HealthResponse,
    QueryHistoryResponse,
    QueryHistoryItem,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

_orchestrator: Orchestrator | None = None


def get_orchestrator() -> Orchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = Orchestrator()
    return _orchestrator


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    settings = get_settings()
    logger.info(
        "Starting Ollama Reporter  |  DB=%s:%s/%s",
        settings.postgres_host,
        settings.postgres_port,
        settings.postgres_db,
    )
    logger.info(
        "SQL model=%s  |  Narrator=%s",
        settings.ollama_sql_model,
        settings.ollama_narrator_model,
    )
    yield
    orch = get_orchestrator()
    await orch.close()
    await dispose_engines()
    logger.info("Shutdown complete.")


app = FastAPI(
    title="Ollama Reporter",
    description="Agentic Text-to-SQL interface powered by local LLMs via Ollama.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

_settings = get_settings()

# Request logging (outermost - logs all requests)
app.add_middleware(RequestLoggingMiddleware)

# Rate limiting
app.add_middleware(
    RateLimitMiddleware,
    max_requests=_settings.rate_limit_max,
    window_seconds=_settings.rate_limit_window,
)

# CORS - configurable allowed origins
_origins = (
    ["*"]
    if _settings.cors_origins.strip() == "*"
    else [o.strip() for o in _settings.cors_origins.split(",") if o.strip()]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


#  Helpers ─


def _map_result(result) -> QueryResponse:
    return QueryResponse(
        question=result.question,
        generated_sql=result.generated_sql,
        raw_results=result.raw_results,
        row_count=result.row_count,
        summary=result.summary,
        duration_ms=result.duration_ms,
        timestamp=result.timestamp,
    )


#  Endpoints 


@app.post(
    "/query",
    response_model=QueryResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Pipeline error."},
        429: {"description": "Rate limit exceeded."},
    },
    tags=["Query"],
    summary="Run the NL→SQL pipeline",
)
async def query(request: QueryRequest):
    """Convert a natural language question into SQL, execute it, and summarise the results."""
    orch = get_orchestrator()
    result = await orch.query(request.question)
    if result.error:
        raise HTTPException(status_code=400, detail=result.error)
    return _map_result(result)


@app.get("/schema", tags=["Schema"], summary="Get database schema metadata")
async def schema():
    """Return table/column metadata for all tables in the public schema."""
    orch = get_orchestrator()
    return await orch.get_schema_info()


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Service health check",
)
async def health():
    """Check connectivity to Ollama and PostgreSQL."""
    settings = get_settings()
    ollama_ok = False
    db_ok = False
    models: list[str] = []

    # Check Ollama
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            if resp.status_code == 200:
                ollama_ok = True
                data = resp.json()
                models = [m["name"] for m in data.get("models", [])]
    except Exception:
        pass

    # Check DB
    try:
        from sqlalchemy import text
        from backend.db.connection import get_engine

        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        pass

    status = "healthy" if (ollama_ok and db_ok) else "degraded"
    return HealthResponse(
        status=status, ollama=ollama_ok, database=db_ok, models=models
    )


#  Stats & Admin 


@app.get("/stats", tags=["Admin"], summary="Runtime statistics")
async def stats():
    """Return cache and history size statistics."""
    orch = get_orchestrator()
    return {
        "cache_size": len(orch._cache),
        "cache_max": orch.CACHE_MAX_SIZE,
        "cache_ttl_seconds": orch.CACHE_TTL_SECONDS,
        "history_size": len(orch._history),
        "history_max": orch.MAX_HISTORY,
    }


@app.post("/cache/clear", tags=["Admin"], summary="Flush the query cache")
async def clear_cache():
    """Remove all entries from the in-memory LRU query cache."""
    orch = get_orchestrator()
    count = len(orch._cache)
    orch._cache.clear()
    logger.info("Cache cleared (%d entries removed)", count)
    return {"cleared": count}


#  Query History 


@app.get(
    "/history",
    response_model=QueryHistoryResponse,
    tags=["Admin"],
    summary="Recent query history",
)
async def history(limit: int = 50):
    """Return recent queries from in-memory history, newest first."""
    orch = get_orchestrator()
    items_raw = orch.get_history()  # returns list[PipelineResult] (newest first)
    items = [
        QueryHistoryItem(
            question=h.question,
            generated_sql=h.generated_sql,
            row_count=h.row_count,
            summary=h.summary,
            duration_ms=h.duration_ms,
            timestamp=h.timestamp,
        )
        for h in items_raw[:limit]
    ]
    return QueryHistoryResponse(total=len(items), items=items)


#  WebSocket Streaming


@app.websocket("/ws/query")
async def ws_query(websocket: WebSocket):
    """Stream pipeline events over WebSocket. Client sends {question}, server streams JSON events."""
    await websocket.accept()
    logger.info("WebSocket client connected")
    try:
        while True:
            # Wait for a question from the client
            raw = await websocket.receive_text()
            try:
                payload = json.loads(raw)
                question = payload.get("question", "").strip()
            except (json.JSONDecodeError, AttributeError):
                await websocket.send_text(
                    json.dumps({"event": "error", "message": "Invalid JSON payload"})
                )
                continue

            if not question or len(question) < 3:
                await websocket.send_text(
                    json.dumps(
                        {
                            "event": "error",
                            "message": "Question must be at least 3 characters",
                        }
                    )
                )
                continue

            # Stream pipeline events (query_stream yields JSON strings)
            orch = get_orchestrator()
            async for event_str in orch.query_stream(question):
                await websocket.send_text(event_str)

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.exception("WebSocket error: %s", e)
        try:
            await websocket.send_text(json.dumps({"event": "error", "message": str(e)}))
        except Exception:
            pass
