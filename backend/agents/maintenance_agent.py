"""
IndustrialBrain AI — Maintenance Intelligence Agent
Analyzes maintenance records and failure history to generate:
- Failure predictions
- Root cause analysis
- Maintenance recommendations
- Risk scores
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from loguru import logger

from backend.config import settings
from backend.models import MaintenanceAnalysisRequest, MaintenanceAnalysisResponse


MAINTENANCE_ANALYSIS_PROMPT = """You are an expert industrial maintenance engineer and reliability specialist.
Analyze the following maintenance records and failure history for {equipment_id}.

Maintenance Data:
{maintenance_data}

Provide a comprehensive analysis in JSON format:
{{
  "failure_predictions": [
    {{
      "failure_mode": "Bearing Failure",
      "probability": 0.75,
      "estimated_days_to_failure": 30,
      "confidence": "High",
      "indicators": ["Increased vibration", "Temperature rise"],
      "recommended_inspection": "Vibration analysis within 7 days"
    }}
  ],
  "root_cause_analysis": [
    {{
      "failure_event": "Pump seizure on 2024-01-15",
      "primary_cause": "Insufficient lubrication",
      "contributing_factors": ["Missed PM schedule", "High ambient temperature"],
      "causal_chain": "Missed lubrication → dry running → overheating → seizure",
      "recurrence_risk": "High"
    }}
  ],
  "maintenance_recommendations": [
    {{
      "priority": "Critical",
      "action": "Replace mechanical seal",
      "frequency": "Every 6 months",
      "estimated_cost": "₹45,000",
      "roi_justification": "Prevents ₹5L unplanned downtime per incident",
      "deadline": "Within 2 weeks"
    }}
  ],
  "risk_score": 7.5,
  "overall_health": "Fair",
  "summary": "Equipment shows signs of accelerated wear. Immediate inspection recommended.",
  "next_pm_date": "2024-03-01"
}}

Be specific, quantitative, and actionable. Use Indian industrial context where relevant.
Return ONLY valid JSON."""


ROOT_CAUSE_PROMPT = """Perform a detailed Root Cause Analysis (RCA) for the following industrial failure:

Failure Description: {failure_description}
Equipment: {equipment_id}
Historical Records: {history}

Use the 5-Why methodology and provide:
1. Immediate cause
2. Contributing factors (5 Whys)
3. Root cause
4. Systemic gaps
5. Corrective actions (short-term and long-term)
6. Preventive measures

