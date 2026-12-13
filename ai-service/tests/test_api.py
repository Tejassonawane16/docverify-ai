import time

from fastapi.testclient import TestClient

from tests.conftest import sample


def client(settings):
    from app.main import app, state

    state["knowledge_base"] = "starting"  # wait for this test's own background indexing
    c = TestClient(app)
    c.__enter__()
    for _ in range(100):  # wait for the background indexing
        if state["knowledge_base"] != "starting":
            break
        time.sleep(0.05)
    return c


def test_health_and_config_hide_secrets(settings, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-key")
    from app.config import get_settings

    get_settings.cache_clear()
    c = client(settings)
    assert c.get("/health").json()["status"] == "ok"
    cfg = c.get("/config").json()
    assert cfg["anthropic_api_key"] == "set" and cfg["top_k"] == 4 and cfg["llm_provider"] == "mock"


def test_verify_endpoint_returns_report(settings):
    c = client(settings)
    r = c.post(
        "/verify",
        files={"file": ("ielts.pdf", sample("ielts_expired.pdf"), "application/pdf")},
        data={"declared_type": "language_certificate", "context": "{}", "check_date": "2026-12-05"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["decision"] == "rejected" and body["sources"] and body["summary"]


def test_verify_validates_input(settings):
    c = client(settings)
    r = c.post(
        "/verify",
        files={"file": ("a.pdf", b"%PDF", "application/pdf")},
        data={"declared_type": "pizza"},
    )
    assert r.status_code == 422


def test_knowledge_base_endpoints(settings):
    c = client(settings)
    assert any(d["source_id"] == "admission-rules" for d in c.get("/kb/documents").json())
    r = c.post(
        "/kb/documents",
        files={"file": ("note.md", b"# Note\n\nGerman B1 is optional.", "text/markdown")},
    )
    assert r.status_code == 201 and r.json()["chunks"] == 1
    assert c.get("/kb/search", params={"q": "German B1 optional"}).json()[0]["source_id"] == "note"
    assert c.delete("/kb/documents/note").status_code == 204
    assert (
        c.post(
            "/kb/documents", files={"file": ("x.exe", b"MZ", "application/octet-stream")}
        ).status_code
        == 422
    )


def test_service_token_is_enforced(settings, monkeypatch):
    monkeypatch.setenv("SERVICE_TOKEN", "s3cret")
    from app.config import get_settings

    get_settings.cache_clear()
    c = client(settings)
    assert c.get("/config").status_code == 401
    assert c.get("/config", headers={"X-Service-Token": "s3cret"}).status_code == 200
    assert c.get("/health").status_code == 200  # health stays open for Docker
