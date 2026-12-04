from contextlib import aclosing

from ai_service.agent.llm.base import prepare_tools, stream_model


class OpenAIAdapter:
    provider = "openai"

    def __init__(self, model: str, api_key: str, timeout: float, max_tokens: int, *, client=None):
        self.model = model
        if client is None:
            from langchain_openai import ChatOpenAI

            client = ChatOpenAI(
                model=model, api_key=api_key, timeout=timeout, max_retries=0,
                max_tokens=max_tokens, use_responses_api=True, stream_usage=True,
            )
        self.client = client

    async def stream(self, request):
        model = self.client
        if request.tools:
            model = model.bind_tools(prepare_tools(request.tools), strict=False)
        elif request.response_schema is not None:
            model = model.with_structured_output(request.response_schema, method="json_schema", include_raw=True)
        async with aclosing(stream_model(model, request, self.provider)) as chunks:
            async for chunk in chunks:
                yield chunk
