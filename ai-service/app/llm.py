"""Configurable LLM clients (US-18).

Every client has the same method, complete_json(), so the pipeline does not care which
model runs behind it. Switching from the local model to a cloud API is a configuration
change (LLM_PROVIDER, LLM_MODEL and an API key), not a code change.
"""

import json
import re
from dataclasses import dataclass, field

import httpx

from app.config import Settings, get_settings


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResult:
    data: dict
    raw: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class LLMRequest:
    task: str  # classify, extract, verify or report
    system: str
    user: str
    context: dict = field(default_factory=dict)  # structured inputs, used only by the mock client


def parse_json(text: str) -> dict:
    """Parse the model's answer as JSON. Tolerates code fences and text around the object."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("The model did not return JSON") from None
        try:
            value = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError(f"The model returned invalid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise LLMError("The model returned JSON that is not an object")
    return value


class LLMClient:
    provider = "base"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self.model = settings.llm_model
        self._transport = transport

    def _http(self) -> httpx.Client:
        return httpx.Client(timeout=self.settings.llm_timeout_seconds, transport=self._transport)

    def complete_json(self, request: LLMRequest) -> LLMResult:
        raise NotImplementedError


class OllamaClient(LLMClient):
    """Local open-source model served by Ollama. Documents never leave the machine."""

    provider = "ollama"

    def complete_json(self, request: LLMRequest) -> LLMResult:
        body = {
            "model": self.model,
            "stream": False,
            "format": "json",  # Ollama constrains the output to valid JSON
            "options": {
                "temperature": self.settings.llm_temperature,
                "num_ctx": self.settings.ollama_num_ctx,
            },
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
        }
        try:
            with self._http() as client:
                r = client.post(f"{self.settings.ollama_url}/api/chat", json=body)
                r.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"Ollama request failed: {exc}") from exc
        payload = r.json()
        raw = payload.get("message", {}).get("content", "")
        return LLMResult(
            parse_json(raw),
            raw,
            payload.get("prompt_eval_count", 0),
            payload.get("eval_count", 0),
        )

    def pull_model(self) -> None:
        with httpx.Client(timeout=3600, transport=self._transport) as client:  # large download
            r = client.post(
                f"{self.settings.ollama_url}/api/pull", json={"model": self.model, "stream": False}
            )
            r.raise_for_status()


class AnthropicClient(LLMClient):
    """Claude models through the Anthropic Messages API (needs ANTHROPIC_API_KEY)."""

    provider = "anthropic"

    def complete_json(self, request: LLMRequest) -> LLMResult:
        if not self.settings.anthropic_api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        body = {
            "model": self.model,
            "max_tokens": 2000,
            "temperature": self.settings.llm_temperature,
            "system": request.system,
            "messages": [{"role": "user", "content": request.user}],
        }
        headers = {
            "x-api-key": self.settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
        }
        try:
            with self._http() as client:
                r = client.post("https://api.anthropic.com/v1/messages", json=body, headers=headers)
                r.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"Anthropic request failed: {exc}") from exc
        payload = r.json()
        raw = "".join(b.get("text", "") for b in payload.get("content", []))
        usage = payload.get("usage", {})
        return LLMResult(
            parse_json(raw), raw, usage.get("input_tokens", 0), usage.get("output_tokens", 0)
        )


class OpenAICompatibleClient(LLMClient):
    """OpenAI or any server with the same API (for example vLLM or LM Studio)."""

    provider = "openai"

    def complete_json(self, request: LLMRequest) -> LLMResult:
        body = {
            "model": self.model,
            "temperature": self.settings.llm_temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.settings.openai_api_key}"}
        try:
            with self._http() as client:
                r = client.post(
                    f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
                    json=body,
                    headers=headers,
                )
                r.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"OpenAI-compatible request failed: {exc}") from exc
        payload = r.json()
        raw = payload["choices"][0]["message"]["content"]
        usage = payload.get("usage", {})
        return LLMResult(
            parse_json(raw),
            raw,
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )


def get_llm(settings: Settings | None = None) -> LLMClient:
    from app.langflow_client import LangflowClient
    from app.mock_llm import MockLLM

    settings = settings or get_settings()
    providers = {
        "ollama": OllamaClient,
        "anthropic": AnthropicClient,
        "openai": OpenAICompatibleClient,
        "langflow": LangflowClient,
        "mock": MockLLM,
    }
    try:
        return providers[settings.llm_provider.lower()](settings)
    except KeyError:
        raise LLMError(f"Unknown LLM_PROVIDER: {settings.llm_provider}") from None
