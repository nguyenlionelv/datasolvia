import copy
import importlib
import inspect
import itertools
import json
from pathlib import Path
import re
import sys

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_service.main import app
from ai_service.schemas import artifacts, datasets, runs, tools


def validate_round_trip(model, payload):
    adapter = TypeAdapter(model)
    value = adapter.validate_python(copy.deepcopy(payload))
    return adapter.validate_json(adapter.dump_json(value))


def test_all_schema_models_generate_json_schema():
    directory = Path(__file__).resolve().parents[1] / "src/ai_service/schemas"
    for path in directory.glob("*.py"):
        module = importlib.import_module("ai_service.schemas." + path.stem)
        for value in vars(module).values():
            if (
                inspect.isclass(value)
                and issubclass(value, BaseModel)
                and value.__module__ == module.__name__
            ):
                value.model_json_schema()


@pytest.mark.parametrize(
    'partition,split_ref',
    [('all', None), ('train', 'split1'), ('test', 'split1')],
)
def test_valid_data_selection(partition, split_ref):
    validate_round_trip(tools.ProfileDataInput, {
        "version_ref": "v1", "partition": partition, "split_ref": split_ref,
    })


@pytest.mark.parametrize(
    'partition,split_ref',
    [('all', 'split1'), ('train', None), ('test', None), ('unknown', None)],
)
def test_invalid_data_selection(partition, split_ref):
    with pytest.raises(ValidationError):
        tools.ProfileDataInput.model_validate({
            "version_ref": "v1", "partition": partition, "split_ref": split_ref,
        })


@pytest.mark.parametrize(
    'model,variant_key,variant,columns,parameters',
    [
        (tools.StatisticsInput, 'method', 'describe', ['age'], {}),
        (tools.StatisticsInput, 'method', 'pearson', ['age', 'income'], {}),
        (tools.StatisticsInput, 'method', 'spearman', ['age', 'income'], {}),
        (tools.StatisticsInput, 'method', 'chi_square', ['city', 'churn'], {}),
        (
            tools.StatisticsInput,
            'method',
            'welch_t',
            ['age', 'churn'],
            {'groups': [0, 1]},
        ),
        (tools.OutlierInput, 'method', 'iqr', ['age'], {}),
        (tools.OutlierInput, 'method', 'zscore', ['age'], {}),
        (tools.OutlierInput, 'method', 'isolation_forest', ['age', 'income'], {}),
        (tools.VisualizationInput, 'chart_type', 'histogram', ['age'], {}),
        (tools.VisualizationInput, 'chart_type', 'box', ['age'], {}),
        (tools.VisualizationInput, 'chart_type', 'violin', ['age'], {}),
        (tools.VisualizationInput, 'chart_type', 'scatter', ['age', 'income'], {}),
        (tools.VisualizationInput, 'chart_type', 'bar', ['city'], {}),
        (
            tools.VisualizationInput,
            'chart_type',
            'bar',
            ['city', 'income'],
            {'aggregation': 'sum'},
        ),
        (tools.VisualizationInput, 'chart_type', 'line', ['date', 'income'], {}),
        (
            tools.VisualizationInput,
            'chart_type',
            'heatmap',
            ['age', 'income'],
            {'kind': 'correlation'},
        ),
        (
            tools.VisualizationInput,
            'chart_type',
            'heatmap',
            ['age'],
            {'kind': 'missing'},
        ),
        (
            tools.VisualizationInput,
            'chart_type',
            'scatter_matrix',
            ['age', 'income'],
            {},
        ),
        (tools.CleanDataInput, 'operation', 'drop_duplicates', ['age'], {}),
        (
            tools.CleanDataInput,
            'operation',
            'fill_missing',
            ['age'],
            {'strategy': 'mean'},
        ),
        (
            tools.CleanDataInput,
            'operation',
            'fill_missing',
            ['age'],
            {'strategy': 'constant', 'value': 0},
        ),
        (
            tools.CleanDataInput,
            'operation',
            'convert_dtype',
            ['age'],
            {'dtype': 'integer'},
        ),
        (
            tools.CleanDataInput,
            'operation',
            'handle_outliers',
            ['age'],
            {'action': 'clip', 'method': 'iqr'},
        ),
        (
            tools.CleanDataInput,
            'operation',
            'handle_outliers',
            ['age'],
            {'action': 'drop_rows', 'method': 'zscore'},
        ),
        (tools.FeatureInput, 'operation', 'one_hot', ['city'], {}),
        (
            tools.FeatureInput,
            'operation',
            'ordinal',
            ['city'],
            {'categories': {'city': ['A', 'B']}},
        ),
        (
            tools.FeatureInput,
            'operation',
            'ordinal',
            ['city'],
            {
                'categories': {'city': ['A', 'B']},
                'handle_unknown': 'use_encoded_value',
                'unknown_value': -1,
            },
        ),
        (tools.FeatureInput, 'operation', 'scale', ['age'], {'method': 'standard'}),
        (tools.FeatureInput, 'operation', 'scale', ['age'], {'method': 'min_max'}),
        (tools.FeatureInput, 'operation', 'scale', ['age'], {'method': 'robust'}),
        (tools.FeatureInput, 'operation', 'log_transform', ['income'], {}),
        (tools.FeatureInput, 'operation', 'binning', ['age'], {'strategy': 'uniform'}),
        (
            tools.FeatureInput,
            'operation',
            'numeric_feature',
            ['age', 'income'],
            {'formula': 'sum', 'output_column': 'sum_feature'},
        ),
        (
            tools.FeatureInput,
            'operation',
            'numeric_feature',
            ['age', 'income'],
            {
                'formula': 'ratio',
                'output_column': 'ratio_feature',
                'zero_policy': 'missing',
            },
        ),
        (
            tools.FeatureInput,
            'operation',
            'datetime_features',
            ['date'],
            {'components': ['year', 'month']},
        ),
    ],
)
def test_tool_variants(model, variant_key, variant, columns, parameters):
    payload = {
        "version_ref": "v1", variant_key: variant,
        "columns": columns, "parameters": parameters,
    }
    if variant_key == "operation":
        payload["split_ref"] = "split1"
    validate_round_trip(model, payload)


