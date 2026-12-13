"""LLM provider "langflow": every LLM step runs through a Langflow flow (LLM_PROVIDER=langflow).

The flow (langflow/docverify-llm-flow.json) is:  Chat Input -> Ollama -> Chat Output.
For each step (classify, extract, verify, report) the ai-service sends
  - the user prompt as the chat input, and
  - the system prompt, model name and Ollama URL as "tweaks" of the Ollama component,
so the versioned prompt files stay the single source of truth and the flow can be inspected,
run and changed in the Langflow editor (http://localhost:7860).

On start-up the client logs in as the Langflow superuser, imports the flow if it is missing and
creates an API key, which is stored in the data volume and reused (Langflow's run endpoint only
accepts API keys). Retrieval, rule checks and guardrails stay in the ai-service code.
"""

import json
import threading
from pathlib import Path

import httpx

from app.config import BASE_DIR, Settings
from app.llm import LLMClient, LLMError, LLMRequest, LLMResult, parse_json

FLOW_FILE = BASE_DIR / "langflow" / "docverify-llm-flow.json"
# Langflow drops a temperature of exactly 0 (it then uses the model default), so send 0.01
MIN_TEMPERATURE = 0.01


class LangflowClient(LLMClient):
    provider = "langflow"
    _lock = threading.Lock()
    _api_key: str | None = None

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        super().__init__(settings, transport)
        self.base = settings.langflow_url.rstrip("/") + "/api/v1"
        self.key_file = Path(settings.langflow_key_file)

    # ------------------------------------------------------------------ set-up
    def _login(self, client: httpx.Client) -> dict:
        r = client.post(
            f"{self.base}/login",
            data={
                "username": self.settings.langflow_superuser,
                "password": self.settings.langflow_superuser_password,
            },
        )
        if r.status_code != 200:
            raise LLMError(f"Langflow login failed ({r.status_code}); check LANGFLOW_SUPERUSER*")
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    def _ensure_flow(self, client: httpx.Client, auth: dict) -> None:
        r = client.get(
            f"{self.base}/flows/",
            headers=auth,
            params={"get_all": "true", "remove_example_flows": "true"},
        )
        r.raise_for_status()
        name = self.settings.langflow_flow
        if any(f.get("endpoint_name") == name for f in r.json()):
            return
        flow = json.loads(FLOW_FILE.read_text(encoding="utf-8"))
        flow["endpoint_name"] = name
        r = client.post(f"{self.base}/flows/", headers=auth, json=flow)
        if r.status_code not in (200, 201):
            raise LLMError(f"Could not import the Langflow flow ({r.status_code}): {r.text[:200]}")

    def _new_api_key(self, client: httpx.Client, auth: dict) -> str:
        r = client.post(
            f"{self.base}/api_key/", headers=auth, json={"name": "docverify-ai-service"}
        )
        if r.status_code not in (200, 201):
            raise LLMError(f"Could not create a Langflow API key ({r.status_code}): {r.text[:200]}")
        key = r.json()["api_key"]
        try:
            self.key_file.parent.mkdir(parents=True, exist_ok=True)
            self.key_file.write_text(key, encoding="utf-8")
        except OSError:
            pass  # the key still works for this run
        return key

    def setup(self, renew_key: bool = False) -> None:
        """Imports the flow and makes sure an API key is available. Safe to call repeatedly."""
        with self._lock:
            with httpx.Client(timeout=60, transport=self._transport) as client:
                auth = self._login(client)
                self._ensure_flow(client, auth)
                key = self.settings.langflow_api_key
                if not key and not renew_key and self.key_file.is_file():
                    key = self.key_file.read_text(encoding="utf-8").strip()
                if not key or renew_key:
                    key = self._new_api_key(client, auth)
                LangflowClient._api_key = key

    # ------------------------------------------------------------------ running
    def _run(self, request: LLMRequest) -> httpx.Response:
        tweaks = {
            self.settings.langflow_component: {
                "system_message": request.system,
                "model_name": self.settings.llm_model,
                "base_url": self.settings.ollama_url,
                "temperature": max(self.settings.llm_temperature, MIN_TEMPERATURE),
            }
        }
        body = {
            "input_value": request.user,
            "input_type": "chat",
            "output_type": "chat",
            "tweaks": tweaks,
        }
        with self._http() as client:
            return client.post(
                f"{self.base}/run/{self.settings.langflow_flow}",
                params={"stream": "false"},
                headers={"x-api-key": LangflowClient._api_key or ""},
                json=body,
            )

    def complete_json(self, request: LLMRequest) -> LLMResult:
        try:
            if not LangflowClient._api_key:
                self.setup()
            r = self._run(request)
            if r.status_code in (401, 403):  # key revoked or Langflow data reset: renew once
                self.setup(renew_key=True)
                r = self._run(request)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"Langflow request failed: {exc}") from exc
        message = r.json()["outputs"][0]["outputs"][0]["results"]["message"]
        data = message.get("data", message)
        raw = data.get("text") or message.get("text") or ""
        usage = (data.get("properties") or {}).get("usage") or {}
        return LLMResult(
            parse_json(raw), raw, usage.get("input_tokens") or 0, usage.get("output_tokens") or 0
        )
