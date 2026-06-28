"""
IndustrialBrain AI — Pydantic Models
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────────────────────

class DocumentStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    indexed = "indexed"
    failed = "failed"


class DocumentType(str, Enum):
    sop = "SOP"
    maintenance = "Maintenance Report"
    inspection = "Inspection Record"
    engineering = "Engineering Manual"
    compliance = "Compliance Document"
    general = "General"


class FileType(str, Enum):
    pdf = "pdf"
    docx = "docx"
    xlsx = "xlsx"
    txt = "txt"
    image = "image"


class Severity(str, Enum):
    low = "Low"
    medium = "Medium"
    high = "High"
    critical = "Critical"


class ComplianceStatus(str, Enum):
    compliant = "Compliant"
    non_compliant = "Non-Compliant"
    partial = "Partial"
    na = "N/A"


class MaintenanceType(str, Enum):
    preventive = "Preventive"
    corrective = "Corrective"
    predictive = "Predictive"
    emergency = "Emergency"


# ── Document Models ───────────────────────────────────────────────────────────

class DocumentBase(BaseModel):
    filename: str
    file_type: FileType
    doc_type: Optional[DocumentType] = DocumentType.general
    equipment_id: Optional[str] = None


class DocumentCreate(DocumentBase):
    file_path: str
    file_size: int
    original_filename: str


class DocumentResponse(DocumentBase):
    id: str
    status: DocumentStatus
    page_count: int
    chunk_count: int
    entity_count: int
    ocr_used: bool
    file_size: int
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    total: int
    documents: List[DocumentResponse]


# ── Chunk Models ──────────────────────────────────────────────────────────────

class ChunkResponse(BaseModel):
    id: str
    document_id: str
    chunk_index: int
    content: str
    page_number: Optional[int]

    class Config:
        from_attributes = True


# ── Entity Models ─────────────────────────────────────────────────────────────

class EntityResponse(BaseModel):
    id: str
    document_id: str
    entity_type: str
    entity_value: str
    confidence: float
    context: Optional[str]

    class Config:
        from_attributes = True


# ── Query / RAG Models ────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    session_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)
    filters: Optional[Dict[str, Any]] = None


class SourceCitation(BaseModel):
    document_id: str
    document_name: str
    chunk_content: str
    page_number: Optional[int]
    relevance_score: float


class QueryResponse(BaseModel):
    question: str
    answer: str
    confidence_score: float
    sources: List[SourceCitation]
    latency_ms: int
    session_id: Optional[str]


# ── Maintenance Models ────────────────────────────────────────────────────────

class MaintenanceRecordResponse(BaseModel):
    id: str
    equipment_id: str
    equipment_name: Optional[str]
    maintenance_type: Optional[str]
    description: Optional[str]
    failure_mode: Optional[str]
    severity: Optional[str]
    status: str
    maintenance_date: Optional[datetime]
    next_due_date: Optional[datetime]

    class Config:
        from_attributes = True


class MaintenanceAnalysisRequest(BaseModel):
    equipment_id: Optional[str] = None
    analysis_type: str = "full"   # full | failure_prediction | root_cause | schedule


class MaintenanceAnalysisResponse(BaseModel):
    equipment_id: Optional[str]
    analysis_type: str
    failure_predictions: List[Dict[str, Any]]
    root_cause_analysis: List[Dict[str, Any]]
    maintenance_recommendations: List[Dict[str, Any]]
    risk_score: float
    summary: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


# ── Compliance Models ─────────────────────────────────────────────────────────

class ComplianceCheckRequest(BaseModel):
    document_id: str
    standards: List[str] = Field(
        default=["Factory Act", "OISD", "ISO 9001", "ISO 45001"]
    )


class ComplianceGap(BaseModel):
    standard: str
    clause: str
    requirement: str
    status: ComplianceStatus
    gap_description: Optional[str]
    recommendation: Optional[str]
    priority: Severity


class ComplianceReportResponse(BaseModel):
    document_id: str
    document_name: str
    overall_score: float
    compliant_count: int
    non_compliant_count: int
    partial_count: int
    gaps: List[ComplianceGap]
    audit_readiness: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


# ── Analytics Models ──────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_documents: int
    total_equipment: int
    total_chunks: int
    total_entities: int
    compliance_score: float
    open_maintenance_alerts: int
    recent_incidents: int
    indexed_documents: int


class FailureTrend(BaseModel):
    month: str
    failure_count: int
    equipment_id: Optional[str]


class EquipmentRisk(BaseModel):
    equipment_id: str
    equipment_name: str
    risk_score: float
    failure_count: int
    last_maintenance: Optional[datetime]


class AnalyticsResponse(BaseModel):
    dashboard_stats: DashboardStats
    failure_trends: List[FailureTrend]
    equipment_risk_ranking: List[EquipmentRisk]
    compliance_breakdown: Dict[str, int]
    incident_categories: Dict[str, int]


# ── Knowledge Graph Models ────────────────────────────────────────────────────

class GraphNode(BaseModel):
    id: str
    label: str
    type: str
    properties: Dict[str, Any] = {}


class GraphEdge(BaseModel):
    source: str
    target: str
    relationship: str
    properties: Dict[str, Any] = {}


class GraphResponse(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    node_count: int
    edge_count: int