Format as structured JSON."""


class MaintenanceAgent:
    """
    Maintenance Intelligence Agent that analyzes maintenance history and
    generates predictive insights using Google Gemini.
    """

    def __init__(self):
        self._gemini = None
        self._init_gemini()

    def _init_gemini(self):
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GOOGLE_API_KEY)
            self._gemini = genai.GenerativeModel(settings.GEMINI_MODEL)
            logger.info("Maintenance Agent: Gemini configured")
        except Exception as exc:
            logger.warning(f"Gemini not available for maintenance agent: {exc}")

    # ── Public API ─────────────────────────────────────────────────────────────

    def analyze(
        self,
        request: MaintenanceAnalysisRequest,
        maintenance_records: List[Dict],
    ) -> MaintenanceAnalysisResponse:
        """Run full maintenance intelligence analysis."""

        equipment_id = request.equipment_id or "ALL_EQUIPMENT"
        logger.info(f"Maintenance analysis for: {equipment_id}")

        # Format maintenance data for LLM
        maintenance_data = self._format_maintenance_data(maintenance_records)

        # Generate AI analysis
        analysis = self._run_analysis(equipment_id, maintenance_data, request.analysis_type)

        return MaintenanceAnalysisResponse(
            equipment_id=equipment_id,
            analysis_type=request.analysis_type,
            failure_predictions=analysis.get("failure_predictions", []),
            root_cause_analysis=analysis.get("root_cause_analysis", []),
            maintenance_recommendations=analysis.get("maintenance_recommendations", []),
            risk_score=float(analysis.get("risk_score", 5.0)),
            summary=analysis.get("summary", "Analysis complete."),
        )

    def predict_failures(self, equipment_id: str, records: List[Dict]) -> List[Dict]:
        """Quick failure prediction for a single equipment."""
        data = self._format_maintenance_data(records)
        analysis = self._run_analysis(equipment_id, data, "failure_prediction")
        return analysis.get("failure_predictions", [])

    def generate_risk_scores(self, all_records: List[Dict]) -> List[Dict]:
        """Generate risk scores for all equipment with maintenance records."""
        # Group by equipment
        by_equipment: Dict[str, List] = {}
        for rec in all_records:
            eid = rec.get("equipment_id", "UNKNOWN")
            by_equipment.setdefault(eid, []).append(rec)

        scores = []
        for eid, recs in by_equipment.items():
            score = self._compute_risk_score(recs)
            scores.append({
                "equipment_id": eid,
                "equipment_name": recs[0].get("equipment_name", eid),
                "risk_score": score,
                "failure_count": sum(1 for r in recs if r.get("maintenance_type") == "Corrective"),
                "last_maintenance": max(
                    (r.get("maintenance_date") for r in recs if r.get("maintenance_date")),
                    default=None,
                ),
            })

        return sorted(scores, key=lambda x: x["risk_score"], reverse=True)

    # ── Internal ───────────────────────────────────────────────────────────────

    def _run_analysis(
        self, equipment_id: str, maintenance_data: str, analysis_type: str
    ) -> Dict[str, Any]:
        """Generate analysis using Gemini or fallback heuristics."""
        if self._gemini and settings.GOOGLE_API_KEY:
            try:
                return self._gemini_analysis(equipment_id, maintenance_data)
            except Exception as exc:
                logger.error(f"Gemini maintenance analysis failed: {exc}")

        return self._heuristic_analysis(equipment_id, maintenance_data)

    def _gemini_analysis(self, equipment_id: str, maintenance_data: str) -> Dict:
        """Use Gemini to generate maintenance analysis."""
        prompt = MAINTENANCE_ANALYSIS_PROMPT.format(
            equipment_id=equipment_id,
            maintenance_data=maintenance_data[:3000],
        )
        response = self._gemini.generate_content(
            prompt,
            generation_config={"temperature": 0.3, "max_output_tokens": 2048},
        )
        raw = response.text.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)

    def _heuristic_analysis(self, equipment_id: str, data: str) -> Dict:
        """Rule-based fallback analysis."""
        failure_count = data.lower().count("failure") + data.lower().count("breakdown")
        risk_score = min(10.0, failure_count * 1.5)

        return {
            "failure_predictions": [
                {
                    "failure_mode": "General Wear",
                    "probability": min(0.9, failure_count * 0.15),
                    "estimated_days_to_failure": max(30, 120 - failure_count * 10),
                    "confidence": "Medium",
                    "indicators": ["Historical failure pattern detected"],
                    "recommended_inspection": "Schedule preventive inspection",
                }
            ] if failure_count > 0 else [],
            "root_cause_analysis": [],
            "maintenance_recommendations": [
                {
                    "priority": "High" if risk_score > 6 else "Medium",
                    "action": "Schedule comprehensive equipment inspection",
                    "frequency": "Monthly",
                    "estimated_cost": "₹25,000",
                    "roi_justification": "Prevent unplanned downtime",
                    "deadline": "Within 30 days",
                }
            ],
            "risk_score": round(risk_score, 1),
            "overall_health": "Fair" if risk_score < 7 else "Poor",
            "summary": f"Equipment {equipment_id} analysis based on {failure_count} failure events found in records.",
            "next_pm_date": (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d"),
        }

    def _format_maintenance_data(self, records: List[Dict]) -> str:
        """Format maintenance records as readable text for the LLM."""
        if not records:
            return "No maintenance records available."

        lines = []
        for i, rec in enumerate(records[:20], 1):  # Cap at 20 records
            lines.append(
                f"{i}. [{rec.get('maintenance_date', 'Unknown date')}] "
                f"Type: {rec.get('maintenance_type', 'N/A')} | "
                f"Equipment: {rec.get('equipment_name', rec.get('equipment_id', 'N/A'))} | "
                f"Failure: {rec.get('failure_mode', 'None')} | "
                f"Severity: {rec.get('severity', 'N/A')} | "
                f"Action: {rec.get('action_taken', rec.get('description', 'N/A'))[:100]}"
            )
        return "\n".join(lines)

    def _compute_risk_score(self, records: List[Dict]) -> float:
        """
        Compute a 0-10 risk score based on:
        - Number of corrective maintenance events (failures)
        - Severity of failures
        - Days since last maintenance
        """
        score = 0.0
        severity_weights = {"Critical": 3.0, "High": 2.0, "Medium": 1.0, "Low": 0.5}

        for rec in records:
            if rec.get("maintenance_type") in ("Corrective", "Emergency"):
                severity = rec.get("severity", "Medium")
                score += severity_weights.get(severity, 1.0)

        # Days since last maintenance
        last_maint = None
        for rec in records:
            if rec.get("maintenance_date"):
                try:
                    d = datetime.fromisoformat(str(rec["maintenance_date"]))
                    if last_maint is None or d > last_maint:
                        last_maint = d
                except Exception:
                    pass

        if last_maint:
            days_overdue = (datetime.utcnow() - last_maint).days - 90
            if days_overdue > 0:
                score += min(3.0, days_overdue / 30)

        return round(min(10.0, score), 1)


# ── Singleton ─────────────────────────────────────────────────────────────────

_maintenance_agent: Optional[MaintenanceAgent] = None


def get_maintenance_agent() -> MaintenanceAgent:
    global _maintenance_agent
    if _maintenance_agent is None:
        _maintenance_agent = MaintenanceAgent()
    return _maintenance_agent
