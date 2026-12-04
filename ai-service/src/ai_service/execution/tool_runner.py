"""File tool_runner.py tổng hợp các hàm thực thi tool, 
bao gồm đọc dữ liệu đầu vào, chạy tool và lưu kết quả đầu ra.
"""
from dataclasses import asdict
import json
from pathlib import Path

import joblib
import pandas as pd
from pandas.testing import assert_frame_equal

from ai_service.execution.tool_outputs import Outputs
from ai_service.processing.cleaning import clean_data
from ai_service.processing.features import engineer_features
from ai_service.processing.outliers import detect_outliers
from ai_service.execution.tool_pipeline import ToolPipeline
from ai_service.processing._transforms import StepTransformer
from ai_service.processing.profiling import profile_data
from ai_service.processing.schema import recommend_schema
from ai_service.processing.splitting import split_data
from ai_service.processing.statistics import test_statistics
from ai_service.processing.types import ProcessingStep
from ai_service.processing.validation import compare_data
from ai_service.processing.visualization import create_figure


def read_frame(request, directory, alias="source"):
    resource = request["datasets"][alias]
    frame = pd.read_parquet(directory / resource["filename"])
    if (not frame.index.is_unique or frame.index.hasnans
            or frame.index.name != resource["row_id_column"]
            or {c: str(frame[c].dtype) for c in frame} != resource["columns"]):
        raise ValueError("Snapshot không khớp schema hoặc mã dòng đã lưu.")
    return frame


def read_split(request, directory, frame):
    split = json.loads((directory / request["split_file"]).read_text(encoding="utf-8"))
    train_ids, test_ids = split["train_ids"], split["test_ids"]
    if (len(set(train_ids)) != len(train_ids) or len(set(test_ids)) != len(test_ids)
            or set(train_ids) & set(test_ids) or not set(test_ids) <= set(frame.index)
            or not set(frame.index) <= set(train_ids) | set(test_ids)):
        raise ValueError("Split không khớp mã dòng của snapshot.")
    train = frame.loc[[row for row in train_ids if row in frame.index]].copy()
    test = frame.loc[test_ids].copy()
    if train.empty or test.empty:
        raise ValueError("Train/test không được rỗng.")
    return train, test


def selected_frame(request, directory):
    frame = read_frame(request, directory)
    partition = request["arguments"].get("partition", "all")
    if partition == "all":
        return frame
    train, test = read_split(request, directory, frame)
    return train if partition == "train" else test


def result_title(arguments, default):
    if arguments.get("title"):
        return arguments["title"].strip()
    columns = arguments.get("columns")
    return f"{default} — {', '.join(columns)}" if columns else default


def analysis(request, directory, output):
    name = request["tool"]
    args = request["arguments"]
    if name == "compare_versions":
        result = compare_data(read_frame(request, directory, "before"),
                              read_frame(request, directory, "after"), target=request["scope"]["target"])
        output.data = {"differences_ref": output.table("differences.json", result.data,
                                                      result_title(args, "So sánh dữ liệu"))}
    else:
        frame = selected_frame(request, directory)
        if name == "profile_data":
            result = profile_data(frame, target=args.get("target"))
            columns = args.get("columns")
            summary = result.data.columns
            if columns is not None:
                summary = summary.set_index("column").loc[columns].reset_index()
            include_distributions = args.get("include_distributions", False)
            output.data = {
                "columns_ref": output.table("columns.json", summary, result_title(args, "Tổng quan dữ liệu")),
                "distribution_refs": {
                    column: output.table(f"distribution-{i}.json", result.data.distributions[column],
                                         f"Phân phối {column}")
                    for i, column in enumerate(summary["column"])
                } if include_distributions else {},
                "class_distribution_ref": output.table("classes.json", result.data.class_distribution,
                                                        f"Tỷ lệ lớp — {args['target']}")
                if include_distributions and result.data.class_distribution is not None else None,
            }
        elif name == "recommend_schema":
            result = recommend_schema(frame)
            output.data = {"recommendations_ref": output.table("schema.json", result.data,
                                                              result_title(args, "Đề xuất kiểu dữ liệu"))}
        elif name in ("test_statistics", "detect_outliers"):
            function = test_statistics if name == "test_statistics" else detect_outliers
            result = function(frame, method=args["method"], columns=args["columns"], parameters=args["parameters"])
            field = "results_ref" if name == "test_statistics" else "outliers_ref"
            titles = {
                "describe": "Thống kê mô tả",
                "pearson": "Tương quan Pearson",
                "spearman": "Tương quan Spearman",
                "chi_square": "Kiểm định Chi-square",
                "welch_t": "Kiểm định Welch",
                "iqr": "Giá trị bất thường theo IQR",
                "zscore": "Giá trị bất thường theo Z-score",
                "isolation_forest": "Giá trị bất thường theo Isolation Forest",
            }
            output.data = {field: output.table("results.json", result.data,
                                              result_title(args, titles[args["method"]]))}
        else:
            result = create_figure(frame, chart_type=args["chart_type"], columns=args["columns"],
                                   group_by=args["group_by"], parameters=args["parameters"])
            figure = result.data
            output.data = {"chart": output.chart(figure.figure, args["columns"], args["group_by"],
                                                  args["chart_type"], figure.summary,
                                                  figure.sampling, figure.aggregation)}
    output.ds_result(result)
    if name == "profile_data" and args.get("columns") is not None:
        # Metrics toàn bảng không thuộc kết quả profiling giới hạn theo cột
        output.metrics.clear()


