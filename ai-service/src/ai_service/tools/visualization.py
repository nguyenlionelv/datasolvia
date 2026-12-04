from ai_service.tools.base_tool import BaseTool


class Visualization(BaseTool):
    name = "visualize_data"
    description = "Tạo biểu đồ Plotly JSON và ảnh, ghi rõ lấy mẫu và tổng hợp."
    required_capabilities = frozenset({"create_artifact"})
