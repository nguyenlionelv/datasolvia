"""Pydantic: Thông tin phiên làm việc (session) và các request/response liên quan"""

from typing import TypedDict
from pydantic import ConfigDict, with_config

from ai_service.schemas.common import ResourceId, WireModel


# Dữ liệu người dùng gửi khi khởi tạo session, total=False là không bắt buộc phải có dataset_id
@with_config(ConfigDict(extra="forbid"))
class CreateSessionRequest(TypedDict, total=False):
    dataset_id: ResourceId

# Dữ liệu trả về khi khởi tạo session
"""VD: 
{
    "session_id": "session_123",
    "dataset_id": "dataset_456"
}
hoặc 
{
    "session_id": "session_123",
    "dataset_id": null
}
"""
class SessionResponse(WireModel):
    session_id: ResourceId
    dataset_id: ResourceId | None

