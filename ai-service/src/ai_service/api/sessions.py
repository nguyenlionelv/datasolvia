from typing import Annotated

from fastapi import APIRouter, Header, Request

from ai_service.persistence.repositories import Repository
from ai_service.schemas.common import ResourceId
from ai_service.schemas.sessions import CreateSessionRequest, SessionResponse


router = APIRouter(tags=["sessions"])


@router.post("/sessions", response_model=SessionResponse, status_code=201)
async def create_session(
    body: CreateSessionRequest,
    request: Request,
    idempotency_key: Annotated[ResourceId, Header(alias="Idempotency-Key")],
) -> SessionResponse:
    return await request.app.state.ingestion.create_session(body, idempotency_key)


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(session_id: ResourceId, request: Request) -> SessionResponse:
    async with request.app.state.sessions() as session:
        return await Repository(session).get_session(session_id)
