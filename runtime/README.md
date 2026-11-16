# runtime

Dữ liệu thật khi chạy, không đưa vào Git. AI Service quản lý.

**Phụ trách:** Thành viên 1.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [artifacts/](artifacts/) | CSV, báo cáo, recipe và biểu đồ theo artifact_id. |
| [datasets/](datasets/) | File gốc và phiên bản theo dataset_id. Không ghi đè original. |
| [db/](db/) | SQLite metadata và checkpoint được tạo khi triển khai persistence. |
| [runs/](runs/) | File tạm riêng cho từng run. Chưa kiểm tra thì chưa công bố. |

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
