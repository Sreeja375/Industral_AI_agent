"""
IndustrialBrain AI — Smart Text Chunker
Splits document text into semantically meaningful chunks with overlap.
Supports sentence-aware splitting to avoid breaking mid-thought.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from loguru import logger

from backend.config import settings


@dataclass
class TextChunk:
    """A single text chunk with metadata."""
    chunk_index: int
    content: str
    page_number: Optional[int] = None
    start_char: int = 0
    end_char: int = 0
    token_count: int = 0
    metadata: dict = field(default_factory=dict)


class SmartChunker:
    """
    Semantic-aware text chunker that:
    1. Splits on sentence boundaries where possible.
    2. Maintains configurable overlap between chunks.
    3. Preserves page context metadata.
    4. Handles industrial document structures (numbered lists, tables).
    """

    # Sentence boundary patterns
    SENTENCE_ENDS = re.compile(
        r'(?<=[.!?])\s+(?=[A-Z])|(?<=\n)\s*\n',
        re.MULTILINE,
    )

    # Section header detection
    SECTION_HEADER = re.compile(
        r'^(?:\d+\.?\s+|[A-Z]{2,}\s*:|\*\*|#{1,3}\s)',
        re.MULTILINE,
    )

    def __init__(
        self,
        chunk_size: int = None,
        chunk_overlap: int = None,
    ):
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

    # ── Public API ─────────────────────────────────────────────────────────────

    def chunk_document(
        self,
        pages: List[dict],
        full_text: Optional[str] = None,
    ) -> List[TextChunk]:
        """
        Chunk a parsed document. Uses page-by-page chunking when page info is
        available, otherwise falls back to full-text chunking.
        """
        if pages and len(pages) > 1:
            return self._chunk_by_pages(pages)
        text = full_text or (pages[0]["content"] if pages else "")
        return self._chunk_text(text, page_number=1)

    def chunk_text(self, text: str, page_number: int = 1) -> List[TextChunk]:
        """Chunk a single text string."""
        return self._chunk_text(text, page_number=page_number)

    # ── Internal ───────────────────────────────────────────────────────────────

    def _chunk_by_pages(self, pages: List[dict]) -> List[TextChunk]:
        """Chunk each page independently and maintain global chunk index."""
        all_chunks: List[TextChunk] = []
        global_index = 0

        for page_data in pages:
            page_num = page_data.get("page_number", 1)
            content = page_data.get("content", "")
            if not content.strip():
                continue

            page_chunks = self._chunk_text(content, page_number=page_num)
            for chunk in page_chunks:
                chunk.chunk_index = global_index
                all_chunks.append(chunk)
                global_index += 1

        return all_chunks

    def _chunk_text(self, text: str, page_number: int = 1) -> List[TextChunk]:
        """
        Split text into overlapping chunks using sentence boundaries.
        """
        if not text or not text.strip():
            return []

        # Split into sentences / natural units
        sentences = self._split_into_sentences(text)
        chunks: List[TextChunk] = []
        current_chunk: List[str] = []
        current_len = 0
        chunk_index = 0
        char_offset = 0

        for sentence in sentences:
            sentence_len = len(sentence)

            # If adding this sentence would exceed chunk size, flush current chunk
            if current_len + sentence_len > self.chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunks.append(TextChunk(
                    chunk_index=chunk_index,
                    content=chunk_text.strip(),
                    page_number=page_number,
                    start_char=char_offset,
                    end_char=char_offset + len(chunk_text),
                    token_count=self._approx_tokens(chunk_text),
                ))
                chunk_index += 1
                char_offset += len(chunk_text)

                # Overlap: keep last N chars worth of sentences
                overlap_text = self._get_overlap(current_chunk)
                current_chunk = [overlap_text] if overlap_text else []
                current_len = len(overlap_text)

            current_chunk.append(sentence)
            current_len += sentence_len

        # Flush remaining
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append(TextChunk(
                chunk_index=chunk_index,
                content=chunk_text.strip(),
                page_number=page_number,
                start_char=char_offset,
                end_char=char_offset + len(chunk_text),
                token_count=self._approx_tokens(chunk_text),
            ))

        logger.debug(
            f"Chunked {len(text)} chars → {len(chunks)} chunks "
            f"(size={self.chunk_size}, overlap={self.chunk_overlap})"
        )
        return chunks

    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences, respecting industrial document structure."""
        # Split on sentence boundaries
        parts = self.SENTENCE_ENDS.split(text)

        # Further split any part that is still too long
        result = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if len(part) <= self.chunk_size:
                result.append(part)
            else:
                # Hard-split by character count
                for i in range(0, len(part), self.chunk_size - self.chunk_overlap):
                    sub = part[i : i + self.chunk_size]
                    if sub:
                        result.append(sub)
        return result

    def _get_overlap(self, sentences: List[str]) -> str:
        """Return the trailing portion of sentences for overlap."""
        overlap_budget = self.chunk_overlap
        overlap_parts = []
        for sent in reversed(sentences):
            if len(sent) <= overlap_budget:
                overlap_parts.insert(0, sent)
                overlap_budget -= len(sent)
            else:
                overlap_parts.insert(0, sent[-overlap_budget:])
                break
            if overlap_budget <= 0:
                break
        return " ".join(overlap_parts)

    @staticmethod
    def _approx_tokens(text: str) -> int:
        """Approximate token count (4 chars ≈ 1 token)."""
        return max(1, len(text) // 4)
