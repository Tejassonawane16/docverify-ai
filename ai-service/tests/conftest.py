import os
import tempfile
from pathlib import Path

# Offline settings: mock LLM, hash embeddings and an in-memory Qdrant (set before app import)
_tmp = tempfile.mkdtemp(prefix="docverify-ai-test-")
os.environ.update(
    {
        "LLM_PROVIDER": "mock",
        "EMBEDDING_PROVIDER": "hash",
        "QDRANT_URL": ":memory:",
        "KB_STORAGE_DIR": f"{_tmp}/kb",
        "OLLAMA_PULL_ON_START": "false",
        "SERVICE_TOKEN": "",
    }
)

import pytest  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.knowledge import KnowledgeBase, reset_knowledge_base  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def sample(name: str) -> bytes:
    return (SAMPLES / name).read_bytes()


@pytest.fixture()
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("KB_STORAGE_DIR", str(tmp_path / "kb"))
    get_settings.cache_clear()
    reset_knowledge_base()
    yield get_settings()
    get_settings.cache_clear()
    reset_knowledge_base()


@pytest.fixture()
def kb(settings):
    k = KnowledgeBase(settings)
    k.ensure_indexed()
    return k
