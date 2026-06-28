"""
IndustrialBrain AI — Compliance Intelligence Routes
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.agents.compliance_agent import get_compliance_agent
from backend.database import Document, DocumentChunk, ComplianceRecord, get_db
from backend.models import ComplianceCheckRequest, ComplianceReportResponse

router = APIRouter()


@router.post("/check", response_model=ComplianceReportResponse)
async def check_compliance(
    request: ComplianceCheckRequest,
    db: Session = Depends(get_db),
):
    """
    Run compliance check on an uploaded document.

    Analyzes document against Factory Act, OISD, ISO 9001, ISO 45001.
    Returns gap analysis with specific clause references and recommendations.
    """
    # Fetch document
    doc = db.query(Document).filter(Document.id == request.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.status != "indexed":
        raise HTTPException(
            status_code=400,
            detail=f"Document is not yet indexed. Current status: {doc.status}"
        )

    # Get document text from chunks
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == request.document_id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )
    document_text = "\n\n".join(c.content for c in chunks[:30])  # First 30 chunks

    if not document_text:
        raise HTTPException(status_code=400, detail="Document has no extractable text")

    agent = get_compliance_agent()
    report = agent.check_compliance(
        document_content=document_text,
        document_id=request.document_id,
        document_name=doc.original_filename,
        standards=request.standards,
    )

    # Persist compliance records
    try:
        for gap in report.gaps:
            rec = ComplianceRecord(
                document_id=request.document_id,
                standard=gap.standard,
                clause=gap.clause,
                requirement=gap.requirement,
                status=gap.status.value,
                gap_description=gap.gap_description,
                recommendation=gap.recommendation,
                priority=gap.priority.value,
            )
            db.add(rec)
        db.commit()
    except Exception:
        pass  # Non-critical

    return report


@router.get("/standards")
def get_compliance_standards():
    """List all supported compliance standards."""
    agent = get_compliance_agent()
    return {"standards": agent.get_available_standards()}


@router.get("/records")
def get_compliance_records(
    standard: str = None,
    status: str = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Get all compliance records with optional filters."""
    query = db.query(ComplianceRecord)
    if standard:
        query = query.filter(ComplianceRecord.standard == standard)
    if status:
        query = query.filter(ComplianceRecord.status == status)
    records = query.order_by(ComplianceRecord.created_at.desc()).limit(limit).all()
    return {"total": len(records), "records": records}


@router.get("/summary")
def get_compliance_summary(db: Session = Depends(get_db)):
    """Get overall compliance summary across all documents."""
    records = db.query(ComplianceRecord).all()
    if not records:
        return {
            "total_checks": 0,
            "compliant": 0,
            "non_compliant": 0,
            "partial": 0,
            "overall_score": 0,
            "by_standard": {},
        }

    total = len(records)
    compliant = sum(1 for r in records if r.status == "Compliant")
    non_compliant = sum(1 for r in records if r.status == "Non-Compliant")
    partial = sum(1 for r in records if r.status == "Partial")

    # Group by standard
    by_standard = {}
    for rec in records:
        std = rec.standard
        if std not in by_standard:
            by_standard[std] = {"compliant": 0, "non_compliant": 0, "partial": 0}
        if rec.status == "Compliant":
            by_standard[std]["compliant"] += 1
        elif rec.status == "Non-Compliant":
            by_standard[std]["non_compliant"] += 1
        elif rec.status == "Partial":
            by_standard[std]["partial"] += 1

    return {
        "total_checks": total,
        "compliant": compliant,
        "non_compliant": non_compliant,
        "partial": partial,
        "overall_score": round(compliant / total * 100, 1) if total > 0 else 0,
        "by_standard": by_standard,
    }
