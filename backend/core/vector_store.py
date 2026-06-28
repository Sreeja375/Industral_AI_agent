"""
IndustrialBrain AI — Vector Store Manager
Supports FAISS (default) and ChromaDB as vector backends.
Handles add, search, delete, and persistence operations.
"""

from __future__ import annotations

import json
import os
import pickle
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from loguru import logger

from backend.config import settings
from backend.core.embeddings import get_embedding_manager


@dataclass
class SearchResult:
    """A single vector search result."""
    chunk_id: str
    document_id: str
    document_name: str
    content: str
    page_number: Optional[int]
    score: float
    metadata: Dict[str, Any]


# ── Abstract Base ─────────────────────────────────────────────────────────────

class VectorStoreBase(ABC):
    @abstractmethod
    def add_chunks(self, chunks: List[Dict]) -> List[str]: ...

    @abstractmethod
    def search(self, query: str, top_k: int = 5, filters: Optional[Dict] = None) -> List[SearchResult]: ...

    @abstractmethod
    def delete_document(self, document_id: str) -> int: ...

    @abstractmethod
    def get_stats(self) -> Dict[str, Any]: ...


# ── FAISS Implementation ──────────────────────────────────────────────────────

class FAISSVectorStore(VectorStoreBase):
    """
    FAISS-based vector store with metadata stored as JSON alongside the index.
    Thread-safe for reads; use external locking for concurrent writes.
    """

    INDEX_FILE = "index.faiss"
    META_FILE = "metadata.json"

    def __init__(self, index_path: Optional[str] = None):
        self.index_path = Path(index_path or settings.FAISS_INDEX_PATH)
        self.index_path.mkdir(parents=True, exist_ok=True)
        self.embedder = get_embedding_manager()
        self._index = None
        self._metadata: List[Dict] = []
        self._load()

    # ── Persistence ────────────────────────────────────────────────────────────

    def _load(self):
        """Load existing FAISS index and metadata from disk."""
        import faiss

        idx_path = self.index_path / self.INDEX_FILE
        meta_path = self.index_path / self.META_FILE

        if idx_path.exists() and meta_path.exists():
            try:
                self._index = faiss.read_index(str(idx_path))
                with open(meta_path, "r") as f:
                    self._metadata = json.load(f)
                logger.info(f"FAISS loaded: {self._index.ntotal} vectors, {len(self._metadata)} entries")
            except Exception as exc:
                logger.warning(f"Failed to load FAISS index: {exc} — starting fresh")
                self._init_index()
        else:
            self._init_index()

    def _init_index(self):
        """Create a new flat L2 FAISS index."""
        import faiss
        dim = self.embedder.dimension
        self._index = faiss.IndexFlatIP(dim)  # Inner Product = cosine similarity (normalised)
        self._metadata = []
        logger.info(f"FAISS index initialised (dim={dim})")

    def _save(self):
        """Persist index and metadata to disk."""
        import faiss
        faiss.write_index(self._index, str(self.index_path / self.INDEX_FILE))
        with open(self.index_path / self.META_FILE, "w") as f:
            json.dump(self._metadata, f)

    # ── Operations ─────────────────────────────────────────────────────────────

    def add_chunks(self, chunks: List[Dict]) -> List[str]:
        """
        Add chunks to the FAISS index.
        Each chunk dict must have: id, document_id, document_name, content,
        page_number, metadata.
        Returns list of chunk IDs added.
        """
        if not chunks:
            return []

        texts = [c["content"] for c in chunks]
        embeddings = self.embedder.embed_batch(texts)

        vectors = np.array(embeddings, dtype="float32")
        self._index.add(vectors)

        for chunk in chunks:
            self._metadata.append({
                "chunk_id": chunk["id"],
                "document_id": chunk["document_id"],
                "document_name": chunk.get("document_name", ""),
                "content": chunk["content"],
                "page_number": chunk.get("page_number"),
                "metadata": chunk.get("metadata", {}),
            })

        self._save()
        logger.info(f"Added {len(chunks)} chunks to FAISS (total: {self._index.ntotal})")
        return [c["id"] for c in chunks]

    def search(
        self, query: str, top_k: int = 5, filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        """Search for the top-k most relevant chunks."""
        if self._index.ntotal == 0:
            return []

        query_vec = np.array([self.embedder.embed_query(query)], dtype="float32")
        k = min(top_k * 3, self._index.ntotal)  # over-fetch to allow post-filtering

        scores, indices = self._index.search(query_vec, k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._metadata):
                continue
            meta = self._metadata[idx]

            # Apply filters
            if filters:
                if "document_id" in filters and meta["document_id"] != filters["document_id"]:
                    continue

            results.append(SearchResult(
                chunk_id=meta["chunk_id"],
                document_id=meta["document_id"],
                document_name=meta["document_name"],
                content=meta["content"],
                page_number=meta.get("page_number"),
                score=float(score),
                metadata=meta.get("metadata", {}),
            ))

            if len(results) >= top_k:
                break

        return results

    def delete_document(self, document_id: str) -> int:
        """Remove all chunks for a document (rebuild index without them)."""
        original_count = len(self._metadata)
        keep = [m for m in self._metadata if m["document_id"] != document_id]
        removed = original_count - len(keep)

        if removed == 0:
            return 0

        # Rebuild index
        self._init_index()
        if keep:
            texts = [m["content"] for m in keep]
            embeddings = self.embedder.embed_batch(texts)
            vectors = np.array(embeddings, dtype="float32")
            self._index.add(vectors)
        self._metadata = keep
        self._save()
        logger.info(f"Removed {removed} chunks for document {document_id}")
        return removed

    def get_stats(self) -> Dict[str, Any]:
        return {
            "backend": "faiss",
            "total_vectors": self._index.ntotal if self._index else 0,
            "total_metadata": len(self._metadata),
            "index_path": str(self.index_path),
            "embedding_model": self.embedder.model_name,
            "embedding_dim": self.embedder.dimension,
        }


# ── ChromaDB Implementation ───────────────────────────────────────────────────

class ChromaVectorStore(VectorStoreBase):
    """ChromaDB-backed vector store."""

    COLLECTION_NAME = "industrialbrain_chunks"

    def __init__(self, persist_dir: Optional[str] = None):
        import chromadb
        persist = persist_dir or settings.CHROMA_PERSIST_DIR
        self.client = chromadb.PersistentClient(path=persist)
        self.embedder = get_embedding_manager()
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(f"ChromaDB collection: {self.COLLECTION_NAME} ({self.collection.count()} docs)")

    def add_chunks(self, chunks: List[Dict]) -> List[str]:
        if not chunks:
            return []
        ids = [c["id"] for c in chunks]
        texts = [c["content"] for c in chunks]
        embeddings = self.embedder.embed_batch(texts)
        metadatas = [
            {
                "document_id": c["document_id"],
                "document_name": c.get("document_name", ""),
                "page_number": str(c.get("page_number", 0)),
            }
            for c in chunks
        ]
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        return ids

    def search(
        self, query: str, top_k: int = 5, filters: Optional[Dict] = None
    ) -> List[SearchResult]:
        query_emb = self.embedder.embed_query(query)
        where = None
        if filters and "document_id" in filters:
            where = {"document_id": filters["document_id"]}

        results = self.collection.query(
            query_embeddings=[query_emb],
            n_results=min(top_k, self.collection.count()),
            where=where,
        )

        search_results = []
        for i, (doc_id, text, meta, dist) in enumerate(
            zip(
                results["ids"][0],
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            )
        ):
            search_results.append(SearchResult(
                chunk_id=doc_id,
                document_id=meta["document_id"],
                document_name=meta.get("document_name", ""),
                content=text,
                page_number=int(meta.get("page_number", 0)) or None,
                score=1.0 - dist,  # Convert distance to similarity
                metadata=meta,
            ))
        return search_results

    def delete_document(self, document_id: str) -> int:
        existing = self.collection.get(where={"document_id": document_id})
        ids = existing["ids"]
        if ids:
            self.collection.delete(ids=ids)
        return len(ids)

    def get_stats(self) -> Dict[str, Any]:
        return {
            "backend": "chromadb",
            "total_vectors": self.collection.count(),
            "collection": self.COLLECTION_NAME,
        }


# ── Factory ────────────────────────────────────────────────────────────────────

_vector_store_instance: Optional[VectorStoreBase] = None


def get_vector_store() -> VectorStoreBase:
    """Return the configured vector store singleton."""
    global _vector_store_instance
    if _vector_store_instance is None:
        store_type = settings.VECTOR_STORE_TYPE.lower()
        if store_type == "chromadb":
            _vector_store_instance = ChromaVectorStore()
        else:
            _vector_store_instance = FAISSVectorStore()
        logger.info(f"Vector store initialised: {store_type}")
    return _vector_store_instance
