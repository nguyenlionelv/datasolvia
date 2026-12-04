from ai_service.tools.base_tool import BaseTool


class DataExporter(BaseTool):
    name = "export_results"
    description = "Xuất dữ liệu và các kết quả đã kiểm tra; không fit hoặc biến đổi dữ liệu."
    required_capabilities = frozenset({"create_artifact"})
