# Data Analysis AI Agent

Trợ lý AI giúp Data Scientist khám phá, trực quan hóa và chuẩn bị dữ liệu cho bài toán **phân loại nhị phân**, thông qua trao đổi bằng ngôn ngữ tự nhiên.

**Trạng thái:** đã có khung thư mục, README ở các thư mục chính và phần DS và màn hình/API kiểm tra kết nối. Các chức năng DS, agent, worker và sandbox còn chưa triển khai.

**Phạm vi đầu tiên:** sử dụng cá nhân với một bảng CSV. Giới hạn thử nghiệm là 10 MB, 50.000 dòng và 100 cột.

## Chức năng chính

- Khám phá dữ liệu, phân tích thống kê, vẽ biểu đồ và đề xuất đặc trưng có giải thích.
- Tự động làm sạch, tiền xử lý và feature engineering khi người dùng yêu cầu. Giữ nguyên dữ liệu gốc và lưu phiên bản.
- Xuất CSV đã xử lý hoặc train.csv/test.csv, kèm báo cáo và các bước xử lý có thể dùng lại. Các tham số tiền xử lý chỉ được học từ train.
- Đánh giá chất lượng bằng thực nghiệm trên 5–8 dataset, so sánh với baseline và notebook tham chiếu. Huấn luyện mô hình nằm trong phần thực nghiệm.

## Kiến trúc và công nghệ

**React → Node.js Backend → FastAPI AI Service → Agent Worker → Tools / Docker Sandbox**

| Thành phần | Công nghệ đã chọn |
| --- | --- |
| Frontend | React, Vite, TypeScript |
| Backend | Node.js, Fastify, TypeScript, tổ chức MVC |
| AI Service / Agent | Python, FastAPI, LangGraph |
| Model | Gemini 3.8 Flash hoặc GPT-6 Luna |
| Data Science / Visualization | Pandas, NumPy, SciPy, scikit-learn, Plotly, Kaleido |
| Lưu trữ / Môi trường chạy | SQLite, filesystem local, Docker Compose |

## Phân công

- **Thành viên 1:** toàn bộ phần ngoài DS — frontend, backend, AI Service, agent, tích hợp tool, lưu trữ, sandbox và kiểm thử hệ thống.
- **Thành viên 2:** DS — hàm xử lý dữ liệu, biểu đồ, kiểm tra chất lượng, baseline và thực nghiệm đánh giá.

## Tài liệu

- [Tổng quan và business requirements](docs/project-overview.md)
- [Yêu cầu chức năng, kiến trúc và tech stack](docs/system-design.md)
- [Kế hoạch triển khai và phân công](docs/development-plan.md)
- [Quy ước bàn giao và Git workflow giữa hai thành viên](docs/handoff-contract.md)
- [Architecture ban đầu — tài liệu tham khảo](docs/old/architecture.md)

## Bắt đầu với khung dự án

Cần Node.js >=22.12, pnpm, Python 3.12 và uv. Chưa cài dependencies trong lần tạo khung.

1. Tại root: pnpm install để cài dependencies và sinh pnpm-lock.yaml thật.
2. Tại ai-service/: uv sync --extra dev --extra experiments, sau đó uv run uvicorn ai_service.main:app --host 127.0.0.1 --port 8000.
3. Mở hai terminal tại root: pnpm dev:backend và pnpm dev:web.
4. Mở http://127.0.0.1:5173, bấm Kiểm tra kết nối. Chỉ health check hoạt động. Chưa có upload/chat/agent.
5. Kiểm tra khung: python scripts/check_structure.py.

## Build và chạy bằng Docker

Mở Docker Desktop và chạy các lệnh tại thư mục gốc dự án. Chuẩn bị `.env` từ `.env.example` nếu chưa có, rồi điền API key cho model đã chọn.

Build lại và khởi động toàn bộ ứng dụng, gồm frontend, backend, AI Service, worker và image sandbox:

```powershell
docker compose --profile dev --profile worker up -d --build
```

Mở http://127.0.0.1:5173 để sử dụng giao diện. Cần cả hai profile `dev` và `worker` để chạy luồng agent trên giao diện.

Sau khi chỉ sửa code Python trong AI Service hoặc agent, build và chạy lại hai service dùng code đó:

```powershell
docker compose --profile dev --profile worker up -d --build ai-service ai-worker
```

Nếu sửa frontend, build và chạy lại frontend:

```powershell
docker compose --profile dev --profile worker up -d --build frontend
```

Kiểm tra trạng thái và xem log:

```powershell
docker compose --profile dev --profile worker ps -a
docker compose --profile dev --profile worker logs -f ai-service ai-worker
```

Service `sandbox` chạy một lần để chuẩn bị image rồi thoát với mã 0; worker tạo container sandbox riêng cho từng tác vụ.

## Các file và thư mục ở root

| Tên | Chức năng |
| --- | --- |
| [frontend/](frontend/README.md) | Giao diện React/Vite |
| [backend/](backend/README.md) | Backend Node.js MVC |
| [ai-service/](ai-service/README.md) | API Python, agent và xử lý DS |
| [sandbox/](sandbox/README.md) | Image và điểm chạy code riêng |
| [packages/](packages/README.md) | Kiểu API dùng chung |
| [experiments/](experiments/README.md) | Notebook và benchmark DS |
| [tests/](tests/README.md) | Kiểm thử toàn bộ luồng |
| [scripts/](scripts/README.md) | Kiểm tra khung và sinh contracts |
| [runtime/](runtime/README.md) | Dữ liệu/database khi chạy, bỏ qua trong Git |
| [docs/](docs/README.md) | Thiết kế và kế hoạch |
| [package.json](package.json) | Lệnh chung của pnpm workspace |
| [pnpm-workspace.yaml](pnpm-workspace.yaml) | Các package TypeScript |
| [docker-compose.yml](docker-compose.yml) | Chạy các phần bằng Docker |
| [.env.example](.env.example) | Cấu hình mẫu, không chứa key thật |
| [.gitignore](.gitignore) | Bỏ qua secret/dữ liệu/build |
| [.dockerignore](.dockerignore) | Loại file không cần thiết khỏi Docker build |
| README.md | Tổng quan và hướng dẫn bắt đầu |

README được đặt ở root và các thư mục ngoài cùng. Các thư mục con chỉ giữ README khi chứa phần việc của Thành viên 2 hoặc dẫn tới phần DS, gồm ai-service/src, ai-service/src/ai_service, processing, ai-service/tests và các nhánh experiments. README cấp trên giải thích cả file trong các thư mục con không có README. Lockfile và contracts sẽ được công cụ sinh khi cài dependencies/chốt schema. Không tạo file rỗng thay cho nội dung thật.
