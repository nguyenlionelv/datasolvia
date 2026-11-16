from typing import Literal
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])

class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["ai-service"] = "ai-service"
    stage: Literal["scaffold"] = "scaffold"

@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()
