"""Common schema chứa các class dùng chung"""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    StringConstraints,
)

ResourceId = Annotated[
    str,
    StringConstraints(
        strict=True,
        min_length=1,
        max_length=128,
        pattern=r"\S",
    ),
]

NonBlankText = Annotated[
    str,
    StringConstraints(
        strict=True,
        min_length=1,
        pattern=r"\S",
    ),
]

NonNegativeInt = Annotated[int, Field(strict=True, ge=0)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]

Scalar = (
    StrictStr| StrictInt| Annotated[float, Field(strict=True, allow_inf_nan=False)]
    | StrictBool| None
)

# 2 chế độ agent
AgentMode = Literal["analysis", "preparation"]


class WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


@dataclass(frozen=True)
class DSWarning:
    code: StrictStr
    message: StrictStr
    columns: list[StrictStr]


class ToolError(WireModel):
    code: ResourceId
    message: StrictStr
    retryable: StrictBool


class APIErrorResponse(WireModel):
    request_id: ResourceId
    error: ToolError