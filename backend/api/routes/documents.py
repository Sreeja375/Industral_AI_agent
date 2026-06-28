"""
IndustrialBrain AI — Document Upload & Management Routes
Handles file upload, processing pipeline, and document CRUD.
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from loguru import logger
from sqlalchemy.orm import Session

from backend.config import settings
from backend.core.chunker import SmartChunker
from backend.core.document_processor import DocumentProcessor
from backend.core.vector_store import get_vector_store
from backend.database import Document, DocumentChunk, ExtractedEntity, EquipmentAsset, get_db
from backend.knowledge_graph.relationship_builder import RelationshipBuilder
from backend.models import DocumentListResponse, DocumentResponse
from backend.utils.helpers import get_file_extension, human_readable_size

router = APIRouter()

# Module-level singletons
_doc_processor = DocumentProcessor()
_chunker = SmartChunker()
_relationship_builder = RelationshipBuilder()


# ── Upload ─────────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    doc_type: str = Form(default="General"),
    equipment_id: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    """
    Upload an industrial document (PDF, DOCX, Excel).
    Processing (OCR, chunking, entity extraction, vector indexing) runs in background.
    """
    ext = get_file_extension(file.filename or "unknown.bin")
    supported = {"pdf", "docx", "doc", "xlsx", "xls", "csv", "txt"}
    if ext not in supported:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported: {supported}",
        )

    # Save file to disk
    doc_id = str(uuid.uuid4())
    filename = f"{doc_id}.{ext}"
    file_path = settings.upload_path / filename

    content = await file.read()
    file_size = len(content)

    if file_size > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {settings.MAX_FILE_SIZE_MB}MB",
        )

    with open(file_path, "wb") as f:
        f.write(content)

    # Create DB record
    doc = Document(
        id=doc_id,
        filename=filename,
        original_filename=file.filename or filename,
        file_type=ext,
        file_size=file_size,
        file_path=str(file_path),
        doc_type=doc_type,
        equipment_id=equipment_id,
        status="pending",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Schedule background processing
    background_tasks.add_task(_process_document_pipeline, doc_id, str(file_path))

    logger.info(f"Document uploaded: {file.filename} ({human_readable_size(file_size)}) → {doc_id}")
    return doc


@router.get("/", response_model=DocumentListResponse)
def list_documents(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
    doc_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List all uploaded documents with optional filters."""
    query = db.query(Document)
    if status:
        query = query.filter(Document.status == status)
    if doc_type:
        query = query.filter(Document.doc_type == doc_type)

    total = query.count()
    docs = query.order_by(Document.created_at.desc()).offset(skip).limit(limit).all()

    return DocumentListResponse(total=total, documents=docs)


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(doc_id: str, db: Session = Depends(get_db)):
    """Get a specific document by ID."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{doc_id}")
def delete_document(doc_id: str, db: Session = Depends(get_db)):
    """Delete a document and remove its vector embeddings."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from vector store
    try:
        vector_store = get_vector_store()
        removed = vector_store.delete_document(doc_id)
        logger.info(f"Removed {removed} vectors for document {doc_id}")
    except Exception as exc:
        logger.warning(f"Could not remove vectors: {exc}")

    # Delete file
    try:
        Path(doc.file_path).unlink(missing_ok=True)
    except Exception:
        pass

    db.delete(doc)
    db.commit()
    return {"message": "Document deleted successfully", "id": doc_id}


