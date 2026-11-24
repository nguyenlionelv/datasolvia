from fastapi import FastAPI
from pydantic import TypeAdapter

from ai_service.schemas.common import APIErrorResponse
from ai_service.schemas.datasets import (
    DatasetResponse,
    RestoreVersionRequest,
    RestoreVersionResponse,
    UploadAccepted,
    VersionListQuery,
    VersionListResponse,
)
from ai_service.schemas.events import SSEEvent
from ai_service.schemas.runs import (
    CreateMessageRequest,
    RunAccepted,
    RunResponse,
    SubmitInputRequest,
)
from ai_service.schemas.sessions import CreateSessionRequest, SessionResponse
from ai_service.schemas.tools import (
    TOOL_INPUT_MODELS,
    TOOL_OUTPUT_MODELS,
    ToolOutput,
    ToolResult,
)


def include_contract_schemas(app: FastAPI) -> None:
    default_openapi = app.openapi

    def contract_openapi() -> dict:
        if app.openapi_schema is not None:
            return app.openapi_schema

        schema = default_openapi()
        models = [
            APIErrorResponse,
            CreateSessionRequest,
            SessionResponse,
            DatasetResponse,
            UploadAccepted,
            CreateMessageRequest,
            RunAccepted,
            RunResponse,
            SubmitInputRequest,
            RestoreVersionRequest,
            RestoreVersionResponse,
            VersionListQuery,
            VersionListResponse,
            ToolResult[ToolOutput],
            SSEEvent[ToolOutput],
            *TOOL_INPUT_MODELS.values(),
            *TOOL_OUTPUT_MODELS.values(),
        ]
        inputs = [(model.__name__, "validation", TypeAdapter(model)) for model in models]
        _, definitions = TypeAdapter.json_schemas(
            inputs,
            ref_template="#/components/schemas/{model}",
        )
        components = schema.setdefault("components", {}).setdefault("schemas", {})
        components.update(definitions.get("$defs", {}))
        app.openapi_schema = schema
        return schema

    # Công bố schema để sinh types mà không thêm route chưa có xử lý.
    app.openapi = contract_openapi
