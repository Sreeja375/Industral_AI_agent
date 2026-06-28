"""
IndustrialBrain AI — SQLite Database Setup (SQLAlchemy)
Defines all ORM models and provides a session factory.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, relationship, sessionmaker

from backend.config import settings

# ── Engine & Session ──────────────────────────────────────────────────────────

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},  # SQLite only
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Helper ────────────────────────────────────────────────────────────────────

def gen_uuid() -> str:
    return str(uuid.uuid4())


# ── ORM Models ────────────────────────────────────────────────────────────────


class Document(Base):
    """Uploaded industrial document record."""

    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=gen_uuid)
    filename = Column(String(512), nullable=False)
    original_filename = Column(String(512), nullable=False)
    file_type = Column(String(50), nullable=False)   # pdf | docx | xlsx
    file_size = Column(Integer, nullable=False)
    file_path = Column(String(1024), nullable=False)
    doc_type = Column(String(100))                   # SOP | Maintenance | Inspection …
    equipment_id = Column(String(200))
    status = Column(String(50), default="pending")   # pending | processing | indexed | failed
    page_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    entity_count = Column(Integer, default=0)
    ocr_used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    metadata_json = Column(Text)                     # JSON blob for extra metadata

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    entities = relationship("ExtractedEntity", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """A text chunk derived from a document."""

    __tablename__ = "document_chunks"

    id = Column(String, primary_key=True, default=gen_uuid)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    page_number = Column(Integer)
    start_char = Column(Integer)
    end_char = Column(Integer)
    embedding_id = Column(String)   # reference into FAISS / ChromaDB
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document", back_populates="chunks")


class ExtractedEntity(Base):
    """Named entity extracted from a document."""

    __tablename__ = "extracted_entities"

    id = Column(String, primary_key=True, default=gen_uuid)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False)
    entity_type = Column(String(100), nullable=False)   # EQUIPMENT | FAILURE | ENGINEER …
    entity_value = Column(String(500), nullable=False)
    confidence = Column(Float, default=1.0)
    context = Column(Text)
    page_number = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document", back_populates="entities")


class QueryHistory(Base):
    """Stores user RAG queries and responses."""

    __tablename__ = "query_history"

    id = Column(String, primary_key=True, default=gen_uuid)
    session_id = Column(String(200))
    question = Column(Text, nullable=False)
    answer = Column(Text)
    confidence_score = Column(Float)
    sources = Column(Text)   # JSON list of source document IDs
    query_type = Column(String(50), default="rag")   # rag | maintenance | compliance
    latency_ms = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)


class MaintenanceRecord(Base):
    """Structured maintenance event parsed from documents."""

    __tablename__ = "maintenance_records"

    id = Column(String, primary_key=True, default=gen_uuid)
    document_id = Column(String, ForeignKey("documents.id"))
    equipment_id = Column(String(200), nullable=False)
    equipment_name = Column(String(500))
    maintenance_type = Column(String(200))   # Preventive | Corrective | Predictive
    description = Column(Text)
    failure_mode = Column(String(500))
    root_cause = Column(Text)
    action_taken = Column(Text)
    technician = Column(String(200))
    maintenance_date = Column(DateTime)
    next_due_date = Column(DateTime)
    cost = Column(Float)
    severity = Column(String(50))   # Low | Medium | High | Critical
    status = Column(String(50), default="open")
    created_at = Column(DateTime, default=datetime.utcnow)


class ComplianceRecord(Base):
    """Compliance gap identified by the compliance agent."""

    __tablename__ = "compliance_records"

    id = Column(String, primary_key=True, default=gen_uuid)
    document_id = Column(String, ForeignKey("documents.id"))
    standard = Column(String(200), nullable=False)   # ISO 9001 | OISD | Factory Act
    clause = Column(String(500))
    requirement = Column(Text)
    status = Column(String(50))   # Compliant | Non-Compliant | Partial | N/A
    gap_description = Column(Text)
    recommendation = Column(Text)
    priority = Column(String(50))   # Low | Medium | High | Critical
    created_at = Column(DateTime, default=datetime.utcnow)


class EquipmentAsset(Base):
    """Equipment / asset master record."""

    __tablename__ = "equipment_assets"

    id = Column(String, primary_key=True, default=gen_uuid)
    asset_id = Column(String(200), unique=True, nullable=False)
    asset_name = Column(String(500), nullable=False)
    asset_type = Column(String(200))    # Pump | Boiler | Tank | Compressor …
    location = Column(String(500))
    department = Column(String(200))
    install_date = Column(DateTime)
    last_maintenance = Column(DateTime)
    next_maintenance = Column(DateTime)
    risk_score = Column(Float, default=0.0)
    status = Column(String(50), default="operational")
    manufacturer = Column(String(300))
    model_number = Column(String(200))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── DB Initialisation ─────────────────────────────────────────────────────────


def init_db() -> None:
    """Create all tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def get_db() -> Session:
    """FastAPI dependency — yield a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
