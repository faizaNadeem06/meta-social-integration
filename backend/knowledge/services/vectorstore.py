"""Vector store: Chroma local by default; Pinecone when API key is set."""

from __future__ import annotations

import logging
import math
import uuid
from pathlib import Path
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)


def use_pinecone() -> bool:
    return bool(getattr(settings, "PINECONE_API_KEY", "").strip())


def _chroma_path() -> Path:
    path = Path(getattr(settings, "CHROMA_PERSIST_DIR", settings.BASE_DIR / "chroma_data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _collection_name() -> str:
    return getattr(settings, "VECTOR_COLLECTION", "business_knowledge")


def upsert_chunks(
    *,
    document_id: int,
    user_id: int,
    filename: str,
    texts: list[str],
    embeddings: list[list[float]],
) -> int:
    if len(texts) != len(embeddings):
        raise ValueError("texts and embeddings length mismatch")
    if use_pinecone():
        return _pinecone_upsert(document_id, user_id, filename, texts, embeddings)
    if _chroma_available():
        return _chroma_upsert(document_id, user_id, filename, texts, embeddings)
    return _local_upsert(document_id, user_id, filename, texts, embeddings)


def delete_document(document_id: int, user_id: int) -> None:
    if use_pinecone():
        _pinecone_delete(document_id, user_id)
    elif _chroma_available():
        _chroma_delete(document_id, user_id)
    else:
        _local_delete(document_id, user_id)


def query_similar(
    *,
    user_id: int,
    query_embedding: list[float],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    if use_pinecone():
        return _pinecone_query(user_id, query_embedding, top_k)
    if _chroma_available():
        return _chroma_query(user_id, query_embedding, top_k)
    return _local_query(user_id, query_embedding, top_k)


def _local_upsert(
    document_id: int,
    user_id: int,
    filename: str,
    texts: list[str],
    embeddings: list[list[float]],
) -> int:
    store = _load_local_store()
    items = [
        item
        for item in store.get("items", [])
        if not (
            int(item.get("document_id", -1)) == int(document_id)
            and int(item.get("user_id", -1)) == int(user_id)
        )
    ]
    for i, (text, emb) in enumerate(zip(texts, embeddings)):
        items.append(
            {
                "id": f"doc{document_id}_chunk{i}_{uuid.uuid4().hex[:8]}",
                "document_id": document_id,
                "user_id": user_id,
                "filename": filename,
                "chunk_index": i,
                "text": text,
                "embedding": emb,
            }
        )
    store["items"] = items
    _save_local_store(store)
    return len(texts)


def _local_delete(document_id: int, user_id: int) -> None:
    store = _load_local_store()
    store["items"] = [
        item
        for item in store.get("items", [])
        if not (
            int(item.get("document_id", -1)) == int(document_id)
            and int(item.get("user_id", -1)) == int(user_id)
        )
    ]
    _save_local_store(store)


def _local_query(
    user_id: int, query_embedding: list[float], top_k: int
) -> list[dict[str, Any]]:
    store = _load_local_store()
    scored: list[dict[str, Any]] = []
    for item in store.get("items", []):
        if int(item.get("user_id", -1)) != int(user_id):
            continue
        score = cosine_similarity(query_embedding, item.get("embedding") or [])
        scored.append(
            {
                "text": item.get("text", ""),
                "filename": item.get("filename", ""),
                "document_id": item.get("document_id"),
                "score": score,
            }
        )
    scored.sort(key=lambda x: x.get("score") or 0, reverse=True)
    return scored[:top_k]


def _chroma_available() -> bool:
    try:
        import chromadb  # noqa: F401

        return True
    except ImportError:
        return False


def _chroma_client():
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    return chromadb.PersistentClient(
        path=str(_chroma_path()),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _local_json_path() -> Path:
    path = _chroma_path() / "local_store.json"
    return path


def _load_local_store() -> dict:
    path = _local_json_path()
    if not path.exists():
        return {"items": []}
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def _save_local_store(data: dict) -> None:
    import json

    path = _local_json_path()
    path.write_text(json.dumps(data), encoding="utf-8")


def _chroma_upsert(
    document_id: int,
    user_id: int,
    filename: str,
    texts: list[str],
    embeddings: list[list[float]],
) -> int:
    client = _chroma_client()
    collection = client.get_or_create_collection(
        name=_collection_name(),
        metadata={"hnsw:space": "cosine"},
    )
    ids = [f"doc{document_id}_chunk{i}_{uuid.uuid4().hex[:8]}" for i in range(len(texts))]
    metadatas = [
        {
            "document_id": document_id,
            "user_id": user_id,
            "filename": filename,
            "chunk_index": i,
        }
        for i in range(len(texts))
    ]
    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return len(texts)


def _chroma_delete(document_id: int, user_id: int) -> None:
    client = _chroma_client()
    try:
        collection = client.get_collection(name=_collection_name())
    except Exception:
        return
    try:
        result = collection.get(where={"document_id": int(document_id)})
        ids = []
        for i, meta in zip(result.get("ids") or [], result.get("metadatas") or []):
            if meta and int(meta.get("user_id", -1)) == int(user_id):
                ids.append(i)
        if ids:
            collection.delete(ids=ids)
    except Exception as exc:
        logger.warning("Chroma delete failed for doc %s: %s", document_id, exc)


def _chroma_query(
    user_id: int, query_embedding: list[float], top_k: int
) -> list[dict[str, Any]]:
    client = _chroma_client()
    try:
        collection = client.get_collection(name=_collection_name())
    except Exception:
        return []
    try:
        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where={"user_id": user_id},
            include=["documents", "metadatas", "distances"],
        )
    except Exception:
        # Some Chroma versions struggle with where on int; fetch more then filter
        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=max(top_k * 5, 20),
            include=["documents", "metadatas", "distances"],
        )

    docs = (result.get("documents") or [[]])[0]
    metas = (result.get("metadatas") or [[]])[0]
    dists = (result.get("distances") or [[]])[0]
    out: list[dict[str, Any]] = []
    for doc, meta, dist in zip(docs, metas, dists):
        if meta and int(meta.get("user_id", -1)) != int(user_id):
            continue
        out.append(
            {
                "text": doc or "",
                "filename": (meta or {}).get("filename", ""),
                "document_id": (meta or {}).get("document_id"),
                "score": 1.0 - float(dist) if dist is not None else 0.0,
            }
        )
        if len(out) >= top_k:
            break
    return out


def _pinecone_index():
    from pinecone import Pinecone

    api_key = settings.PINECONE_API_KEY
    index_name = getattr(settings, "PINECONE_INDEX_NAME", "business-knowledge")
    pc = Pinecone(api_key=api_key)
    return pc.Index(index_name)


def _pinecone_upsert(
    document_id: int,
    user_id: int,
    filename: str,
    texts: list[str],
    embeddings: list[list[float]],
) -> int:
    index = _pinecone_index()
    vectors = []
    for i, (text, emb) in enumerate(zip(texts, embeddings)):
        vectors.append(
            {
                "id": f"u{user_id}-d{document_id}-c{i}-{uuid.uuid4().hex[:6]}",
                "values": emb,
                "metadata": {
                    "document_id": document_id,
                    "user_id": user_id,
                    "filename": filename,
                    "chunk_index": i,
                    "text": text[:3500],
                },
            }
        )
    # batch upsert
    batch = 50
    for start in range(0, len(vectors), batch):
        index.upsert(vectors=vectors[start : start + batch])
    return len(vectors)


def _pinecone_delete(document_id: int, user_id: int) -> None:
    index = _pinecone_index()
    try:
        index.delete(
            filter={
                "document_id": {"$eq": document_id},
                "user_id": {"$eq": user_id},
            }
        )
    except Exception as exc:
        logger.warning("Pinecone delete failed: %s", exc)


def _pinecone_query(
    user_id: int, query_embedding: list[float], top_k: int
) -> list[dict[str, Any]]:
    index = _pinecone_index()
    result = index.query(
        vector=query_embedding,
        top_k=top_k,
        include_metadata=True,
        filter={"user_id": {"$eq": user_id}},
    )
    out: list[dict[str, Any]] = []
    for match in result.get("matches") or []:
        meta = match.get("metadata") or {}
        out.append(
            {
                "text": meta.get("text", ""),
                "filename": meta.get("filename", ""),
                "document_id": meta.get("document_id"),
                "score": float(match.get("score") or 0.0),
            }
        )
    return out


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)
