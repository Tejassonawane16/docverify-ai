"""DocVerify AI - AI service.

A separate, configurable service (US-18) that the backend calls for every uploaded document.
It extracts text (PDF parsing or OCR), classifies the document, extracts fields, checks them
against the knowledge base with RAG and returns a verification report with cited sources.
"""

import json
import logging
import threading
import time
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile, status

from app.config import get_settings
from app.knowledge import KnowledgeBaseError, get_knowledge_base
from app.langflow_client import LangflowClient
from app.llm import OllamaClient, get_llm
from app.pipeline import DOC_TYPES, Pipeline
from app.prompts import available_versions

log = logging.getLogger("ai-service")
MAX_BYTES = 11 * 1024 * 1024

state = {"knowledge_base": "starting", "model": "starting", "langflow": "not used", "error": None}


def _prepare() -> None:
    """Runs in the background so the service answers health checks immediately."""
    settings = get_settings()
    try:
        kb = get_knowledge_base()
        if settings.ingest_on_start:
            kb.ensure_indexed()
        state["knowledge_base"] = "ready"
    except Exception as exc:  # noqa: BLE001 - report any start-up problem on /status
        log.exception("Knowledge base could not be prepared")
        state["knowledge_base"], state["error"] = "error", str(exc)
    if settings.llm_provider == "langflow":
        threading.Thread(target=_prepare_langflow, daemon=True).start()
    if settings.llm_provider in ("ollama", "langflow") and settings.ollama_pull_on_start:
        # Ollama may start after this service, so try for a few minutes
        for attempt in range(20):
            try:
                log.info(
                    "Pulling model %s (the first start can take several minutes)",
                    settings.llm_model,
                )
                state["model"] = "downloading"
                OllamaClient(settings).pull_model()
                state["model"] = "ready"
                return
            except Exception as exc:  # noqa: BLE001
                log.warning("Model pull attempt %s failed: %s", attempt + 1, exc)
                state["model"] = f"not available: {exc}"
                time.sleep(15)
    else:
        state["model"] = "ready"


def _prepare_langflow() -> None:
    """Imports the DocVerify flow into Langflow and creates an API key (Langflow starts slowly)."""
    state["langflow"] = "starting"
    for attempt in range(40):
        try:
            LangflowClient(get_settings()).setup()
            state["langflow"] = "ready"
            return
        except Exception as exc:  # noqa: BLE001
            log.info("Langflow not ready yet (attempt %s): %s", attempt + 1, exc)
            state["langflow"] = f"not available: {exc}"
            time.sleep(15)


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_prepare, daemon=True).start()
    yield


app = FastAPI(title="DocVerify AI - AI Service", version="0.3.0", lifespan=lifespan)


def check_token(x_service_token: str | None = Header(None)) -> None:
    expected = get_settings().service_token
    if expected and x_service_token != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token"
        )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ai-service"}


@app.get("/status", dependencies=[Depends(check_token)])
def service_status() -> dict:
    return {**state, "prompt_versions": available_versions()}


@app.get("/config", dependencies=[Depends(check_token)])
def config() -> dict:
    """Current AI configuration (US-18). Secrets are never returned."""
    return get_settings().public()


@app.post("/verify", dependencies=[Depends(check_token)])
def verify(
    file: UploadFile = File(...),
    declared_type: str = Form("other"),
    context: str = Form("{}"),
    check_date: date | None = Form(None),
) -> dict:
    """Verifies one document and returns the report (US-07 to US-12)."""
    if declared_type not in DOC_TYPES:
        raise HTTPException(status_code=422, detail=f"declared_type must be one of {DOC_TYPES}")
    try:
        ctx = json.loads(context)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="context must be JSON") from exc
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large")
    if state["knowledge_base"] == "starting":
        raise HTTPException(status_code=503, detail="The knowledge base is still being indexed")
    pipeline = Pipeline(get_llm(), get_knowledge_base())
    return pipeline.run(data, file.content_type or "", declared_type, ctx, check_date)


# ----------------------------------------------------------- knowledge base (US-17)


@app.get("/kb/documents", dependencies=[Depends(check_token)])
def kb_documents() -> list[dict]:
    return get_knowledge_base().overview()


@app.post("/kb/documents", status_code=201, dependencies=[Depends(check_token)])
def kb_upload(file: UploadFile = File(...)) -> dict:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large")
    try:
        doc, chunks = get_knowledge_base().add_file(file.filename or "document.md", data)
    except (KnowledgeBaseError, UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "source_id": doc.source_id,
        "title": doc.title,
        "version": doc.version,
        "chunks": chunks,
    }


@app.delete("/kb/documents/{source_id}", status_code=204, dependencies=[Depends(check_token)])
def kb_delete(source_id: str) -> None:
    try:
        get_knowledge_base().remove(source_id)
    except KnowledgeBaseError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/kb/reindex", dependencies=[Depends(check_token)])
def kb_reindex() -> dict:
    counts = get_knowledge_base().reindex_all()
    return {"documents": len(counts), "chunks": sum(counts.values()), "per_document": counts}


@app.get("/kb/search", dependencies=[Depends(check_token)])
def kb_search(
    q: str = Query(..., min_length=2, max_length=300), top_k: int = Query(4, ge=1, le=20)
) -> list[dict]:
    """Shows what the retrieval step finds for a question (useful for testing and Phase 4)."""
    return [s.as_dict() for s in get_knowledge_base().retrieve([q], top_k)]
