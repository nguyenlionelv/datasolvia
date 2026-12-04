import asyncio
import json

import httpx
from langchain_core.messages import HumanMessage, ToolMessage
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
from ai_service.agent.state import initial_state
from ai_service.config import ModelSettings
from ai_service.persistence.checkpoints import decode_state, encode_state
from ai_service.schemas.tools import TOOL_INPUT_MODELS
from test_llm_orchestrator import ScriptAdapter, chunk
from test_llm_sdk import google_event, openai_events


@pytest.mark.parametrize("provider", ["gemini", "openai"])
def test_native_tool_history_survives_json_checkpoint_and_next_sdk_request(provider):
    async def run():
        requests = []
        library = google_http.httpx if provider == "gemini" else httpx

        def transport(request):
            requests.append(json.loads(request.content))
            mode = "tools" if len(requests) == 1 else "text"
            body = google_event(mode) if provider == "gemini" else openai_events(mode)
            return library.Response(200, content=body, headers={"content-type": "text/event-stream"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
            if provider == "gemini":
                client = ChatGoogleGenerativeAI(model="unit-model", api_key="fake-key", max_retries=0, timeout=1,
                                                vertexai=False, client_args={"transport": library.MockTransport(transport)})
                adapter = GeminiAdapter("unit-model", "fake-key", 1, 100, client=client)
            else:
                client = ChatOpenAI(model="unit-model", api_key="fake-key", max_retries=0, timeout=1,
                                    use_responses_api=True, http_async_client=http)
                adapter = OpenAIAdapter("unit-model", "fake-key", 1, 100, client=client)
            router = ModelOrchestrator([adapter, ScriptAdapter("openai" if provider == "gemini" else "gemini", [chunk("backup")])], ModelSettings())
            tools = [{"name": "profile_data", "description": "Profile", "parameters": TOOL_INPUT_MODELS["profile_data"].model_json_schema()}]
            original = HumanMessage(content="Analyze")
            response = await router.generate(ModelRequest("run-unit", [original], tools=tools))
            state = initial_state()
            state["messages"] = [original, response.message,
                                 ToolMessage(content='{"row_count":12}', tool_call_id=response.tool_calls[0].id)]
            restored = decode_state(json.loads(json.dumps(encode_state(state))))
            assert restored["messages"][1].additional_kwargs == response.message.additional_kwargs
            final = await router.generate(ModelRequest("run-unit", restored["messages"], tools=tools))
            assert final.provider == provider and final.text == "ok" and len(requests) == 2
            if provider == "gemini":
                history = requests[1]["contents"]
                assert any("thoughtSignature" in part for content in history for part in content.get("parts", []))
                await client.client.aio.aclose()
            else:
                assert any(item.get("type") == "function_call_output" for item in requests[1]["input"])
    asyncio.run(run())