@pytest.mark.parametrize(
    'model,payload',
    [
        (
            tools.StatisticsInput,
            {'method': 'pearson', 'columns': ['age'], 'parameters': {}},
        ),
        (
            tools.StatisticsInput,
            {
                'method': 'describe',
                'columns': ['age'],
                'parameters': {'percentiles': [0.75, 0.25]},
            },
        ),
        (
            tools.StatisticsInput,
            {
                'method': 'describe',
                'columns': ['age'],
                'parameters': {'percentiles': [0.5, 0.5]},
            },
        ),
        (
            tools.StatisticsInput,
            {
                'method': 'pearson',
                'columns': ['age', 'income'],
                'parameters': {'alpha': 1},
            },
        ),
        (
            tools.StatisticsInput,
            {
                'method': 'welch_t',
                'columns': ['age', 'churn'],
                'parameters': {'groups': [1, 1]},
            },
        ),
        (
            tools.StatisticsInput,
            {
                'method': 'welch_t',
                'columns': ['age', 'churn'],
                'parameters': {'groups': [None, 1]},
            },
        ),
        (
            tools.OutlierInput,
            {'method': 'iqr', 'columns': ['age'], 'parameters': {'factor': 0}},
        ),
        (
            tools.OutlierInput,
            {'method': 'iqr', 'columns': ['age'], 'parameters': {'threshold': 3}},
        ),
        (
            tools.OutlierInput,
            {'method': 'iqr', 'columns': ['age', 'age'], 'parameters': {}},
        ),
        (
            tools.OutlierInput,
            {'method': 'zscore', 'columns': ['age'], 'parameters': {'ddof': True}},
        ),
        (
            tools.OutlierInput,
            {
                'method': 'isolation_forest',
                'columns': ['age'],
                'parameters': {'n_estimators': 501},
            },
        ),
        (
            tools.OutlierInput,
            {
                'method': 'isolation_forest',
                'columns': ['age'],
                'parameters': {'contamination': 0.6},
            },
        ),
        (
            tools.VisualizationInput,
            {'chart_type': 'histogram', 'columns': ['age'], 'parameters': {'bins': 201}},
        ),
        (
            tools.VisualizationInput,
            {
                'chart_type': 'scatter',
                'columns': ['age', 'income'],
                'parameters': {'max_points': 5001},
            },
        ),
        (
            tools.VisualizationInput,
            {
                'chart_type': 'bar',
                'columns': ['age'],
                'parameters': {'aggregation': 'sum'},
            },
        ),
        (
            tools.VisualizationInput,
            {
                'chart_type': 'heatmap',
                'columns': ['age'],
                'parameters': {'kind': 'correlation'},
            },
        ),
        (
            tools.VisualizationInput,
            {
                'chart_type': 'heatmap',
                'columns': ['age'],
                'parameters': {'kind': 'missing', 'method': 'pearson'},
            },
        ),
        (
            tools.VisualizationInput,
            {
                'chart_type': 'line',
                'columns': ['date', 'income'],
                'parameters': {'time_unit': 'day'},
            },
        ),
        (
            tools.VisualizationInput,
            {
                'chart_type': 'box',
                'columns': ['age'],
                'group_by': ['city', 'churn'],
                'parameters': {},
            },
        ),
        (
            tools.CleanDataInput,
            {
                'operation': 'fill_missing',
                'columns': ['age'],
                'parameters': {'strategy': 'mean'},
            },
        ),
        (
            tools.CleanDataInput,
            {
                'operation': 'fill_missing',
                'columns': ['age'],
                'parameters': {'strategy': 'constant', 'value': None},
            },
        ),
        (
            tools.CleanDataInput,
            {
                'operation': 'fill_missing',
                'columns': ['age'],
                'split_ref': 'split1',
                'parameters': {'strategy': 'mean', 'value': 0},
            },
        ),
        (
            tools.CleanDataInput,
            {
                'operation': 'convert_dtype',
                'columns': ['age'],
                'parameters': {'dtype': 'integer', 'datetime_format': '%Y'},
            },
        ),
        (
            tools.CleanDataInput,
            {
                'operation': 'handle_outliers',
                'columns': ['age'],
                'parameters': {'action': 'clip', 'method': 'iqr'},
            },
        ),
        (
            tools.FeatureInput,
            {'operation': 'one_hot', 'columns': ['city'], 'parameters': {}},
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'ordinal',
                'columns': ['city'],
                'split_ref': 'split1',
                'parameters': {'categories': {'city': ['A', 'A']}},
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'ordinal',
                'columns': ['city'],
                'split_ref': 'split1',
                'parameters': {'categories': {'wrong': ['A']}},
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'ordinal',
                'columns': ['city'],
                'split_ref': 'split1',
                'parameters': {
                                  'categories': {'city': ['A', 'B']},
                                  'handle_unknown': 'use_encoded_value',
                                  'unknown_value': 1,
                              },
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'scale',
                'columns': ['age'],
                'split_ref': 'split1',
                'parameters': {'method': 'min_max', 'feature_range': [1, 0]},
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'scale',
                'columns': ['age'],
                'split_ref': 'split1',
                'parameters': {'method': 'standard', 'feature_range': [0, 1]},
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'scale',
                'columns': ['age'],
                'split_ref': 'split1',
                'parameters': {'method': 'robust', 'quantile_range': [0, 75]},
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'binning',
                'columns': ['age'],
                'split_ref': 'split1',
                'parameters': {'strategy': 'quantile', 'n_bins': 21},
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'numeric_feature',
                'columns': ['age', 'income'],
                'parameters': {
                                  'formula': 'sum',
                                  'output_column': 'sum',
                                  'zero_policy': 'error',
                              },
            },
        ),
        (
            tools.FeatureInput,
            {
                'operation': 'datetime_features',
                'columns': ['date'],
                'parameters': {'components': ['year', 'year']},
            },
        ),
    ],
)
def test_invalid_tool_parameters(model, payload):
    with pytest.raises(ValidationError):
        model.model_validate({"version_ref": "v1", **payload})


