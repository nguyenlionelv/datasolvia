# ai-service

FastAPI, agent và worker. API/worker dùng cùng package Python.

**Phụ trách:** Thành viên 1 (API/agent/hạ tầng), Thành viên 2 (processing và kiểm thử DS).

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [src/](src/README.md) | Source package Python. |
| [tests/](tests/README.md) | Test API/agent/execution/persistence (Thành viên 1), test processing/leakage (Thành viên 2). |
| [.python-version](.python-version) | Phiên bản Python chính |
| [Dockerfile](Dockerfile) | Image tin cậy cho AI API/worker |
| [pyproject.toml](pyproject.toml) | Dependencies Python với extra dev/experiments. uv.lock được công cụ sinh sau |

## Cách bắt đầu / lưu ý

Cần Python 3.12 và uv. Tại đây chạy uv sync --extra dev --extra experiments, sau đó uv run uvicorn ai_service.main:app --host 127.0.0.1 --port 8000. Chỉ /internal/v1/health hoạt động. uv.lock được uv lock/uv sync sinh thật, không tạo file giả.

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