def split(request, directory, output):
    args = request["arguments"]
    frame = read_frame(request, directory)
    result = split_data(frame, target=request["scope"]["target"], strategy=args["strategy"],
                        test_size=args["test_size"], seed=args["seed"],
                        group_column=args.get("group_column"), time_column=args.get("time_column"))
    data = result.data
    manifest = {"dataset_id": request["dataset_id"], "version_ref": request["version_ref"],
                "target": request["scope"]["target"], "strategy": data.strategy, "seed": data.seed,
                "test_size": args["test_size"], "actual_test_ratio": len(data.test) / len(frame),
                "group_column": args.get("group_column"), "time_column": args.get("time_column"),
                "train_ids": data.train.index.tolist(), "test_ids": data.test.index.tolist()}
    reference = output.json("split.json", manifest, "split")
    output.data = {"split_ref": reference, "strategy": data.strategy, "seed": data.seed,
                   "train_rows": len(data.train), "test_rows": len(data.test)}
    output.ds_result(result)


def protect(before, after, target, id_columns, *, allow_drop):
    if (not isinstance(after, pd.DataFrame) or not after.index.is_unique or after.index.hasnans
            or not after.columns.is_unique or not all(isinstance(c, str) for c in after)):
        raise ValueError("Output cần DataFrame với schema và row ID hợp lệ.")
    if not set(after.index) <= set(before.index) or not allow_drop and not after.index.equals(before.index):
        raise ValueError("Output làm thay đổi mã dòng không được phép.")
    protected = [target, *id_columns]
    try:
        assert_frame_equal(before.loc[after.index, protected], after[protected])
    except (AssertionError, KeyError) as error:
        raise ValueError("Output đã sửa hoặc loại target/ID.") from error


def candidate(request, output, frame, metadata):
    frame.to_parquet(output.directory / "candidate.parquet", index=True)
    output.candidate = {
        "candidate_ref": request["candidate_ref"], "parent_ref": request["version_ref"],
        "filename": "candidate.parquet", "row_count": len(frame),
        "columns": {c: str(frame[c].dtype) for c in frame}, "row_id_column": frame.index.name,
        "metadata": metadata,
    }


