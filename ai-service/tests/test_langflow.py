import json

import httpx
import pytest

from app.config import Settings
from app.langflow_client import FLOW_FILE, LangflowClient
from app.llm import LLMError, LLMRequest, get_llm


def make_settings(tmp_path, **kw):
    return Settings(
        llm_provider="langflow",
        langflow_url="http://lf:7860",
        langflow_superuser="admin",
        langflow_superuser_password="pw",
        langflow_key_file=str(tmp_path / "key"),
        ollama_url="http://ollama:11434",
        **kw,
    )


class FakeLangflow:
    """Minimal stand-in for the Langflow API: login, flows, api_key, run."""

    def __init__(self, flow_exists=False, valid_keys=("sk-new",)):
        self.flows = [{"id": "1", "endpoint_name": "docverify-llm"}] if flow_exists else []
        self.valid_keys = set(valid_keys)
        self.created = []
        self.runs = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/v1/login":
            return httpx.Response(200, json={"access_token": "tok"})
        if path == "/api/v1/flows/" and request.method == "GET":
            return httpx.Response(200, json=self.flows)
        if path == "/api/v1/flows/" and request.method == "POST":
            body = json.loads(request.content)
            self.created.append(body)
            self.flows.append({"id": "2", "endpoint_name": body["endpoint_name"]})
            return httpx.Response(201, json={"id": "2"})
        if path == "/api/v1/api_key/":
            return httpx.Response(201, json={"api_key": "sk-new"})
        if path == "/api/v1/run/docverify-llm":
            if request.headers.get("x-api-key") not in self.valid_keys:
                return httpx.Response(403, json={"detail": "Invalid API key"})
            body = json.loads(request.content)
            self.runs.append(body)
            message = {
                "data": {
                    "text": '```json\n{"summary": "ok"}\n```',
                    "properties": {"usage": {"input_tokens": 9, "output_tokens": 3}},
                }
            }
            return httpx.Response(
                200, json={"outputs": [{"outputs": [{"results": {"message": message}}]}]}
            )
        return httpx.Response(404)


@pytest.fixture(autouse=True)
def reset_key():
    LangflowClient._api_key = None
    yield
    LangflowClient._api_key = None


def test_flow_file_matches_the_client():
    flow = json.loads(FLOW_FILE.read_text())
    ids = [n["id"] for n in flow["data"]["nodes"]]
    assert ids == ["ChatInput-dvIn1", "OllamaModel-dvLlm", "ChatOutput-dvOut"]
    assert flow["endpoint_name"] == Settings().langflow_flow
    assert Settings().langflow_component in ids
    edges = {(e["source"], e["target"]) for e in flow["data"]["edges"]}
    assert edges == {
        ("ChatInput-dvIn1", "OllamaModel-dvLlm"),
        ("OllamaModel-dvLlm", "ChatOutput-dvOut"),
    }


def test_setup_imports_flow_creates_key_and_runs_step(tmp_path):
    fake = FakeLangflow()
    client = LangflowClient(make_settings(tmp_path), transport=httpx.MockTransport(fake))
    result = client.complete_json(LLMRequest("report", "SYSTEM PROMPT", "USER PROMPT"))
    assert result.data == {"summary": "ok"} and result.input_tokens == 9
    assert fake.created and fake.created[0]["endpoint_name"] == "docverify-llm"
    assert (tmp_path / "key").read_text() == "sk-new"
    run = fake.runs[0]
    assert run["input_value"] == "USER PROMPT"
    tweak = run["tweaks"]["OllamaModel-dvLlm"]
    assert tweak["system_message"] == "SYSTEM PROMPT" and tweak["model_name"] == "llama3.2:3b"
    assert tweak["base_url"] == "http://ollama:11434"
    assert tweak["temperature"] == 0.01  # Langflow ignores exactly 0


def test_existing_flow_is_not_imported_twice_and_stored_key_is_reused(tmp_path):
    (tmp_path / "key").write_text("sk-stored")
    fake = FakeLangflow(flow_exists=True, valid_keys=("sk-stored",))
    LangflowClient(make_settings(tmp_path), transport=httpx.MockTransport(fake)).complete_json(
        LLMRequest("report", "s", "u")
    )
    assert fake.created == [] and len(fake.runs) == 1


def test_invalid_key_is_renewed_once(tmp_path):
    (tmp_path / "key").write_text("sk-old")
    fake = FakeLangflow(flow_exists=True, valid_keys=("sk-new",))
    LangflowClient(make_settings(tmp_path), transport=httpx.MockTransport(fake)).complete_json(
        LLMRequest("report", "s", "u")
    )
    assert (tmp_path / "key").read_text() == "sk-new" and len(fake.runs) == 1


def test_wrong_password_gives_clear_error(tmp_path):
    def handler(request):
        return httpx.Response(401, json={"detail": "Incorrect username or password"})

    client = LangflowClient(make_settings(tmp_path), transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError, match="login failed"):
        client.complete_json(LLMRequest("report", "s", "u"))


def test_langflow_is_a_configurable_provider(tmp_path):
    assert get_llm(make_settings(tmp_path)).provider == "langflow"
