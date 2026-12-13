import pytest

from app.knowledge import KnowledgeBaseError


def test_built_in_documents_are_indexed(kb):
    docs = {d["source_id"]: d for d in kb.overview()}
    assert {
        "admission-rules",
        "language-requirements",
        "grade-conversion",
        "recognised-institutions",
        "document-templates",
    } <= set(docs)
    assert all(d["chunks"] > 0 for d in docs.values())


def test_retrieval_finds_the_right_rule_with_citation(kb):
    sources = kb.retrieve(["English test results valid for two years expired"], top_k=3)
    assert sources[0].source_id == "language-requirements"
    assert sources[0].id == "S1" and "v3.0" in sources[0].citation()


def test_upload_replace_and_delete_document(kb):
    doc, chunks = kb.add_file(
        "extra.md",
        b"---\nid: extra\ntitle: Extra\nversion: 1\n---\n# Extra\n\nGerman B2 is required.",
    )
    assert chunks == 1 and kb.store.count("extra") == 1
    kb.add_file(
        "extra-new.md",
        b"---\nid: extra\ntitle: Extra\nversion: 2\n---\n# Extra\n\nA.\n\n## B\n\nB.",
    )
    assert kb.store.count("extra") == 2  # old chunks were replaced
    assert [d["version"] for d in kb.overview() if d["source_id"] == "extra"] == ["2"]
    kb.remove("extra")
    assert kb.store.count("extra") == 0
    with pytest.raises(KnowledgeBaseError):
        kb.remove("extra")


def test_wrong_file_type_is_rejected(kb):
    with pytest.raises(KnowledgeBaseError):
        kb.add_file("script.exe", b"MZ")


def test_reindex_rebuilds_everything(kb):
    before = kb.store.count()
    result = kb.reindex_all()
    assert sum(result.values()) == before == kb.store.count()
