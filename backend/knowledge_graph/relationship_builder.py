"""
IndustrialBrain AI — Knowledge Graph Relationship Builder
Orchestrates entity extraction → Neo4j graph population pipeline.
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional

from loguru import logger

from backend.knowledge_graph.entity_extractor import EntityExtractor, ExtractedEntities
from backend.knowledge_graph.neo4j_client import get_neo4j_client


class RelationshipBuilder:
    """
    Takes extracted entities and builds corresponding nodes + relationships
    in the Neo4j knowledge graph.
    """

    def __init__(self):
        self.extractor = EntityExtractor()
        self.neo4j = get_neo4j_client()

    # ── Public API ─────────────────────────────────────────────────────────────

    def build_from_document(
        self,
        text: str,
        doc_id: str,
        filename: str,
        doc_type: str = "General",
    ) -> ExtractedEntities:
        """
        Extract entities from text and populate the knowledge graph.
        Returns the extracted entities for storage in SQLite.
        """
        logger.info(f"Building knowledge graph for: {filename}")

        # 1. Extract entities
        entities = self.extractor.extract(text)
        logger.info(
            f"Extracted: {len(entities.equipment)} equipment, "
            f"{len(entities.failures)} failures, "
            f"{len(entities.maintenance_events)} maintenance events"
        )

        if not self.neo4j.is_available:
            logger.warning("Neo4j unavailable — skipping graph population")
            return entities

        # 2. Create document node
        self.neo4j.upsert_document(doc_id, filename, doc_type)

        # 3. Create equipment nodes + link to document
        for eq in entities.equipment:
            asset_id = eq.get("asset_id") or eq.get("name", f"EQ-{uuid.uuid4().hex[:6]}")
            self.neo4j.upsert_equipment(
                asset_id=asset_id,
                name=eq.get("name", asset_id),
                props={
                    "type": eq.get("type", "Unknown"),
                    "location": eq.get("location", ""),
                    "department": eq.get("department", ""),
                },
            )
            self.neo4j.link_document_equipment(doc_id, asset_id)

        # 4. Create failure nodes + link to equipment
        for failure in entities.failures:
            failure_name = failure.get("name", "Unknown Failure")
            self.neo4j.upsert_failure(
                failure_name=failure_name,
                severity=failure.get("severity", "Medium"),
            )
            # Link to equipment if reference available
            eq_id = failure.get("equipment_id")
            if eq_id:
                self.neo4j.link_equipment_failure(eq_id, failure_name, doc_id)
            elif entities.equipment:
                # Heuristically link to first equipment in document
                first_eq = entities.equipment[0].get("asset_id", entities.equipment[0].get("name"))
                if first_eq:
                    self.neo4j.link_equipment_failure(first_eq, failure_name, doc_id)

        # 5. Create maintenance events + link to equipment
        for event in entities.maintenance_events:
            event_id = event.get("event_id") or f"ME-{uuid.uuid4().hex[:8]}"
            self.neo4j.create_maintenance_event(
                event_id=event_id,
                event_type=event.get("type", "General"),
                description=event.get("description", ""),
                date=event.get("date"),
                technician=event.get("technician"),
            )
            eq_id = event.get("equipment_id")
            if eq_id:
                self.neo4j.link_equipment_maintenance(eq_id, event_id, doc_id)

        # 6. Create regulation nodes + link to equipment
        for reg in entities.regulations:
            self.neo4j.upsert_regulation(
                code=reg.get("code", ""),
                name=reg.get("name", ""),
                category=reg.get("category", ""),
            )
            # Link all equipment in document to this regulation
            for eq in entities.equipment:
                asset_id = eq.get("asset_id") or eq.get("name")
                if asset_id:
                    self.neo4j.link_equipment_regulation(asset_id, reg.get("code", ""))

        logger.info(f"Knowledge graph updated for document: {doc_id}")
        return entities

    def get_graph_summary(self) -> Dict:
        """Return a summary of the current knowledge graph state."""
        stats = self.neo4j.get_stats() if self.neo4j.is_available else {}
        return {
            "available": self.neo4j.is_available,
            "stats": stats,
        }
