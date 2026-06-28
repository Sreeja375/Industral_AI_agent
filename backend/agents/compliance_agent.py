"""
IndustrialBrain AI — Compliance Intelligence Agent
Compares industrial documents against regulatory standards and generates
gap analysis reports and audit readiness assessments.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from backend.config import settings
from backend.models import (
    ComplianceCheckRequest,
    ComplianceGap,
    ComplianceReportResponse,
    ComplianceStatus,
    Severity,
)


# ── Regulatory Knowledge Base ─────────────────────────────────────────────────

COMPLIANCE_STANDARDS = {
    "Factory Act": {
        "description": "The Factories Act, 1948 - Indian labour safety law",
        "clauses": [
            {"clause": "Section 7A", "requirement": "General duties of occupier: safe plant, systems, work"},
            {"clause": "Section 7B", "requirement": "General duties of manufacturers: safe design and testing"},
            {"clause": "Section 11", "requirement": "Cleanliness of factory premises"},
            {"clause": "Section 12", "requirement": "Disposal of wastes and effluents"},
            {"clause": "Section 13", "requirement": "Ventilation and temperature control"},
            {"clause": "Section 21", "requirement": "Fencing of machinery"},
            {"clause": "Section 31", "requirement": "Pressure plant: safe working pressure certification"},
            {"clause": "Section 38", "requirement": "Precautions in case of fire"},
            {"clause": "Section 40-B", "requirement": "Safety officers requirement for large factories"},
        ],
    },
    "OISD": {
        "description": "Oil Industry Safety Directorate standards",
        "clauses": [
            {"clause": "OISD-116", "requirement": "Fire protection facilities for petroleum refineries"},
            {"clause": "OISD-117", "requirement": "Fire protection in LPG bottling plants"},
            {"clause": "OISD-118", "requirement": "Layout for petroleum installations"},
            {"clause": "OISD-144", "requirement": "Liquefied petroleum gas installation"},
            {"clause": "OISD-150", "requirement": "Inspection of pumps"},
            {"clause": "OISD-152", "requirement": "Static electricity protection"},
            {"clause": "OISD-163", "requirement": "Process Safety Management"},
        ],
    },
    "ISO 9001": {
        "description": "Quality Management Systems - Requirements",
        "clauses": [
            {"clause": "Clause 4", "requirement": "Context of the organization: internal/external issues"},
            {"clause": "Clause 6", "requirement": "Planning: risk management and objectives"},
            {"clause": "Clause 7", "requirement": "Support: resources, competence, documentation"},
            {"clause": "Clause 8", "requirement": "Operation: process controls and documented procedures"},
            {"clause": "Clause 8.5", "requirement": "Production control: controlled conditions"},
            {"clause": "Clause 9", "requirement": "Performance evaluation: monitoring and measurement"},
            {"clause": "Clause 10", "requirement": "Improvement: nonconformity and corrective action"},
        ],
    },
    "ISO 45001": {
        "description": "Occupational Health and Safety Management Systems",
        "clauses": [
            {"clause": "Clause 4.1", "requirement": "Understanding context and workers' needs"},
            {"clause": "Clause 6.1", "requirement": "Risk and opportunity identification"},
            {"clause": "Clause 6.1.2", "requirement": "Hazard identification and risk assessment"},
            {"clause": "Clause 8.1", "requirement": "Operational planning and control"},
            {"clause": "Clause 8.1.3", "requirement": "Management of change"},
            {"clause": "Clause 8.2", "requirement": "Emergency preparedness and response"},
            {"clause": "Clause 9.2", "requirement": "Internal audit programme"},
            {"clause": "Clause 10.2", "requirement": "Incident investigation and corrective action"},
        ],
    },
}


COMPLIANCE_PROMPT = """You are an industrial regulatory compliance expert specializing in Indian and international standards.

Analyze the following industrial document against the specified regulatory standards.

Document Content:
{document_content}

Standards to check: {standards}

For each standard clause, determine compliance status and provide specific gap analysis.

