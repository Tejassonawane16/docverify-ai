import pytest

from app import ai_client
from app.config import get_settings
from tests.conftest import admin_token, auth, create_staff, register, upload

REPORT = {
    "status": "completed",
    "decision": "needs_review",
    "confidence": 52,
    "fields": {
        "full_name": {"value": "Arjun Sanjay Mehta", "evidence": "Name: Arjun Sanjay Mehta"}
    },
    "checks": [],
    "sources": [],
    "summary": "Name differs between documents.",
    "meta": {"total_ms": 1500},
}


@pytest.fixture()
def ai_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_enabled", True)
    calls = []

    def fake_verify(content, filename, content_type, doc_type, context):
        calls.append({"doc_type": doc_type, "context": context, "size": len(content)})
        return dict(REPORT)

    monkeypatch.setattr(ai_client, "call_verify", fake_verify)
    return calls


def test_upload_runs_ai_in_background_and_stores_report(client, ai_on):
    applicant = register(client)
    reviewer = create_staff(client)
    doc_id = upload(client, applicant).json()["id"]
    assert ai_on[0]["doc_type"] == "transcript"
    assert ai_on[0]["context"]["applicant_name"] == "Arjun Mehta"

    detail = client.get(f"/api/review/documents/{doc_id}", headers=auth(reviewer)).json()
    assert detail["status"] == "in_review"
    assert detail["ai_recommendation"] == "needs_review" and detail["ai_confidence"] == 52
    assert detail["ai_report"]["summary"] == "Name differs between documents."

    # The applicant sees the status but never the internal AI report
    mine = client.get(f"/api/documents/{doc_id}", headers=auth(applicant)).json()
    assert mine["status"] == "in_review" and "ai_report" not in mine


def test_other_documents_are_sent_for_cross_checks(client, ai_on):
    applicant = register(client)
    upload(client, applicant, "id_document")
    upload(client, applicant, "transcript")
    assert ai_on[1]["context"]["other_documents"] == [
        {"doc_type": "id_document", "fields": {"full_name": "Arjun Sanjay Mehta"}}
    ]


def test_ai_failure_still_reaches_reviewer(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_enabled", True)

    def broken(*args):
        raise ai_client.AIServiceError("AI service not reachable")

    monkeypatch.setattr(ai_client, "call_verify", broken)
    applicant = register(client)
    reviewer = create_staff(client)
    doc_id = upload(client, applicant).json()["id"]
    detail = client.get(f"/api/review/documents/{doc_id}", headers=auth(reviewer)).json()
    assert detail["status"] == "in_review"
    assert detail["ai_recommendation"] is None
    assert detail["ai_report"]["status"] == "failed"
    audit = client.get(
        "/api/admin/audit?action=ai_verification", headers=auth(admin_token(client))
    ).json()
    assert audit[0]["result"] == "failure"


def test_override_needs_comment_and_matching_decision_does_not(client, ai_on):
    applicant = register(client)
    reviewer = create_staff(client)
    doc_id = upload(client, applicant).json()["id"]
    url = f"/api/review/documents/{doc_id}/decision"
    # AI said needs_review; "verified" overrides it, so a comment is required
    assert (
        client.post(url, headers=auth(reviewer), json={"decision": "verified"}).status_code == 422
    )
    r = client.post(
        url,
        headers=auth(reviewer),
        json={"decision": "needs_more_info", "comment": "Please upload your passport."},
    )
    assert r.status_code == 200


def test_reverify_and_stats(client, ai_on):
    applicant = register(client)
    reviewer = create_staff(client)
    doc_id = upload(client, applicant).json()["id"]
    r = client.post(f"/api/review/documents/{doc_id}/reverify", headers=auth(reviewer))
    assert r.status_code == 202 and len(ai_on) == 2
    client.post(
        f"/api/review/documents/{doc_id}/decision",
        headers=auth(reviewer),
        json={"decision": "verified", "comment": "Name order only."},
    )
    assert (
        client.post(f"/api/review/documents/{doc_id}/reverify", headers=auth(reviewer)).status_code
        == 409
    )
    stats = client.get("/api/admin/stats", headers=auth(admin_token(client))).json()
    assert stats["ai_processed"] == 1 and stats["ai_recommendations"] == {"needs_review": 1}
    assert stats["ai_override_rate"] == 1.0 and stats["ai_avg_processing_ms"] == 1500


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code, self._data, self.content, self.text = status_code, data, b"x", str(data)

    def json(self):
        return self._data


def test_admin_knowledge_base_proxy(client, monkeypatch):
    seen = []

    def fake_request(method, path, **kwargs):
        seen.append((method, path))
        if path == "/kb/documents" and method == "POST":
            return FakeResponse(201, {"source_id": "rules", "version": "2", "chunks": 5})
        if method == "DELETE":
            return FakeResponse(404, {"detail": "Unknown document: x"})
        return FakeResponse(200, [{"source_id": "rules", "chunks": 5}])

    monkeypatch.setattr("app.routers.admin.ai_request", fake_request)
    admin = auth(admin_token(client))
    assert client.get("/api/admin/ai/kb", headers=admin).json()[0]["chunks"] == 5
    r = client.post(
        "/api/admin/ai/kb", headers=admin, files={"file": ("rules.md", b"# R", "text/markdown")}
    )
    assert r.status_code == 201 and r.json()["chunks"] == 5
    assert client.delete("/api/admin/ai/kb/x", headers=admin).status_code == 404
    audit = client.get("/api/admin/audit?action=kb_upload", headers=admin).json()
    assert "rules.md" in audit[0]["details"]
    reviewer = create_staff(client)
    assert client.get("/api/admin/ai/kb", headers=auth(reviewer)).status_code == 403
