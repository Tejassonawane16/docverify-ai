"""Splits knowledge-base documents into chunks for the vector database.

Documents are first split at Markdown headings so that a chunk never mixes two topics.
Sections longer than CHUNK_SIZE characters are split again at paragraph or line breaks,
with CHUNK_OVERLAP characters repeated between neighbouring chunks so that a sentence at a
border is not lost. Every chunk starts with the document title and section heading, which
gives the embedding model the context of the text.
"""

import re
from dataclasses import dataclass, field

HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$", re.M)


@dataclass
class KBDocument:
    source_id: str
    title: str
    version: str
    category: str
    updated: str
    body: str
    filename: str = ""
    meta: dict = field(default_factory=dict)


@dataclass
class Chunk:
    chunk_id: str
    source_id: str
    title: str
    version: str
    category: str
    section: str
    text: str
    position: int

    @property
    def embed_text(self) -> str:
        return f"{self.title} – {self.section}\n{self.text}"

    def payload(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "source_id": self.source_id,
            "title": self.title,
            "version": self.version,
            "category": self.category,
            "section": self.section,
            "text": self.text,
            "position": self.position,
        }


def parse_document(text: str, filename: str) -> KBDocument:
    """Reads the optional header between --- lines (id, title, version, category, updated)."""
    meta: dict[str, str] = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip().lower()] = value.strip()
        body = text[m.end() :]
    stem = re.sub(r"\.[^.]+$", "", filename)
    source_id = re.sub(r"[^a-z0-9-]+", "-", meta.get("id", stem).lower()).strip("-") or "document"
    title = meta.get("title") or (HEADING.search(body).group(2) if HEADING.search(body) else stem)
    return KBDocument(
        source_id=source_id,
        title=title,
        version=meta.get("version", "1.0"),
        category=meta.get("category", "general"),
        updated=meta.get("updated", ""),
        body=body.strip(),
        filename=filename,
        meta=meta,
    )


def _sections(body: str) -> list[tuple[str, str]]:
    """Returns (heading path, text) pairs, for example ("2. Academic requirements", "...")."""
    sections, path = [], {}
    last_end, last_heading = 0, ""
    for m in HEADING.finditer(body):
        text = body[last_end : m.start()].strip()
        if text:
            sections.append((last_heading, text))
        level = len(m.group(1))
        path = {k: v for k, v in path.items() if k < level}
        path[level] = m.group(2)
        # Use the most specific heading, with its parent for level-3 headings
        keys = sorted(path)
        last_heading = " › ".join(path[k] for k in keys[-2:]) if level == 3 else path[level]
        last_end = m.end()
    tail = body[last_end:].strip()
    if tail:
        sections.append((last_heading, tail))
    return sections


def _split_long(text: str, size: int, overlap: int) -> list[str]:
    if len(text) <= size:
        return [text]
    units = [u for u in re.split(r"\n\s*\n|\n(?=[-*|]|\d+\.)", text) if u.strip()]
    pieces, current = [], ""
    for unit in units:
        unit = unit.strip()
        while len(unit) > size:  # a single very long paragraph: cut at a sentence end
            cut = unit.rfind(". ", 0, size)
            cut = cut + 1 if cut > size // 2 else size
            units_head, unit = unit[:cut], unit[cut:].strip()
            if current:
                pieces.append(current)
                current = ""
            pieces.append(units_head)
        if current and len(current) + len(unit) + 1 > size:
            pieces.append(current)
            current = current[-overlap:] if overlap else ""
            # start the overlap at a word boundary
            current = current[current.find(" ") + 1 :] if " " in current else current
        current = f"{current}\n{unit}".strip() if current else unit
    if current:
        pieces.append(current)
    return pieces


def chunk_document(doc: KBDocument, size: int = 800, overlap: int = 120) -> list[Chunk]:
    chunks: list[Chunk] = []
    for heading, text in _sections(doc.body):
        for piece in _split_long(text, size, overlap):
            n = len(chunks) + 1
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.source_id}#{n}",
                    source_id=doc.source_id,
                    title=doc.title,
                    version=doc.version,
                    category=doc.category,
                    section=heading or doc.title,
                    text=piece,
                    position=n,
                )
            )
    return chunks
