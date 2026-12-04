import asyncio
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
import pytest
from sqlalchemy import select

from ai_service.config import Settings
from ai_service.execution.sandbox_manager import SandboxResult
from ai_service.execution.tool_runner import run_tool
from ai_service.execution.tool_runtime import RunDataContext, ToolRuntime
from ai_service.persistence.database import create_database_engine, create_session_factory, initialize_database
from ai_service.persistence.models import DatasetRecord, RunRecord, SessionRecord, ToolResourceRecord, VersionRecord
from ai_service.persistence.storage import Storage
from ai_service.persistence.tool_store import ToolStore
from ai_service.schemas.tools import ToolContext
from ai_service.service.errors import ServiceError
from ai_service.tools.registry import ToolRegistry


class FixtureExecutor:
    def __init__(self):
        self.calls = []
        self.fail_phase = None
        self.tamper = None

    async def execute_tool(self, task, limits):
        request = json.loads((task.input_dir / "tool.json").read_text(encoding="utf-8"))
        self.calls.append((request["tool"], sorted(p.name for p in task.input_dir.iterdir())))
        if request["tool"] == self.fail_phase:
            return SandboxResult("failed", 1, "", "fixture failure")
        run_tool(request, task.input_dir, task.output_dir)
        if self.tamper is not None:
            self.tamper(task.output_dir)
        return SandboxResult("succeeded", 0, "", "", tuple(task.output_dir.iterdir()))


async def setup(tmp_path, handoff="train_test"):
    settings = Settings(tmp_path)
    storage = Storage(settings)
    engine = create_database_engine(settings)
    await initialize_database(engine)
    sessions = create_session_factory(engine)
    dataset_id, run_id, version_id, session_id = [str(uuid4()) for _ in range(4)]
    data = pd.DataFrame({
        "id": list(range(1, 13)), "x": [1., np.nan, 3, 4, 5, np.nan, 7, 8, 9, 100, np.nan, 200],
        "cat": ["a", "b"] * 4 + ["a", "new", "a", "new"],
        "target": [0, 1] * 6, "time": pd.date_range("2024-01-01", periods=12),
    }, index=pd.Index(range(10, 130, 10), name="__row_id__"))
    key = f"datasets/{dataset_id}/versions/{version_id}.parquet"
    path = storage.path(key)
    path.parent.mkdir(parents=True)
    data.to_parquet(path, index=True)
    columns = [{"name": c, "dtype": str(data[c].dtype)} for c in data]
    async with sessions() as session:
        session.add(SessionRecord(id=session_id, dataset_id=dataset_id))
        session.add(DatasetRecord(id=dataset_id, import_run_id=run_id, filename="fixture.csv", size_bytes=100,
                                  status="ready", current_version_id=version_id, revision=1, row_count=len(data),
                                  column_count=len(data.columns), columns=columns))
        await session.flush()
        session.add(RunRecord(id=run_id, session_id=session_id, dataset_id=dataset_id, status="running"))
        await session.flush()
        session.add(VersionRecord(id=version_id, dataset_id=dataset_id, created_by_run_id=run_id,
                                  snapshot_key=key, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                  row_id_column=data.index.name, row_count=len(data), column_count=len(data.columns), columns=columns))
        await session.commit()
    context = ToolContext(run_id, str(uuid4()), str(uuid4()), dataset_id, version_id, 1,
                          "preparation", frozenset({"read_data", "create_artifact", "transform_data"}))
    executor = FixtureExecutor()
    store = ToolStore(sessions, storage)
    runtime = ToolRuntime(store, executor, RunDataContext(dataset_id, "target", ("id",), handoff, time_column="time"))
    return ToolRegistry(runtime), context, store, executor, data, engine


def next_call(context):
    return replace(context, tool_call_id=str(uuid4()), operation_id=str(uuid4()))


async def call(registry, context, name, arguments):
    result = await registry.execute(name, arguments, context=next_call(context))
    assert result.status == "success", result
    return result


