from fastapi import APIRouter, Request

from ai_service.persistence.repositories import Repository
from ai_service.schemas.common import ResourceId
from ai_service.schemas.runs import RunResponse


router = APIRouter(tags=["runs"])


@router.get("/runs/{run_id}", response_model=RunResponse)
async def get_run(run_id: ResourceId, request: Request) -> RunResponse:
    async with request.app.state.sessions() as session:
        return await Repository(session).get_run(run_id)
