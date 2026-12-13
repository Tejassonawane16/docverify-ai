"""Qdrant vector database access: store chunk embeddings and search by similarity."""

import uuid

from qdrant_client import QdrantClient, models

from app.chunking import Chunk

NAMESPACE = uuid.UUID("6f1c2b8e-1d0a-4f3e-9a51-3b6d2c7e9f10")


class VectorStore:
    def __init__(self, url: str, collection: str):
        self.collection = collection
        self.client = (
            QdrantClient(location=":memory:") if url == ":memory:" else QdrantClient(url=url)
        )

    def ensure_collection(self, dim: int) -> None:
        """Creates the collection; recreates it if the embedding size changed (new model)."""
        if self.client.collection_exists(self.collection):
            info = self.client.get_collection(self.collection)
            size = info.config.params.vectors.size
            if size == dim:
                return
            self.client.delete_collection(self.collection)
        self.client.create_collection(
            self.collection,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
        )
        self.client.create_payload_index(
            self.collection, "source_id", field_schema=models.PayloadSchemaType.KEYWORD
        )

    def _source_filter(self, source_id: str) -> models.Filter:
        return models.Filter(
            must=[models.FieldCondition(key="source_id", match=models.MatchValue(value=source_id))]
        )

    def delete_source(self, source_id: str) -> None:
        self.client.delete(
            self.collection,
            points_selector=models.FilterSelector(filter=self._source_filter(source_id)),
        )

    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        points = [
            models.PointStruct(
                id=str(uuid.uuid5(NAMESPACE, c.chunk_id)), vector=v, payload=c.payload()
            )
            for c, v in zip(chunks, vectors, strict=True)
        ]
        if points:
            self.client.upsert(self.collection, points=points, wait=True)

    def count(self, source_id: str | None = None) -> int:
        flt = self._source_filter(source_id) if source_id else None
        return self.client.count(self.collection, count_filter=flt, exact=True).count

    def search(
        self, vector: list[float], top_k: int, source_id: str | None = None
    ) -> list[tuple[float, dict]]:
        """Most similar chunks; with source_id only chunks of that document (metadata filter)."""
        result = self.client.query_points(
            self.collection,
            query=vector,
            limit=top_k,
            with_payload=True,
            query_filter=self._source_filter(source_id) if source_id else None,
        )
        return [(p.score, p.payload) for p in result.points]

    def sources(self) -> dict[str, int]:
        """Number of chunks per source document."""
        counts: dict[str, int] = {}
        offset = None
        while True:
            points, offset = self.client.scroll(
                self.collection, limit=256, offset=offset, with_payload=["source_id"]
            )
            for p in points:
                sid = p.payload["source_id"]
                counts[sid] = counts.get(sid, 0) + 1
            if offset is None:
                return counts
