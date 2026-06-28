"""
IndustrialBrain AI — Entity Extractor
Uses Google Gemini to extract industrial entities from document text.
Returns structured JSON with equipment, failures, persons, dates, regulations, etc.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

from backend.config import settings


EXTRACTION_PROMPT = """
You are an industrial knowledge extraction expert. Extract all entities from the following industrial document text.

Return a JSON object with these arrays:
{{
  "equipment": [
    {{"asset_id": "P101", "name": "Feed Pump", "type": "Pump", "location": "Unit-1", "department": "Operations"}}
  ],
  "failures": [
    {{"name": "Bearing Failure", "severity": "High", "equipment_id": "P101"}}
  ],
  "maintenance_events": [
    {{"event_id": "ME-001", "type": "Preventive", "description": "Oil change", "date": "2024-01-15", "technician": "John Smith", "equipment_id": "P101"}}
  ],
  "regulations": [
    {{"code": "OISD-116", "name": "Fire Protection", "category": "Safety"}}
  ],
  "persons": [
    {{"name": "John Smith", "role": "Maintenance Engineer"}}
  ],
  "dates": ["2024-01-15", "2024-03-22"],
  "compliance_references": ["ISO 9001:2015 Clause 8.5", "Factory Act Section 7B"]
}}

Rules:
- Extract ALL equipment IDs (e.g., P101, HX-202, T-301, Boiler-3, Pump A)
- Extract ALL failure modes, defects, breakdowns mentioned
- Extract maintenance dates, schedules, inspection dates
- Extract regulatory references (OISD, ISO, Factory Act, ASME, API)
- Extract engineer/technician names
- Return ONLY valid JSON, no markdown, no extra text

Document Text:
{text}
"""


@dataclass
class ExtractedEntities:
    """Container for all extracted entities."""
    equipment: List[Dict[str, Any]] = field(default_factory=list)
    failures: List[Dict[str, Any]] = field(default_factory=list)
    maintenance_events: List[Dict[str, Any]] = field(default_factory=list)
    regulations: List[Dict[str, Any]] = field(default_factory=list)
    persons: List[Dict[str, Any]] = field(default_factory=list)
    dates: List[str] = field(default_factory=list)
    compliance_references: List[str] = field(default_factory=list)

    @property
    def total_count(self) -> int:
        return (
            len(self.equipment) + len(self.failures) + len(self.maintenance_events)
            + len(self.regulations) + len(self.persons)
        )


class EntityExtractor:
    """
    Uses Google Gemini to extract structured industrial entities from text.
    Falls back to regex-based heuristic extraction when AI is unavailable.
    """

    def __init__(self):
        self._gemini = None
        self._init_gemini()

    def _init_gemini(self):
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GOOGLE_API_KEY)
            self._gemini = genai.GenerativeModel(settings.GEMINI_MODEL)
            logger.info("Entity extractor: Gemini configured")
        except Exception as exc:
            logger.warning(f"Gemini not available for entity extraction: {exc}")

    # ── Public API ─────────────────────────────────────────────────────────────

    def extract(self, text: str, chunk_size: int = 3000) -> ExtractedEntities:
        """
        Extract entities from document text.
        For long texts, processes in chunks and merges results.
        """
        if not text or not text.strip():
            return ExtractedEntities()

        # Process in chunks to stay within token limits
        if len(text) > chunk_size:
            return self._extract_chunked(text, chunk_size)

        return self._extract_single(text)

    # ── Internal ───────────────────────────────────────────────────────────────

    def _extract_single(self, text: str) -> ExtractedEntities:
        """Extract entities from a single text segment."""
        if self._gemini and settings.GOOGLE_API_KEY:
            result = self._extract_with_gemini(text)
            if result:
                return result

        # Fallback to regex
        return self._extract_with_regex(text)

    def _extract_chunked(self, text: str, chunk_size: int) -> ExtractedEntities:
        """Process long text in overlapping chunks and merge results."""
        chunks = [text[i : i + chunk_size] for i in range(0, len(text), chunk_size - 200)]
        merged = ExtractedEntities()
        seen_equipment = set()
        seen_failures = set()

        for chunk in chunks[:10]:  # Cap at 10 chunks to limit API calls
            result = self._extract_single(chunk)

            for eq in result.equipment:
                key = eq.get("asset_id", eq.get("name", ""))
                if key and key not in seen_equipment:
                    merged.equipment.append(eq)
                    seen_equipment.add(key)

            for f in result.failures:
                key = f.get("name", "")
                if key and key not in seen_failures:
                    merged.failures.append(f)
                    seen_failures.add(key)

            merged.maintenance_events.extend(result.maintenance_events)
            merged.regulations.extend(result.regulations)
            merged.persons.extend(result.persons)
            merged.dates.extend(result.dates)
            merged.compliance_references.extend(result.compliance_references)

        # Deduplicate
        merged.dates = list(set(merged.dates))
        merged.compliance_references = list(set(merged.compliance_references))

        return merged

    def _extract_with_gemini(self, text: str) -> Optional[ExtractedEntities]:
        """Use Gemini to extract entities. Returns None on failure."""
        try:
            prompt = EXTRACTION_PROMPT.format(text=text[:4000])
            response = self._gemini.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.1,
                    "max_output_tokens": 2048,
                    "response_mime_type": "application/json",
                },
            )
            raw = response.text.strip()

            # Strip markdown code fences if present
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)

            data = json.loads(raw)
            return ExtractedEntities(
                equipment=data.get("equipment", []),
                failures=data.get("failures", []),
                maintenance_events=data.get("maintenance_events", []),
                regulations=data.get("regulations", []),
                persons=data.get("persons", []),
                dates=data.get("dates", []),
                compliance_references=data.get("compliance_references", []),
            )
        except json.JSONDecodeError as exc:
            logger.warning(f"Gemini returned invalid JSON: {exc}")
            return None
        except Exception as exc:
            logger.error(f"Gemini entity extraction failed: {exc}")
            return None

    def _extract_with_regex(self, text: str) -> ExtractedEntities:
        """Heuristic regex-based entity extraction as fallback."""
        from backend.utils.helpers import extract_equipment_ids, extract_dates

        equipment_ids = extract_equipment_ids(text)
        equipment = [
            {"asset_id": eid, "name": eid, "type": "Unknown"}
            for eid in equipment_ids
        ]

        # Extract failure keywords
        failure_patterns = [
            r"(?:bearing|seal|impeller|shaft|rotor|leak|rupture|corrosion|"
            r"vibration|overheating|cavitation|blockage|erosion|fatigue)\s*(?:failure|fault|defect)?",
        ]
        failures = []
        seen = set()
        for pat in failure_patterns:
            for match in re.finditer(pat, text, re.IGNORECASE):
                name = match.group().strip().title()
                if name not in seen:
                    failures.append({"name": name, "severity": "Medium"})
                    seen.add(name)

        dates = extract_dates(text)

        # Extract regulation references
        reg_pattern = r"\b(?:OISD|ISO|IEC|ASME|API|NFPA|OSHA|Factory Act)\s*[-–]?\s*\d+(?:\.\d+)*(?::\d{4})?\b"
        compliance_refs = list(set(re.findall(reg_pattern, text, re.IGNORECASE)))

        return ExtractedEntities(
            equipment=equipment,
            failures=failures,
            dates=dates,
            compliance_references=compliance_refs,
        )
