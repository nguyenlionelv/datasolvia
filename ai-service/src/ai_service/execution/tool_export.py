from dataclasses import asdict
import json
import shutil

from ai_service.processing.validation import validate_data


def export_results(request, directory, output):
    from ai_service.execution.tool_runner import read_frame, read_split

    frame = read_frame(request, directory)
    scope, args = request["scope"], request["arguments"]
    parent = request["datasets"]["source"]["metadata"]
    if args["handoff"] == "train_test":
        train, test = read_split(request, directory, frame)
        partitions = [("train.csv", train), ("test.csv", test)]
        manifest = json.loads((directory / request["split_file"]).read_text(encoding="utf-8"))
        manifest.update(version_ref=request["version_ref"], train_ids=train.index.tolist(), test_ids=test.index.tolist())
        output.json("split-manifest.json", manifest, "split")
    else:
        partitions = [("cleaned.csv", frame)]
    for filename, partition in partitions:
        partition.to_csv(output.directory / filename, index=False)
        output.add(filename, "csv", "text/csv")
    recipe = {"version_ref": request["version_ref"], "split_ref": request.get("split_ref"),
              "target": scope["target"], "id_columns": scope["id_columns"],
              "steps": parent.get("steps", []), "pipeline_steps": parent.get("pipeline_steps", [])}
    output.json("recipe.json", recipe)
    output.json("schema.json", {
        "columns": {c: str(frame[c].dtype) for c in frame}, "row_id_column": frame.index.name,
        "target": scope["target"], "id_columns": scope["id_columns"],
        "feature_columns": [c for c in frame if c not in {scope["target"], *scope["id_columns"]}],
        "labels": frame[scope["target"]].dropna().unique().tolist(),
    }, "schema")
    pipeline_ref = request.get("pipeline_file")
    if pipeline_ref:
        shutil.copyfile(directory / pipeline_ref, output.directory / "preprocessor.joblib")
        output.add("preprocessor.joblib", "transformer", "application/octet-stream", {"role": "pipeline"})
    pipeline_source = '''import json

from ai_service.processing.cleaning import clean_data
from ai_service.processing.features import engineer_features
from ai_service.processing.pipeline import transform_data
from ai_service.processing.types import ProcessingStep

RECIPE = json.loads(%r)


def transform(frame, transformer=None):
    if transformer is not None:
        return transform_data(frame, transformer).data.frame
    output = frame.copy()
    for item in RECIPE["pipeline_steps"]:
        step = ProcessingStep(**item)
        function = clean_data if step.kind == "cleaning" else engineer_features
        output = function(output, step, target=RECIPE["target"], id_columns=RECIPE["id_columns"]).data.frame
    return output
''' % json.dumps(recipe, ensure_ascii=False)
    (output.directory / "pipeline.py").write_text(pipeline_source, encoding="utf-8")
    replayable = parent.get("replayable", True)
    if replayable:
        output.add("pipeline.py", "pipeline", "text/x-python")
    else:
        (output.directory / "pipeline.py").unlink()
    quality = validate_data(frame, target=scope["target"], id_columns=scope["id_columns"], rules={})
    failures = quality.data.loc[~quality.data["passed"], "rule"].tolist()
    report = (
        f"# Báo cáo xử lý\n\nVersion: {request['version_ref']}\n\n"
        f"Số dòng: {len(frame)}; số cột: {len(frame.columns)}\n\n"
        f"Target: {scope['target']}; ID: {', '.join(scope['id_columns'])}\n\n"
        f"Số bước đã ghi nhận: {len(recipe['steps'])}\n\n"
        f"Kiểm tra chất lượng: {quality.metrics['check_status']}\n\n"
        f"Các quy tắc chưa đạt: {', '.join(failures) or 'Không có'}\n\n"
        f"{args['report_text']}\n"
    )
    (output.directory / "report.md").write_text(report, encoding="utf-8")
    output.add("report.md", "report", "text/markdown")
    output.data = {"artifacts": [output.artifact(item) for item in output.files]
                   + [item["artifact"] for item in request.get("attachments", [])]}
    output.metrics = {"row_count": len(frame), "column_count": len(frame.columns),
                      "exported_files": len(output.files), **quality.metrics}
    output.warnings = [asdict(warning) for warning in quality.warnings]
    if not replayable:
        output.warnings.append({"code": "PIPELINE_NOT_REPLAYABLE", "message": "Dữ liệu cleaned có bước Python không bàn giao transformer; không xuất pipeline áp dụng lại", "columns": []})
