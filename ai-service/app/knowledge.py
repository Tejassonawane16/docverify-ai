"""The knowledge base (US-17): ingestion into the vector database and retrieval with sources.

Built-in documents are copied once into a writable folder. Admins can then add, replace or
delete documents; each change re-indexes only that document (its old chunks are deleted).
"""

import json
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

from app.chunking import KBDocument, chunk_document, parse_document
from app.config import Settings, get_settings
from app.embeddings import Embedder, make_embedder
from app.vectorstore import VectorStore

ALLOWED_SUFFIXES = {".md", ".txt", ".pdf"}


class KnowledgeBaseError(ValueError):
    pass


@dataclass
class Source:
    """One retrieved chunk, cited in reports as S1, S2, ..."""

    id: str
    chunk_id: str
    source_id: str
    title: str
    version: str
    section: str
    text: str
    score: float

    def citation(self) -> str:
        return f"{self.title} (v{self.version}), {self.section}"

    def as_dict(self) -> dict:
        return {**self.__dict__, "score": round(self.score, 4), "citation": self.citation()}


class KnowledgeBase:
    def __init__(self, settings: Settings, embedder: Embedder | None = None):
        self.settings = settings
        self.storage = Path(settings.kb_storage_dir)
        self.embedder = embedder or make_embedder(settings)
        self.store = VectorStore(settings.qdrant_url, settings.qdrant_collection)
        self.store.ensure_collection(self.embedder.dim)
        self._lock = threading.Lock()

    # ---------- files ----------
    def seed(self) -> None:
        """Copies the built-in documents into the writable folder the first time."""
        self.storage.mkdir(parents=True, exist_ok=True)
        if any(self.storage.iterdir()):
            return
        for f in Path(self.settings.knowledge_base_dir).iterdir():
            if f.suffix in ALLOWED_SUFFIXES | {".json"} and f.name.lower() != "readme.md":
                shutil.copy2(f, self.storage / f.name)

    def policy(self) -> dict:
        for folder in (self.storage, Path(self.settings.knowledge_base_dir)):
            path = folder / "policy.json"
            if path.is_file():
                return json.loads(path.read_text(encoding="utf-8"))
        raise KnowledgeBaseError("policy.json not found in the knowledge base")

    def _read(self, path: Path) -> KBDocument:
        if path.suffix == ".pdf":
            from app.extraction import extract_text

            text = extract_text(path.read_bytes(), "application/pdf").text
        else:
            text = path.read_text(encoding="utf-8")
        return parse_document(text, path.name)

    def documents(self) -> list[KBDocument]:
        if not self.storage.is_dir():
            return []
        files = sorted(
            p
            for p in self.storage.iterdir()
            if p.suffix in ALLOWED_SUFFIXES and p.name.lower() != "readme.md"
        )
        return [self._read(p) for p in files]

    # ---------- indexing ----------
    def index_document(self, doc: KBDocument) -> int:
        chunks = chunk_document(doc, self.settings.chunk_size, self.settings.chunk_overlap)
        vectors = self.embedder.embed_documents([c.embed_text for c in chunks])
        with self._lock:
            self.store.delete_source(doc.source_id)
            self.store.upsert(chunks, vectors)
        return len(chunks)

    def reindex_all(self) -> dict[str, int]:
        """Rebuilds the whole index, for example after changing the chunk size or the model."""
        with self._lock:
            self.store.client.delete_collection(self.store.collection)
            self.store.ensure_collection(self.embedder.dim)
        return {d.source_id: self.index_document(d) for d in self.documents()}

    def ensure_indexed(self) -> None:
        self.seed()
        indexed = self.store.sources()
        for doc in self.documents():
            if doc.source_id not in indexed:
                self.index_document(doc)

    def add_file(self, filename: str, data: bytes) -> tuple[KBDocument, int]:
        name = Path(filename).name
        suffix = Path(name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES | {".json"}:
            raise KnowledgeBaseError("Allowed file types: .md, .txt, .pdf (and policy.json)")
        if suffix == ".json":
            if name != "policy.json":
                raise KnowledgeBaseError("Only policy.json can be uploaded as JSON")
            json.loads(data.decode("utf-8"))  # validate
        self.storage.mkdir(parents=True, exist_ok=True)
        path = self.storage / name
        path.write_bytes(data)
        if suffix == ".json":
            return KBDocument("policy", "Policy parameters", "-", "rules", "", ""), 0
        doc = self._read(path)
        # A new file with the same id replaces the old one
        for other in self.storage.iterdir():
            if other != path and other.suffix in ALLOWED_SUFFIXES:
                if self._read(other).source_id == doc.source_id:
                    other.unlink()
        return doc, self.index_document(doc)

    def remove(self, source_id: str) -> None:
        found = False
        for path in list(self.storage.iterdir()):
            if path.suffix in ALLOWED_SUFFIXES and self._read(path).source_id == source_id:
                path.unlink()
                found = True
        if not found:
            raise KnowledgeBaseError(f"Unknown document: {source_id}")
        with self._lock:
            self.store.delete_source(source_id)

    def overview(self) -> list[dict]:
        counts = self.store.sources()
        return [
            {
                "source_id": d.source_id,
                "title": d.title,
                "version": d.version,
                "category": d.category,
                "updated": d.updated,
                "filename": d.filename,
                "chunks": counts.get(d.source_id, 0),
            }
            for d in self.documents()
        ]

    # ---------- retrieval ----------
    def search(
        self, query: str, top_k: int | None = None, source_id: str | None = None
    ) -> list[tuple[float, dict]]:
        return self.store.search(
            self.embedder.embed_query(query), top_k or self.settings.top_k, source_id
        )

    @staticmethod
    def to_sources(hits: list[tuple[float, dict]]) -> list[Source]:
        """Numbers the chunks S1, S2, ... in the order given (best first)."""
        return [
            Source(
                id=f"S{i}",
                chunk_id=p["chunk_id"],
                source_id=p["source_id"],
                title=p["title"],
                version=p["version"],
                section=p["section"],
                text=p["text"],
                score=score,
            )
            for i, (score, p) in enumerate(hits, start=1)
        ]

    def retrieve(self, queries: list[str], top_k: int | None = None) -> list[Source]:
        """Searches once per query and merges the results (best score per chunk)."""
        best: dict[str, tuple[float, dict]] = {}
        for q in queries:
            for score, payload in self.search(q, top_k):
                cid = payload["chunk_id"]
                if cid not in best or score > best[cid][0]:
                    best[cid] = (score, payload)
        return self.to_sources(sorted(best.values(), key=lambda x: x[0], reverse=True))


_kb: KnowledgeBase | None = None
_kb_lock = threading.Lock()


def get_knowledge_base() -> KnowledgeBase:
    global _kb
    with _kb_lock:
        if _kb is None:
            _kb = KnowledgeBase(get_settings())
        return _kb


def reset_knowledge_base() -> None:
    global _kb
    with _kb_lock:
        _kb = None