def test_learned_transform_can_reuse_fitted_transformer():
    validate_round_trip(tools.CleanDataInput, {
        "version_ref": "v1", "transformer_ref": "fitted1",
        "operation": "fill_missing", "columns": ["age"], "parameters": {"strategy": "median"},
    })


@pytest.mark.parametrize(
    'strategy,column',
    [
        ('random', {}),
        ('stratified', {}),
        ('group', {'group_column': 'customer'}),
        ('time', {'time_column': 'date'}),
    ],
)
def test_split_strategies(strategy, column):
    validate_round_trip(tools.SplitDataInput, {"version_ref": "v1", "strategy": strategy, **column})


@pytest.mark.parametrize(
    'extra',
    [
        {'strategy': 'group'},
        {'strategy': 'time'},
        {'group_column': 'customer'},
        {'strategy': 'group', 'group_column': 'customer', 'time_column': 'date'},
        {'test_size': 0},
        {'test_size': 1},
        {'seed': -1},
        {'test_size': float('nan')},
    ],
)
def test_invalid_split(extra):
    with pytest.raises(ValidationError):
        tools.SplitDataInput.model_validate({"version_ref": "v1", **extra})


@pytest.mark.parametrize(
    'alias',
    ['data', 'train_data', '_input', 'd1'],
)
def test_python_alias(alias):
    validate_round_trip(tools.ExecutePythonInput, {
        "code": "print(data)", "inputs": {alias: {"kind": "dataset", "version_ref": "v1"}},
        "output_kind": "analysis",
    })


