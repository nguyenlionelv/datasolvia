from ai_service.tools.base_tool import BaseTool


class OutlierDetector(BaseTool):
    name = "detect_outliers"
    description = "Phát hiện outlier theo method; không xóa dòng."
    required_capabilities = frozenset({"read_data"})
