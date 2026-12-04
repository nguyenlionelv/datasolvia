import asyncio
import json

import httpx
from langchain_core.messages import HumanMessage
from pydantic import BaseModel
import pytest

pytest.importorskip("langchain_openai")
pytest.importorskip("langchain_google_genai")

from google.genai import _api_client as google_http
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from ai_service.agent.llm.base import ModelRequest
from ai_service.agent.llm.gemini import GeminiAdapter
from ai_service.agent.llm.openai import OpenAIAdapter
from ai_service.agent.llm.orchestrator import ModelOrchestrator
from ai_service.config import ModelSettings
from ai_service.schemas.tools import TOOL_INPUT_MODELS
from test_llm_orchestrator import ScriptAdapter, chunk


class Result(BaseModel):
    summary: str


def openai_events(mode):
    text = '{"summary":"ok"}' if mode == "schema" else "ok"
    item = ({"type": "function_call", "id": "fc_unit", "call_id": "call_unit", "name": "profile_data",
             "arguments": '{"version_ref":"v1"}', "status": "completed"} if mode == "tools" else
            {"type": "message", "id": "msg_unit", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": text, "annotations": []}]})
    response = {"id": "resp_unit", "object": "response", "created_at": 0, "model": "unit-model",
                "status": "completed", "output": [item],
                "usage": {"input_tokens": 7, "output_tokens": 3, "total_tokens": 10,
                          "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}}
    if mode == "schema":
        response["text"] = {"format": {"type": "json_schema", "name": "Result", "schema": Result.model_json_schema(), "strict": True}}
    events = [{"type": "response.created", "response": {**response, "status": "in_progress", "output": []}}]
    events.append({"type": "response.output_item.added", "output_index": 0,
                   "item": {**item, "arguments": ""} if mode == "tools" else {**item, "content": []}})
    if mode == "tools":
        events.append({"type": "response.function_call_arguments.delta", "output_index": 0,
                       "item_id": item["id"], "delta": item["arguments"]})
    else:
        events.append({"type": "response.output_text.delta", "output_index": 0, "content_index": 0,
                       "item_id": item["id"], "delta": text})
    events.extend([{"type": "response.output_item.done", "output_index": 0, "item": item},
                   {"type": "response.completed", "response": response}])
    return "".join("data: " + json.dumps({**event, "sequence_number": i}) + "\n\n" for i, event in enumerate(events))


def google_event(mode):
    parts = [{"functionCall": {"name": "profile_data", "args": {"version_ref": "v1"}},
              "thoughtSignature": "c2lnbmF0dXJl"}] if mode == "tools" else [{"text": '{"summary":"ok"}' if mode == "schema" else "ok"}]
    return "data: " + json.dumps({
        "candidates": [{"content": {"role": "model", "parts": parts}, "index": 0, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3, "totalTokenCount": 10},
        "modelVersion": "unit-model", "responseId": "unit-response",
    }) + "\n\n"


@pytest.mark.parametrize("provider", ["gemini", "openai"])
@pytest.mark.parametrize("mode", ["text", "tools", "schema", "unavailable"])
def test_real_sdk_serialization_streaming_and_no_hidden_retry(provider, mode):
    async def run():
        requests = []
        transport_http = google_http.httpx if provider == "gemini" else httpx

        def transport(request):
            requests.append(json.loads(request.content))
            if mode == "unavailable":
                error = {"error": {"code": 503, "message": "temporary", "status": "UNAVAILABLE"}} if provider == "gemini" else {"error": {"message": "temporary", "type": "server_error"}}
                return transport_http.Response(503, json=error)
            body = google_event(mode) if provider == "gemini" else openai_events(mode)
            return transport_http.Response(200, content=body, headers={"content-type": "text/event-stream"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
            if provider == "gemini":
                client = ChatGoogleGenerativeAI(model="unit-model", api_key="fake-key", max_retries=0, timeout=1,
                                                vertexai=False, client_args={"transport": transport_http.MockTransport(transport)})
                adapter = GeminiAdapter("unit-model", "fake-key", 1, 100, client=client)
            else:
                client = ChatOpenAI(model="unit-model", api_key="fake-key", max_retries=0, timeout=1,
                                    use_responses_api=True, http_async_client=http)
                adapter = OpenAIAdapter("unit-model", "fake-key", 1, 100, client=client)
            fallback = ScriptAdapter("openai" if provider == "gemini" else "gemini", [chunk("backup")])
            router = ModelOrchestrator([adapter, fallback], ModelSettings())
            tools = [{"name": name, "description": name, "parameters": model.model_json_schema()}
                     for name, model in TOOL_INPUT_MODELS.items()] if mode == "tools" else []
            request = ModelRequest("run-unit", [HumanMessage(content="Hi")], tools=tools,
                                   response_schema=Result if mode == "schema" else None)
            response = await router.generate(request)
            assert len(requests) == 1
            if mode == "unavailable":
                assert response.text == "backup" and fallback.calls == 1
            else:
                assert response.provider == provider and response.usage.total_tokens == 10
                if mode == "schema":
                    assert response.structured == {"summary": "ok"}
                elif mode == "tools":
                    assert response.tool_calls[0].name == "profile_data"
                    assert response.tool_calls[0].arguments == {"version_ref": "v1"}
                else:
                    assert response.text == "ok"
            if provider == "openai":
                assert requests[0]["stream"] is True
                if mode == "tools":
                    assert all(tool["strict"] is False for tool in requests[0]["tools"])
            else:
                await client.client.aio.aclose()
    asyncio.run(run())