@pytest.mark.parametrize(
    'alias',
    ['class', '__builtins__', '../data', '1data', 'x' * 65],
)
def test_invalid_python_alias(alias):
    with pytest.raises(ValidationError):
        tools.ExecutePythonInput.model_validate({
            "code": "print(data)", "inputs": {alias: {"kind": "artifact", "artifact_ref": "a1"}},
            "output_kind": "analysis",
        })


def test_export_requires_split_for_train_test():
    with pytest.raises(ValidationError):
        tools.ExportResultsInput.model_validate({"version_ref": "v1", "handoff": "train_test"})
    validate_round_trip(tools.ExportResultsInput, {
        "version_ref": "v1", "handoff": "train_test", "split_ref": "split1",
    })


@pytest.mark.parametrize("candidate,valid", [(None, False), ("candidate1", True)])
def test_transform_result_requires_candidate(candidate, valid):
    payload = {
        "tool_name": "clean_data", "tool_call_id": "tc1", "operation_id": "op1",
        "status": "success", "candidate_version_ref": candidate,
        "data": {"changes_ref": "changes1", "recipe_ref": "recipe1", "transformer_ref": None},
        "metrics": {}, "warnings": [], "artifact_refs": ["changes1", "recipe1"],
    }
    if valid:
        validate_round_trip(tools.ToolResult[tools.TransformOutput], payload)
    else:
        with pytest.raises(ValidationError):
            tools.ToolResult[tools.TransformOutput].model_validate(payload)


def test_public_tool_union_rejects_candidate_for_read_only_result():
    payload = {
        "tool_name": "test_statistics", "tool_call_id": "tc1", "operation_id": "op1",
        "status": "success", "candidate_version_ref": "candidate1",
        "data": {"results_ref": "a1"}, "metrics": {}, "warnings": [], "artifact_refs": ["a1"],
    }
    with pytest.raises(ValidationError):
        tools.ToolResult[tools.ToolOutput].model_validate(payload)
    payload["candidate_version_ref"] = None
    validate_round_trip(tools.ToolResult[tools.ToolOutput], payload)


@pytest.mark.parametrize("strategy,seed,valid", [
    ("random", 42, True), ("stratified", 42, True), ("group", 42, True),
    ("time", None, True), ("time", 42, False), ("stratified", None, False),
])
def test_split_output_records_effective_seed(strategy, seed, valid):
    payload = {
        "split_ref": "split1", "strategy": strategy, "seed": seed,
        "train_rows": 80, "test_rows": 20,
    }
    if valid:
        validate_round_trip(tools.SplitOutput, payload)
    else:
        with pytest.raises(ValidationError):
            tools.SplitOutput.model_validate(payload)


def version(number=1):
    return {
        "version_id": f"v{number}", "parent_version_id": None if number == 1 else "v1",
        "version_number": number, "created_at": "2026-11-24T08:30:00Z",
        "created_by_run_id": "r1", "summary": "Snapshot", "row_count": 20,
        "column_count": 120, "csv_artifact": None,
    }


def artifact():
    return {
        "artifact_id": "original1", "run_id": "r1", "dataset_version_id": "v1",
        "kind": "dataset_original", "filename": "original.csv", "mime_type": "text/csv",
        "size_bytes": 100, "sha256": "a" * 64, "download_url": "/api/v1/artifacts/original1",
    }


def version_page():
    return {
        "dataset_id": "d1", "current_version_id": "v1", "revision": 3,
        "original_artifact": artifact(), "items": [version(3), version(2)],
        "total": 3, "offset": 0, "limit": 2,
    }


def test_versions_support_pagination_and_intermediate_without_csv():
    validate_round_trip(datasets.VersionListResponse, version_page())
    validate_round_trip(datasets.VersionListResponse, {**version_page(), "offset": 10, "items": []})
    validate_round_trip(datasets.VersionListQuery, {})
    query = datasets.VersionListQuery.model_validate({"offset": "20", "limit": "10"})
    assert query.offset == 20
    assert query.limit == 10
    validate_round_trip(datasets.RestoreVersionResponse, {
        "dataset_id": "d1", "current_version_id": "v1", "revision": 4,
    })


