from ai_service.tools.base_tool import BaseTool


class DataProfiler(BaseTool):
    name = "profile_data"
    description = (
        "Profiling chỉ đọc: dtype, số null, tỷ lệ null và số giá trị phân biệt. "
        "Khi hỏi một hoặc vài cột, truyền đúng tên cột trong columns; columns=null cho toàn bảng. "
        "Metrics tổng quan số dòng, số cột, dòng trùng chỉ trả khi columns=null. "
        "include_distributions mặc định false; chỉ bật khi được hỏi phân phối hoặc tỷ lệ lớp. "
        "Phân phối chỉ xuất cho các cột được chọn; chỉ truyền target khi cần phân tích target. "
        "Missing ở đây chỉ là null, chưa kiểm tra placeholder như Unknown, N/A hoặc giá trị lạ."
    )
    required_capabilities = frozenset({"read_data"})