Return JSON:
{{
  "compliance_results": [
    {{
      "standard": "ISO 45001",
      "clause": "Clause 6.1.2",
      "requirement": "Hazard identification and risk assessment",
      "status": "Compliant",
      "evidence": "Document contains risk assessment table on page 3",
      "gap_description": null,
      "recommendation": null,
      "priority": "Low"
    }},
    {{
      "standard": "OISD",
      "clause": "OISD-163",
      "requirement": "Process Safety Management",
      "status": "Non-Compliant",
      "evidence": "No PSM elements found in document",
      "gap_description": "Document lacks Process Hazard Analysis (PHA) records and Management of Change (MOC) procedures",
      "recommendation": "Implement PSM program covering PHA, MOC, and incident investigation. Reference OISD-163 Section 4.",
      "priority": "High"
    }}
  ],
  "overall_score": 72.5,
  "audit_readiness": "Partially Ready",
  "critical_gaps": ["Missing emergency response plan", "No safety data sheets for chemicals"],
  "strengths": ["Good maintenance records", "Proper equipment labeling"],
  "immediate_actions": ["Conduct PHA study", "Update emergency procedures"],
  "timeline_recommendations": {{
    "immediate_30_days": ["Draft MOC procedure", "Update HAZOP study"],
    "short_term_90_days": ["Complete safety training records", "Implement near-miss reporting"],
    "long_term_180_days": ["Third-party safety audit", "ISO 45001 certification"]
  }}
}}

