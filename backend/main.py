"""
IndustrialBrain AI — FastAPI Application Entry Point
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from backend.config import settings
from backend.database import init_db
from backend.utils.logger import setup_logging

# Import all route modules
from backend.api.routes import (
    analytics,
    compliance,
    documents,
    knowledge_graph,
    maintenance,
    rag,
)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown logic."""
    # Startup
    setup_logging()
    logger.info("🚀 IndustrialBrain AI starting up …")

    # Create data directories
    for d in ["data/uploads", "data/logs", "data/faiss_index", "data/chroma_db"]:
        Path(d).mkdir(parents=True, exist_ok=True)

    # Initialise SQLite
    init_db()
    logger.info("✅ SQLite database initialised")

    yield

    # Shutdown
    logger.info("🛑 IndustrialBrain AI shutting down …")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.PROJECT_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request Timing Middleware ─────────────────────────────────────────────────

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed = round((time.time() - start) * 1000)
    response.headers["X-Process-Time-Ms"] = str(elapsed)
    return response


# ── Global Exception Handler ──────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)},
    )


# ── Health Check ──────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health_check():
    return {
        "status": "healthy",
        "app": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION,
    }


@app.get("/", tags=["System"])
async def root():
    return {
        "message": "Welcome to IndustrialBrain AI API",
        "docs": "/docs",
        "version": settings.PROJECT_VERSION,
    }


# ── Routers ───────────────────────────────────────────────────────────────────

app.include_router(documents.router, prefix="/api/v1/documents", tags=["Documents"])
app.include_router(knowledge_graph.router, prefix="/api/v1/graph", tags=["Knowledge Graph"])
app.include_router(rag.router, prefix="/api/v1/rag", tags=["RAG Assistant"])
app.include_router(maintenance.router, prefix="/api/v1/maintenance", tags=["Maintenance"])
app.include_router(compliance.router, prefix="/api/v1/compliance", tags=["Compliance"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.API_RELOAD,
        log_level=settings.LOG_LEVEL.lower(),
    )
