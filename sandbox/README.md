# sandbox

Image riêng chạy code/tool. Hiện entrypoint đang chủ động dừng vì chưa triển khai executor an toàn.

**Phụ trách:** Thành viên 1.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [Dockerfile](Dockerfile) | Image DS có Chromium. Entrypoint chủ động dừng vì chưa có executor an toàn |
| [entrypoint.py](entrypoint.py) | SYS-05: chưa có executor an toàn. Không chạy code tùy ý. |

## Cách bắt đầu / lưu ý

Dockerfile chỉ chuẩn bị image. Worker phải áp network off, input read-only và CPU/RAM/time/output quota. entrypoint.py chưa thực thi code. Không bật worker để xử lý dữ liệu thật.

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
