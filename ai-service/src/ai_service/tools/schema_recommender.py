from ai_service.tools.base_tool import BaseTool


class SchemaRecommender(BaseTool):
    name = "recommend_schema"
    description = "Đề xuất kiểu dữ liệu có căn cứ; không áp dụng chuyển kiểu."
    required_capabilities = frozenset({"read_data"})
