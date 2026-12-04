import hashlib
import json
from pathlib import Path
import shutil

import joblib
import pandas as pd
from plotly.graph_objects import Figure

from ai_service.execution.code_validator import validate_code
from ai_service.execution.output_sanitizer import sanitize_output
from ai_service.execution.tool_pipeline import ToolPipeline
from ai_service.execution.tool_runner import candidate, protect, read_frame, read_split
from ai_service.processing.validation import compare_data

def prepare_python(request, directory, output):

    bindings = {}
    for number, (alias, binding) in enumerate(request["arguments"]["inputs"].items()):
        if binding["kind"] == "dataset":
            frame = read_frame(request, directory, alias)
            if binding["partition"] != "all":
                scoped = {**request, "split_file": request["split_files"][alias]}
                train, test = read_split(scoped, directory, frame)
                frame = train if binding["partition"] == "train" else test
            filename = f"bound-{number}.parquet"
            frame.to_parquet(output.directory / filename, index=True)
            bindings[alias] = {"kind": "dataset", "filename": filename}
        else:
            asset = request["bound_artifacts"][alias]
            filename = f"bound-{number}{Path(asset['filename']).suffix}"
            shutil.copyfile(directory / asset["filename"], output.directory / filename)
            bindings[alias] = {"kind": asset["kind"], "filename": filename}
    output.data = {"bindings": bindings}


def load_binding(binding, directory):
    path = directory / binding["filename"]
    kind = binding["kind"]
    if kind == "dataset":
        return pd.read_parquet(path)
    if kind == "transformer":
        return joblib.load(path)
    if kind == "csv":
        return pd.read_csv(path)
    if kind in ("table", "figure_json", "split", "recipe", "schema", "json"):
        value = json.loads(path.read_text(encoding="utf-8"))
        if kind == "table":
            return pd.DataFrame(value["rows"], columns=[c["name"] for c in value["columns"]])
        return Figure(value) if kind == "figure_json" else value
    return path.read_bytes() if kind == "image" else path.read_text(encoding="utf-8")


def run_python(request, directory, output):
    code = request["arguments"]["code"]
    validate_code(code)
    environment = {alias: load_binding(binding, directory) for alias, binding in request["bindings"].items()}
    input_rows = sum(len(value) for value in environment.values() if isinstance(value, pd.DataFrame))
    exec(compile(code, "<tool-python>", "exec"), environment)
    result = environment.get("result")
    if not isinstance(result, dict):
        raise ValueError("Code phải gán result thành dict theo mô tả tool.")
    if request["arguments"]["output_kind"] == "transformation":
        frame = result.get("frame")
        if not isinstance(frame, pd.DataFrame):
            raise ValueError("Transformation cần result['frame'] là DataFrame.")
        frame.to_parquet(output.directory / "python-frame.parquet", index=True)
        transformer = result.get("transformer")
        if transformer is not None:
            if not callable(getattr(transformer, "transform", None)):
                raise ValueError("Transformer phải có transform(data).")
            joblib.dump(transformer, output.directory / "python-transformer.joblib")
        output.data = {"has_transformer": transformer is not None}
    else:
        tables = result.get("tables", {})
        figures = result.get("figures", {})
        if not isinstance(tables, dict) or not isinstance(figures, dict):
            raise ValueError("tables và figures phải là mapping tên tới DataFrame/Figure.")
        previews = []
        for i, (title, frame) in enumerate(tables.items()):
            if not isinstance(frame, pd.DataFrame):
                raise ValueError("Mỗi table phải là DataFrame.")
            output.table(f"python-table-{i}.json", frame, str(title))
            previews.append(output.files[-1]["metadata"]["preview"])
        charts = []
        for title, figure in figures.items():
            if not isinstance(figure, Figure):
                raise ValueError("Mỗi figure phải là Plotly Figure.")
            charts.append(output.chart(figure, [], [], str(title), "Biểu đồ từ Python đã chạy trong sandbox",
                                       {"method": "custom_code", "source_rows": input_rows, "used_rows": None},
                                       {"method": "custom_code"}))
        if figures:
            output.warnings.append({"code": "CUSTOM_CHART", "message": "Số dòng tổng hợp/lấy mẫu của biểu đồ tùy biến chưa được suy ra tự động", "columns": []})
        extra_files = result.get("artifacts", [])
        if not isinstance(extra_files, list) or any(not isinstance(name, str) or Path(name).name != name for name in extra_files):
            raise ValueError("artifacts phải là danh sách tên file trong /output.")
        if set(extra_files) & {"tool-result.json", "tool.json", "candidate.parquet", "python-frame.parquet", "python-transformer.joblib"}:
            raise ValueError("Tên artifact trùng file dành riêng của runner.")
        formats = {".csv": ("csv", "text/csv"), ".json": ("json", "application/json"),
                   ".md": ("report", "text/markdown"), ".py": ("pipeline", "text/x-python"),
                   ".joblib": ("transformer", "application/octet-stream")}
        for filename in extra_files:
            path = output.directory / filename
            if not path.is_file() or path.suffix not in formats:
                raise ValueError("File output không tồn tại hoặc không thuộc định dạng được hỗ trợ.")
            if path.suffix == ".csv":
                pd.read_csv(path)
            elif path.suffix == ".json":
                json.loads(path.read_text(encoding="utf-8"))
            if filename not in {item["filename"] for item in output.files}:
                kind, mime = formats[path.suffix]
                output.add(filename, kind, mime)
        output.data = {"kind": "analysis", "text": sanitize_output(str(result.get("text", ""))),
                       "tables": previews, "charts": charts, "artifacts": [output.artifact(item) for item in output.files]}
        output.metrics = {"input_rows": input_rows, "table_count": len(previews), "chart_count": len(charts)}


