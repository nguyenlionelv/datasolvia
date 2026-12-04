from ai_service.tools.base_tool import BaseTool


class DataCleaner(BaseTool):
    name = "clean_data"
    description = "Làm sạch theo một operation; fit trên train và trả candidate."
    required_capabilities = frozenset({"transform_data"})
