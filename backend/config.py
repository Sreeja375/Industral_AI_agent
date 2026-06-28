"""
IndustrialBrain AI — Configuration Management
Centralised settings loaded from environment variables / .env file.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Project ──────────────────────────────────────────────────────
    PROJECT_NAME: str = "IndustrialBrain AI"
    PROJECT_VERSION: str = "1.0.0"
    PROJECT_DESCRIPTION: str = (
        "AI-powered Industrial Knowledge Intelligence Platform"
    )
    BASE_DIR: Path = Path(__file__).resolve().parent.parent

    # ── Google Gemini ─────────────────────────────────────────────────
    GOOGLE_API_KEY: str = Field(default="", env="GOOGLE_API_KEY")
    GEMINI_MODEL: str = Field(default="gemini-1.5-pro", env="GEMINI_MODEL")
    GEMINI_EMBEDDING_MODEL: str = Field(
        default="models/embedding-001", env="GEMINI_EMBEDDING_MODEL"
    )

    # ── Neo4j ─────────────────────────────────────────────────────────
    NEO4J_URI: str = Field(default="bolt://localhost:7687", env="NEO4J_URI")
    NEO4J_USER: str = Field(default="neo4j", env="NEO4J_USER")
    NEO4J_PASSWORD: str = Field(
        default="industrialbrain123", env="NEO4J_PASSWORD"
    )

    # ── SQLite ────────────────────────────────────────────────────────
    DATABASE_URL: str = Field(
        default="sqlite:///./data/industrialbrain.db", env="DATABASE_URL"
    )

    # ── Vector Store ──────────────────────────────────────────────────
    VECTOR_STORE_TYPE: str = Field(default="faiss", env="VECTOR_STORE_TYPE")
    FAISS_INDEX_PATH: str = Field(
        default="./data/faiss_index", env="FAISS_INDEX_PATH"
    )
    CHROMA_PERSIST_DIR: str = Field(
        default="./data/chroma_db", env="CHROMA_PERSIST_DIR"
    )
    EMBEDDING_MODEL: str = Field(
        default="all-MiniLM-L6-v2", env="EMBEDDING_MODEL"
    )

    # ── Document Storage ──────────────────────────────────────────────
    UPLOAD_DIR: str = Field(default="./data/uploads", env="UPLOAD_DIR")
    MAX_FILE_SIZE_MB: int = Field(default=50, env="MAX_FILE_SIZE_MB")

    # ── Chunking ──────────────────────────────────────────────────────
    CHUNK_SIZE: int = Field(default=512, env="CHUNK_SIZE")
    CHUNK_OVERLAP: int = Field(default=64, env="CHUNK_OVERLAP")

    # ── RAG ───────────────────────────────────────────────────────────
    RAG_TOP_K: int = Field(default=5, env="RAG_TOP_K")
    RAG_CONFIDENCE_THRESHOLD: float = Field(
        default=0.3, env="RAG_CONFIDENCE_THRESHOLD"
    )

    # ── FastAPI ───────────────────────────────────────────────────────
    API_HOST: str = Field(default="0.0.0.0", env="API_HOST")
    API_PORT: int = Field(default=8000, env="API_PORT")
    API_RELOAD: bool = Field(default=True, env="API_RELOAD")
    SECRET_KEY: str = Field(
        default="industrialbrain-secret-key", env="SECRET_KEY"
    )

    # ── Streamlit ─────────────────────────────────────────────────────
    STREAMLIT_PORT: int = Field(default=8501, env="STREAMLIT_PORT")
    API_BASE_URL: str = Field(
        default="http://localhost:8000", env="API_BASE_URL"
    )

    # ── Logging ───────────────────────────────────────────────────────
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_FILE: str = Field(default="./data/logs/app.log", env="LOG_FILE")

    # ── Tesseract ─────────────────────────────────────────────────────
    TESSERACT_CMD: str = Field(default="tesseract", env="TESSERACT_CMD")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"

    # ── Derived helpers ───────────────────────────────────────────────
    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def faiss_index_path(self) -> Path:
        p = Path(self.FAISS_INDEX_PATH)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def chroma_persist_path(self) -> Path:
        p = Path(self.CHROMA_PERSIST_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def log_path(self) -> Path:
        p = Path(self.LOG_FILE).parent
        p.mkdir(parents=True, exist_ok=True)
        return Path(self.LOG_FILE)

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


# Singleton used across the app
settings = get_settings()
