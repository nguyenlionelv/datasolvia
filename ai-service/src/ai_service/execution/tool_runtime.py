import asyncio
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Literal
from uuid import uuid4

from ai_service.execution.code_validator import validate_code
from ai_service.execution.output_sanitizer import sanitize_output
from ai_service.execution.sandbox_manager import SandboxTask
from ai_service.execution.tool_protocol import ToolManifest
from ai_service.schemas.tools import TOOL_OUTPUT_MODELS
from ai_service.service.errors import ServiceError


@dataclass(frozen=True)
class RunDataContext:
    dataset_id: str
    target: str | None = None
    id_columns: tuple[str, ...] = ()
    handoff: Literal["cleaned", "train_test"] = "train_test"
    group_column: str | None = None
    time_column: str | None = None


class ToolRuntime:
    def __init__(self, store, executor, scope: RunDataContext):
        self.store = store
        self.executor = executor
        self.scope = scope

    def copy_input(self, resource, directory, filename, limits):
        source = self.store.storage.path(resource["key"])
        if source.stat().st_size > limits.max_output_bytes:
            raise ServiceError(422, "INPUT_LIMIT", "Input vượt giới hạn của tool.")
        if hashlib.sha256(source.read_bytes()).hexdigest() != resource["sha256"]:
            raise ServiceError(422, "RESOURCE_CHANGED", "File không khớp metadata đã lưu.")
        shutil.copyfile(source, directory / filename)
        return filename

    async def stage_snapshot(self, reference, alias, request, directory, context, limits):
        resource = await self.store.snapshot(reference, context)
        filename = self.copy_input(resource, directory, f"snapshot-{len(request['datasets'])}.parquet", limits)
        request["datasets"][alias] = {**resource, "filename": filename}
        return resource

    async def stage_split(self, reference, version, request, directory, context, limits, alias=None):
        resource = await self.store.artifact(reference, context, {"split"}, version)
        manifest = self.store.read_json(resource)
        if (manifest["dataset_id"] != context.dataset_id or manifest["version_ref"] != resource["version_ref"]
                or self.scope.target is not None and manifest["target"] != self.scope.target):
            raise ServiceError(403, "INVALID_SPLIT", "Split không khớp version hoặc target đã xác nhận.")
        filename = f"split-{len(request['split_files'])}.json"
        self.copy_input(resource, directory, filename, limits)
        request["split_files"][alias or "source"] = filename
        return filename

    async def stage_pipeline(self, source, request, directory, context, limits):
        reference = source["metadata"].get("pipeline_ref")
        if reference:
            resource = await self.store.artifact(reference, context, {"transformer"}, source["ref"])
            if resource["metadata"].get("role") != "pipeline":
                raise ServiceError(403, "INVALID_TRANSFORMER", "Tham chiếu không phải pipeline đã lưu.")
            request["pipeline_file"] = self.copy_input(resource, directory, "pipeline.joblib", limits)

    async def prepare(self, name, arguments, context, directory, limits):
        request = {
            "tool": name, "arguments": arguments, "scope": asdict(self.scope),
            "run_id": context.run_id, "dataset_id": context.dataset_id,
            "namespace": str(uuid4()), "candidate_ref": str(uuid4()),
            "version_ref": arguments.get("version_ref", context.input_version_id),
            "datasets": {}, "split_files": {}, "bound_artifacts": {},
        }
        requires_target = name in {"split_data", "clean_data", "engineer_features", "export_results"}
        requires_target |= name == "execute_python" and arguments["output_kind"] == "transformation"
        if requires_target and self.scope.target is None:
            raise ServiceError(422, "MISSING_CONTEXT", "Cần xác nhận target và ID trước khi xử lý.")
        if name == "compare_versions":
            for alias in ("before", "after"):
                await self.stage_snapshot(arguments[f"{alias}_ref"], alias, request, directory, context, limits)
            request["version_ref"] = arguments["after_ref"]
            return request
        if name == "execute_python":
            dataset_bindings = {alias: binding for alias, binding in arguments["inputs"].items() if binding["kind"] == "dataset"}
            if set(arguments["inputs"]) & {"result", "__builtins__"}:
                raise ServiceError(422, "RESERVED_ALIAS", "Alias trùng tên dành riêng của runner.")
            if arguments["output_kind"] == "transformation":
                if len(dataset_bindings) != 1:
                    raise ServiceError(422, "INVALID_BINDINGS", "Transformation cần đúng một dataset input.")
                alias, binding = next(iter(dataset_bindings.items()))
                expected = "train" if self.scope.handoff == "train_test" else "all"
                if binding["partition"] != expected:
                    raise ServiceError(422, "INVALID_PARTITION", "Phạm vi Python không khớp mục đích bàn giao.")
                request.update(source_alias=alias, version_ref=binding["version_ref"], split_ref=binding.get("split_ref"))
                if not await self.store.is_ancestor(context.input_version_id, binding["version_ref"], context):
                    raise ServiceError(403, "INVALID_REFERENCE", "Biến đổi phải thuộc lineage của input version.")
            elif dataset_bindings:
                request["version_ref"] = next(iter(dataset_bindings.values()))["version_ref"]
            for alias, binding in arguments["inputs"].items():
                if binding["kind"] == "dataset":
                    source = await self.stage_snapshot(binding["version_ref"], alias, request, directory, context, limits)
                    if binding.get("split_ref"):
                        filename = await self.stage_split(binding["split_ref"], source["ref"], request, directory, context, limits, alias)
                        if alias == request.get("source_alias"):
                            request["split_file"] = filename
                    if arguments["output_kind"] == "transformation":
                        await self.stage_pipeline(source, request, directory, context, limits)
                else:
                    resource = await self.store.artifact(binding["artifact_ref"], context)
                    filename = f"artifact-{len(request['bound_artifacts'])}{Path(resource['key']).suffix}"
                    self.copy_input(resource, directory, filename, limits)
                    request["bound_artifacts"][alias] = {**resource, "filename": filename}
            return request
        source = await self.stage_snapshot(arguments["version_ref"], "source", request, directory, context, limits)
        if name in {"split_data", "clean_data", "engineer_features"} and not await self.store.is_ancestor(context.input_version_id, source["ref"], context):
            raise ServiceError(403, "INVALID_REFERENCE", "Biến đổi phải thuộc lineage của input version.")
        split_ref = arguments.get("split_ref") or source["metadata"].get("split_ref")
        if split_ref:
            request["split_ref"] = split_ref
            request["split_file"] = await self.stage_split(split_ref, source["ref"], request, directory, context, limits)
        if name in {"clean_data", "engineer_features"}:
            if self.scope.handoff == "train_test" and not split_ref:
                raise ServiceError(422, "SPLIT_REQUIRED", "Cần chia train/test trước preprocessing.")
            transformer_ref = arguments.get("transformer_ref")
            if transformer_ref:
                resource = await self.store.artifact(transformer_ref, context, {"transformer"})
                metadata = resource["metadata"]
                expected = {"kind": "cleaning" if name == "clean_data" else "feature", "operation": arguments["operation"],
                            "columns": arguments["columns"], "parameters": arguments["parameters"]}
                if (metadata.get("step") != expected or metadata.get("target") != self.scope.target
                        or metadata.get("id_columns") != list(self.scope.id_columns)
                        or not await self.store.is_ancestor(metadata.get("fit_version_ref"), source["ref"], context)):
                    raise ServiceError(403, "INVALID_TRANSFORMER", "Transformer không khớp recipe hoặc nguồn fit.")
                request["transformer_file"] = self.copy_input(resource, directory, "transformer.joblib", limits)
        if name in {"clean_data", "engineer_features", "export_results"}:
            await self.stage_pipeline(source, request, directory, context, limits)
        if name == "split_data" and arguments["strategy"] in {"group", "time"}:
            field = "group_column" if arguments["strategy"] == "group" else "time_column"
            if arguments[field] != getattr(self.scope, field):
                raise ServiceError(422, "MISSING_CONTEXT", "Cột nhóm/thời gian chưa được xác nhận trong context.")
        if name == "export_results":
            request["attachments"] = []
            for reference in dict.fromkeys(arguments["artifact_refs"]):
                resource = await self.store.artifact(reference, context, version_ref=source["ref"])
                path = self.store.storage.path(resource["key"])
                if hashlib.sha256(path.read_bytes()).hexdigest() != resource["sha256"]:
                    raise ServiceError(422, "RESOURCE_CHANGED", "Artifact đã thay đổi sau khi lưu.")
                request["attachments"].append(resource)
        return request

    async def run_sandbox(self, request, directory, context, limits):
        input_dir, output_dir = directory / "input", directory / "output"
        input_dir.mkdir(exist_ok=True)
        (input_dir / "tool.json").write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        result = await self.executor.execute_tool(SandboxTask(context.run_id, "", input_dir, output_dir), limits)
        if result.status != "succeeded":
            code = {"timed_out": "TOOL_TIMEOUT", "output_limit_exceeded": "OUTPUT_LIMIT", "cancelled": "TOOL_CANCELLED"}.get(result.status, "SANDBOX_FAILED")
            message = {
                "TOOL_TIMEOUT": "Sandbox đã vượt thời gian thực thi cho phép.",
                "OUTPUT_LIMIT": "Sandbox đã vượt giới hạn output cho phép.",
                "TOOL_CANCELLED": "Thao tác sandbox đã bị hủy.",
            }.get(code, "Sandbox không thể hoàn tất tool.")
            if result.status == "failed" and result.stderr.strip():
                details = sanitize_output(
                    result.stderr,
                    secrets=[os.getenv("GOOGLE_API_KEY", ""), os.getenv("OPENAI_API_KEY", "")],
                    host_paths=[self.store.storage.root], max_bytes=2000,
                )
                message += "\n" + details
            raise ServiceError(422, code, message)
        manifest_path = output_dir / "tool-result.json"
        if not manifest_path.is_file() or manifest_path.stat().st_size > 4_000_000:
            raise ServiceError(422, "INVALID_OUTPUT", "Sandbox không trả manifest hợp lệ.")
        manifest = ToolManifest.model_validate_json(manifest_path.read_bytes())
        if manifest.error is not None:
            raise ServiceError(422, manifest.error.code, manifest.error.message, manifest.error.retryable)
        return manifest, output_dir

    async def run_python(self, request, work, context, limits):
        prepared, prepared_dir = await self.run_sandbox({**request, "tool": "prepare_python"}, work, context, limits)

        python_dir = work / "python"
        python_input = python_dir / "input"
        python_input.mkdir(parents=True)

        bindings = prepared.data["bindings"]

        for binding in bindings.values():
            filename = binding["filename"]

            if Path(filename).name != filename:
                raise ValueError("invalid prepared binding")

            shutil.copyfile(
                prepared_dir / filename,
                python_input / filename,
            )

        request_fields = (
            "tool",
            "arguments",
            "scope",
            "run_id",
            "dataset_id",
            "namespace",
            "candidate_ref",
            "version_ref",
        )

        python_request = {
            key: request[key]
            for key in request_fields
        }
        python_request["bindings"] = bindings

        manifest, output_dir = await self.run_sandbox(python_request, python_dir, context, limits)

        if request["arguments"]["output_kind"] == "transformation":
            final_dir = work / "final"
            final_input = final_dir / "input"

            shutil.copytree(work / "input", final_input)

            for filename in (
                "python-frame.parquet",
                "python-transformer.joblib",
            ):
                source = output_dir / filename

                if source.is_file():
                    shutil.copyfile(source, final_input / filename)

            manifest, output_dir = await self.run_sandbox({**request, "tool": "finish_python"}, final_dir, context, limits)

        return manifest, output_dir

    # hàm gọi tool runtime để thực thi tool
    async def call(self, name, arguments, context, limits):
        if self.scope.dataset_id != context.dataset_id:
            raise ServiceError(403, "INVALID_CONTEXT", "Context không khớp dataset được cấp.")
        # nếu là tool execute_python thì validate code trước khi thực thi
        if name == "execute_python":
            try:
                validate_code(arguments["code"])
            except ValueError as error:
                raise ServiceError(422, "INVALID_CODE", str(error)) from error
        
        scope = asdict(self.scope)
        replay = await self.store.reserve(name, arguments, context, scope)
        if replay is not None:
            return replay
        try:
            run_dir = self.store.storage.path(f"runs/{context.run_id}")
            run_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="tool-", dir=run_dir) as temporary:

                # prepare
                work = Path(temporary)
                input_dir = work / "input"
                input_dir.mkdir()
                request = await self.prepare(name, arguments, context, input_dir, limits)

                # run python
                if name == "execute_python":
                    manifest, output_dir = await self.run_python(request, work, context, limits)
                else:
                    manifest, output_dir = await self.run_sandbox(request, work, context, limits)
                
                changes_data = name in {"clean_data", "engineer_features"} or (
                    name == "execute_python" and arguments["output_kind"] == "transformation"
                )
                if (manifest.candidate is not None) != changes_data:
                    raise ServiceError(422, "INVALID_OUTPUT", "Candidate không khớp loại tool.")
                if name == "execute_python" and manifest.data.get("kind") != arguments["output_kind"]:
                    raise ServiceError(422, "INVALID_OUTPUT", "Output kind không khớp yêu cầu Python.")
                publication = asyncio.create_task(self.store.publish(
                    manifest, output_dir, context, request["namespace"], request["version_ref"],
                    request["candidate_ref"], TOOL_OUTPUT_MODELS[name],
                    external_artifacts=request.get("attachments", []),
                ))
                try:
                    return await asyncio.shield(publication)
                except asyncio.CancelledError:
                    await asyncio.gather(publication, return_exceptions=True)
                    raise
        except BaseException:
            await asyncio.shield(self.store.fail(context))
            raise
