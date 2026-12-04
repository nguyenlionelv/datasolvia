from ai_service.tools.base_tool import BaseTool


class StatisticalTester(BaseTool):
    name = "test_statistics"
    description = "Tính thống kê hoặc kiểm định theo method và điều kiện áp dụng."
    required_capabilities = frozenset({"read_data"})