def transform(request, directory, output):
    args, scope = request["arguments"], request["scope"]
    before = read_frame(request, directory)
    function = clean_data if request["tool"] == "clean_data" else engineer_features
    step = ProcessingStep("cleaning" if function is clean_data else "feature", args["operation"],
                          args["columns"], args["parameters"])
    fitted = joblib.load(directory / request["transformer_file"]) if request.get("transformer_file") else None
    removes_rows = step.operation == "drop_duplicates" or (step.operation == "handle_outliers" and step.parameters["action"] == "drop_rows")
    kwargs = {"target": scope["target"], "id_columns": scope["id_columns"]}
    if request.get("split_file"):
        train, test = read_split(request, directory, before)
        computed = function(train, step, **kwargs, fit=fitted is None, transformer=fitted)
        trained = computed.data.frame
        tested_result = None if removes_rows else function(test, step, **kwargs, transformer=computed.data.transformer)
        tested = test.copy() if tested_result is None else tested_result.data.frame
        protect(train, trained, **kwargs, allow_drop=True)
        protect(test, tested, **kwargs, allow_drop=False)
        if list(trained.columns) != list(tested.columns) or not trained.dtypes.equals(tested.dtypes):
            raise ValueError("Train/test không có cùng schema sau biến đổi.")
        joined = pd.concat([trained, tested])
        after = joined.loc[before.index[before.index.isin(joined.index)]].copy()
    else:
        computed = function(before, step, **kwargs, fit=False, transformer=fitted)
        after = computed.data.frame
        protect(before, after, **kwargs, allow_drop=scope["handoff"] == "cleaned")
    parent = request["datasets"]["source"]["metadata"]
    steps = parent.get("steps", []) + [asdict(step)]
    pipeline_steps = list(parent.get("pipeline_steps", []))
    previous = joblib.load(directory / request["pipeline_file"]) if request.get("pipeline_file") else None
    processors = list(previous.processors) if previous else [
        StepTransformer(ProcessingStep(**item), scope["target"], scope["id_columns"], {})
        for item in pipeline_steps if item["kind"] in {"cleaning", "feature"}
    ]
    if not removes_rows:
        pipeline_steps.append(asdict(step))
        processors.append(computed.data.transformer or StepTransformer(step, scope["target"], scope["id_columns"], {}))
    pipeline_ref = None
    metadata = {"steps": steps, "pipeline_steps": pipeline_steps,
                "pipeline_input_columns": parent.get("pipeline_input_columns", list(before.columns)),
                "pipeline_input_dtypes": parent.get("pipeline_input_dtypes", {c: str(before[c].dtype) for c in before}),
                "split_ref": request.get("split_ref"), "target": scope["target"], "id_columns": scope["id_columns"],
                "replayable": parent.get("replayable", True)}
    candidate(request, output, after, metadata)
    transformer_ref = None
    if computed.data.transformer is not None and not removes_rows:
        joblib.dump(computed.data.transformer, output.directory / "step.joblib")
        transformer_ref = output.add("step.joblib", "transformer", "application/octet-stream", {
            "step": asdict(step), "target": scope["target"], "id_columns": scope["id_columns"],
            "fit_version_ref": request["version_ref"], "split_ref": request.get("split_ref"),
        })
    if metadata["replayable"] and (previous is not None or computed.data.transformer is not None and not removes_rows):
        pipeline = ToolPipeline(
            tuple(processors), scope["target"], tuple(scope["id_columns"]),
            tuple(metadata["pipeline_input_columns"]), tuple(after.columns),
        )
        joblib.dump(pipeline, output.directory / "pipeline.joblib")
        pipeline_ref = output.add("pipeline.joblib", "transformer", "application/octet-stream", {"role": "pipeline"})
    metadata["pipeline_ref"] = pipeline_ref
    recipe = {**metadata, "operation": asdict(step), "fit_on": "train" if request.get("split_file") else "reuse_or_stateless",
              "training_only": removes_rows, "learned_parameters": computed.data.learned_parameters,
              "source_version_ref": request["version_ref"], "removed_row_ids": before.index.difference(after.index).tolist()}
    recipe_ref = output.json("recipe.json", recipe)
    metadata["recipe_ref"] = recipe_ref
    comparison = compare_data(before, after, target=scope["target"])
    output.data = {"changes_ref": output.table("changes.json", comparison.data,
                                              result_title(args, "Thay đổi dữ liệu")),
                   "recipe_ref": recipe_ref, "transformer_ref": transformer_ref}
    output.ds_result(computed)
    if request.get("split_file"):
        output.metrics = {f"train_{key}": value for key, value in output.metrics.items()}
        if tested_result is not None:
            output.metrics.update({f"test_{key}": value for key, value in tested_result.metrics.items()})
            output.warnings.extend(asdict(w) for w in tested_result.warnings)
    output.metrics.update(input_rows=len(before), output_rows=len(after), removed_rows=len(before) - len(after))
    output.warnings.extend(asdict(w) for w in comparison.warnings)


def export(request, directory, output):
    from ai_service.execution.tool_export import export_results

    export_results(request, directory, output)


def run_tool(request, input_dir=Path("/input"), output_dir=Path("/output")):
    handlers = {
        "profile_data": analysis, "recommend_schema": analysis, "test_statistics": analysis,
        "detect_outliers": analysis, "visualize_data": analysis, "compare_versions": analysis,
        "split_data": split, "clean_data": transform, "engineer_features": transform,
        "export_results": export,
    }
    from ai_service.execution.tool_python import prepare_python, run_python, finish_python

    handlers.update(prepare_python=prepare_python, execute_python=run_python, finish_python=finish_python)
    output = Outputs(request, output_dir)
    try:
        handler = handlers[request["tool"]]
        handler(request, input_dir, output)
        return output.finish()
    except (ValueError, TypeError, KeyError, NotImplementedError) as error:
        from ai_service.execution.output_sanitizer import sanitize_output

        payload = {"error": {"code": "INVALID_DS_INPUT", "message": sanitize_output(str(error)), "retryable": False}}
        (output_dir / "tool-result.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return payload


def main():
    request = json.loads(Path("/input/tool.json").read_text(encoding="utf-8"))
    run_tool(request)
