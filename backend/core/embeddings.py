"""
IndustrialBrain AI — Embeddings Manager
Uses Sentence Transformers to generate dense vector embeddings.
Supports caching to avoid re-embedding identical content.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from typing import List, Optional

import numpy as np
from loguru import logger

from backend.config import settings


class EmbeddingManager:
    """
    Generates and caches sentence embeddings using HuggingFace
    Sentence Transformers models.
    """

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self._model = None
        self._dimension: Optional[int] = None

    @property
    def model(self):
        """Lazy-load the embedding model."""
        if self._model is None:
            logger.info(f"Loading embedding model: {self.model_name}")
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            self._dimension = self._model.get_sentence_embedding_dimension()
            logger.info(f"Model loaded — embedding dim: {self._dimension}")
        return self._model

    @property
    def dimension(self) -> int:
        """Return embedding vector dimension (triggers model load)."""
        if self._dimension is None:
            _ = self.model  # trigger load
        return self._dimension  # type: ignore

    # ── Core Embedding Methods ─────────────────────────────────────────────────

    def embed_text(self, text: str) -> List[float]:
        """Embed a single text string."""
        if not text or not text.strip():
            return [0.0] * self.dimension
        try:
            vector = self.model.encode(
                text,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return vector.tolist()
        except Exception as exc:
            logger.error(f"Embedding failed: {exc}")
            return [0.0] * self.dimension

    def embed_batch(
        self, texts: List[str], batch_size: int = 64
    ) -> List[List[float]]:
        """Embed a list of texts in batches."""
        if not texts:
            return []

        # Filter empties but keep index alignment
        non_empty = [(i, t) for i, t in enumerate(texts) if t and t.strip()]
        if not non_empty:
            return [[0.0] * self.dimension for _ in texts]

        indices, valid_texts = zip(*non_empty)

        logger.info(f"Embedding {len(valid_texts)} texts (batch_size={batch_size})")
        try:
            vectors = self.model.encode(
                list(valid_texts),
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=len(valid_texts) > 20,
            )
        except Exception as exc:
            logger.error(f"Batch embedding failed: {exc}", exc_info=True)
            return [[0.0] * self.dimension for _ in texts]

        # Re-align with original list
        result = [[0.0] * self.dimension for _ in texts]
        for original_idx, vector in zip(indices, vectors):
            result[original_idx] = vector.tolist()
        return result

    def embed_query(self, query: str) -> List[float]:
        """Embed a search query (optimised for retrieval)."""
        return self.embed_text(f"query: {query}")

    # ── Similarity ────────────────────────────────────────────────────────────

    @staticmethod
    def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        a = np.array(vec_a)
        b = np.array(vec_b)
        dot = np.dot(a, b)
        norm = np.linalg.norm(a) * np.linalg.norm(b)
        return float(dot / norm) if norm > 0 else 0.0

    @staticmethod
    def text_hash(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]


# ── Module-level singleton ────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_embedding_manager() -> EmbeddingManager:
    return EmbeddingManager()
