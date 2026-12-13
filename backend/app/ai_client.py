"""Connection to the separate AI service (Phase 3).

After an upload the backend answers immediately and runs the verification in the
background: status Uploaded -> Processing -> In review. The AI result is only a
recommendation; the final decision is always made by a reviewer (US-15).
"""

import json
import logging
import time

import httpx

from app.audit import log_action
from app.config import get_settings
from app.database import SessionLocal
from app.models import DocStatus, Document
from app.storage import file_path

log = logging.getLogger("docverify.ai")

# The AI's "needs_review" corresponds to the reviewer decision "needs_more_info"
AI_TO_DECISION = {"verified": "verified", "needs_review": "needs_more_info", "rejected": "rejected"}


class AIServiceError(RuntimeError):
    pass


def ai_request(method: str, path: str, **kwargs) -> httpx.Response:
    """Calls the AI service with the shared service token."""
    settings = get_settings()
    headers = {"X-Service-Token": settings.ai_service_token} if settings.ai_service_token else {}
    timeout = kwargs.pop("timeout", 30.0)
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.request(
                method, f"{settings.ai_service_url}{path}", headers=headers, **kwargs
            )
    except httpx.HTTPError as exc:
        raise AIServiceError(f"AI service not reachable: {exc}") from exc
    return r


def call_verify(
    content: bytes, filename: str, content_type: str, doc_type: str, context: dict
) -> dict:
    """Sends one document to POST /verify. Retries while the knowledge base is still loading."""
    settings = get_settings()
    for attempt in range(4):
        r = ai_request(
            "POST",
            "/verify",
            files={"file": (filename, content, content_type)},
            data={"declared_type": doc_type, "context": json.dumps(context)},
            timeout=settings.ai_timeout_seconds,
        )
        if r.status_code == 503 and attempt < 3:
            time.sleep(10)
            continue
        if r.status_code != 200:
            raise AIServiceError(f"AI service answered {r.status_code}: {r.text[:200]}")
        return r.json()
    raise AIServiceError("AI service is not ready")


def _context(db, doc: Document) -> dict:
    """Data for the cross-document checks (US-11): the account name and the fields the AI
    already extracted from the applicant's other current documents."""
    others = []
    for other in doc.owner.documents:
        if other.id == doc.id or not other.is_current or not other.ai_report:
            continue
        fields = {
            k: v.get("value")
            for k, v in (other.ai_report.get("fields") or {}).items()
            if isinstance(v, dict) and v.get("value")
        }
        if fields:
            others.append({"doc_type": other.doc_type.value, "fields": fields})
    return {"applicant_name": doc.owner.full_name, "other_documents": others}


def verify_document(doc_id: int) -> None:
    """Background task: runs the AI verification for one document and stores the report."""
    with SessionLocal() as db:
        doc = db.get(Document, doc_id)
        if doc is None or not doc.is_current:
            return
        doc.status = DocStatus.processing
        db.commit()
        started = time.perf_counter()
        try:
            content = file_path(doc.stored_filename).read_bytes()
            report = call_verify(
                content,
                doc.original_filename,
                doc.content_type,
                doc.doc_type.value,
                _context(db, doc),
            )
            doc.ai_recommendation = report.get("decision")
            doc.ai_confidence = report.get("confidence")
            doc.ai_report = report
            details = f"{doc.ai_recommendation} ({doc.ai_confidence})"
            result = "success"
        except (AIServiceError, OSError, ValueError) as exc:
            log.warning("AI verification of document %s failed: %s", doc_id, exc)
            doc.ai_recommendation = None
            doc.ai_confidence = None
            doc.ai_report = {
                "status": "failed",
                "summary": "The AI verification could not be completed. Please review this document manually.",
                "warnings": [str(exc)[:300]],
            }
            details, result = str(exc)[:200], "failure"
        # Only move on if no reviewer decided in the meantime
        if doc.status == DocStatus.processing:
            doc.status = DocStatus.in_review
        db.commit()
        ms = round((time.perf_counter() - started) * 1000)
        log_action(db, "ai_verification", None, "document", doc.id, result, f"{details}; {ms} ms")
