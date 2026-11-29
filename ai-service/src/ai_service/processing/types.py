from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, Literal, Protocol, TypeVar

from pandas import DataFrame

from ai_service.schemas.common import DSWarning

if TYPE_CHECKING:
    from plotly.graph_objects import Figure

Scalar = str | int | float | bool | None
T = TypeVar("T")


@dataclass(frozen=True)
class DSResult(Generic[T]):
    data: T
    metrics: dict[str, Scalar]
    warnings: list[DSWarning]


@dataclass(frozen=True)
class ProcessingStep:
    kind: Literal["cleaning", "feature"]
    operation: str
    columns: list[str]
    parameters: dict[str, object]


class FittedTransformer(Protocol):
    def transform(self, data: DataFrame) -> DataFrame:
        ...


@dataclass(frozen=True)
class ProfileData:
    columns: DataFrame
    distributions: dict[str, DataFrame]
    class_distribution: DataFrame | None


@dataclass(frozen=True)
class FigureData:
    figure: Figure
    summary: str
    source_rows: int
    used_rows: int
    sampling: dict[str, object]
    aggregation: dict[str, object]


@dataclass(frozen=True)
class SplitData:
    train: DataFrame
    test: DataFrame
    strategy: str
    seed: int | None


@dataclass(frozen=True)
class TransformData:
    frame: DataFrame
    transformer: FittedTransformer | None
    steps: list[ProcessingStep]
    learned_parameters: dict[str, object]
    changes: DataFrame
