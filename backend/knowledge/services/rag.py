"""RAG pipeline: retrieve from vector store + generate via Ollama."""

from __future__ import annotations

import logging
from typing import Any

import requests
from django.conf import settings

from knowledge.services.embeddings import EmbeddingError, embed_query
from knowledge.services.prompts import BUSINESS_SYSTEM_PROMPT, build_rag_user_prompt
from knowledge.services.vectorstore import query_similar

logger = logging.getLogger(__name__)


class RAGError(Exception):
    pass


def retrieve(user_id: int, question: str, top_k: int = 5) -> list[dict[str, Any]]:
    try:
        embedding = embed_query(question)
    except EmbeddingError as exc:
        raise RAGError(str(exc)) from exc
    return query_similar(user_id=user_id, query_embedding=embedding, top_k=top_k)


def chat_ollama(system: str, user: str) -> str:
    base = getattr(settings, "OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = getattr(settings, "OLLAMA_CHAT_MODEL", "llama3.2")
    try:
        resp = requests.post(
            f"{base}/api/chat",
            json={
                "model": model,
                "stream": False,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "options": {"temperature": 0.2},
            },
            timeout=180,
        )
        resp.raise_for_status()
        data = resp.json()
        content = ((data.get("message") or {}).get("content") or "").strip()
        if not content:
            raise RAGError(f"Empty response from Ollama model {model}")
        return content
    except requests.RequestException as exc:
        raise RAGError(
            f"Ollama chat failed ({model}). Is Ollama running with the model pulled? {exc}"
        ) from exc


def answer(question: str, *, user_id: int | None = None) -> dict[str, Any]:
    """
    Generate a business RAG answer.
    If user_id is None, search across all users' documents (messaging auto-reply).
    For multi-tenant messaging we pass the page owner's user id when known.
    """
    q = (question or "").strip()
    if not q:
        return {
            "answer": "Please ask a question about our business.",
            "sources": [],
        }

    # When user_id is None, try each document owner — for messaging we should pass owner.
    if user_id is None:
        from knowledge.models import KnowledgeDocument

        owner_ids = list(
            KnowledgeDocument.objects.filter(status=KnowledgeDocument.STATUS_READY)
            .values_list("user_id", flat=True)
            .distinct()
        )
        contexts: list[dict[str, Any]] = []
        for oid in owner_ids:
            contexts.extend(retrieve(oid, q, top_k=3))
        # keep top by score
        contexts = sorted(contexts, key=lambda c: c.get("score") or 0, reverse=True)[:5]
    else:
        contexts = retrieve(user_id, q, top_k=5)

    prompt = build_rag_user_prompt(q, contexts)
    try:
        text = chat_ollama(BUSINESS_SYSTEM_PROMPT, prompt)
    except RAGError as exc:
        logger.exception("RAG generation failed")
        return {
            "answer": (
                "I'm having trouble accessing our knowledge assistant right now. "
                "Please try again shortly."
            ),
            "sources": contexts,
            "error": str(exc),
        }

    return {"answer": text, "sources": contexts}
