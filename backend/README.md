# backend

Node.js MVC. Hiện chỉ có health API.

**Phụ trách:** Thành viên 1.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [src/](src/) | Routes → controllers → services → clients. React là View. |
| [src/clients/](src/clients/) | Giao tiếp FastAPI qua HTTP, stream file/SSE. |
| [src/clients/ai-service.client.ts](src/clients/ai-service.client.ts) | Gọi FastAPI qua HTTP. Hiện chỉ kiểm tra health |
| [src/controllers/](src/controllers/) | Nhận request và trả HTTP/SSE. |
| [src/controllers/artifacts.controller.ts](src/controllers/artifacts.controller.ts) | Nhận request và trả HTTP/SSE cho artifacts — chưa triển khai |
| [src/controllers/datasets.controller.ts](src/controllers/datasets.controller.ts) | Nhận request và trả HTTP/SSE cho datasets — chưa triển khai |
| [src/controllers/health.controller.ts](src/controllers/health.controller.ts) | Nhận request health và trả HTTP |
| [src/controllers/messages.controller.ts](src/controllers/messages.controller.ts) | Nhận request và trả HTTP/SSE cho messages — chưa triển khai |
| [src/controllers/runs.controller.ts](src/controllers/runs.controller.ts) | Nhận request và trả HTTP/SSE cho runs — chưa triển khai |
| [src/controllers/sessions.controller.ts](src/controllers/sessions.controller.ts) | Nhận request và trả HTTP/SSE cho sessions — chưa triển khai |
| [src/controllers/versions.controller.ts](src/controllers/versions.controller.ts) | Nhận request và trả HTTP/SSE cho versions — chưa triển khai |
| [src/models/](src/models/) | Dữ liệu nghiệp vụ. Không phải model AI, chưa có database riêng. |
| [src/models/artifact.model.ts](src/models/artifact.model.ts) | Model nghiệp vụ artifact dùng/map contracts đã sinh — chưa triển khai |
| [src/models/dataset.model.ts](src/models/dataset.model.ts) | Model nghiệp vụ dataset dùng/map contracts đã sinh — chưa triển khai |
| [src/models/health.model.ts](src/models/health.model.ts) | Model trạng thái backend. Không phải model AI |
| [src/models/run.model.ts](src/models/run.model.ts) | Model nghiệp vụ run dùng/map contracts đã sinh — chưa triển khai |
| [src/models/session.model.ts](src/models/session.model.ts) | Model nghiệp vụ session dùng/map contracts đã sinh — chưa triển khai |
| [src/plugins/](src/plugins/) | Các xử lý dùng chung của Fastify. |
| [src/plugins/errors.ts](src/plugins/errors.ts) | Chuẩn hóa lỗi và che thông tin nhạy cảm — chưa triển khai |
| [src/plugins/request-id.ts](src/plugins/request-id.ts) | Giữ mã yêu cầu xuyên hai dịch vụ — chưa triển khai |
| [src/plugins/validation.ts](src/plugins/validation.ts) | Kiểm tra request theo JSON Schema — chưa triển khai |
| [src/routes/](src/routes/) | Đăng ký endpoint và chọn controller. |
| [src/routes/artifacts.routes.ts](src/routes/artifacts.routes.ts) | Đăng ký endpoint cho artifacts — chưa triển khai |
| [src/routes/datasets.routes.ts](src/routes/datasets.routes.ts) | Đăng ký endpoint cho datasets — chưa triển khai |
| [src/routes/health.routes.ts](src/routes/health.routes.ts) | GET /api/v1/health |
| [src/routes/messages.routes.ts](src/routes/messages.routes.ts) | Đăng ký endpoint cho messages — chưa triển khai |
| [src/routes/runs.routes.ts](src/routes/runs.routes.ts) | Đăng ký endpoint cho runs — chưa triển khai |
| [src/routes/sessions.routes.ts](src/routes/sessions.routes.ts) | Đăng ký endpoint cho sessions — chưa triển khai |
| [src/routes/versions.routes.ts](src/routes/versions.routes.ts) | Đăng ký endpoint cho versions — chưa triển khai |
| [src/services/](src/services/) | Điều phối, gọi AI client. Không xử lý Pandas. |
| [src/services/artifacts.service.ts](src/services/artifacts.service.ts) | Điều phối và gọi AI client cho artifacts — chưa triển khai |
| [src/services/datasets.service.ts](src/services/datasets.service.ts) | Điều phối và gọi AI client cho datasets — chưa triển khai |
| [src/services/health.service.ts](src/services/health.service.ts) | Điều phối kiểm tra kết nối Node.js → FastAPI |
| [src/services/messages.service.ts](src/services/messages.service.ts) | Điều phối và gọi AI client cho messages — chưa triển khai |
| [src/services/runs.service.ts](src/services/runs.service.ts) | Điều phối và gọi AI client cho runs — chưa triển khai |
| [src/services/sessions.service.ts](src/services/sessions.service.ts) | Điều phối và gọi AI client cho sessions — chưa triển khai |
| [src/services/versions.service.ts](src/services/versions.service.ts) | Điều phối và gọi AI client cho versions — chưa triển khai |
| [src/app.ts](src/app.ts) | Khởi tạo Fastify. Chỉ đăng ký health |
| [src/config.ts](src/config.ts) | Cấu hình backend, không đọc key model |
| [src/server.ts](src/server.ts) | Entry point HTTP server |
| [tests/](tests/) | Test Fastify inject/API sẽ viết ở SYS-12. Chưa có test. |
| [Dockerfile](Dockerfile) | Image backend dev. Chưa phục vụ React build production |
| [package.json](package.json) | Dependencies/lệnh Fastify, tổ chức MVC |
| [tsconfig.json](tsconfig.json) | Biên dịch TypeScript backend sang ESM |

## Cách bắt đầu / lưu ý

Sau pnpm install ở root, chạy pnpm dev:backend. /api/v1/health sẽ trả 503 nếu AI Service chưa chạy. Chưa có API nghiệp vụ hoặc phục vụ React build production.

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