Status options: "Compliant", "Non-Compliant", "Partial", "N/A"
Priority options: "Critical", "High", "Medium", "Low"
Return ONLY valid JSON."""


class ComplianceAgent:
    """
    Compliance Intelligence Agent that:
    1. Analyses document content against selected regulatory standards
    2. Identifies compliance gaps with specific clause references
    3. Generates prioritised recommendations
    4. Produces audit readiness scores
    """

    def __init__(self):
        self._gemini = None
        self._init_gemini()

    def _init_gemini(self):
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GOOGLE_API_KEY)
            self._gemini = genai.GenerativeModel(settings.GEMINI_MODEL)
            logger.info("Compliance Agent: Gemini configured")
        except Exception as exc:
            logger.warning(f"Gemini not available for compliance agent: {exc}")

    # ── Public API ─────────────────────────────────────────────────────────────

    def check_compliance(
        self,
        document_content: str,
        document_id: str,
        document_name: str,
        standards: List[str],
    ) -> ComplianceReportResponse:
        """
        Run compliance check against specified standards.
        Returns structured report with gaps and recommendations.
        """
        logger.info(
            f"Compliance check: {document_name} against {standards}"
        )

        # Use AI if available, else heuristic
        if self._gemini and settings.GOOGLE_API_KEY:
            try:
                raw_analysis = self._gemini_compliance_check(
                    document_content, standards
                )
            except Exception as exc:
                logger.error(f"Gemini compliance check failed: {exc}")
                raw_analysis = self._heuristic_compliance_check(
                    document_content, standards
                )
        else:
            raw_analysis = self._heuristic_compliance_check(
                document_content, standards
            )

        return self._build_report(
            raw_analysis, document_id, document_name
        )

    def get_available_standards(self) -> Dict[str, str]:
        """Return list of supported compliance standards."""
        return {
            k: v["description"] for k, v in COMPLIANCE_STANDARDS.items()
        }

    # ── Internal ───────────────────────────────────────────────────────────────

    def _gemini_compliance_check(
        self, content: str, standards: List[str]
    ) -> Dict[str, Any]:
        """Use Gemini for compliance analysis."""
        # Inject relevant clause context for selected standards
        standards_context = ""
        for std in standards:
            if std in COMPLIANCE_STANDARDS:
                clauses = COMPLIANCE_STANDARDS[std]["clauses"]
                standards_context += f"\n{std} clauses: " + ", ".join(
                    f"{c['clause']}: {c['requirement']}" for c in clauses
                )

        prompt = COMPLIANCE_PROMPT.format(
            document_content=content[:4000],
            standards=standards_context,
        )
        response = self._gemini.generate_content(
            prompt,
            generation_config={"temperature": 0.1, "max_output_tokens": 3000},
        )
        raw = response.text.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)

    def _heuristic_compliance_check(
        self, content: str, standards: List[str]
    ) -> Dict[str, Any]:
        """Keyword-based compliance check as fallback."""
        content_lower = content.lower()
        results = []

        for std in standards:
            if std not in COMPLIANCE_STANDARDS:
                continue
            clauses = COMPLIANCE_STANDARDS[std]["clauses"]
            for clause_info in clauses:
                # Simple keyword matching
                keywords = clause_info["requirement"].lower().split()[:3]
                matched = sum(1 for kw in keywords if kw in content_lower)
                ratio = matched / max(len(keywords), 1)

                if ratio >= 0.6:
                    status = "Compliant"
                    gap = None
                    rec = None
                    priority = "Low"
                elif ratio >= 0.3:
                    status = "Partial"
                    gap = f"Partial evidence of {clause_info['requirement']}"
                    rec = f"Strengthen documentation for {clause_info['clause']}"
                    priority = "Medium"
                else:
                    status = "Non-Compliant"
                    gap = f"No evidence of {clause_info['requirement']} in document"
                    rec = f"Implement {clause_info['requirement']} as per {clause_info['clause']}"
                    priority = "High"

                results.append({
                    "standard": std,
                    "clause": clause_info["clause"],
                    "requirement": clause_info["requirement"],
                    "status": status,
                    "evidence": f"Keyword match ratio: {ratio:.0%}",
                    "gap_description": gap,
                    "recommendation": rec,
                    "priority": priority,
                })

        compliant = sum(1 for r in results if r["status"] == "Compliant")
        total = len(results) or 1
        score = (compliant / total) * 100

        return {
            "compliance_results": results,
            "overall_score": round(score, 1),
            "audit_readiness": self._audit_readiness_label(score),
            "critical_gaps": [
                r["gap_description"]
                for r in results
                if r.get("priority") == "High" and r.get("gap_description")
            ][:5],
            "strengths": [],
            "immediate_actions": [
                r["recommendation"]
                for r in results
                if r.get("priority") in ("High", "Critical") and r.get("recommendation")
            ][:5],
            "timeline_recommendations": {},
        }

    def _build_report(
        self,
        raw: Dict[str, Any],
        document_id: str,
        document_name: str,
    ) -> ComplianceReportResponse:
        """Convert raw analysis dict to structured Pydantic model."""
        gaps: List[ComplianceGap] = []
        compliant_count = 0
        non_compliant_count = 0
        partial_count = 0

        for item in raw.get("compliance_results", []):
            status_str = item.get("status", "N/A")
            status = ComplianceStatus.compliant
            if status_str == "Non-Compliant":
                status = ComplianceStatus.non_compliant
                non_compliant_count += 1
            elif status_str == "Partial":
                status = ComplianceStatus.partial
                partial_count += 1
            elif status_str == "Compliant":
                compliant_count += 1
            else:
                status = ComplianceStatus.na

            priority_str = item.get("priority", "Medium")
            priority = Severity.medium
            if priority_str == "Critical":
                priority = Severity.critical
            elif priority_str == "High":
                priority = Severity.high
            elif priority_str == "Low":
                priority = Severity.low

            gaps.append(ComplianceGap(
                standard=item.get("standard", ""),
                clause=item.get("clause", ""),
                requirement=item.get("requirement", ""),
                status=status,
                gap_description=item.get("gap_description"),
                recommendation=item.get("recommendation"),
                priority=priority,
            ))

        overall_score = float(raw.get("overall_score", 50.0))
        audit_readiness = raw.get("audit_readiness", self._audit_readiness_label(overall_score))

        return ComplianceReportResponse(
            document_id=document_id,
            document_name=document_name,
            overall_score=overall_score,
            compliant_count=compliant_count,
            non_compliant_count=non_compliant_count,
            partial_count=partial_count,
            gaps=gaps,
            audit_readiness=audit_readiness,
        )

    @staticmethod
    def _audit_readiness_label(score: float) -> str:
        if score >= 85:
            return "Audit Ready ✅"
        elif score >= 70:
            return "Mostly Ready 🟡"
        elif score >= 50:
            return "Partially Ready ⚠️"
        else:
            return "Not Ready ❌"


# ── Singleton ─────────────────────────────────────────────────────────────────

_compliance_agent: Optional[ComplianceAgent] = None


def get_compliance_agent() -> ComplianceAgent:
    global _compliance_agent
    if _compliance_agent is None:
        _compliance_agent = ComplianceAgent()
    return _compliance_agent
