# packages

Package nội bộ dùng chung.

**Phụ trách:** Thành viên 1.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [contracts/](contracts/) | OpenAPI và TypeScript được sinh từ API thật. Không viết DTO nghiệp vụ trùng. |
| [contracts/src/](contracts/src/) | index.ts xuất kiểu. generated.ts sẽ được công cụ sinh. |
| [contracts/src/index.ts](contracts/src/index.ts) | Điểm xuất kiểu API. Chưa có file generated giả |
| [contracts/package.json](contracts/package.json) | Package kiểu API dùng chung |

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
