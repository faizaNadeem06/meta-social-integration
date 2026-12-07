"""Process uploaded documents into embeddings."""

from __future__ import annotations

import logging

from knowledge.models import KnowledgeDocument
from knowledge.services.chunk import chunk_text
from knowledge.services.embeddings import EmbeddingError, embed_texts
from knowledge.services.extract import extract_text
from knowledge.services.vectorstore import delete_document, upsert_chunks

logger = logging.getLogger(__name__)


def process_document(document_id: int) -> None:
    try:
        doc = KnowledgeDocument.objects.get(pk=document_id)
    except KnowledgeDocument.DoesNotExist:
        return

    doc.status = KnowledgeDocument.STATUS_PROCESSING
    doc.error = ""
    doc.save(update_fields=["status", "error", "updated_at"])

    try:
        text = extract_text(doc.file.path)
        if not text.strip():
            raise ValueError("No extractable text found in the document.")

        chunks = chunk_text(text)
        if not chunks:
            raise ValueError("Document produced no chunks.")

        embeddings = embed_texts(chunks)
        # Replace any previous vectors for this document
        delete_document(doc.id, doc.user_id)
        count = upsert_chunks(
            document_id=doc.id,
            user_id=doc.user_id,
            filename=doc.filename,
            texts=chunks,
            embeddings=embeddings,
        )
        doc.chunk_count = count
        doc.status = KnowledgeDocument.STATUS_READY
        doc.error = ""
        doc.save(update_fields=["chunk_count", "status", "error", "updated_at"])
    except (EmbeddingError, ValueError, OSError) as exc:
        logger.exception("Failed processing document %s", document_id)
        doc.status = KnowledgeDocument.STATUS_FAILED
        doc.error = str(exc)
        doc.chunk_count = 0
        doc.save(update_fields=["status", "error", "chunk_count", "updated_at"])
    except Exception as exc:  # noqa: BLE001 — mark failed for any unexpected error
        logger.exception("Unexpected error processing document %s", document_id)
        doc.status = KnowledgeDocument.STATUS_FAILED
        doc.error = str(exc)
        doc.save(update_fields=["status", "error", "updated_at"])


def remove_document(doc: KnowledgeDocument) -> None:
    delete_document(doc.id, doc.user_id)
    if doc.file:
        doc.file.delete(save=False)
    doc.delete()
