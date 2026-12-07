"""Generate embeddings via local Ollama."""

from __future__ import annotations

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class EmbeddingError(Exception):
    pass


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    base = getattr(settings, "OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = getattr(settings, "OLLAMA_EMBED_MODEL", "nomic-embed-text")
    vectors: list[list[float]] = []
    for text in texts:
        try:
            resp = requests.post(
                f"{base}/api/embeddings",
                json={"model": model, "prompt": text},
                timeout=120,
            )
            resp.raise_for_status()
            data = resp.json()
            emb = data.get("embedding")
            if not emb:
                raise EmbeddingError(f"Ollama returned no embedding: {data}")
            vectors.append(emb)
        except requests.RequestException as exc:
            raise EmbeddingError(
                f"Ollama embedding failed ({model}). Is Ollama running? {exc}"
            ) from exc
    return vectors


def embed_query(text: str) -> list[float]:
    vectors = embed_texts([text])
    return vectors[0]
