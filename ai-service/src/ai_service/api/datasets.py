from typing import Annotated

from fastapi import APIRouter, Header, Request
from pydantic import TypeAdapter, ValidationError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from ai_service.config import MAX_UPLOAD_BYTES
from ai_service.persistence.repositories import Repository
from ai_service.schemas.common import ResourceId
from ai_service.schemas.datasets import DatasetResponse, UploadAccepted
from ai_service.service.errors import ServiceError


router = APIRouter(tags=["datasets"])


class UploadLimitError(MultiPartException):
    pass


@router.post(
    "/datasets",
    response_model=UploadAccepted,
    status_code=202,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["session_id", "file"],
                        "additionalProperties": False,
                        "properties": {
                            "session_id": {"type": "string", "minLength": 1, "maxLength": 128},
                            "file": {"type": "string", "format": "binary"},
                        },
                    },
                },
            },
        },
    },
)
async def upload_dataset(
    request: Request,
    idempotency_key: Annotated[ResourceId, Header(alias="Idempotency-Key")],
) -> UploadAccepted:
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise ServiceError(415, "INVALID_CONTENT_TYPE", "Upload cần multipart/form-data.")

    async def bounded_stream():
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_UPLOAD_BYTES + 65_536:
                raise UploadLimitError("Upload vượt giới hạn kích thước.")
            yield chunk

    try:
        form = await MultiPartParser(
            request.headers, bounded_stream(), max_files=1, max_fields=1, max_part_size=4096,
        ).parse()
    except UploadLimitError as error:
        raise ServiceError(413, "UPLOAD_TOO_LARGE", "CSV vượt giới hạn 10 MB.") from error
    except MultiPartException as error:
        raise ServiceError(422, "INVALID_UPLOAD", "Multipart không hợp lệ hoặc thừa trường/file.") from error

    try:
        if set(form) != {"session_id", "file"} or any(len(form.getlist(key)) != 1 for key in form):
            raise ServiceError(422, "INVALID_UPLOAD", "Cần đúng một session_id và một file CSV.")
        try:
            session_id = TypeAdapter(ResourceId).validate_python(form["session_id"])
        except ValidationError as error:
            raise ServiceError(422, "INVALID_SESSION", "session_id không hợp lệ.") from error
        file = form["file"]
        if not isinstance(file, UploadFile):
            raise ServiceError(422, "INVALID_UPLOAD", "Thiếu file CSV.")
        filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        if not filename.strip() or not filename.lower().endswith(".csv"):
            raise ServiceError(415, "INVALID_FILE_TYPE", "Chỉ nhận file CSV.")
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise ServiceError(413, "UPLOAD_TOO_LARGE", "CSV vượt giới hạn 10 MB.")
        if not content:
            raise ServiceError(422, "EMPTY_FILE", "CSV không được rỗng.")

        # Keep the existing acceptance envelope while ingestion runs in this request.
        return await request.app.state.ingestion.import_csv(session_id, filename, content, idempotency_key)
    finally:
        await form.close()


@router.get("/datasets/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(dataset_id: ResourceId, request: Request) -> DatasetResponse:
    async with request.app.state.sessions() as session:
        return await Repository(session).get_dataset(dataset_id)
