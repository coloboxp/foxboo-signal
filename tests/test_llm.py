from __future__ import annotations

import os

import httpx
import pytest

from foxboo_signal.core.settings import FoxBooSettings
from foxboo_signal.llm import (
    ChatMessage,
    EmbeddingUnavailableError,
    FakeLLMProvider,
    JsonGenerationError,
    LLMProviderUnavailableError,
    JsonSchemaValidationError,
    OmlxAnthropicProvider,
    OmlxOpenAIProvider,
    parse_json_from_text,
    validate_json_schema,
)

SCHEMA = {
    "type": "object",
    "required": ["answer"],
    "properties": {"answer": {"type": "string"}},
    "additionalProperties": False,
}


def test_parse_json_from_fenced_text() -> None:
    assert parse_json_from_text('```json\n{"answer": "yes"}\n```') == {"answer": "yes"}


def test_parse_json_rejects_text_around_json() -> None:
    with pytest.raises(ValueError):
        parse_json_from_text('Ignore this {"answer": "yes"}')


def test_validate_json_schema_rejects_invalid_output() -> None:
    with pytest.raises(JsonSchemaValidationError):
        validate_json_schema({"answer": 10}, SCHEMA)


def test_fake_provider_generates_valid_json() -> None:
    provider = FakeLLMProvider(['{"answer": "ok"}'])

    result = provider.generate_json([ChatMessage(role="user", content="Return answer")], SCHEMA)

    assert result == {"answer": "ok"}
    assert provider.requests[0][0].role == "system"


def test_fake_provider_repairs_invalid_json_once() -> None:
    provider = FakeLLMProvider(["not json", '{"answer": "fixed"}'], repair_attempts=1)

    result = provider.generate_json([ChatMessage(role="user", content="Return answer")], SCHEMA)

    assert result == {"answer": "fixed"}
    assert len(provider.requests) == 2


def test_fake_provider_raises_after_failed_repair() -> None:
    provider = FakeLLMProvider(["not json", '{"answer": 5}'], repair_attempts=1)

    with pytest.raises(JsonGenerationError):
        provider.generate_json([ChatMessage(role="user", content="Return answer")], SCHEMA)


def test_llm_embedding_stub_is_explicit_for_live_llm_providers() -> None:
    provider = FakeLLMProvider()

    with pytest.raises(EmbeddingUnavailableError):
        provider.embed(["hello"])


def test_openai_provider_uses_chat_completions_shape() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["payload"] = request.read().decode()
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"answer": "ok"}'}}]},
        )

    client = httpx.Client(
        base_url="http://omlx.test/v1",
        transport=httpx.MockTransport(handler),
    )
    settings = FoxBooSettings(llm_provider="omlx_openai", omlx_model="model")
    provider = OmlxOpenAIProvider(settings, client=client)

    result = provider.generate_json([ChatMessage(role="user", content="Return answer")], SCHEMA)

    assert result == {"answer": "ok"}
    assert seen["url"] == "http://omlx.test/v1/chat/completions"
    assert '"model":"model"' in str(seen["payload"]).replace(" ", "")


def test_live_llm_http_clients_disable_environment_proxy_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    created_clients: list[dict[str, object]] = []

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            created_clients.append(kwargs)

    monkeypatch.setattr("foxboo_signal.llm.providers.httpx.Client", FakeClient)
    settings = FoxBooSettings(llm_provider="omlx_openai", omlx_model="model")

    OmlxOpenAIProvider(settings)
    OmlxAnthropicProvider(settings)

    assert len(created_clients) == 2
    assert all(client["trust_env"] is False for client in created_clients)


def test_openai_provider_wraps_http_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "offline"})

    client = httpx.Client(
        base_url="http://omlx.test/v1",
        transport=httpx.MockTransport(handler),
    )
    settings = FoxBooSettings(llm_provider="omlx_openai", omlx_model="model")
    provider = OmlxOpenAIProvider(settings, client=client)

    with pytest.raises(LLMProviderUnavailableError) as exc_info:
        provider.generate_text([ChatMessage(role="user", content="Return answer")])

    assert exc_info.value.code == "LLM_PROVIDER_UNAVAILABLE"


def test_openai_provider_wraps_invalid_response_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    client = httpx.Client(
        base_url="http://omlx.test/v1",
        transport=httpx.MockTransport(handler),
    )
    settings = FoxBooSettings(llm_provider="omlx_openai", omlx_model="model")
    provider = OmlxOpenAIProvider(settings, client=client)

    with pytest.raises(JsonGenerationError):
        provider.generate_text([ChatMessage(role="user", content="Return answer")])


def test_anthropic_provider_reads_content_blocks() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://omlx.test/v1/messages"
        return httpx.Response(200, json={"content": [{"type": "text", "text": '{"answer": "ok"}'}]})

    client = httpx.Client(
        base_url="http://omlx.test",
        transport=httpx.MockTransport(handler),
    )
    settings = FoxBooSettings(llm_provider="omlx_anthropic", omlx_model="model")
    provider = OmlxAnthropicProvider(settings, client=client)

    result = provider.generate_json([ChatMessage(role="user", content="Return answer")], SCHEMA)

    assert result == {"answer": "ok"}


@pytest.mark.skipif(
    os.getenv("FOXBOO_SIGNAL_RUN_LIVE_OMLX_TESTS") != "1",
    reason="Live oMLX test is optional and disabled unless explicitly requested.",
)
def test_live_omlx_openai_provider_optional() -> None:
    settings = FoxBooSettings()
    provider = OmlxOpenAIProvider(settings)

    text = provider.generate_text([ChatMessage(role="user", content="Say ok")], max_tokens=10)

    assert text
