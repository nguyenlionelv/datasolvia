"""Nhận câu hỏi/yêu cầu gửi agent

TODO(SYS-08)
"""
from typing import Annotated

from fastapi import APIRouter, Header, Request

from ai_service.schemas.common import ResourceId
from ai_service.schemas.runs import CreateMessageRequest, RunAccepted


router = APIRouter(tags=["messages"])


@router.post("/sessions/{session_id}/messages", response_model=RunAccepted, status_code=202)
async def create_message(
    session_id: ResourceId,
    body: CreateMessageRequest,
    request: Request,
    idempotency_key: Annotated[ResourceId, Header(alias="Idempotency-Key")],
) -> RunAccepted:
    return await request.app.state.runs.create_message(session_id, body, idempotency_key)
