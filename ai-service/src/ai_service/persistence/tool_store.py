import hashlib
import json
from pathlib import Path
import re
import shutil
from uuid import UUID, uuid5

from sqlalchemy import text

from ai_service.persistence.models import (
    DatasetRecord, JobRecord, RunRecord, ToolOperationRecord, ToolResourceRecord, VersionRecord,
)
from ai_service.schemas.artifacts import Artifact
from ai_service.service.errors import ServiceError


def reject_reference():
    raise ServiceError(403, "INVALID_REFERENCE", "Tham chiếu không thuộc dataset, lineage hoặc phạm vi run.")


class ToolStore:
    def __init__(self, sessions, storage):
        self.sessions = sessions
        self.storage = storage

    async def check_context(self, session, context):
        UUID(context.run_id)
        run = await session.get(RunRecord, context.run_id)
        dataset = await session.get(DatasetRecord, context.dataset_id)
        version = await session.get(VersionRecord, context.input_version_id)
        if (run is None or dataset is None or version is None
                or run.dataset_id != dataset.id or version.dataset_id != dataset.id):
            reject_reference()
        if run.status != "running":
            raise ServiceError(409, "RUN_NOT_ACTIVE", "Run không ở trạng thái thực thi.")
        if (dataset.revision != context.expected_revision
                or dataset.current_version_id != context.input_version_id):
            raise ServiceError(409, "VERSION_CONFLICT", "Phiên bản dữ liệu đã thay đổi.")
        job = await session.get(JobRecord, context.run_id)
        if job is not None:
            expected = (job.payload.get("input_version_id"), job.payload.get("expected_revision"), job.payload.get("mode"))
            if expected != (context.input_version_id, context.expected_revision, context.mode):
                reject_reference()

    async def reserve(self, name, arguments, context, scope):
        request_hash = hashlib.sha256(json.dumps(
            {"tool": name, "arguments": arguments, "scope": scope,
             "dataset": context.dataset_id, "input": context.input_version_id,
             "revision": context.expected_revision, "mode": context.mode},
            sort_keys=True, ensure_ascii=False,
        ).encode()).hexdigest()
        async with self.sessions() as session:
            await session.execute(text("BEGIN IMMEDIATE"))
            await self.check_context(session, context)
            record = await session.get(ToolOperationRecord, (context.run_id, context.operation_id))
            if record is not None:
                if record.request_hash != request_hash:
                    raise ServiceError(409, "OPERATION_CONFLICT", "operation_id đã dùng cho nội dung khác.")
                if record.status == "succeeded":
                    return record.result
                if record.status == "pending":
                    raise ServiceError(409, "OPERATION_IN_PROGRESS", "Thao tác đang chạy hoặc cần khôi phục trước khi thử lại.")
                record.status = "pending"
            else:
                session.add(ToolOperationRecord(
                    run_id=context.run_id, operation_id=context.operation_id,
                    request_hash=request_hash, status="pending",
                ))
            await session.commit()
        return None

    async def fail(self, context):
        async with self.sessions() as session:
            record = await session.get(ToolOperationRecord, (context.run_id, context.operation_id))
            if record is not None and record.status == "pending":
                record.status = "failed"
                await session.commit()

    async def snapshot(self, reference, context):
        async with self.sessions() as session:
            version = await session.get(VersionRecord, reference)
            if version is not None:
                if version.dataset_id != context.dataset_id:
                    reject_reference()
                return {
                    "ref": version.id, "key": version.snapshot_key, "sha256": version.sha256,
                    "row_id_column": version.row_id_column,
                    "columns": {c["name"]: c["dtype"] for c in version.columns}, "metadata": {},
                }
            record = await session.get(ToolResourceRecord, reference)
            if (record is None or record.kind != "candidate"
                    or record.dataset_id != context.dataset_id or record.run_id != context.run_id):
                reject_reference()
            details = record.details
            return {"ref": record.id, "key": record.storage_key, "sha256": record.sha256, **details}

    async def is_ancestor(self, ancestor, reference, context):
        seen = set()
        while reference not in seen:
            if reference == ancestor:
                return True
            seen.add(reference)
            async with self.sessions() as session:
                candidate = await session.get(ToolResourceRecord, reference)
                if candidate is not None and candidate.kind == "candidate":
                    if candidate.run_id != context.run_id or candidate.dataset_id != context.dataset_id:
                        reject_reference()
                    reference = candidate.version_ref
                else:
                    version = await session.get(VersionRecord, reference)
                    if version is None or version.dataset_id != context.dataset_id:
                        return False
                    reference = version.parent_version_id
            if reference is None:
                return False
        return False

    async def artifact(self, reference, context, kinds=None, version_ref=None):
        async with self.sessions() as session:
            record = await session.get(ToolResourceRecord, reference)
            if (record is None or record.kind == "candidate" or record.dataset_id != context.dataset_id
                    or kinds is not None and record.kind not in kinds):
                reject_reference()
            await self.snapshot(record.version_ref, context)
            if version_ref is not None and not await self.is_ancestor(record.version_ref, version_ref, context):
                reject_reference()
            return {"ref": record.id, "key": record.storage_key, "kind": record.kind,
                    "version_ref": record.version_ref, "sha256": record.sha256, **record.details}

    def read_json(self, resource):
        path = self.storage.path(resource["key"])
        if path.stat().st_size > 4_000_000:
            raise ServiceError(422, "INVALID_RESOURCE", "Metadata vượt giới hạn.")
        return json.loads(path.read_text(encoding="utf-8"))

    async def publish(self, manifest, output_dir: Path, context, namespace: str, version_ref: str,
                      candidate_ref: str, output_model, external_artifacts=()):
        output_model.model_validate(manifest.data)
        identifiers = {item.artifact_id for item in manifest.files} | {item["ref"] for item in external_artifacts}
        reference_fields = {"columns_ref", "class_distribution_ref", "recommendations_ref", "results_ref",
                            "outliers_ref", "split_ref", "changes_ref", "recipe_ref", "transformer_ref",
                            "differences_ref", "figure_json_ref", "artifact_ref", "artifact_id", "table_id", "chart_id"}

        def check_references(value):
            if isinstance(value, list):
                for item in value:
                    check_references(item)
            elif isinstance(value, dict):
                for field, item in value.items():
                    if field in {"rows", "metrics", "sampling", "aggregation"}:
                        continue
                    references = []
                    if field in reference_fields and item is not None:
                        references = [item]
                    elif field == "distribution_refs":
                        references = list(item.values())
                    elif field == "image_artifact_ids":
                        references = item
                    if any(reference not in identifiers for reference in references):
                        raise ValueError("output contains an unavailable artifact reference")
                    check_references(item)

        check_references(manifest.data)
        candidate = manifest.candidate
        if candidate is not None and (candidate.candidate_ref != candidate_ref or candidate.parent_ref != version_ref):
            reject_reference()
        asset_version = candidate_ref if candidate else version_ref
        records = []
        copied = []
        names = set()
        try:
            for item in manifest.files:
                if (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", item.filename) is None
                        or item.filename in names
                        or item.artifact_id != str(uuid5(UUID(namespace), item.filename))):
                    raise ValueError("invalid artifact descriptor")
                names.add(item.filename)
                source = output_dir / item.filename
                if not source.is_file() or source.is_symlink():
                    raise ValueError("artifact file missing")
                key = f"artifacts/{context.dataset_id}/{item.artifact_id}{source.suffix}"
                target = self.storage.path(key)
                target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256(source.read_bytes()).hexdigest()
                with target.open("xb") as stream, source.open("rb") as incoming:
                    shutil.copyfileobj(incoming, stream)
                copied.append(target)
                artifact = Artifact(
                    artifact_id=item.artifact_id, run_id=context.run_id,
                    dataset_version_id=asset_version, kind=item.kind, filename=item.filename,
                    mime_type=item.mime_type, size_bytes=target.stat().st_size, sha256=digest,
                    download_url=f"/api/v1/artifacts/{item.artifact_id}",
                )
                records.append(ToolResourceRecord(
                    id=item.artifact_id, dataset_id=context.dataset_id, run_id=context.run_id,
                    version_ref=asset_version, kind=item.kind, storage_key=key, sha256=digest,
                    details={"artifact": artifact.model_dump(mode="json"), "metadata": item.metadata},
                ))
            if candidate is not None:
                source = output_dir / candidate.filename
                with source.open("rb") as stream:
                    if stream.read(4) != b"PAR1":
                        raise ValueError("invalid candidate file")
                key = f"datasets/{context.dataset_id}/candidates/{context.run_id}/{candidate_ref}.parquet"
                target = self.storage.path(key)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream, source.open("rb") as incoming:
                    shutil.copyfileobj(incoming, stream)
                copied.append(target)
                records.append(ToolResourceRecord(
                    id=candidate_ref, dataset_id=context.dataset_id, run_id=context.run_id,
                    version_ref=version_ref, kind="candidate", storage_key=key,
                    sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                    details={"columns": candidate.columns, "row_id_column": candidate.row_id_column,
                             "row_count": candidate.row_count, "metadata": candidate.metadata},
                ))
            payload = {
                "data": manifest.data, "metrics": manifest.metrics,
                "warnings": [dict(code=w.code, message=w.message, columns=w.columns) for w in manifest.warnings],
                "artifact_refs": [r.id for r in records if r.kind != "candidate"] + [item["ref"] for item in external_artifacts],
                "candidate_version_ref": candidate_ref if candidate else None,
            }
            async with self.sessions() as session:
                await session.execute(text("BEGIN IMMEDIATE"))
                await self.check_context(session, context)
                session.add_all(records)
                operation = await session.get(ToolOperationRecord, (context.run_id, context.operation_id))
                operation.status = "succeeded"
                operation.result = payload
                await session.commit()
            return payload
        except BaseException:
            for path in copied:
                path.unlink(missing_ok=True)
            raise
