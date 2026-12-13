import json

import httpx
import pytest

from app.config import Settings
from app.llm import AnthropicClient, LLMError, LLMRequest, OllamaClient, get_llm, parse_json

REQ = LLMRequest("classify", "system", "user")


def test_parse_json_tolerates_code_fences_and_text():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Here it is: {"a": 2} done') == {"a": 2}
    with pytest.raises(LLMError):
        parse_json("no json here")


def test_ollama_client_sends_json_mode_and_reads_tokens():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"message": {"content": '{"ok": true}'}, "prompt_eval_count": 12, "eval_count": 3},
        )

    client = OllamaClient(Settings(llm_model="llama3.2:3b"), transport=httpx.MockTransport(handler))
    result = client.complete_json(REQ)
    assert result.data == {"ok": True} and result.input_tokens == 12
    assert seen["format"] == "json" and seen["options"]["temperature"] == 0


def test_anthropic_client_needs_key_and_parses_answer():
    with pytest.raises(LLMError):
        AnthropicClient(Settings(llm_provider="anthropic")).complete_json(REQ)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "k"
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": '{"ok": 1}'}],
                "usage": {"input_tokens": 5, "output_tokens": 2},
            },
        )

    client = AnthropicClient(
        Settings(llm_provider="anthropic", anthropic_api_key="k"),
        transport=httpx.MockTransport(handler),
    )
    assert client.complete_json(REQ).data == {"ok": 1}


def test_provider_is_chosen_by_configuration():
    assert get_llm(Settings(llm_provider="ollama")).provider == "ollama"
    assert get_llm(Settings(llm_provider="mock")).provider == "mock"
    with pytest.raises(LLMError):
        get_llm(Settings(llm_provider="nope"))
