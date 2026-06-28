"""
IndustrialBrain AI — Maintenance Intelligence Routes
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.agents.maintenance_agent import get_maintenance_agent
from backend.database import MaintenanceRecord, EquipmentAsset, get_db
from backend.models import MaintenanceAnalysisRequest, MaintenanceAnalysisResponse

router = APIRouter()


@router.post("/analyze", response_model=MaintenanceAnalysisResponse)
async def analyze_maintenance(
    request: MaintenanceAnalysisRequest,
    db: Session = Depends(get_db),
):
    """
    Run Maintenance Intelligence Analysis.

    Analyzes maintenance records to produce:
    - Failure predictions with probability scores
    - Root cause analysis with 5-Why methodology
    - Maintenance recommendations with cost-benefit analysis
    - Risk scores for equipment prioritization
    """
    agent = get_maintenance_agent()

    # Fetch relevant maintenance records
    query = db.query(MaintenanceRecord)
    if request.equipment_id:
        query = query.filter(
            MaintenanceRecord.equipment_id == request.equipment_id
        )
    records = query.order_by(MaintenanceRecord.maintenance_date.desc()).limit(50).all()

    records_dicts = [
        {
            "equipment_id": r.equipment_id,
            "equipment_name": r.equipment_name,
            "maintenance_type": r.maintenance_type,
            "description": r.description,
            "failure_mode": r.failure_mode,
            "severity": r.severity,
            "action_taken": r.action_taken,
            "technician": r.technician,
            "maintenance_date": str(r.maintenance_date) if r.maintenance_date else None,
            "next_due_date": str(r.next_due_date) if r.next_due_date else None,
            "cost": r.cost,
            "status": r.status,
        }
        for r in records
    ]

    return agent.analyze(request, records_dicts)


@router.get("/records")
def get_maintenance_records(
    equipment_id: Optional[str] = None,
    maintenance_type: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """List maintenance records with optional filters."""
    query = db.query(MaintenanceRecord)
    if equipment_id:
        query = query.filter(MaintenanceRecord.equipment_id == equipment_id)
    if maintenance_type:
        query = query.filter(MaintenanceRecord.maintenance_type == maintenance_type)
    if severity:
        query = query.filter(MaintenanceRecord.severity == severity)

    records = query.order_by(MaintenanceRecord.maintenance_date.desc()).limit(limit).all()
    return {"total": len(records), "records": records}


@router.get("/risk-scores")
def get_risk_scores(db: Session = Depends(get_db)):
    """Get risk scores for all equipment based on maintenance history."""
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
    scores = agent.generate_risk_scores(records_dicts)
    return {"risk_scores": scores}


@router.get("/alerts")
def get_maintenance_alerts(db: Session = Depends(get_db)):
    """Get equipment needing immediate maintenance attention."""
    records = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.severity.in_(["High", "Critical"]))
        .filter(MaintenanceRecord.status == "open")
        .order_by(MaintenanceRecord.maintenance_date.desc())
        .limit(20)
        .all()
    )
    return {
        "alert_count": len(records),
        "alerts": [
            {
                "equipment_id": r.equipment_id,
                "equipment_name": r.equipment_name,
                "severity": r.severity,
                "failure_mode": r.failure_mode,
                "description": r.description,
                "maintenance_date": str(r.maintenance_date) if r.maintenance_date else None,
            }
            for r in records
        ],
    }


@router.get("/equipment")
def get_equipment_list(db: Session = Depends(get_db)):
    """Get all equipment assets."""
    assets = db.query(EquipmentAsset).all()
    return {"total": len(assets), "equipment": assets}