@router.get("/{doc_id}/chunks")
def get_document_chunks(doc_id: str, db: Session = Depends(get_db)):
    """Get all text chunks for a document."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    chunks = db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).all()
    return {"document_id": doc_id, "total_chunks": len(chunks), "chunks": chunks}


@router.get("/{doc_id}/entities")
def get_document_entities(doc_id: str, db: Session = Depends(get_db)):
    """Get all extracted entities for a document."""
    entities = (
        db.query(ExtractedEntity)
        .filter(ExtractedEntity.document_id == doc_id)
        .all()
    )
    return {
        "document_id": doc_id,
        "total_entities": len(entities),
        "entities": [
            {
                "type": e.entity_type,
                "value": e.entity_value,
                "confidence": e.confidence,
                "context": e.context,
            }
            for e in entities
        ],
    }


@router.post("/{doc_id}/reprocess")
def reprocess_document(
    doc_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Trigger reprocessing of an existing document."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    doc.status = "pending"
    db.commit()
    background_tasks.add_task(_process_document_pipeline, doc_id, doc.file_path)
    return {"message": "Reprocessing started", "id": doc_id}


# ── Background Processing Pipeline ─────────────────────────────────────────────

def _process_document_pipeline(doc_id: str, file_path: str):
    """
    Full document processing pipeline:
    1. Parse (PDF/DOCX/Excel)
    2. Chunk
    3. Embed + index in vector store
    4. Extract entities
    5. Build knowledge graph
    6. Update DB
    """
    # Use a new DB session for background task
    from backend.database import SessionLocal
    db = SessionLocal()

    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return

        doc.status = "processing"
        db.commit()

        # Step 1: Parse document
        parsed = _doc_processor.process(file_path)
        if parsed.error:
            doc.status = "failed"
            doc.metadata_json = json.dumps({"error": parsed.error})
            db.commit()
            logger.error(f"Document parsing failed: {parsed.error}")
            return

        doc.page_count = parsed.page_count
        doc.ocr_used = parsed.ocr_used
        doc.metadata_json = json.dumps(parsed.metadata)
        db.commit()

        # Step 2: Chunk
        chunks = _chunker.chunk_document(parsed.pages, parsed.full_text)
        logger.info(f"Document {doc_id}: {len(chunks)} chunks created")

        # Step 3: Store chunks in DB
        vector_chunks = []
        for chunk in chunks:
            chunk_id = str(uuid.uuid4())
            db_chunk = DocumentChunk(
                id=chunk_id,
                document_id=doc_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                page_number=chunk.page_number,
                start_char=chunk.start_char,
                end_char=chunk.end_char,
            )
            db.add(db_chunk)
            vector_chunks.append({
                "id": chunk_id,
                "document_id": doc_id,
                "document_name": doc.original_filename,
                "content": chunk.content,
                "page_number": chunk.page_number,
                "metadata": {"doc_type": doc.doc_type or "General"},
            })

        db.commit()

        # Step 4: Embed + index in vector store
        vector_store = get_vector_store()
        vector_store.add_chunks(vector_chunks)

        doc.chunk_count = len(chunks)
        db.commit()

        # Step 5: Extract entities + build knowledge graph
        entities = _relationship_builder.build_from_document(
            text=parsed.full_text,
            doc_id=doc_id,
            filename=doc.original_filename,
            doc_type=doc.doc_type or "General",
        )

        # Step 6: Store entities in DB
        entity_count = 0
        for eq in entities.equipment:
            db.add(ExtractedEntity(
                document_id=doc_id,
                entity_type="EQUIPMENT",
                entity_value=eq.get("name", eq.get("asset_id", "")),
                confidence=1.0,
                context=str(eq),
            ))
            # Also update equipment_assets table
            asset_id = eq.get("asset_id") or eq.get("name", "")
            if asset_id:
                existing = db.query(EquipmentAsset).filter(
                    EquipmentAsset.asset_id == asset_id
                ).first()
                if not existing:
                    db.add(EquipmentAsset(
                        asset_id=asset_id,
                        asset_name=eq.get("name", asset_id),
                        asset_type=eq.get("type", "Unknown"),
                        location=eq.get("location", ""),
                        department=eq.get("department", ""),
                    ))
            entity_count += 1

        for failure in entities.failures:
            db.add(ExtractedEntity(
                document_id=doc_id,
                entity_type="FAILURE",
                entity_value=failure.get("name", ""),
                confidence=0.9,
            ))
            entity_count += 1

        for reg in entities.regulations:
            db.add(ExtractedEntity(
                document_id=doc_id,
                entity_type="REGULATION",
                entity_value=reg.get("code", ""),
                confidence=1.0,
            ))
            entity_count += 1

        db.commit()

        doc.entity_count = entity_count
        doc.status = "indexed"
        db.commit()

        logger.info(
            f"Document {doc_id} processing complete: "
            f"{len(chunks)} chunks, {entity_count} entities"
        )

    except Exception as exc:
        logger.error(f"Pipeline error for {doc_id}: {exc}", exc_info=True)
        try:
            doc = db.query(Document).filter(Document.id == doc_id).first()
            if doc:
                doc.status = "failed"
                doc.metadata_json = json.dumps({"error": str(exc)})
                db.commit()
        except Exception:
            pass
    finally:
        db.close()
