"""Text embeddings for the knowledge base and the search queries.

fastembed runs a small ONNX model (BAAI/bge-small-en-v1.5, 384 dimensions) on the CPU, so
no data is sent to an external service. "hash" is an offline fallback without a model,
used by the automated tests and the CI pipeline.
"""

import hashlib
import math
import re

import httpx

from app.config import Settings, get_settings

TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


class Embedder:
    name = "base"
    dim = 0

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class FastEmbedEmbedder(Embedder):
    name = "fastembed"

    def __init__(self, settings: Settings):
        from fastembed import TextEmbedding

        self.model_name = settings.embedding_model
        self._model = TextEmbedding(
            settings.embedding_model, cache_dir=settings.embedding_cache_dir
        )
        self.dim = len(next(iter(self._model.embed(["dimension probe"]))))

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._model.query_embed(text))).tolist()


class OllamaEmbedder(Embedder):
    name = "ollama"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.model_name = settings.embedding_model
        self._transport = transport
        self.dim = len(self.embed_documents(["dimension probe"])[0])

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        with httpx.Client(timeout=120, transport=self._transport) as client:
            r = client.post(
                f"{self.settings.ollama_url}/api/embed",
                json={"model": self.model_name, "input": texts},
            )
            r.raise_for_status()
        return r.json()["embeddings"]


class HashEmbedder(Embedder):
    """Bag-of-words vectors made with a hash function. Purely lexical, but deterministic."""

    name = "hash"
    model_name = "hashing-384"

    def __init__(self, dim: int = 384):
        self.dim = dim

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = TOKEN.findall(text.lower())
        grams = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:], strict=False)]
        for g in grams:
            h = int.from_bytes(hashlib.md5(g.encode()).digest()[:8], "big")  # noqa: S324 - not security
            vec[h % self.dim] += 1.0 if (h >> 63) == 0 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


def make_embedder(settings: Settings | None = None) -> Embedder:
    settings = settings or get_settings()
    provider = settings.embedding_provider.lower()
    if provider == "fastembed":
        return FastEmbedEmbedder(settings)
    if provider == "ollama":
        return OllamaEmbedder(settings)
    if provider == "hash":
        return HashEmbedder()
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {settings.embedding_provider}")