async def snapshot(store, reference, context):
    resource = await store.snapshot(reference, context)
    return pd.read_parquet(store.storage.path(resource["key"]))


async def time_split(registry, context):
    return await call(registry, context, "split_data", {"version_ref": context.input_version_id,
                      "strategy": "time", "time_column": "time", "test_size": 0.25})


def test_registry_permissions_validation_and_idempotency(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            assert len(registry.tools) == 11
            analysis = replace(context, mode="analysis", capabilities=frozenset({"read_data", "create_artifact"}))
            names = {item["name"] for item in registry.definitions(analysis)}
            assert "clean_data" not in names and "profile_data" in names
            denied = await registry.execute("split_data", {"version_ref": context.input_version_id}, context=analysis)
            assert denied.error.code == "CAPABILITY_DENIED"
            invalid = await registry.execute("profile_data", {"version_ref": context.input_version_id, "context": {}}, context=context)
            assert invalid.error.code == "INVALID_ARGUMENTS"
            assert not executor.calls
            arguments = {"version_ref": context.input_version_id, "target": "target"}
            first = await registry.execute("profile_data", arguments, context=context)
            assert first.status == "success", first
            assert first.metrics == {"row_count": 12, "column_count": 5, "duplicate_rows": 0}
            replay = await registry.execute("profile_data", arguments, context=replace(context, tool_call_id=str(uuid4())))
            assert first.artifact_refs == replay.artifact_refs
            assert len(executor.calls) == 1
            conflict = await registry.execute("profile_data", {"version_ref": context.input_version_id}, context=context)
            assert conflict.error.code == "OPERATION_CONFLICT"
            resource = await store.artifact(first.data.columns_ref, context)
            table = store.read_json(resource)
            row = next(row for row in table["rows"] if row["column"] == "x")
            assert row["missing_count"] == 3 and row["missing_ratio"] == 0.25
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_read_tools_and_cross_dataset_reference(tmp_path, monkeypatch):
    from plotly.graph_objects import Figure

    def image(figure, path, format):
        Path(path).write_bytes(b"\x89PNG\r\n\x1a\nfixture" if format == "png" else b'<svg xmlns="http://www.w3.org/2000/svg"/>')

    monkeypatch.setattr(Figure, "write_image", image)

    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            base = {"version_ref": context.input_version_id}
            schema = await call(registry, context, "recommend_schema", base)
            assert schema.data.recommendations_ref in schema.artifact_refs
            stats = await call(registry, context, "test_statistics", {**base, "method": "describe", "columns": ["x"], "parameters": {}})
            table = store.read_json(await store.artifact(stats.data.results_ref, context))
            assert table["rows"][0]["mean"] == pytest.approx(337 / 9)
            outliers = await call(registry, context, "detect_outliers", {**base, "method": "iqr", "columns": ["x"], "parameters": {}})
            assert outliers.metrics["outlier_rows"] == 2
            chart = await call(registry, context, "visualize_data", {**base, "chart_type": "histogram", "columns": ["x"], "parameters": {"bins": 2}})
            assert len(chart.data.chart.image_artifact_ids) == 2
            assert chart.metrics["used_rows"] == 9
            compared = await call(registry, context, "compare_versions", {"before_ref": context.input_version_id, "after_ref": context.input_version_id})
            assert compared.metrics["removed_rows"] == compared.metrics["target_changed_cells"] == 0
            other = replace(context, dataset_id=str(uuid4()))
            rejected = await registry.execute("profile_data", base, context=other)
            assert rejected.error.code == "INVALID_CONTEXT"
            missing = await registry.execute("profile_data", {"version_ref": str(uuid4())}, context=next_call(context))
            assert missing.error.code == "INVALID_REFERENCE"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_train_only_pipeline_candidate_and_real_exports(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            split = await time_split(registry, context)
            clean = await call(registry, context, "clean_data", {
                "version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                "operation": "fill_missing", "columns": ["x"], "parameters": {"strategy": "median"},
            })
            cleaned = await snapshot(store, clean.candidate_version_ref, context)
            assert cleaned.loc[20, "x"] == cleaned.loc[110, "x"] == 5
            assert_frame_equal(cleaned[["id", "target"]], data[["id", "target"]])
            encoded = await call(registry, context, "engineer_features", {
                "version_ref": clean.candidate_version_ref, "split_ref": split.data.split_ref,
                "operation": "one_hot", "columns": ["cat"], "parameters": {"handle_unknown": "ignore"},
            })
            frame = await snapshot(store, encoded.candidate_version_ref, context)
            assert list(frame.loc[100, ["cat_a", "cat_b"]]) == [0, 0]
            assert frame.index.equals(data.index)
            assert any(w.code == "UNKNOWN_CATEGORY" for w in encoded.warnings)
            exported = await call(registry, context, "export_results", {
                "version_ref": encoded.candidate_version_ref, "split_ref": split.data.split_ref, "handoff": "train_test",
            })
            names = {item.filename for item in exported.data.artifacts}
            assert {"train.csv", "test.csv", "recipe.json", "schema.json", "report.md", "pipeline.py", "preprocessor.joblib"} <= names
            for item in exported.data.artifacts:
                resource = await store.artifact(item.artifact_id, context)
                path = store.storage.path(resource["key"])
                assert path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == item.sha256
            async with store.sessions() as session:
                dataset = await session.get(DatasetRecord, context.dataset_id)
                assert dataset.current_version_id == context.input_version_id and dataset.revision == 1
                assert len((await session.scalars(select(VersionRecord))).all()) == 1
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_python_receives_only_selected_train_and_validates_output(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            split = await time_split(registry, context)
            analysis = await call(registry, context, "execute_python", {
                "inputs": {"train": {"kind": "dataset", "version_ref": context.input_version_id,
                                       "split_ref": split.data.split_ref, "partition": "train"}},
                "output_kind": "analysis", "code": "result = {'text': str(len(train)), 'tables': {'sample': train.head(2)}}",
            })
            assert analysis.data.root.text == "9"
            python_inputs = next(files for name, files in executor.calls if name == "execute_python")
            assert python_inputs == ["bound-0.parquet", "tool.json"]
            transformed = await call(registry, context, "execute_python", {
                "inputs": {"train": {"kind": "dataset", "version_ref": context.input_version_id,
                                       "split_ref": split.data.split_ref, "partition": "train"}},
                "output_kind": "transformation", "code": (
                    "from sklearn.compose import ColumnTransformer\n"
                    "from sklearn.impute import SimpleImputer\n"
                    "processor = ColumnTransformer([('fill', SimpleImputer(strategy='median'), ['x'])], "
                    "remainder='passthrough', verbose_feature_names_out=False).set_output(transform='pandas')\n"
                    "frame = processor.fit_transform(train)\n"
                    "result = {'frame': frame, 'transformer': processor}\n"
                ),
            })
            output = await snapshot(store, transformed.candidate_version_ref, context)
            assert output.loc[110, "x"] == 5
            assert_frame_equal(output[["id", "target"]], data[["id", "target"]])
            bad = await registry.execute("execute_python", {
                "inputs": {}, "output_kind": "analysis", "code": "import os\nresult = {}",
            }, context=next_call(context))
            assert bad.error.code == "INVALID_CODE"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_failure_and_revision_conflict_never_publish_candidate(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            split = await time_split(registry, context)
            executor.fail_phase = "clean_data"
            failure = await registry.execute("clean_data", {
                "version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                "operation": "convert_dtype", "columns": ["x"], "parameters": {"dtype": "number"},
            }, context=next_call(context))
            assert failure.error.code == "SANDBOX_FAILED"
            async with store.sessions() as session:
                candidates = (await session.scalars(select(ToolResourceRecord).where(ToolResourceRecord.kind == "candidate"))).all()
                assert candidates == []
                dataset = await session.get(DatasetRecord, context.dataset_id)
                assert dataset.current_version_id == context.input_version_id
                dataset.revision = 2
                await session.commit()
            conflict = await registry.execute("profile_data", {"version_ref": context.input_version_id}, context=next_call(context))
            assert conflict.error.code == "VERSION_CONFLICT"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_transformer_reuse_and_failed_test_partition_are_atomic(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            split = await time_split(registry, context)
            arguments = {"version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                         "operation": "fill_missing", "columns": ["x"], "parameters": {"strategy": "median"}}
            first = await call(registry, context, "clean_data", arguments)
            reused = await call(registry, context, "clean_data", {**arguments, "transformer_ref": first.data.transformer_ref})
            assert_frame_equal(await snapshot(store, first.candidate_version_ref, context),
                               await snapshot(store, reused.candidate_version_ref, context))
            wrong = await registry.execute("engineer_features", {
                "version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                "transformer_ref": first.data.transformer_ref, "operation": "scale", "columns": ["x"],
                "parameters": {"method": "standard"},
            }, context=next_call(context))
            assert wrong.error.code == "INVALID_TRANSFORMER"
            async with store.sessions() as session:
                previous = len((await session.scalars(select(ToolResourceRecord))).all())
            rejected = await registry.execute("engineer_features", {
                "version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                "operation": "one_hot", "columns": ["cat"], "parameters": {"handle_unknown": "error"},
            }, context=next_call(context))
            assert rejected.status == "error"
            async with store.sessions() as session:
                assert len((await session.scalars(select(ToolResourceRecord))).all()) == previous
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_train_row_removal_keeps_every_test_row_and_split_read_filters_train(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            split = await time_split(registry, context)
            dropped = await call(registry, context, "clean_data", {
                "version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                "operation": "drop_duplicates", "columns": ["target"], "parameters": {"keep": "first"},
            })
            frame = await snapshot(store, dropped.candidate_version_ref, context)
            assert list(frame.index) == [10, 20, 100, 110, 120]
            assert_frame_equal(frame.loc[[100, 110, 120]], data.loc[[100, 110, 120]])
            profiled = await call(registry, context, "profile_data", {
                "version_ref": dropped.candidate_version_ref, "split_ref": split.data.split_ref, "partition": "train",
            })
            assert profiled.metrics["row_count"] == 2
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_candidate_is_private_to_run_and_output_references_are_checked(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            split = await time_split(registry, context)
            changed = await call(registry, context, "clean_data", {
                "version_ref": context.input_version_id, "split_ref": split.data.split_ref,
                "operation": "convert_dtype", "columns": ["x"], "parameters": {"dtype": "number"},
            })
            new_run = str(uuid4())
            async with store.sessions() as session:
                original = await session.get(RunRecord, context.run_id)
                session.add(RunRecord(id=new_run, session_id=original.session_id, dataset_id=context.dataset_id, status="running"))
                await session.commit()
            denied = await registry.execute("profile_data", {"version_ref": changed.candidate_version_ref},
                                             context=replace(next_call(context), run_id=new_run))
            assert denied.error.code == "INVALID_REFERENCE"

            def tamper(directory):
                path = directory / "tool-result.json"
                manifest = json.loads(path.read_text(encoding="utf-8"))
                manifest["data"]["recommendations_ref"] = str(uuid4())
                path.write_text(json.dumps(manifest), encoding="utf-8")

            executor.tamper = tamper
            malformed = await registry.execute("recommend_schema", {"version_ref": context.input_version_id}, context=next_call(context))
            assert malformed.status == "error"
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_python_table_values_named_artifact_id_are_not_treated_as_references(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path)
        try:
            result = await call(registry, context, "execute_python", {
                "inputs": {"data": {"kind": "dataset", "version_ref": context.input_version_id}},
                "output_kind": "analysis", "code": "result = {'tables': {'ids': data[['id']].rename(columns={'id': 'artifact_id'})}}",
            })
            assert result.data.root.tables[0].rows[0]["artifact_id"] == 1
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_cleaned_python_without_transformer_can_continue_but_does_not_export_fake_pipeline(tmp_path):
    async def run():
        registry, context, store, executor, data, engine = await setup(tmp_path, handoff="cleaned")
        try:
            raw = await call(registry, context, "execute_python", {
                "inputs": {"data": {"kind": "dataset", "version_ref": context.input_version_id}},
                "output_kind": "transformation", "code": "result = {'frame': data.copy()}",
            })
            assert raw.data.root.transformer_ref is None
            next_step = await call(registry, context, "clean_data", {
                "version_ref": raw.candidate_version_ref, "operation": "convert_dtype",
                "columns": ["x"], "parameters": {"dtype": "number"},
            })
            exported = await call(registry, context, "export_results", {
                "version_ref": next_step.candidate_version_ref, "handoff": "cleaned",
            })
            assert "cleaned.csv" in {item.filename for item in exported.data.artifacts}
            assert "pipeline.py" not in {item.filename for item in exported.data.artifacts}
            assert any(w.code == "PIPELINE_NOT_REPLAYABLE" for w in exported.warnings)
        finally:
            await engine.dispose()
    asyncio.run(run())


def test_python_cannot_export_runner_manifest_as_user_artifact(tmp_path):
    output = tmp_path / "output"
    output.mkdir()
    (output / "tool-result.json").write_text("{}", encoding="utf-8")
    request = {
        "tool": "execute_python", "arguments": {"output_kind": "analysis",
        "code": "result = {'artifacts': ['tool-result.json']}"},
        "namespace": str(uuid4()), "version_ref": "v", "run_id": "r", "bindings": {},
    }
    manifest = run_tool(request, tmp_path / "input", output)
    assert manifest["error"]["code"] == "INVALID_DS_INPUT"


def test_python_tool_example_runs_with_direct_alias(tmp_path):
    async def run():
        registry, context, store, _, data, engine = await setup(tmp_path)
        description = next(item["description"] for item in registry.definitions(context)
                           if item["name"] == "execute_python")
        code = description.split("```python\n", 1)[1].split("```", 1)[0]
        try:
            result = await call(registry, context, "execute_python", {
                "inputs": {"df": {"kind": "dataset", "version_ref": context.input_version_id}},
                "output_kind": "analysis", "code": code,
            })
            table = result.data.root.tables[0]
            assert next(row for row in table.rows if row["column"] == "x")["missing_count"] == 3
            assert result.data.root.charts == []
            assert_frame_equal(await snapshot(store, context.input_version_id, context), data)
        finally:
            await engine.dispose()
    asyncio.run(run())


@pytest.mark.parametrize(("status", "code"), [
    ("failed", "SANDBOX_FAILED"),
    ("timed_out", "TOOL_TIMEOUT"),
    ("cancelled", "TOOL_CANCELLED"),
    ("output_limit_exceeded", "OUTPUT_LIMIT"),
])
def test_sandbox_failure_keeps_safe_bounded_reason(tmp_path, monkeypatch, status, code):
    secret = "fixture-provider-key-for-redaction"
    monkeypatch.setenv("OPENAI_API_KEY", secret)
    stderr = f"NameError: name 'inputs' is not defined\n{tmp_path}\n{secret}\n" + "đ" * 3000

    class FailedExecutor:
        async def execute_tool(self, task, limits):
            return SandboxResult(status, 1, "stdout must not be returned", stderr)

    async def run():
        store = SimpleNamespace(storage=SimpleNamespace(root=tmp_path))
        runtime = ToolRuntime(store, FailedExecutor(), RunDataContext("fixture"))
        context = SimpleNamespace(run_id=str(uuid4()))
        with pytest.raises(ServiceError) as raised:
            await runtime.run_sandbox({}, tmp_path, context, None)
        error = raised.value
        assert error.code == code
        assert secret not in error.message and str(tmp_path) not in error.message
        assert "stdout must not be returned" not in error.message
        assert len(error.message.encode("utf-8")) <= 2200
        if status == "failed":
            assert "NameError: name 'inputs' is not defined" in error.message
            assert "[REDACTED]" in error.message and "[PATH]" in error.message
        else:
            assert "NameError" not in error.message
    asyncio.run(run())
