# ai_service

main.py chạy API, còn worker.py chạy công việc nền khi được triển khai.

**Phụ trách:** Thành viên 1 (API/agent/hạ tầng), Thành viên 2 (processing và kiểm thử DS).

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [agent/](agent/) | LangGraph và quyền đọc/sửa dữ liệu. |
| [agent/llm/](agent/llm/) | Adapter Gemini/OpenAI, chỉ AI Service được đọc key. |
| [agent/llm/__init__.py](agent/llm/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [agent/llm/base.py](agent/llm/base.py) | Cách gọi model thống nhất — chưa triển khai |
| [agent/llm/factory.py](agent/llm/factory.py) | Chọn provider/model theo cấu hình — chưa triển khai |
| [agent/llm/gemini.py](agent/llm/gemini.py) | Adapter Gemini — chưa triển khai |
| [agent/llm/openai.py](agent/llm/openai.py) | Adapter gpt-6-luna qua Responses API — chưa triển khai |
| [agent/prompts/](agent/prompts/) | Prompt theo tác vụ. Cần viết và kiểm thử trước khi dùng. |
| [agent/prompts/analysis.md](agent/prompts/analysis.md) | Hướng dẫn phân tích và diễn giải — chưa triển khai |
| [agent/prompts/preparation.md](agent/prompts/preparation.md) | Hướng dẫn chuẩn bị dữ liệu và tránh leakage — chưa triển khai |
| [agent/prompts/system.md](agent/prompts/system.md) | Vai trò, giới hạn và quyền của agent — chưa triển khai |
| [agent/__init__.py](agent/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [agent/graph.py](agent/graph.py) | Tạo luồng LangGraph — chưa triển khai |
| [agent/nodes.py](agent/nodes.py) | Các bước hiểu yêu cầu, gọi tool và trả lời — chưa triển khai |
| [agent/policy.py](agent/policy.py) | Quyền UN-01 chỉ đọc và UN-02 được biến đổi — chưa triển khai |
| [agent/state.py](agent/state.py) | Bộ nhớ, kế hoạch, mã dữ liệu và số lần thử — chưa triển khai |
| [api/](api/) | API nội bộ. Hiện chỉ health.py được đăng ký. |
| [api/__init__.py](api/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [api/artifacts.py](api/artifacts.py) | Tải file kết quả theo ID — chưa triển khai |
| [api/datasets.py](api/datasets.py) | Upload và xem dữ liệu — chưa triển khai |
| [api/health.py](api/health.py) | GET /internal/v1/health. Không khẳng định agent đã hoạt động |
| [api/messages.py](api/messages.py) | Nhận câu hỏi/yêu cầu gửi agent — chưa triển khai |
| [api/runs.py](api/runs.py) | Trạng thái, SSE, bổ sung và hủy — chưa triển khai |
| [api/sessions.py](api/sessions.py) | Quản lý phiên — chưa triển khai |
| [api/versions.py](api/versions.py) | Lịch sử và khôi phục phiên bản — chưa triển khai |
| [execution/](execution/) | Điều khiển sandbox, kiểm tra code/output và xuất file. |
| [execution/__init__.py](execution/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [execution/code_validator.py](execution/code_validator.py) | Kiểm tra AST và thư viện/lệnh được phép — chưa triển khai |
| [execution/exporter.py](execution/exporter.py) | Lưu CSV, report, recipe và transformer trong môi trường cho phép — chưa triển khai |
| [execution/output_sanitizer.py](execution/output_sanitizer.py) | Giới hạn stdout và che key/đường dẫn trong lỗi — chưa triển khai |
| [execution/result_validator.py](execution/result_validator.py) | Kiểm tra file/output và gọi quy tắc DS — chưa triển khai |
| [execution/sandbox_manager.py](execution/sandbox_manager.py) | Tạo/dừng container và cấp đúng file input/output — chưa triển khai |
| [persistence/](persistence/) | SQLite, lịch sử, job và quản lý file theo ID. |
| [persistence/__init__.py](persistence/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [persistence/checkpoints.py](persistence/checkpoints.py) | Lưu/khôi phục tiến độ LangGraph — chưa triển khai |
| [persistence/database.py](persistence/database.py) | Kết nối SQLite và transaction — chưa triển khai |
| [persistence/jobs.py](persistence/jobs.py) | Nhận job, hủy và tránh xử lý trùng — chưa triển khai |
| [persistence/models.py](persistence/models.py) | Bảng session, dataset, run, version, artifact — chưa triển khai |
| [persistence/repositories.py](persistence/repositories.py) | Đọc/ghi dữ liệu cho API và worker — chưa triển khai |
| [persistence/storage.py](persistence/storage.py) | Đường dẫn an toàn và file theo ID — chưa triển khai |
| [persistence/versions.py](persistence/versions.py) | Phiên bản, revision và rollback — chưa triển khai |
| [processing/](processing/README.md) | Hàm DS độc lập với HTTP/agent để app và benchmark dùng chung. |
| [schemas/](schemas/) | Pydantic mô tả đầu vào/đầu ra API và tool. |
| [schemas/__init__.py](schemas/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [schemas/artifacts.py](schemas/artifacts.py) | Pydantic: Tên, MIME, kích thước và mã file — chưa triển khai |
| [schemas/charts.py](schemas/charts.py) | Pydantic: Bảng/biểu đồ và sampling — chưa triển khai |
| [schemas/datasets.py](schemas/datasets.py) | Pydantic: Thông tin dữ liệu/phiên bản — chưa triển khai |
| [schemas/events.py](schemas/events.py) | Pydantic: Sự kiện SSE và event ID — chưa triển khai |
| [schemas/runs.py](schemas/runs.py) | Pydantic: Trạng thái, kết quả, readiness và lỗi — chưa triển khai |
| [schemas/sessions.py](schemas/sessions.py) | Pydantic: Thông tin phiên — chưa triển khai |
| [schemas/tools.py](schemas/tools.py) | Pydantic: Tham số, ToolContext và ToolResult — chưa triển khai |
| [tools/](tools/) | 11 tool độc lập, mỗi tool một file và gọi hàm từ processing. |
| [tools/__init__.py](tools/__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [tools/base_tool.py](tools/base_tool.py) | Lớp chung: tham số, kết quả và quyền — chưa triển khai |
| [tools/data_cleaner.py](tools/data_cleaner.py) | DataCleaner (clean_data): Thực hiện bước làm sạch được yêu cầu — chưa triển khai |
| [tools/data_comparator.py](tools/data_comparator.py) | DataComparator (compare_versions): So sánh hai phiên bản — chưa triển khai |
| [tools/data_exporter.py](tools/data_exporter.py) | DataExporter (export_results): Đóng gói dữ liệu/kết quả đã được kiểm tra — chưa triển khai |
| [tools/data_profiler.py](tools/data_profiler.py) | DataProfiler (profile_data): Thống kê cấu trúc, missing, duplicate và tỷ lệ lớp — chưa triển khai |
| [tools/data_splitter.py](tools/data_splitter.py) | DataSplitter (split_data): Chia train/test trước bước fit — chưa triển khai |
| [tools/feature_generator.py](tools/feature_generator.py) | FeatureGenerator (engineer_features): Tạo hoặc biến đổi đặc trưng — chưa triển khai |
| [tools/outlier_detector.py](tools/outlier_detector.py) | OutlierDetector (detect_outliers): Phát hiện bất thường, không tự xóa — chưa triển khai |
| [tools/python_executor.py](tools/python_executor.py) | PythonExecutor (execute_python): Chạy code sinh trong sandbox — chưa triển khai |
| [tools/registry.py](tools/registry.py) | Đăng ký riêng 11 tool. Không gộp nhiệm vụ — chưa triển khai |
| [tools/schema_recommender.py](tools/schema_recommender.py) | SchemaRecommender (recommend_schema): Gợi ý dtype, không tự đổi dữ liệu — chưa triển khai |
| [tools/statistical_tester.py](tools/statistical_tester.py) | StatisticalTester (test_statistics): Kiểm định và tương quan — chưa triển khai |
| [tools/visualization.py](tools/visualization.py) | Visualization (visualize_data): Vẽ biểu đồ Plotly và xuất ảnh — chưa triển khai |
| [__init__.py](__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [config.py](config.py) | Đọc cấu hình model, key và runtime — chưa triển khai |
| [main.py](main.py) | Entry point FastAPI. Hiện chỉ có health API |
| [worker.py](worker.py) | SYS-04/SYS-05: worker và sandbox chưa triển khai. |

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