def finish_python(request, directory, output):

    scope = request["scope"]
    before = read_frame(request, directory, request["source_alias"])
    transformed = pd.read_parquet(directory / "python-frame.parquet")
    transformer_path = directory / "python-transformer.joblib"
    transformer = joblib.load(transformer_path) if transformer_path.exists() else None
    kwargs = {"target": scope["target"], "id_columns": scope["id_columns"]}
    if request.get("split_file"):
        train, test = read_split(request, directory, before)
        protect(train, transformed, **kwargs, allow_drop=True)
        if transformer is None:
            raise ValueError("Transformation train_test cần transformer đã fit từ train.")
        tested = transformer.transform(test.copy())
        protect(test, tested, **kwargs, allow_drop=False)
        if list(transformed.columns) != list(tested.columns) or not transformed.dtypes.equals(tested.dtypes):
            raise ValueError("Transformer không giữ schema train/test giống nhau.")
        joined = pd.concat([transformed, tested])
        after = joined.loc[before.index[before.index.isin(joined.index)]].copy()
    else:
        protect(before, transformed, **kwargs, allow_drop=True)
        after = transformed
    parent = request["datasets"][request["source_alias"]]["metadata"]
    code = request["arguments"]["code"]
    step = {"kind": "python", "operation": "execute_python", "code_sha256": hashlib.sha256(code.encode()).hexdigest()}
    metadata = {"steps": parent.get("steps", []) + [step], "pipeline_steps": parent.get("pipeline_steps", []) + [step],
                "pipeline_input_columns": parent.get("pipeline_input_columns", list(before.columns)),
                "split_ref": request.get("split_ref"), "target": scope["target"], "id_columns": scope["id_columns"],
                "replayable": transformer is not None and parent.get("replayable", True)}
    candidate(request, output, after, metadata)
    transformer_ref = None
    metadata["pipeline_ref"] = None
    if transformer is not None:
        shutil.copyfile(transformer_path, output.directory / "step.joblib")
        transformer_ref = output.add("step.joblib", "transformer", "application/octet-stream", {"role": "python_step"})
        if metadata["replayable"]:
            previous = joblib.load(directory / request["pipeline_file"]) if request.get("pipeline_file") else None
            processors = tuple(previous.processors) if previous else ()
            pipeline = ToolPipeline(processors + (transformer,), scope["target"], tuple(scope["id_columns"]),
                                    tuple(metadata["pipeline_input_columns"]), tuple(after.columns))
            joblib.dump(pipeline, output.directory / "pipeline.joblib")
            metadata["pipeline_ref"] = output.add("pipeline.joblib", "transformer", "application/octet-stream", {"role": "pipeline"})
    else:
        metadata["pipeline_ref"] = None
        output.warnings.append({"code": "NO_REUSABLE_TRANSFORMER", "message": "Đã tạo dữ liệu cleaned; code không bàn giao transformer để áp dụng lại", "columns": []})
    (output.directory / "operation.py").write_text(code, encoding="utf-8")
    code_ref = output.add("operation.py", "pipeline", "text/x-python")
    metadata["code_ref"] = code_ref
    recipe_ref = output.json("recipe.json", {**metadata, "code_ref": code_ref,
                                            "fit_on": "train" if request.get("split_file") else "all"})
    metadata["recipe_ref"] = recipe_ref
    compared = compare_data(before, after, target=scope["target"])
    output.ds_result(compared)
    output.data = {"kind": "transformation", "changes_ref": output.table("changes.json", compared.data, "Thay đổi từ Python"),
                   "recipe_ref": recipe_ref, "transformer_ref": transformer_ref}
