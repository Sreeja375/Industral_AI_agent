"""
IndustrialBrain AI — Knowledge Graph Routes
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from backend.knowledge_graph.neo4j_client import get_neo4j_client
from backend.models import GraphResponse

router = APIRouter()


@router.get("/", response_model=GraphResponse)
def get_full_graph(limit: int = Query(default=200, le=500)):
    """
    Retrieve the full knowledge graph for visualisation.
    Returns nodes (Equipment, Failure, Maintenance, Regulation) and edges.
    """
    client = get_neo4j_client()
    data = client.get_graph_data(limit=limit)

    return GraphResponse(
        nodes=data.get("nodes", []),
        edges=data.get("edges", []),
        node_count=len(data.get("nodes", [])),
        edge_count=len(data.get("edges", [])),
    )


@router.get("/stats")
def get_graph_stats():
    """Get node and relationship counts in the knowledge graph."""
    client = get_neo4j_client()
    return {
        "available": client.is_available,
        "stats": client.get_stats() if client.is_available else {},
    }


@router.get("/equipment/{asset_id}")
def get_equipment_graph(asset_id: str):
    """Get all relationships for a specific equipment asset."""
    client = get_neo4j_client()
    if not client.is_available:
        raise HTTPException(503, "Knowledge graph is not available")
    return client.get_equipment_relationships(asset_id)


@router.get("/repeated-failures")
def get_repeated_failures(min_count: int = Query(default=2, ge=1)):
    """Find equipment with repeated failure modes in the graph."""
    client = get_neo4j_client()
    if not client.is_available:
        return {"repeated_failures": [], "note": "Neo4j not available"}
    failures = client.get_repeated_failures(min_count=min_count)
    return {"repeated_failures": failures}


@router.get("/search")
def search_graph(
    q: str = Query(..., min_length=2),
    node_type: Optional[str] = Query(default=None),
):
    """Full-text search across knowledge graph nodes."""
    client = get_neo4j_client()
    if not client.is_available:
        return {"results": [], "note": "Neo4j not available"}
    results = client.search_nodes(q, node_type=node_type)
    return {"query": q, "results": results}


@router.post("/setup-schema")
def setup_graph_schema():
    """Initialize Neo4j constraints and indexes."""
    client = get_neo4j_client()
    if not client.is_available:
        raise HTTPException(503, "Knowledge graph is not available")
    client.setup_schema()
    return {"message": "Schema set up successfully"}
