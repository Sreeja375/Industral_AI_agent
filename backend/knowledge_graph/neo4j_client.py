"""
IndustrialBrain AI — Neo4j Knowledge Graph Client
Manages connections, schema setup, and CRUD operations for the graph.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from backend.config import settings


class Neo4jClient:
    """
    Thread-safe Neo4j client with connection pooling via the official driver.
    Provides high-level methods for industrial knowledge graph operations.
    """

    def __init__(
        self,
        uri: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
    ):
        self.uri = uri or settings.NEO4J_URI
        self.user = user or settings.NEO4J_USER
        self.password = password or settings.NEO4J_PASSWORD
        self._driver = None
        self._available = False
        self._connect()

    # ── Connection ─────────────────────────────────────────────────────────────

    def _connect(self):
        try:
            from neo4j import GraphDatabase
            self._driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password),
                max_connection_lifetime=3600,
                max_connection_pool_size=50,
            )
            self._driver.verify_connectivity()
            self._available = True
            logger.info(f"Neo4j connected: {self.uri}")
        except Exception as exc:
            logger.warning(f"Neo4j not available ({exc}) — graph features disabled")
            self._available = False

    @property
    def is_available(self) -> bool:
        return self._available

    @contextmanager
    def _session(self):
        if not self._available:
            raise RuntimeError("Neo4j is not available")
        with self._driver.session() as session:
            yield session

    def close(self):
        if self._driver:
            self._driver.close()

    # ── Schema Setup ───────────────────────────────────────────────────────────

    def setup_schema(self):
        """Create constraints and indexes for the knowledge graph."""
        if not self._available:
            return

        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (e:Equipment) REQUIRE e.asset_id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (f:FailureMode) REQUIRE f.name IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (r:Regulation) REQUIRE r.code IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Person) REQUIRE p.name IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (d:Document) REQUIRE d.doc_id IS UNIQUE",
        ]
        indexes = [
            "CREATE INDEX IF NOT EXISTS FOR (e:Equipment) ON (e.name)",
            "CREATE INDEX IF NOT EXISTS FOR (e:Equipment) ON (e.type)",
            "CREATE INDEX IF NOT EXISTS FOR (m:MaintenanceEvent) ON (m.date)",
        ]

        with self._session() as session:
            for stmt in constraints + indexes:
                try:
                    session.run(stmt)
                except Exception as exc:
                    logger.warning(f"Schema stmt failed: {exc}")

        logger.info("Neo4j schema/indexes set up")

    # ── Equipment Nodes ────────────────────────────────────────────────────────

    def upsert_equipment(self, asset_id: str, name: str, props: Dict = None) -> str:
        """Create or update an Equipment node."""
        if not self._available:
            return asset_id
        props = props or {}
        with self._session() as session:
            session.run(
                """
                MERGE (e:Equipment {asset_id: $asset_id})
                SET e.name = $name, e.type = $type, e.location = $location,
                    e.department = $department, e.updated_at = datetime()
                """,
                asset_id=asset_id,
                name=name,
                type=props.get("type", "Unknown"),
                location=props.get("location", ""),
                department=props.get("department", ""),
            )
        return asset_id

    # ── Failure Mode Nodes ─────────────────────────────────────────────────────

    def upsert_failure(self, failure_name: str, severity: str = "Medium") -> str:
        if not self._available:
            return failure_name
        with self._session() as session:
            session.run(
                """
                MERGE (f:FailureMode {name: $name})
                SET f.severity = $severity
                """,
                name=failure_name,
                severity=severity,
            )
        return failure_name

    # ── Maintenance Event Nodes ────────────────────────────────────────────────

    def create_maintenance_event(
        self, event_id: str, event_type: str, description: str,
        date: Optional[str] = None, technician: Optional[str] = None,
    ) -> str:
        if not self._available:
            return event_id
        with self._session() as session:
            session.run(
                """
                MERGE (m:MaintenanceEvent {event_id: $event_id})
                SET m.type = $type, m.description = $description,
                    m.date = $date, m.technician = $technician
                """,
                event_id=event_id,
                type=event_type,
                description=description,
                date=date or "",
                technician=technician or "",
            )
        return event_id

    # ── Regulation Nodes ───────────────────────────────────────────────────────

    def upsert_regulation(self, code: str, name: str, category: str = "") -> str:
        if not self._available:
            return code
        with self._session() as session:
            session.run(
                """
                MERGE (r:Regulation {code: $code})
                SET r.name = $name, r.category = $category
                """,
                code=code,
                name=name,
                category=category,
            )
        return code

    # ── Document Nodes ─────────────────────────────────────────────────────────

    def upsert_document(self, doc_id: str, filename: str, doc_type: str = "") -> str:
        if not self._available:
            return doc_id
        with self._session() as session:
            session.run(
                """
                MERGE (d:Document {doc_id: $doc_id})
                SET d.filename = $filename, d.doc_type = $doc_type
                """,
                doc_id=doc_id,
                filename=filename,
                doc_type=doc_type,
            )
        return doc_id

    # ── Relationships ──────────────────────────────────────────────────────────

    def link_equipment_failure(self, asset_id: str, failure_name: str, doc_id: str = "") -> None:
        if not self._available:
            return
        with self._session() as session:
            session.run(
                """
                MATCH (e:Equipment {asset_id: $asset_id})
                MATCH (f:FailureMode {name: $failure_name})
                MERGE (e)-[r:HAS_FAILURE]->(f)
                SET r.doc_id = $doc_id, r.updated_at = datetime()
                """,
                asset_id=asset_id,
                failure_name=failure_name,
                doc_id=doc_id,
            )

    def link_equipment_maintenance(
        self, asset_id: str, event_id: str, doc_id: str = ""
    ) -> None:
        if not self._available:
            return
        with self._session() as session:
            session.run(
                """
                MATCH (e:Equipment {asset_id: $asset_id})
                MATCH (m:MaintenanceEvent {event_id: $event_id})
                MERGE (e)-[r:HAS_MAINTENANCE]->(m)
                SET r.doc_id = $doc_id
                """,
                asset_id=asset_id,
                event_id=event_id,
                doc_id=doc_id,
            )

    def link_equipment_regulation(self, asset_id: str, reg_code: str) -> None:
        if not self._available:
            return
        with self._session() as session:
            session.run(
                """
                MATCH (e:Equipment {asset_id: $asset_id})
                MATCH (r:Regulation {code: $reg_code})
                MERGE (e)-[:GOVERNED_BY]->(r)
                """,
                asset_id=asset_id,
                reg_code=reg_code,
            )

    def link_document_equipment(self, doc_id: str, asset_id: str) -> None:
        if not self._available:
            return
        with self._session() as session:
            session.run(
                """
                MATCH (d:Document {doc_id: $doc_id})
                MATCH (e:Equipment {asset_id: $asset_id})
                MERGE (d)-[:REFERENCES]->(e)
                """,
                doc_id=doc_id,
                asset_id=asset_id,
            )

    # ── Query Methods ──────────────────────────────────────────────────────────

    def get_graph_data(self, limit: int = 200) -> Dict[str, List]:
        """Return nodes and edges for visualisation."""
        if not self._available:
            return {"nodes": [], "edges": []}

        with self._session() as session:
            result = session.run(
                """
                MATCH (n)-[r]->(m)
                RETURN n, r, m
                LIMIT $limit
                """,
                limit=limit,
            )

            nodes: Dict[str, Dict] = {}
            edges: List[Dict] = []

            for record in result:
                n = record["n"]
                m = record["m"]
                rel = record["r"]

                for node in [n, m]:
                    nid = str(node.id)
                    if nid not in nodes:
                        props = dict(node.items())
                        label = list(node.labels)[0] if node.labels else "Node"
                        display = (
                            props.get("name")
                            or props.get("asset_id")
                            or props.get("filename")
                            or props.get("code")
                            or nid
                        )
                        nodes[nid] = {
                            "id": nid,
                            "label": display,
                            "type": label,
                            "properties": props,
                        }

                edges.append({
                    "source": str(n.id),
                    "target": str(m.id),
                    "relationship": rel.type,
                    "properties": dict(rel.items()),
                })

        return {"nodes": list(nodes.values()), "edges": edges}

    def get_equipment_relationships(self, asset_id: str) -> Dict:
        """Fetch all relationships for a specific equipment asset."""
        if not self._available:
            return {}
        with self._session() as session:
            result = session.run(
                """
                MATCH (e:Equipment {asset_id: $asset_id})-[r]->(n)
                RETURN type(r) as rel_type, labels(n) as node_labels,
                       properties(n) as props
                """,
                asset_id=asset_id,
            )
            rels = [dict(r) for r in result]
        return {"asset_id": asset_id, "relationships": rels}

    def search_nodes(self, query: str, node_type: Optional[str] = None) -> List[Dict]:
        """Full-text search across node properties."""
        if not self._available:
            return []
        label_filter = f":{node_type}" if node_type else ""
        with self._session() as session:
            result = session.run(
                f"""
                MATCH (n{label_filter})
                WHERE any(prop in keys(n) WHERE toLower(toString(n[prop])) CONTAINS toLower($query))
                RETURN n LIMIT 50
                """,
                query=query,
            )
            return [
                {
                    "id": str(r["n"].id),
                    "labels": list(r["n"].labels),
                    "properties": dict(r["n"].items()),
                }
                for r in result
            ]

    def get_repeated_failures(self, min_count: int = 2) -> List[Dict]:
        """Find equipment with repeated failure modes."""
        if not self._available:
            return []
        with self._session() as session:
            result = session.run(
                """
                MATCH (e:Equipment)-[:HAS_FAILURE]->(f:FailureMode)
                WITH e, count(f) as failure_count
                WHERE failure_count >= $min_count
                RETURN e.asset_id as asset_id, e.name as name, failure_count
                ORDER BY failure_count DESC
                """,
                min_count=min_count,
            )
            return [dict(r) for r in result]

    def get_stats(self) -> Dict[str, int]:
        """Return node and relationship counts."""
        if not self._available:
            return {}
        with self._session() as session:
            counts = {}
            for label in ["Equipment", "FailureMode", "MaintenanceEvent", "Regulation", "Document"]:
                r = session.run(f"MATCH (n:{label}) RETURN count(n) as c")
                counts[label.lower()] = r.single()["c"]
            r = session.run("MATCH ()-[r]->() RETURN count(r) as c")
            counts["relationships"] = r.single()["c"]
        return counts


# ── Singleton ─────────────────────────────────────────────────────────────────

_neo4j_client: Optional[Neo4jClient] = None


def get_neo4j_client() -> Neo4jClient:
    global _neo4j_client
    if _neo4j_client is None:
        _neo4j_client = Neo4jClient()
    return _neo4j_client
