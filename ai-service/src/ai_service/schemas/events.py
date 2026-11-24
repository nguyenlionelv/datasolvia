"""Pydantic: Sự kiện SSE và event ID

(SYS-01)
"""
from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, Field, RootModel, StrictStr, model_validator

from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.charts import ChartData
from ai_service.schemas.common import ResourceId, ToolError, WireModel
from ai_service.schemas.runs import PendingInput, RunResponse, RunStatus
from ai_service.schemas.tools import ToolResult


DataT = TypeVar("DataT", bound=BaseModel)


class EventBase(WireModel):
    event_id: ResourceId
    run_id: ResourceId


class StatusEvent(EventBase):
    type: Literal["status"]
    payload: RunStatus


class TextDeltaPayload(WireModel):
    text: StrictStr


class TextDeltaEvent(EventBase):
    type: Literal["text_delta"]
    payload: TextDeltaPayload


class ToolResultEvent(EventBase, Generic[DataT]):
    type: Literal["tool_result"]
    payload: ToolResult[DataT]


class ChartReadyEvent(EventBase):
    type: Literal["chart_ready"]
    payload: ChartData


class ArtifactReadyEvent(EventBase):
    type: Literal["artifact_ready"]
    payload: Artifact

    @model_validator(mode="after")
    def validate_run(self) -> Self:
        if self.payload.run_id != self.run_id:
            raise ValueError("Artifact phải thuộc run của sự kiện.")
        return self


class InputRequiredEvent(EventBase):
    type: Literal["input_required"]
    payload: PendingInput


class ErrorEvent(EventBase):
    type: Literal["error"]
    payload: ToolError


class DoneEvent(EventBase):
    type: Literal["done"]
    payload: RunResponse

    @model_validator(mode="after")
    def validate_final_run(self) -> Self:
        if self.payload.run_id != self.run_id:
            raise ValueError("Kết quả phải thuộc run của sự kiện.")

        if self.payload.status not in {"succeeded", "failed", "cancelled"}:
            raise ValueError("done chỉ chứa trạng thái cuối của run.")
        return self


class SSEEvent(
    RootModel[
        Annotated[
            StatusEvent| TextDeltaEvent| ToolResultEvent[DataT]| ChartReadyEvent
            | ArtifactReadyEvent| InputRequiredEvent| ErrorEvent| DoneEvent,
            Field(discriminator="type"),
        ]
    ],
    Generic[DataT],
):
    pass
