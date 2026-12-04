from contextlib import aclosing

from ai_service.agent.llm.base import prepare_tools, stream_model


class GeminiAdapter:
    provider = "gemini"

    def __init__(self, model: str, api_key: str, timeout: float, max_tokens: int, *, client=None):
        self.model = model
        if client is None:
            from langchain_google_genai import ChatGoogleGenerativeAI

            client = ChatGoogleGenerativeAI(
                model=model, api_key=api_key, timeout=timeout, max_retries=0,
                max_tokens=max_tokens, vertexai=False,
            )
        self.client = client

    async def stream(self, request):
        model = self.client
        if request.tools:
            from google.genai.types import FunctionDeclaration, Tool

            # Dùng JSON Schema trực tiếp để giữ enum số và schema object của tool
            declarations = [FunctionDeclaration(name=tool["name"], description=tool["description"],
                                                parameters_json_schema=tool["parameters"])
                            for tool in prepare_tools(request.tools)]
            model = model.bind(tools=[Tool(function_declarations=declarations)])
        elif request.response_schema is not None:
            model = model.with_structured_output(request.response_schema, method="json_schema", include_raw=True)
        async with aclosing(stream_model(model, request, self.provider)) as chunks:
            async for chunk in chunks:
                yield chunk
