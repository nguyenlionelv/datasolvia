"""Quy định quyền của agent"""

from ai_service.schemas.tools import ToolContext
from ai_service.service.errors import ServiceError


# danh sách 7 tool phân tích dữ liệu được phép gọi trong chế độ analysis, không cho phép biến đổi dữ liệu
ANALYSIS_TOOLS = frozenset({
    "profile_data", "recommend_schema", "test_statistics", "detect_outliers",
    "visualize_data", "compare_versions", "execute_python",
})


def analysis_context(job, tool_call_id, operation_id) -> ToolContext:
    return ToolContext(job.run_id, tool_call_id, operation_id, job.payload["dataset_id"],
                       job.payload["input_version_id"], job.payload["expected_revision"],
                       "analysis", frozenset({"read_data", "create_artifact"}))

# chặn tool ngoài danh sách
def check_tool(name, arguments):
    if name not in ANALYSIS_TOOLS or name == "execute_python" and arguments.get("output_kind") != "analysis":
        raise ServiceError(403, "ANALYSIS_ONLY", "UN-01 chỉ phân tích và tạo artifact, không biến đổi dữ liệu.")
