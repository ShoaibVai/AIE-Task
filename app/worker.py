"""Celery worker configuration and document processing pipeline skeleton."""

from __future__ import annotations

import time
from typing import Any

from celery import Celery
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session_factory
from app.models import Document, ProcessingHistory

settings = get_settings()

celery_app = Celery(
    "doc_intel",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=False,
    task_default_queue="default",
    task_routes={
        "app.worker.run_ocr_page": {"queue": "ocr"},
        "app.worker.run_llm_stage": {"queue": "llm"},
    },
    broker_connection_retry_on_startup=True,
)


class PermanentProcessingError(Exception):
    """Non-retryable document error (corrupt, password-protected, oversize, etc.)."""


class TransientProcessingError(Exception):
    """Retryable error (network timeout, temporary service unavailability)."""


def record_history(
    db: Session,
    document_id: str,
    stage: str,
    status: str,
    duration_ms: int,
    attempt: int = 1,
    error: str | None = None,
) -> None:
    entry = ProcessingHistory(
        document_id=document_id,
        stage=stage,
        status=status,
        duration_ms=duration_ms,
        attempt=attempt,
        error=error,
    )
    db.add(entry)
    db.commit()


@celery_app.task(
    name="app.worker.process_document",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def process_document(self: Any, document_id: str) -> dict[str, Any]:
    """Entrypoint task for processing an uploaded document."""
    session_factory = get_session_factory()
    db = session_factory()
    attempt = (self.request.retries or 0) + 1
    t0 = time.perf_counter()

    try:
        doc = db.get(Document, document_id)
        if doc is None:
            return {"status": "not_found"}

        if doc.status == "completed" and doc.stage == "completed":
            return {"status": "already_completed"}

        doc.status = "processing"
        db.commit()

        # Phase 1 skeleton: record uploaded -> completed transition;
        # Phases 2-6 will plug in parse, segment, extract, ground, validate, embed, cross_check.
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        doc.stage = "parsed"
        record_history(db, document_id, "parsed", "ok", elapsed_ms, attempt=attempt)

        doc.status = "completed"
        doc.stage = "completed"
        db.commit()
        return {"status": "completed", "document_id": document_id}

    except PermanentProcessingError as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status = "failed"
            doc.error = str(exc)
            db.commit()
        record_history(db, document_id, "failed", "error", elapsed_ms, attempt=attempt, error=str(exc))
        return {"status": "failed", "error": str(exc)}

    except TransientProcessingError as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        record_history(
            db, document_id, "retry", "error", elapsed_ms, attempt=attempt, error=str(exc)
        )
        backoffs = [10, 60, 300]
        delay = backoffs[min(self.request.retries or 0, len(backoffs) - 1)]
        if (self.request.retries or 0) < 3 and not settings.celery_task_always_eager:
            raise self.retry(exc=exc, countdown=delay) from exc
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status = "failed"
            doc.error = str(exc)
            db.commit()
        return {"status": "failed", "error": str(exc)}

    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status = "failed"
            doc.error = str(exc)
            db.commit()
        record_history(db, document_id, "failed", "error", elapsed_ms, attempt=attempt, error=str(exc))
        return {"status": "failed", "error": str(exc)}

    finally:
        db.close()
