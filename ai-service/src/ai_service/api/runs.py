from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import StreamingResponse

from ai_service.persistence.repositories import Repository
from ai_service.schemas.common import ResourceId
from ai_service.schemas.runs import RunAccepted, RunResponse, SubmitInputRequest
from ai_service.service.errors import ServiceError


router = APIRouter(tags=["runs"])


@router.get("/runs/{run_id}", response_model=RunResponse)
async def get_run(run_id: ResourceId, request: Request) -> RunResponse:
    async with request.app.state.sessions() as session:
        return await Repository(session).get_run(run_id)


@router.post("/runs/{run_id}/cancel", response_model=RunResponse, status_code=200,
    responses={202: {"model": RunResponse}},
)
async def cancel_run(
    run_id: ResourceId,
    request: Request,
    response: Response,
    idempotency_key: Annotated[ResourceId, Header(alias="Idempotency-Key")],
) -> RunResponse:
    if await request.body():
        raise ServiceError(422, "INVALID_REQUEST", "Yêu cầu hủy không nhận body.")
    result, status = await request.app.state.runs.cancel(run_id, idempotency_key)
    response.status_code = status
    return result


@router.post("/runs/{run_id}/input", response_model=RunAccepted, status_code=202)
async def submit_input(
    run_id: ResourceId,
    body: SubmitInputRequest,
    request: Request,
    idempotency_key: Annotated[ResourceId, Header(alias="Idempotency-Key")],
) -> RunAccepted:
    return await request.app.state.runs.submit_input(run_id, body, idempotency_key)


@router.get("/runs/{run_id}/events", response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
)
async def get_events(
    run_id: ResourceId,
    request: Request,
    last_event_id: Annotated[ResourceId | None, Header(alias="Last-Event-ID")] = None,
):
    cursor = await request.app.state.runs.event_cursor(run_id, last_event_id)
    return StreamingResponse(
        request.app.state.runs.events(run_id, cursor, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
