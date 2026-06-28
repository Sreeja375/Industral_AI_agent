"""
IndustrialBrain AI — RAG Assistant Routes
"""

from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.agents.rag_agent import get_rag_agent
from backend.database import QueryHistory, get_db
from backend.models import QueryRequest, QueryResponse

router = APIRouter()


@router.post("/query", response_model=QueryResponse)
async def query_rag(request: QueryRequest, db: Session = Depends(get_db)):
    """
    Query the Industrial RAG Assistant.

    Retrieves relevant document chunks and generates a grounded,
    cited answer using Google Gemini.

    Example questions:
    - "What is the maintenance procedure for Pump P101?"
    - "Show all incidents involving Boiler 3"
    - "What safety regulations apply to Tank T202?"
    - "Which equipment has the most failures?"
    """
    agent = get_rag_agent()
    response = agent.query(request)

    # Persist query history
    try:
        import json
        history = QueryHistory(
            session_id=response.session_id,
            question=request.question,
            answer=response.answer,
            confidence_score=response.confidence_score,
            sources=json.dumps([s.document_id for s in response.sources]),
            query_type="rag",
            latency_ms=response.latency_ms,
        )
        db.add(history)
        db.commit()
    except Exception:
        pass  # Non-critical

    return response


@router.get("/history")
def get_query_history(
    session_id: Optional[str] = None,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    """Retrieve recent query history."""
    query = db.query(QueryHistory).filter(QueryHistory.query_type == "rag")
    if session_id:
        query = query.filter(QueryHistory.session_id == session_id)
    history = query.order_by(QueryHistory.created_at.desc()).limit(limit).all()
    return {
        "total": len(history),
        "history": [
            {
                "id": h.id,
                "question": h.question,
                "answer": h.answer[:200] + "…" if h.answer and len(h.answer) > 200 else h.answer,
                "confidence_score": h.confidence_score,
                "latency_ms": h.latency_ms,
                "created_at": str(h.created_at),
            }
            for h in history
        ],
    }


@router.get("/vector-store/stats")
def vector_store_stats():
    """Get statistics about the vector store."""
    from backend.core.vector_store import get_vector_store
    store = get_vector_store()
    return store.get_stats()


@router.get("/suggested-questions")
def get_suggested_questions():
    """Return pre-defined example questions for the UI."""
    return {
        "questions": [
            "What is the maintenance procedure for Pump P101?",
            "Show all incidents involving Boiler 3.",
            "What safety regulations apply to Tank T202?",
            "Which equipment has repeated failures?",
            "What are the inspection requirements for pressure vessels?",
            "List all OISD compliance requirements in the uploaded documents.",
            "What is the recommended maintenance interval for centrifugal pumps?",
            "Which engineer performed the last inspection of HX-202?",
            "What are the emergency shutdown procedures?",
            "List all corrective maintenance events from last quarter.",
        ]
    }
