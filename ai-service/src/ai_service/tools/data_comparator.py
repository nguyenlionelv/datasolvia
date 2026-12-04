from ai_service.tools.base_tool import BaseTool


class DataComparator(BaseTool):
    name = "compare_versions"
    description = "So sánh hai snapshot cùng dataset, gồm thay đổi và thông tin mất đi."
    required_capabilities = frozenset({"read_data"})
