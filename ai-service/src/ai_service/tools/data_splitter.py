from ai_service.tools.base_tool import BaseTool


class DataSplitter(BaseTool):
    name = "split_data"
    description = "Chia train/test theo strategy đã yêu cầu, giữ mã dòng và seed."
    required_capabilities = frozenset({"transform_data"})
