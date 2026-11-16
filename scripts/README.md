# scripts

Kiểm tra khung và sinh contracts.

**Phụ trách:** Thành viên 1.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [check_structure.py](check_structure.py) | Kiểm tra README và cú pháp cấu hình. Không giả làm test app |
| [export_openapi.py](export_openapi.py) | Xuất OpenAPI thật từ FastAPI. Hiện mới có health API |
| [generate_contracts.mjs](generate_contracts.mjs) | Sinh TypeScript từ OpenAPI. Cần registry, không tự chạy trong lần dựng khung |

## Cách bắt đầu / lưu ý

Từ root: python scripts/check_structure.py. Xuất OpenAPI: cd ai-service rồi uv run python ../scripts/export_openapi.py. Sau đó ở root: node scripts/generate_contracts.mjs (cần mạng/registry). Chưa chạy lệnh sinh contracts trong lần dựng khung.

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
