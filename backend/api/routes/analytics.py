"""
IndustrialBrain AI — Analytics Routes
Dashboard statistics, failure trends, equipment risk ranking.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import (
    ComplianceRecord, Document, DocumentChunk, EquipmentAsset,
    ExtractedEntity, MaintenanceRecord, QueryHistory, get_db,
)
from backend.models import AnalyticsResponse, DashboardStats, EquipmentRisk, FailureTrend

router = APIRouter()


@router.get("/dashboard", response_model=DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)):
    """
    Get high-level dashboard statistics:
    - Document counts by status
    - Equipment count
    - Compliance score
    - Maintenance alerts
    - Recent incidents
    """
    total_docs = db.query(Document).count()
    indexed_docs = db.query(Document).filter(Document.status == "indexed").count()
    total_equipment = db.query(EquipmentAsset).count()
    total_chunks = db.query(DocumentChunk).count()
    total_entities = db.query(ExtractedEntity).count()

    # Compliance score
    comp_records = db.query(ComplianceRecord).all()
    if comp_records:
        compliant = sum(1 for r in comp_records if r.status == "Compliant")
        compliance_score = round(compliant / len(comp_records) * 100, 1)
    else:
        compliance_score = 0.0

    # Maintenance alerts (open High/Critical)
    open_alerts = (
        db.query(MaintenanceRecord)
        .filter(
            MaintenanceRecord.severity.in_(["High", "Critical"]),
            MaintenanceRecord.status == "open",
        )
        .count()
    )

    # Recent incidents (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    recent_incidents = (
        db.query(MaintenanceRecord)
        .filter(
            MaintenanceRecord.maintenance_type == "Corrective",
            MaintenanceRecord.created_at >= thirty_days_ago,
        )
        .count()
    )

    return DashboardStats(
        total_documents=total_docs,
        total_equipment=total_equipment,
        total_chunks=total_chunks,
        total_entities=total_entities,
        compliance_score=compliance_score,
        open_maintenance_alerts=open_alerts,
        recent_incidents=recent_incidents,
        indexed_documents=indexed_docs,
    )


@router.get("/failure-trends")
def get_failure_trends(months: int = 12, db: Session = Depends(get_db)):
    """Get monthly failure trend data for charting."""
    cutoff = datetime.utcnow() - timedelta(days=months * 30)
    records = (
        db.query(MaintenanceRecord)
        .filter(
            MaintenanceRecord.maintenance_type.in_(["Corrective", "Emergency"]),
            MaintenanceRecord.maintenance_date >= cutoff,
        )
        .all()
    )

    # Group by month
    monthly: dict = defaultdict(int)
    for rec in records:
        if rec.maintenance_date:
            key = rec.maintenance_date.strftime("%Y-%m")
            monthly[key] += 1

    # Generate all months in range
    trends = []
    for i in range(months, 0, -1):
        month_dt = datetime.utcnow() - timedelta(days=i * 30)
        month_key = month_dt.strftime("%Y-%m")
        trends.append({
            "month": month_dt.strftime("%b %Y"),
            "failure_count": monthly.get(month_key, 0),
        })

    return {"trends": trends, "total_failures": sum(monthly.values())}


@router.get("/equipment-risk")
def get_equipment_risk_ranking(db: Session = Depends(get_db)):
    """Get equipment ranked by risk score."""
    from backend.agents.maintenance_agent import get_maintenance_agent

    agent = get_maintenance_agent()
    records = db.query(MaintenanceRecord).all()
    records_dicts = [
        {
            "equipment_id": r.equipment_id,
            "equipment_name": r.equipment_name,
            "maintenance_type": r.maintenance_type,
            "severity": r.severity,
            "maintenance_date": str(r.maintenance_date) if r.maintenance_date else None,
        }
        for r in records
    ]

    risk_scores = agent.generate_risk_scores(records_dicts)
    return {"equipment_risk": risk_scores[:20]}  # Top 20


@router.get("/compliance-breakdown")
def get_compliance_breakdown(db: Session = Depends(get_db)):
    """Compliance status breakdown for pie chart."""
    records = db.query(ComplianceRecord).all()
    breakdown = Counter(r.status for r in records)
    by_standard = defaultdict(lambda: Counter())
    for r in records:
        by_standard[r.standard][r.status] += 1

    return {
        "overall": dict(breakdown),
        "by_standard": {std: dict(counts) for std, counts in by_standard.items()},
    }


@router.get("/incident-categories")
def get_incident_categories(db: Session = Depends(get_db)):
    """Incident categories breakdown for charting."""
    records = db.query(MaintenanceRecord).all()
    categories = Counter(r.maintenance_type or "Unknown" for r in records)
    severity_dist = Counter(r.severity or "Unknown" for r in records)

    return {
        "by_type": dict(categories),
        "by_severity": dict(severity_dist),
    }


@router.get("/document-types")
def get_document_types(db: Session = Depends(get_db)):
    """Document type distribution."""
    docs = db.query(Document).all()
    by_type = Counter(d.doc_type or "General" for d in docs)
    by_status = Counter(d.status for d in docs)
    by_file_type = Counter(d.file_type for d in docs)
    return {
        "by_doc_type": dict(by_type),
        "by_status": dict(by_status),
        "by_file_type": dict(by_file_type),
    }


@router.get("/full", response_model=AnalyticsResponse)
def get_full_analytics(db: Session = Depends(get_db)):
    """Get complete analytics payload for dashboard."""
    stats = get_dashboard_stats(db)
    trends_data = get_failure_trends(db=db)
    risk_data = get_equipment_risk_ranking(db)
    compliance_data = get_compliance_breakdown(db)
    incident_data = get_incident_categories(db)

    trends = [
        FailureTrend(month=t["month"], failure_count=t["failure_count"])
        for t in trends_data["trends"]
    ]

    risk_ranking = [
        EquipmentRisk(
            equipment_id=r["equipment_id"],
            equipment_name=r.get("equipment_name", r["equipment_id"]),
            risk_score=r["risk_score"],
            failure_count=r.get("failure_count", 0),
            last_maintenance=r.get("last_maintenance"),
        )
        for r in risk_data["equipment_risk"]
    ]

    return AnalyticsResponse(
        dashboard_stats=stats,
        failure_trends=trends,
        equipment_risk_ranking=risk_ranking,
        compliance_breakdown=compliance_data["overall"],
        incident_categories=incident_data["by_type"],
    )
