from typing import Literal

from pydantic import Field

from ai_service.schemas.common import DSWarning, NonNegativeInt, ResourceId, Scalar, ToolError, WireModel


class OutputFile(WireModel):
    artifact_id: ResourceId
    filename: str
    kind: Literal["table", "figure_json", "image", "split", "recipe", "transformer", "csv", "report", "pipeline", "schema", "json"]
    mime_type: str
    metadata: dict[str, object] = Field(default_factory=dict)


class CandidateOutput(WireModel):
    candidate_ref: ResourceId
    parent_ref: ResourceId
    filename: Literal["candidate.parquet"] = "candidate.parquet"
    row_count: NonNegativeInt
    columns: dict[str, str]
    row_id_column: str
    metadata: dict[str, object] = Field(default_factory=dict)


class ToolManifest(WireModel):
    data: dict[str, object] = Field(default_factory=dict)
    metrics: dict[str, Scalar] = Field(default_factory=dict)
    warnings: list[DSWarning] = Field(default_factory=list)
    files: list[OutputFile] = Field(default_factory=list)
    candidate: CandidateOutput | None = None
    error: ToolError | None = None
