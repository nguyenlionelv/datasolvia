# frontend

Giao diện React/Vite. Hiện chỉ có màn hình kiểm tra kết nối.

**Phụ trách:** Thành viên 1.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [src/](src/) | Mã React và các phần giao diện. |
| [src/api/](src/api/) | Gọi Node.js và nhận SSE. Không gọi model hoặc FastAPI trực tiếp. |
| [src/api/client.ts](src/api/client.ts) | HTTP client cho API nghiệp vụ — chưa triển khai |
| [src/api/events.ts](src/api/events.ts) | Nhận SSE và nối lại theo event ID — chưa triển khai |
| [src/api/health.ts](src/api/health.ts) | Gọi Node.js để kiểm tra kết nối |
| [src/components/](src/components/) | Thành phần UI dùng chung. |
| [src/components/index.ts](src/components/index.ts) | Xuất các UI component dùng chung khi đã có — chưa triển khai |
| [src/features/](src/features/) | Mỗi thư mục con là một chức năng giao diện. |
| [src/features/charts/](src/features/charts/) | Hiển thị figure Plotly và tải biểu đồ. |
| [src/features/charts/index.ts](src/features/charts/index.ts) | Hiển thị figure Plotly và tải biểu đồ — chưa triển khai |
| [src/features/chat/](src/features/chat/) | Tin nhắn, câu hỏi bổ sung và kết quả agent. |
| [src/features/chat/index.ts](src/features/chat/index.ts) | Tin nhắn, câu hỏi bổ sung và kết quả agent — chưa triển khai |
| [src/features/dataset/](src/features/dataset/) | Bảng, thông tin dữ liệu và lịch sử phiên bản. |
| [src/features/dataset/index.ts](src/features/dataset/index.ts) | Bảng, thông tin dữ liệu và lịch sử phiên bản — chưa triển khai |
| [src/features/download/](src/features/download/) | Danh sách và tải file kết quả. |
| [src/features/download/index.ts](src/features/download/index.ts) | Danh sách và tải file kết quả — chưa triển khai |
| [src/features/runs/](src/features/runs/) | Tiến độ, trạng thái và hủy công việc. |
| [src/features/runs/index.ts](src/features/runs/index.ts) | Tiến độ, trạng thái và hủy công việc — chưa triển khai |
| [src/features/upload/](src/features/upload/) | Chọn CSV, xem trước và hiển thị lỗi nhập file. |
| [src/features/upload/index.ts](src/features/upload/index.ts) | Chọn CSV, xem trước và hiển thị lỗi nhập file — chưa triển khai |
| [src/App.tsx](src/App.tsx) | Giao diện khởi điểm để kiểm tra kết nối ba lớp, chưa có nghiệp vụ |
| [src/main.tsx](src/main.tsx) | Gắn App vào trang HTML |
| [src/styles.css](src/styles.css) | Style tối thiểu cho App |
| [tests/](tests/) | Test giao diện sẽ viết ở SYS-11/SYS-12. Chưa có test. |
| [Dockerfile](Dockerfile) | Image frontend dev. Khóa dependencies thật trước khi dùng build tái lập |
| [index.html](index.html) | HTML nạp React |
| [package.json](package.json) | Dependencies và lệnh chạy React/Vite. Chưa tích hợp Plotly |
| [tsconfig.json](tsconfig.json) | Kiểm tra TypeScript của giao diện |
| [vite.config.ts](vite.config.ts) | Cấu hình Vite và chuyển /api đến Node.js |

## Cách bắt đầu / lưu ý

Sau pnpm install ở root, chạy pnpm dev:web. Plotly sẽ được thêm khi triển khai features/charts.

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