@pytest.mark.parametrize(
    'extra',
    [
        {'created_at': '2026-11-24T08:30:00'},
        {'created_at': '2026-11-24T08:30:00+07:00'},
        {'created_at': 12345},
        {'version_number': 0},
        {'parent_version_id': 'v1'},
        {'row_count': -1},
        {'csv_artifact': {**artifact(), 'kind': 'dataset_train'}},
        {'csv_artifact': {**artifact(), 'kind': 'dataset', 'dataset_version_id': 'v2'}},
    ],
)
def test_invalid_version(extra):
    with pytest.raises(ValidationError):
        datasets.VersionSummary.model_validate({**version(), **extra})


@pytest.mark.parametrize(
    'extra',
    [
        {'limit': 0},
        {'limit': 101},
        {'total': 0},
        {'offset': -1},
        {'offset': 3},
        {'items': [version(2), version(3)]},
        {'items': [version(2), version(2)]},
        {'original_artifact': {**artifact(), 'kind': 'dataset_train'}},
    ],
)
def test_invalid_version_page(extra):
    with pytest.raises(ValidationError):
        datasets.VersionListResponse.model_validate({**version_page(), **extra})


@pytest.mark.parametrize(
    "status,has_result,has_error,has_pending,readiness",
    list(itertools.product(
        ["queued", "running", "waiting_input", "succeeded", "failed", "cancelled"],
        [False, True],
        [False, True],
        [False, True],
        ["not_applicable", "ready", "needs_attention"],
    )),
)
def test_run_state_matrix(status, has_result, has_error, has_pending, readiness):
    expected_flags = {
        "queued": (False, False, False),
        "running": (False, False, False),
        "waiting_input": (False, False, True),
        "succeeded": (True, False, False),
        "failed": (False, True, False),
        "cancelled": (False, False, False),
    }
    valid = expected_flags[status] == (has_result, has_error, has_pending) and (
        status == "succeeded" or readiness == "not_applicable"
    )
    result = {
        "text": "", "metrics": {}, "tables": [], "charts": [],
        "artifacts": [], "warnings": [], "suggested_next_steps": [],
    }
    payload = {
        "session_id": "s1", "run_id": "r1", "status": status, "input_version_id": "v1",
        "output_version_id": None, "readiness": readiness,
        "result": result if has_result else None,
        "error": {"code": "FAILED", "message": "Failed", "retryable": False} if has_error else None,
        "pending_input": {"question_id": "q1", "question": "Target?"} if has_pending else None,
    }
    if valid:
        validate_round_trip(runs.RunResponse, payload)
    else:
        with pytest.raises(ValidationError):
            runs.RunResponse.model_validate(payload)


def test_contract_json_examples():
    contract = Path(__file__).resolve().parents[2] / "docs/contract.md"
    examples = re.findall(r"^```json\n(.*?)^```", contract.read_text(encoding="utf-8"), re.M | re.S)
    models = [
        tools.OutlierInput, tools.ToolResult[tools.SplitOutput], tools.FeatureInput,
        tools.ToolResult[tools.OutlierOutput], datasets.RestoreVersionResponse,
        datasets.VersionListResponse, datasets.VersionSummary, list[artifacts.Artifact],
    ]
    assert len(examples) == len(models)
    for body, model in zip(examples, models):
        validate_round_trip(model, json.loads(body))


def test_openapi_exposes_contract_without_placeholder_routes():
    schema = app.openapi()
    assert set(schema["paths"]) == {
        "/internal/v1/health", "/internal/v1/sessions", "/internal/v1/sessions/{session_id}",
        "/internal/v1/datasets", "/internal/v1/datasets/{dataset_id}", "/internal/v1/runs/{run_id}",
        "/internal/v1/runs/{run_id}/events", "/internal/v1/runs/{run_id}/cancel",
        "/internal/v1/runs/{run_id}/input", "/internal/v1/sessions/{session_id}/messages",
        "/internal/v1/artifacts/{artifact_id}",
    }
    components = schema["components"]["schemas"]
    for name in [
        "VersionSummary", "VersionListResponse", "RestoreVersionResponse",
        "SessionResponse", "CreateSessionRequest", "DatasetResponse",
        *[model.__name__ for model in tools.TOOL_INPUT_MODELS.values()],
        *[model.__name__ for model in tools.TOOL_OUTPUT_MODELS.values()],
    ]:
        assert name in components
    assert len(tools.TOOL_INPUT_MODELS) == len(tools.TOOL_OUTPUT_MODELS) == 11
    assert app.openapi() is schema

    def check_references(value):
        if isinstance(value, dict):
            reference = value.get("$ref")
            if reference is not None:
                assert reference.startswith("#/components/schemas/")
                assert reference.rsplit("/", 1)[1] in components
            for child in value.values():
                check_references(child)
        elif isinstance(value, list):
            for child in value:
                check_references(child)

    check_references(schema)
