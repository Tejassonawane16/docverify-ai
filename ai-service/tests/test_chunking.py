from app.chunking import chunk_document, parse_document

DOC = """---
id: test-rules
title: Test rules
version: 2.0
category: rules
---
# Test rules

## 1. Short section
One short paragraph.

## 2. Long section
""" + "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(6))


def test_header_is_parsed():
    doc = parse_document(DOC, "test.md")
    assert (doc.source_id, doc.title, doc.version, doc.category) == (
        "test-rules",
        "Test rules",
        "2.0",
        "rules",
    )


def test_file_without_header_uses_file_name_and_heading():
    doc = parse_document("# My Title\n\nText", "My File.md")
    assert doc.source_id == "my-file" and doc.title == "My Title" and doc.version == "1.0"


def test_chunks_follow_sections_and_size_limit():
    chunks = chunk_document(parse_document(DOC, "test.md"), size=400, overlap=60)
    assert chunks[0].section == "1. Short section" and chunks[0].text == "One short paragraph."
    long_chunks = [c for c in chunks if c.section == "2. Long section"]
    assert len(long_chunks) > 2
    assert all(len(c.text) <= 400 + 60 for c in chunks)
    assert [c.chunk_id for c in chunks][:2] == ["test-rules#1", "test-rules#2"]


def test_neighbouring_chunks_overlap():
    chunks = [
        c for c in chunk_document(parse_document(DOC, "t.md"), 400, 80) if c.section.startswith("2")
    ]
    tail = chunks[0].text[-30:].split()[-1]
    assert tail in chunks[1].text
