"""
IndustrialBrain AI — Industrial RAG Assistant Agent
Retrieval-Augmented Generation for industrial Q&A with citations.
Uses LangChain + FAISS/ChromaDB + Google Gemini.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from loguru import logger

from backend.config import settings
from backend.core.vector_store import get_vector_store, SearchResult
from backend.models import QueryRequest, QueryResponse, SourceCitation


RAG_SYSTEM_PROMPT = """You are IndustrialBrain AI, an expert industrial knowledge assistant specializing in:
- Equipment maintenance and operations
- Failure analysis and root cause investigation  
- Safety compliance and regulatory standards
- Industrial SOPs and engineering procedures

You answer questions based STRICTLY on the provided context documents.
If the context doesn't contain enough information, say so clearly.
Always cite which document/section your answer comes from.
Provide structured, actionable answers suitable for industrial engineers and operations teams.

Be precise, technical, and safety-conscious. Format answers with clear sections when appropriate.
"""

RAG_USER_PROMPT = """Context Documents:
{context}

Question: {question}

Instructions:
1. Answer based only on the context provided above
2. Cite the source document name for each key fact
3. If asking about maintenance procedures, list steps clearly
4. If asking about safety/compliance, highlight critical requirements
5. Include a confidence assessment at the end
6. Format: Answer → Key Points → Sources Used → Confidence Level

Answer:"""


class RAGAgent:
    """
    Industrial RAG Agent that:
    1. Retrieves semantically similar chunks from vector store
    2. Constructs a grounded prompt with context
    3. Generates a cited answer using Gemini
    4. Returns structured response with confidence score
    """

    def __init__(self):
        self.vector_store = get_vector_store()
        self._gemini = None
        self._langchain_llm = None
        self._init_llm()

    def _init_llm(self):
        """Initialise Gemini LLM."""
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GOOGLE_API_KEY)
            self._gemini = genai.GenerativeModel(
                settings.GEMINI_MODEL,
                system_instruction=RAG_SYSTEM_PROMPT,
            )
            logger.info("RAG Agent: Gemini initialised")
        except Exception as exc:
            logger.warning(f"Gemini not available for RAG: {exc}")

    # ── Public API ─────────────────────────────────────────────────────────────

    def query(self, request: QueryRequest) -> QueryResponse:
        """
        Process a user question and return a grounded, cited answer.
        """
        start_ms = time.time() * 1000

        session_id = request.session_id or str(uuid.uuid4())

        # 1. Retrieve relevant chunks
        results = self.vector_store.search(
            query=request.question,
            top_k=request.top_k,
            filters=request.filters,
        )

        if not results:
            return QueryResponse(
                question=request.question,
                answer=(
                    "I couldn't find relevant information in the uploaded documents. "
                    "Please upload relevant industrial documents first, or rephrase your question."
                ),
                confidence_score=0.0,
                sources=[],
                latency_ms=int(time.time() * 1000 - start_ms),
                session_id=session_id,
            )

        # 2. Build context string
        context = self._build_context(results)

        # 3. Generate answer
        answer = self._generate_answer(request.question, context)

        # 4. Compute confidence
        confidence = self._compute_confidence(results, answer)

        # 5. Build source citations
        sources = self._build_citations(results)

        latency = int(time.time() * 1000 - start_ms)

        logger.info(
            f"RAG query answered in {latency}ms | "
            f"sources={len(sources)} | confidence={confidence:.2f}"
        )

        return QueryResponse(
            question=request.question,
            answer=answer,
            confidence_score=confidence,
            sources=sources,
            latency_ms=latency,
            session_id=session_id,
        )

    def get_similar_questions(self, question: str) -> List[str]:
        """Suggest similar questions based on indexed content."""
        # This is a simple heuristic — in production use an LLM to generate
        templates = [
            f"What are the maintenance procedures for {question.split()[-1]}?",
            f"What failures are associated with {question.split()[-1]}?",
            f"What compliance requirements apply to {question.split()[-1]}?",
        ]
        return templates[:3]

    # ── Internal ───────────────────────────────────────────────────────────────

    def _build_context(self, results: List[SearchResult]) -> str:
        """Format retrieved chunks into a numbered context block."""
        parts = []
        for i, result in enumerate(results, 1):
            page_info = f" (Page {result.page_number})" if result.page_number else ""
            parts.append(
                f"[Document {i}: {result.document_name}{page_info}]\n"
                f"{result.content}\n"
                f"[Relevance Score: {result.score:.3f}]"
            )
        return "\n\n---\n\n".join(parts)

    def _generate_answer(self, question: str, context: str) -> str:
        """Generate answer using Gemini with context."""
        if not self._gemini:
            return self._fallback_answer(question, context)

        try:
            prompt = RAG_USER_PROMPT.format(context=context, question=question)
            response = self._gemini.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.2,
                    "max_output_tokens": 2048,
                    "top_p": 0.8,
                },
            )
            return response.text.strip()
        except Exception as exc:
            logger.error(f"Gemini generation failed: {exc}", exc_info=True)
            return self._fallback_answer(question, context)

    def _fallback_answer(self, question: str, context: str) -> str:
        """Simple keyword-match answer when LLM is unavailable."""
        return (
            f"Based on the retrieved documents:\n\n{context[:1000]}\n\n"
            f"[Note: AI answer generation is currently unavailable. "
            f"Please configure GOOGLE_API_KEY for full AI responses.]"
        )

    def _compute_confidence(
        self, results: List[SearchResult], answer: str
    ) -> float:
        """
        Estimate answer confidence based on:
        - Average retrieval score of top-k results
        - Whether the answer contains uncertainty markers
        """
        if not results:
            return 0.0

        avg_score = sum(r.score for r in results) / len(results)

        # Penalise if answer contains uncertainty language
        uncertainty_phrases = [
            "i don't know", "not found", "no information",
            "cannot find", "unclear", "not available",
        ]
        uncertainty_penalty = sum(
            0.1 for phrase in uncertainty_phrases
            if phrase in answer.lower()
        )

        confidence = max(0.0, min(1.0, avg_score - uncertainty_penalty))
        return round(confidence, 3)

    def _build_citations(self, results: List[SearchResult]) -> List[SourceCitation]:
        """Build citation objects from search results."""
        seen_docs = set()
        citations = []
        for result in results:
            # Deduplicate citations by document + page
            key = f"{result.document_id}:{result.page_number}"
            if key not in seen_docs:
                citations.append(SourceCitation(
                    document_id=result.document_id,
                    document_name=result.document_name,
                    chunk_content=result.content[:300] + "…" if len(result.content) > 300 else result.content,
                    page_number=result.page_number,
                    relevance_score=round(result.score, 3),
                ))
                seen_docs.add(key)
        return citations


# ── Singleton ─────────────────────────────────────────────────────────────────

_rag_agent: Optional[RAGAgent] = None


def get_rag_agent() -> RAGAgent:
    global _rag_agent
    if _rag_agent is None:
        _rag_agent = RAGAgent()
    return _rag_agent
