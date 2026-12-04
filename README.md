# DataSolvia

**DataSolvia** là một **AI Agent** hỗ trợ Data Scientist khám phá, phân tích và trực quan hóa dữ liệu bảng thông qua ngôn ngữ tự nhiên. Người dùng tải lên một file CSV, đặt câu hỏi về dữ liệu và nhận câu trả lời kèm số liệu, bảng kết quả, biểu đồ hoặc file phân tích có thể tải xuống.

Hệ thống kết hợp **mô hình ngôn ngữ lớn LLM** để hiểu yêu cầu và điều phối công việc với **các hàm Data Science** để thực hiện tính toán trên dữ liệu thực. Agent lựa chọn công cụ phù hợp để kiểm tra dữ liệu thiếu, phân tích thống kê, phát hiện giá trị bất thường và tạo biểu đồ, sau đó tổng hợp kết quả thành giải thích dễ hiểu. Quá trình phân tích giữ nguyên dữ liệu nguồn và lưu kết quả gắn với từng lượt yêu cầu.

Dự án được triển khai dưới dạng ứng dụng web, gồm giao diện tương tác, API backend, worker xử lý tác vụ và môi trường Docker sandbox để thực thi Python cô lập. Các thành phần quản lý ngữ cảnh hội thoại, theo dõi tiến trình, giới hạn thực thi và chuyển sang model dự phòng hỗ trợ luồng agent hoạt động xuyên suốt.

**Trạng thái:** đã hiện thực luồng UN-01 từ upload CSV đến agent phân tích, hiển thị bảng/biểu đồ và tải artifact. Chất lượng prompt, lựa chọn tool và đầu vào/đầu ra tiếp tục được kiểm tra và cải thiện.

**Phạm vi:** sử dụng cá nhân với một bảng CSV cho mỗi project. Giới hạn nhập dữ liệu là **10 MB, 50.000 dòng và 100 cột**.

## Chức năng và tiến độ

| Phần | Hiện trạng |
| --- | --- |
| Nhập CSV | Upload, kiểm tra cấu trúc/giới hạn, giữ file gốc, lưu metadata và snapshot ban đầu |
| UN-01 — Khám phá dữ liệu | Chat với agent, profiling, gợi ý schema, thống kê, outlier và biểu đồ |
| Kết quả phân tích | Bảng, biểu đồ tương tác, file tải xuống và liên kết từ chat đến đúng kết quả |
| Thực thi | Worker xử lý hàng đợi, cập nhật trạng thái qua SSE, hủy và hỏi bổ sung |
| Model | Adapter Gemini/OpenAI, model chính/dự phòng, timeout và circuit breaker |
| Memory | Lịch sử cùng version và summary lưu SQLite, cập nhật theo batch 5 cặp hỏi–đáp |
| UN-02 — Chuẩn bị dữ liệu | Các hàm DS và tool đã có, agent preparation chưa được nối vào luồng sử dụng |
| Version và gói bàn giao | Còn phần tích hợp lưu phiên bản biến đổi, rollback và xuất kết quả xuyên suốt |

## Kiến trúc và công nghệ

**React → Node.js Backend → FastAPI AI Service → Agent Worker → Tools / Docker Sandbox**

| Thành phần | Công nghệ đã chọn |
| --- | --- |
| Frontend | React, Vite, TypeScript |
| Backend | Node.js, Fastify, TypeScript, tổ chức MVC |
| AI Service / Agent | Python, FastAPI, LangGraph |
| Model | Gemini và OpenAI qua adapter LangChain, cấu hình model ID trong `.env` |
| Data Science / Visualization | Pandas, NumPy, SciPy, scikit-learn, Plotly, Kaleido |
| Lưu trữ / Môi trường chạy | SQLite, filesystem local, Docker Compose |

API tiếp nhận yêu cầu và trả run ID. Worker lấy job từ hàng đợi SQLite, chạy agent loop và gọi tool. Code Python do model sinh được thực thi trong container sandbox riêng. Frontend theo dõi trạng thái và nhận kết quả qua Backend.

## Cấu trúc thư mục

```text
DataSolvia/
├── frontend/                  # Giao diện React, chat, bảng và biểu đồ
├── backend/                   # API Node.js, proxy tới AI Service và SSE
├── ai-service/
│   ├── src/ai_service/
│   │   ├── agent/             # Agent loop, adapter model, prompts và memory
│   │   ├── api/               # Các endpoint FastAPI
│   │   ├── execution/         # Thực thi tool, sandbox và xử lý output
│   │   ├── persistence/       # SQLite, lưu trữ, checkpoint và metadata
│   │   ├── processing/        # Các hàm Data Science
│   │   ├── schemas/           # Schema đầu vào, đầu ra và API
│   │   ├── service/           # Logic nghiệp vụ và nhập dữ liệu
│   │   ├── tools/             # Các tool agent có thể gọi
│   │   └── worker.py          # Worker xử lý tác vụ trong hàng đợi
│   └── tests/                 # Kiểm thử AI Service và hàm DS
├── sandbox/                   # Docker image và entrypoint thực thi cô lập
├── packages/contracts/        # OpenAPI và kiểu TypeScript dùng chung
├── scenarios/                 # Kịch bản tool, UN-01 và hội thoại dài
├── tests/                     # Kiểm thử hệ thống
├── experiments/               # Notebook và cấu hình thực nghiệm
├── scripts/                   # Công cụ kiểm tra cấu trúc và sinh contracts
├── docs/                      # Yêu cầu, thiết kế, kế hoạch và contract
├── runtime/                   # Dữ liệu, database và artifact khi chạy local
├── docker-compose.yml         # Cấu hình chạy các service
├── .env.example               # Cấu hình môi trường mẫu
└── README.md
```

## Build và chạy Docker

Trước khi build, sao chép `.env.example` thành `.env` nếu chưa có, rồi điền các cấu hình cần thiết. Cấu hình model hiện yêu cầu đủ `GOOGLE_API_KEY`, `OPENAI_API_KEY`, provider và model ID cho cả model chính lẫn dự phòng. Giữ `.env` local, không đưa API key vào Git.

Sau đó chạy tại thư mục gốc dự án:

```powershell
docker compose --profile dev --profile worker up -d --build
```

Mở [http://127.0.0.1:5173](http://127.0.0.1:5173) để sử dụng ứng dụng.

## Tài liệu

- [Tổng quan và business requirements](docs/project-overview.md)
- [Yêu cầu chức năng, kiến trúc và tech stack](docs/system-design.md)
- [Contract DS, tool, kết quả và API](docs/contract.md)
- [Kế hoạch triển khai](docs/development-plan.md)
- [Quy ước bàn giao và Git workflow](docs/handoff-contract.md)
- [Architecture ban đầu — tài liệu tham khảo](docs/old/architecture.md)
