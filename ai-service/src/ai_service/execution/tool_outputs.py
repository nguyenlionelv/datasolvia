from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
from uuid import UUID, uuid5

import numpy as np
import pandas as pd

from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.charts import ChartData, TableColumn, TableData


def json_value(value):
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [json_value(item) for item in value]
    if isinstance(value, np.generic):
        return json_value(value.item())
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (str, int, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise ValueError("Giá trị không thể chuyển thành JSON.")


def scalar_metadata(values):
    return {key: json.dumps(json_value(value), ensure_ascii=False) if isinstance(value, (dict, list, tuple))
            else json_value(value) for key, value in values.items()}


class Outputs:
    def __init__(self, request, directory: Path):
        self.request = request
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.files = []
        self.data = {}
        self.metrics = {}
        self.warnings = []
        self.candidate = None

    @property
    def version(self):
        return self.request["candidate_ref"] if self.candidate else self.request["version_ref"]

    def add(self, filename, kind, mime, metadata=None):
        artifact_id = str(uuid5(UUID(self.request["namespace"]), filename))
        self.files.append({"artifact_id": artifact_id, "filename": filename,
                           "kind": kind, "mime_type": mime, "metadata": metadata or {}})
        return artifact_id

    def json(self, filename, value, kind="recipe", metadata=None):
        (self.directory / filename).write_text(
            json.dumps(json_value(value), ensure_ascii=False, allow_nan=False), encoding="utf-8",
        )
        return self.add(filename, kind, "application/json", metadata)

    def table(self, filename, frame, title):
        rows = json.loads(frame.to_json(orient="records", date_format="iso"))
        for row in rows:
            for key, value in row.items():
                if isinstance(value, (dict, list)):
                    row[key] = json.dumps(value, ensure_ascii=False)
        artifact_id = str(uuid5(UUID(self.request["namespace"]), filename))
        columns = [TableColumn(name=str(c), dtype=str(frame[c].dtype)) for c in frame]
        full = TableData(
            table_id=artifact_id, dataset_version_id=self.version, title=title,
            columns=columns, rows=rows, total_rows=len(frame), artifact_ref=artifact_id,
            sampling={}, offset=None, limit=None,
        )
        preview_rows = [{key: value[:256] + "…" if isinstance(value, str) and len(value) > 256 else value
                         for key, value in row.items()} for row in rows[:20]]
        preview = full.model_copy(update={"rows": preview_rows, "offset": 0, "limit": 20})
        self.json(filename, full.model_dump(mode="json"), "table", {"preview": preview.model_dump(mode="json")})
        return artifact_id

    def chart(self, figure, columns, group_by, title, summary, sampling, aggregation):
        number = sum(item["kind"] == "figure_json" for item in self.files)
        stem = f"chart-{number}"
        figure.write_json(self.directory / f"{stem}.json")
        reference = self.add(f"{stem}.json", "figure_json", "application/json",
                             {"sampling": json_value(sampling), "aggregation": json_value(aggregation)})
        images = []
        for extension, mime in (("png", "image/png"), ("svg", "image/svg+xml")):
            filename = f"{stem}.{extension}"
            figure.write_image(self.directory / filename, format=extension)
            images.append(self.add(filename, "image", mime))
        return ChartData(
            chart_id=reference, dataset_version_id=self.version, title=title, summary=summary,
            columns=columns, group_by=group_by, figure_json_ref=reference,
            image_artifact_ids=images, sampling=scalar_metadata(sampling),
            aggregation=scalar_metadata(aggregation),
        ).model_dump(mode="json")

    def artifact(self, descriptor):
        path = self.directory / descriptor["filename"]
        return Artifact(
            artifact_id=descriptor["artifact_id"], run_id=self.request["run_id"],
            dataset_version_id=self.version, kind=descriptor["kind"], filename=path.name,
            mime_type=descriptor["mime_type"], size_bytes=path.stat().st_size,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            download_url=f"/api/v1/artifacts/{descriptor['artifact_id']}",
        ).model_dump(mode="json")

    def ds_result(self, result):
        self.metrics.update(json_value(result.metrics))
        self.warnings.extend(asdict(warning) for warning in result.warnings)

    def finish(self):
        payload = {"data": self.data, "metrics": self.metrics, "warnings": self.warnings,
                   "files": self.files, "candidate": self.candidate}
        (self.directory / "tool-result.json").write_text(
            json.dumps(json_value(payload), ensure_ascii=False, allow_nan=False), encoding="utf-8",
        )
        return payload
