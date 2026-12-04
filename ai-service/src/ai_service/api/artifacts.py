import hashlib

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from ai_service.persistence.models import DatasetRecord, RunRecord, SessionRecord, ToolResourceRecord, VersionRecord
from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.common import ResourceId
from ai_service.service.errors import ServiceError


router = APIRouter(tags=["artifacts"])


@router.get("/artifacts/{artifact_id}", response_class=FileResponse)
async def get_artifact(artifact_id: ResourceId, request: Request):
    async with request.app.state.sessions() as session:
        record = await session.get(ToolResourceRecord, artifact_id)
        if record is None or record.kind == "candidate":
            raise ServiceError(404, "NOT_FOUND", "Không tìm thấy artifact.")
        run = await session.get(RunRecord, record.run_id)
        dataset = await session.get(DatasetRecord, record.dataset_id)
        version = await session.get(VersionRecord, record.version_ref)
        owner = await session.get(SessionRecord, run.session_id) if run is not None else None
        if (run is None or dataset is None or owner is None or run.dataset_id != dataset.id
                or version is None or version.dataset_id != dataset.id):
            raise ServiceError(404, "NOT_FOUND", "Artifact không thuộc dữ liệu hợp lệ.")
        artifact = Artifact.model_validate(record.details["artifact"])
        key = record.storage_key
    # gọi storage service để lấy artifact
    path = request.app.state.storage.path(key)
    if (not path.is_file() or path.stat().st_size != artifact.size_bytes
            or hashlib.sha256(path.read_bytes()).hexdigest() != artifact.sha256):
        raise ServiceError(409, "ARTIFACT_CHANGED", "Artifact không còn khớp metadata đã lưu.")
    inline = artifact.mime_type in {"application/json", "image/png"}
    return FileResponse(path, media_type=artifact.mime_type, filename=artifact.filename,
                        content_disposition_type="inline" if inline else "attachment",
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
