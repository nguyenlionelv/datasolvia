from ai_service.tools.base_tool import BaseTool


class FeatureGenerator(BaseTool):
    name = "engineer_features"
    description = "Tạo đặc trưng theo một operation, giữ target/ID và tái sử dụng transformer."
    required_capabilities = frozenset({"transform_data"})
