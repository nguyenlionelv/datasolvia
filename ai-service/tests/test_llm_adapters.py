import asyncio
from dataclasses import replace

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from pydantic import BaseModel
import pytest

from ai_service.agent.llm.base import ModelRequest, prepare_messages, prepare_tools, provider_error
from ai_service.agent.llm.gemini import GeminiAdapter
from ai_service.agent.llm.openai import OpenAIAdapter
from ai_service.agent.llm.orchestrator import ModelOrchestrator
from ai_service.config import ModelSettings, load_model_settings
from ai_service.schemas.tools import TOOL_INPUT_MODELS


class Result(BaseModel):
    summary: str


class Client:
    def __init__(self, script):
        self.script = script
        self.bound_tools = None
        self.bound_schema = None

    def bind_tools(self, tools, **kwargs):
        assert kwargs == {"strict": False}
        self.bound_tools = tools
        return self

    def bind(self, *, tools):
        self.bound_tools = tools
        return self

    def with_structured_output(self, schema, **kwargs):
        assert kwargs == {"method": "json_schema", "include_raw": True}
        self.bound_schema = schema
        return self

    async def astream(self, messages):
        for chunk in self.script:
            yield chunk


@pytest.mark.parametrize("adapter_type", [GeminiAdapter, OpenAIAdapter])
def test_adapter_stream_tools_and_structured_response(adapter_type):
    if adapter_type is GeminiAdapter:
        pytest.importorskip("google.genai")

    async def run():
        client = Client([AIMessageChunk(content="hello")])
        adapter = adapter_type("unit-model", "not-a-key", 1, 100, client=client)
        other = OpenAIAdapter("other", "not-a-key", 1, 100, client=Client([])) if adapter.provider == "gemini" else GeminiAdapter("other", "not-a-key", 1, 100, client=Client([]))
        router = ModelOrchestrator([adapter, other], ModelSettings())
        tools = [{"name": "clean_data", "description": "Clean", "parameters": TOOL_INPUT_MODELS["clean_data"].model_json_schema(), "timeout_seconds": 60}]
        response = await router.generate(ModelRequest("run", [HumanMessage(content="Hi")], tools=tools))
        assert response.text == "hello"
        if adapter.provider == "gemini":
            assert client.bound_tools[0].function_declarations[0].parameters_json_schema["type"] == "object"
        else:
            assert client.bound_tools[0]["parameters"]["type"] == "object"
            assert "timeout_seconds" not in client.bound_tools[0]
        client.script = [{"raw": AIMessageChunk(content='{"summary":"ok"}')}, {"parsed": Result(summary="ok"), "parsing_error": None}]
        response = await router.generate(ModelRequest("run", [HumanMessage(content="Hi")], response_schema=Result))
        assert response.structured == {"summary": "ok"} and client.bound_schema is Result
    asyncio.run(run())


def test_native_metadata_preserved_for_same_provider_and_removed_on_fallback():
    message = AIMessage(content="answer", tool_calls=[{"id": "call1", "name": "profile_data", "args": {}}],
                        additional_kwargs={"signature": "provider-specific"}, response_metadata={"adapter_provider": "gemini"})
    messages = [HumanMessage(content="Hi"), message, ToolMessage(content="done", tool_call_id="call1")]
    assert prepare_messages(messages, "gemini")[1].additional_kwargs == message.additional_kwargs
    assert prepare_messages(messages, "openai")[1].additional_kwargs == {}
    assert prepare_messages(messages, "openai")[2].tool_call_id == "call1"
    assert message.additional_kwargs == {"signature": "provider-specific"}


def test_schema_normalization_handles_all_registered_tools():
    for name, model in TOOL_INPUT_MODELS.items():
        tools = prepare_tools([{"name": name, "description": name, "parameters": model.model_json_schema()}])
        parameters = tools[0]["parameters"]
        assert parameters["type"] == "object"
        assert "$defs" not in parameters


@pytest.mark.parametrize("status,retryable", [(400, False), (401, False), (403, False), (429, True), (503, True), (507, True)])
def test_provider_error_classification_never_exposes_exception_message(status, retryable):
    error = RuntimeError("secret-key-and-host-path")
    error.status_code = status
    parsed = provider_error(error)
    assert parsed.retryable == parsed.trip_breaker == retryable
    assert "secret" not in str(parsed)


def test_model_settings_reject_invalid_limits():
    for values in ({"total_timeout_seconds": 0}, {"idle_timeout_seconds": float("nan")},
                   {"failure_threshold": 0}, {"fallback_provider": "gemini"}, {"fallback_reserve_seconds": 45}):
        with pytest.raises(ValueError):
            replace(ModelSettings(), **values)
    configured = load_model_settings({"LLM_PROVIDER": "openai", "LLM_MODEL": "configured", "LLM_FALLBACK_MODEL": "other"})
    assert configured.fallback_provider == "gemini"


def test_stream_server_error_is_transient_and_rate_limit_keeps_retry_after():
    error_type = type("OpenAIResponsesServerError", (RuntimeError,), {})
    assert provider_error(error_type("private details")).trip_breaker
    response_type = type("Response", (), {"status_code": 429, "headers": {"retry-after": "30"}})
    error = RuntimeError("private details")
    error.response = response_type()
    assert provider_error(error).retry_after == 30
