# Yêu cầu chức năng, kiến trúc và tech stack

**Phiên bản:** 1.8 — **Ngày cập nhật:** 17/11/2026. Cơ sở: [Project Overview](</D:/Users/BuiTrongNguyen/CodexProject/Data Analysis AI Agent/docs/project-overview.md>).
**Phạm vi:** Data Scientist sử dụng cá nhân với một bảng CSV cho bài toán phân loại nhị phân. Giới hạn thử nghiệm đồng thời là 10 MB, 50.000 dòng, 100 cột.

## 1. Yêu cầu chức năng

| ID | Chức năng | Yêu cầu chính |
| --- | --- | --- |
| FR-01 | Tiếp nhận dữ liệu | Upload và kiểm tra CSV theo giới hạn đầu vào, cho xem trước schema/dữ liệu và giữ nguyên file gốc. |
| FR-02 | Tương tác và ngữ cảnh | Chat theo phiên, phân biệt UN-01/UN-02 và nhận target, ý nghĩa nhãn/dòng, ID cùng các ràng buộc. Hỏi bổ sung khi thiếu thông tin cần thiết. |
| FR-03 | Khám phá dữ liệu | Thống kê kiểu dữ liệu, phân phối, missing, trùng lặp, bất thường và tỷ lệ lớp. Các số liệu được tính bằng công cụ. |
| FR-04 | Phân tích thống kê | Trả lời câu hỏi bằng thống kê và kiểm định phù hợp, đồng thời ghi rõ giả định, dữ liệu toàn bộ/sample và giới hạn kết luận. |
| FR-05 | Đề xuất đặc trưng | Gợi ý đặc trưng và cách xử lý phù hợp bài toán, giải thích cơ sở và nguy cơ leakage. UN-01 không tự áp dụng biến đổi. |
| FR-06 | Làm sạch tự động | UN-02 thực hiện sửa kiểu/định dạng, xử lý missing, trùng lặp và outlier theo ngữ cảnh. Không mặc định xóa mọi giá trị bất thường. |
| FR-07 | Feature engineering | Hỗ trợ encoding, scaling, log/binning, đặc trưng số và ngày tháng, đồng thời bảo vệ target/ID và ghi lại công thức, tham số. |
| FR-08 | Chuẩn bị train/test | Kiểm tra target nhị phân. Mặc định chia stratified 80/20 với seed 42 khi phù hợp. Hỏi rõ trường hợp nhóm/thời gian. Fit preprocessing chỉ trên train rồi transform test. |
| FR-09 | Kiểm tra và giải thích | Kiểm tra schema, ràng buộc, thay đổi trước/sau. Báo rõ điều kiện chưa đạt. Không gắn nhãn “sẵn sàng để train” cho kết quả chưa đạt. |
| FR-10 | Bàn giao kết quả | Xuất CSV đã làm sạch hoặc train.csv/test.csv, report.md kèm ảnh biểu đồ PNG/SVG khi có, recipe.json, mã pipeline, transformer đã fit và schema/nhãn để áp dụng lại. |
| FR-11 | Phiên và phiên bản | Lưu lịch sử, phiên bản, kết quả và trạng thái. Cho phép xem lại/khôi phục phiên bản, theo dõi tiến độ, hủy tác vụ và tải artifact. |
| FR-12 | Thực nghiệm DS | Bộ chạy riêng so sánh preprocessing tối thiểu, notebook tham chiếu và agent trên 8-10 dataset, dùng Logistic Regression và Random Forest, đồng thời lưu cấu hình, F1-macro, AP khi phù hợp, thời gian và công sức sử dụng. |
| FR-13 | Visualization | Tạo histogram, box/violin, scatter, bar, line, heatmap tương quan/missing và scatter matrix có giới hạn, đồng thời hỗ trợ phân nhóm theo target, biểu đồ tỷ lệ lớp và so sánh trước/sau. Hiển thị tương tác, diễn giải và tải biểu đồ. |

UN-02 tự động thực hiện và xuất kết quả, không xin phê duyệt từng bước. Thiếu thông tin thì hỏi bổ sung. Lỗi được khắc phục trong giới hạn và báo rõ nếu thất bại. Training trong FR-12 phục vụ đánh giá ngoài luồng ứng dụng. Phê duyệt từng phần, phân loại đa lớp, nhiều bảng, RAG và SHAP để giai đoạn sau.

## 2. Kiến trúc hệ thống

**Một monorepo gồm frontend React/Vite, backend Node.js tổ chức theo MVC và AI Service Python/FastAPI, chạy local. Agent thuộc AI Service, chạy trong worker riêng. Một tác vụ dữ liệu hoạt động tại một thời điểm.**

    React + Vite → Node.js Backend → FastAPI AI Service
                                           ↓
                                  hàng đợi SQLite
                                           ↓
                                Runner + LangGraph ↔ LLM Adapter (Gemini / OpenAI)
                                           ↓
                                Tool Executor → Docker Sandbox
                                           ↓
                                Validator → lưu version/artifact

Kết quả, trạng thái và SSE trả về frontend qua Node.js. Tác vụ dài trả run_id ngay. Frontend theo dõi tiến độ và tải kết quả sau.

| Thành phần | Trách nhiệm |
| --- | --- |
| React + Vite | Upload, chat, bảng/biểu đồ, trạng thái và download. Chỉ gọi Node.js Backend. |
| Node.js Backend | API/BFF theo MVC. Trong đó, controllers xử lý HTTP, services điều phối yêu cầu đến AI Service, models biểu diễn dữ liệu nghiệp vụ. Backend còn relay SSE, chuẩn hóa lỗi và request ID. React đảm nhiệm View. |
| FastAPI AI Service | API nội bộ cho session, dataset, run, version và artifact. API kiểm tra dữ liệu/ngữ cảnh, tạo job và trả run_id, đồng thời cung cấp trạng thái, SSE và chức năng hủy tác vụ. |
| Runner + LangGraph | Tiến trình tin cậy riêng với API, lấy job tuần tự và xử lý theo luồng: hiểu yêu cầu → lập kế hoạch/chọn tool → thực thi → kiểm tra → trả lời hoặc xuất file. |
| Tool Executor + Sandbox | Đăng ký và thực thi riêng từng tool theo mục 5.4, kiểm tra schema/capability. Python do LLM sinh luôn chạy trong container riêng. |
| Visualization Tool | Chạy trong sandbox, tính dữ liệu và tạo figure Plotly bằng Python, sau đó lưu figure JSON và ảnh PNG/SVG thành artifact. React dựng biểu đồ tương tác từ JSON nhận qua Node.js. |
| Validator + Storage | Thuộc AI Service và kiểm tra output bằng quy tắc có chương trình. SQLite giữ metadata/checkpoint, filesystem giữ input, version và artifact. Node.js truy cập qua API, không ghi trực tiếp database/file của AI Service. |

**Nguyên tắc:** UN-01 chỉ phân tích. UN-02 tự động xử lý và xuất kết quả. Dữ liệu gốc bất biến, code sinh bởi LLM chạy trong sandbox, kết quả được kiểm tra trước khi công bố. Hợp đồng thành phần và quy tắc thực thi được chốt tại mục 5.

API tối thiểu gồm upload/dataset, session/chat, tạo và xem run, events, cancel, versions/restore và artifact download. Client dùng ID. AI Service tự phân giải đường dẫn. Node.js là đầu mối API của frontend. FastAPI chỉ mở trong mạng nội bộ. Cổng cho người dùng chỉ publish trên localhost. Dữ liệu và SQLite thuộc volume của AI Service. Chưa triển khai dịch vụ công khai.

## 3. Tech stack đã chọn

| Lớp | Công nghệ | Lý do |
| --- | --- | --- |
| Runtime và dependencies | Node.js LTS + TypeScript + pnpm và Python 3.12 + uv | Frontend/backend dùng pnpm workspace. AI Service/DS dùng pyproject.toml + uv.lock. Khóa môi trường cho từng phía. |
| Giao diện | React + Vite + TypeScript | Giao diện chat, upload, bảng, trạng thái và kết quả phân tích. |
| Visualization | Plotly Express/Graph Objects phía Python, Plotly.js + react-plotly.js phía React và Kaleido để xuất ảnh | Python tạo figure JSON, React hiển thị tương tác. Xuất PNG/SVG cho download và báo cáo. Image sandbox cài sẵn Chrome/Chromium tương thích với Kaleido để chạy khi network off. |
| Backend | Node.js + TypeScript + Fastify, tổ chức MVC + service layer | Routes → controllers → services → AI client. Models biểu diễn nghiệp vụ, React là View. Agent và xử lý DS thuộc AI Service. |
| AI Service và schema | FastAPI + Uvicorn + Pydantic và OpenAPI | API Python cho agent/data, có hợp đồng schema dùng chung với TypeScript. |
| Agent | LangGraph và langchain-core cho message/tool | Kiểm soát state, nhánh đọc/ghi và vòng lặp gọi tool. |
| LLM — Gemini | Gemini API, mặc định gemini-3.8-flash, dùng langchain-google-genai | Lựa chọn mặc định với LLM_PROVIDER=gemini, LLM_MODEL=gemini-3.8-flash. |
| LLM — OpenAI | OpenAI Responses API, GPT-6 Luna (gpt-6-luna), dùng langchain-openai | Lựa chọn bổ sung với LLM_PROVIDER=openai, LLM_MODEL=gpt-6-luna, hỗ trợ tool calling và structured output, cần kiểm thử adapter trên cùng benchmark. |
| Data Science | Pandas, NumPy, SciPy, scikit-learn | EDA, kiểm định, preprocessing và mô hình benchmark. |
| Preprocessing | scikit-learn Pipeline + ColumnTransformer | Tách fit/transform. Dùng lại cho test/dữ liệu mới và CV. |
| Lưu trữ | SQLite + SQLAlchemy, langgraph-checkpoint-sqlite và local filesystem + PyArrow | AI Service sở hữu metadata, checkpoint, memory tóm tắt và file. Working versions dùng Parquet, bàn giao CSV. Node.js chưa cần database riêng. |
| Tái lập và bàn giao | JSON recipe + mã Python + joblib | Lưu tham số/schema và transformer đã fit. Artifact joblib chỉ được nạp trong sandbox, không deserialize trong API/runner. |
| Sandbox và chạy local | Docker SDK for Python + Docker Engine/Desktop (Linux containers) và Docker Compose | Compose chạy Node.js, AI API/runner và volumes. Chỉ runner có quyền Docker. Dev dùng Vite. Bản build React được Node.js phục vụ như static assets. |
| Kiểm thử và thực nghiệm | pytest + HTTPX, Vitest, Playwright và notebook/script benchmark | Kiểm tra AI/data, Node.js/React, luồng xuyên suốt và kết quả DS tái lập được. |
| Log và cấu hình | Pino phía Node.js, logging JSON + pydantic-settings phía Python và .env | Liên kết request_id/run_id giữa hai phía. Ghi usage/lỗi, che dữ liệu nhạy cảm và giữ secret ở server. |

Nguồn kỹ thuật: [Vite](https://vite.dev/guide/), [Fastify](https://fastify.dev/docs/latest/), [Plotly cho React](https://plotly.com/javascript/react/), [Plotly xuất ảnh](https://plotly.com/python/static-image-export/), [LangGraph và checkpoint](https://docs.langchain.com/oss/python/langgraph/checkpointers), [Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash), [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), [Docker runtime](https://docs.docker.com/engine/containers/run/), [scikit-learn và leakage](https://scikit-learn.org/stable/common_pitfalls.html).

## 4. Cấu trúc thư mục đề xuất

```text
data-analysis-agent/
├── frontend/                       # React + Vite + TypeScript
│   ├── src/
│   │   ├── components/             # UI dùng chung
│   │   ├── features/               # Upload, chat, dataset, charts, runs, download
│   │   ├── api/                    # Client gọi Node.js và nhận SSE
│   │   └── App.tsx
│   ├── tests/
│   ├── package.json
│   └── vite.config.ts
├── backend/                        # Node.js + Fastify, MVC và phục vụ React build
│   ├── src/
│   │   ├── routes/                 # Ánh xạ endpoint/schema đến controller
│   │   ├── controllers/            # Nhận request, gọi service, trả HTTP/SSE
│   │   ├── models/                 # Model nghiệp vụ: session, dataset, run, artifact
│   │   ├── services/               # Điều phối nghiệp vụ và gọi AI client
│   │   ├── clients/                # Client AI Service, hỗ trợ stream file/SSE
│   │   ├── plugins/                # Validation, request ID, log và xử lý lỗi
│   │   ├── config.ts
│   │   ├── app.ts                  # Khởi tạo Fastify, đăng ký plugin/routes
│   │   └── server.ts               # Entry point khởi chạy HTTP server
│   ├── tests/
│   ├── package.json
│   └── Dockerfile
├── ai-service/                     # Python với API và worker dùng cùng package
│   ├── src/ai_service/
│   │   ├── api/                    # FastAPI routes để tiếp nhận và tra cứu tác vụ
│   │   ├── schemas/                # Pydantic: request, response, tool, event, chart
│   │   ├── agent/                  # LangGraph graph/nodes/state và policy đọc/ghi
│   │   │   ├── prompts/            # System prompt và hướng dẫn theo tác vụ
│   │   │   └── llm/                # Adapter/factory Gemini và OpenAI
│   │   ├── tools/                  # Mỗi tool một module, có base_tool và registry
│   │   ├── processing/             # Profile, statistics, cleaning, features,
│   │   │                           # fit/transform, visualization, validation, export
│   │   ├── execution/              # Điều khiển sandbox, AST, timeout và giới hạn
│   │   ├── persistence/            # SQLite models/repositories, jobs, checkpoint,
│   │   │                           # dataset versions và artifact storage
│   │   ├── config.py
│   │   ├── main.py                 # Entry point FastAPI
│   │   └── worker.py               # Entry point runner, xử lý job tuần tự
│   ├── tests/                      # API, agent, processing, leakage và recovery
│   ├── pyproject.toml
│   ├── uv.lock
│   └── Dockerfile                  # Image tin cậy cho AI API/worker
├── sandbox/
│   ├── Dockerfile                  # Image thực thi có Plotly/Kaleido/Chrome
│   └── entrypoint.py               # Nhận tác vụ, chạy code/tool và trả artifact
├── packages/
│   └── contracts/                  # OpenAPI JSON và TypeScript types được sinh
├── experiments/
│   ├── configs/                    # Nguồn dataset, hash, split, seed, model, metric
│   ├── baselines/                  # Preprocessing tối thiểu và notebook tham chiếu
│   ├── notebooks/                  # Khám phá và phân tích kết quả DS
│   ├── run.py                      # So sánh baseline/reference/agent
│   └── results/                    # Kết quả chạy, bảng và biểu đồ. Bỏ qua trong Git
├── tests/e2e/                      # Playwright: React → Node.js → AI Service
├── scripts/                        # Sinh contracts và các lệnh hỗ trợ phát triển
├── runtime/                        # SQLite, input, versions, run outputs, artifacts.
│                                   # Volume local, bỏ qua trong Git
├── docs/                           # Overview, system-design, architecture ban đầu
├── docker-compose.yml
├── pnpm-workspace.yaml             # frontend, backend, packages/contracts
├── package.json                    # Lệnh chung cho workspace TypeScript
├── pnpm-lock.yaml
├── .env.example                    # Tên biến và giá trị mẫu. Không chứa secret
├── .gitignore
└── README.md
```

- **Phụ thuộc:** frontend → backend → AI Service qua HTTP. Node.js không import mã Python hoặc truy cập trực tiếp runtime. AI API và worker là hai tiến trình của cùng package.
- **MVC backend:** Model là dữ liệu/quy tắc nghiệp vụ, View là React frontend, Controller xử lý HTTP và gọi service. Backend trả JSON/SSE, không cần thư mục views hoặc template server. Models dùng/map kiểu từ contracts. Không viết lại DTO được sinh hay thêm database Node.js chỉ để đáp ứng MVC. Controller giữ mỏng. Logic điều phối nằm trong services, giao tiếp FastAPI nằm trong clients.
- **AI/DS:** agent chọn tool. Tools điều phối executor. Processing chứa logic DS có thể kiểm thử và tái sử dụng trong experiments. Image sandbox cài cùng package xử lý để tránh sao chép thuật toán. Code sinh bởi LLM và artifact joblib chỉ được thực thi/nạp trong sandbox.
- **Contracts:** schemas Pydantic là nguồn chuẩn. Sinh OpenAPI và kiểu TypeScript vào packages/contracts để frontend/backend dùng chung, không sửa tay file được sinh.
- **Dữ liệu và cấu hình:** chỉ AI API/worker tin cậy truy cập volume runtime. Sandbox chỉ nhận input/output của job. Key LLM chỉ cấp cho AI Service. Experiments dùng môi trường Python của ai-service với dependency thực nghiệm khai báo riêng, không đưa training vào luồng ứng dụng.

## 5. Component Details & Rules

Phần này phát triển từ thiết kế ban đầu, áp dụng cho React/Vite, backend Node.js MVC và FastAPI AI Service hiện tại. Đây là hợp đồng triển khai. Các giới hạn tài nguyên cần được kiểm chứng bằng benchmark.

### 5.1. Data Flow & File Handling

1. React gửi CSV và ngữ cảnh đến Node.js. Controller gọi service/client để stream file sang FastAPI. Cả hai lớp kiểm tra giới hạn bytes, AI Service kiểm tra số dòng/cột và cấu trúc CSV trong tác vụ nhập dữ liệu có giới hạn tài nguyên.
2. AI Service cấp dataset_id, lưu file nguyên bản vào khu vực staging, rồi chỉ công bố dataset sau khi kiểm tra hợp lệ. Tên file người dùng chỉ là metadata. Đường dẫn lưu trữ do server tạo từ ID.
3. Mỗi run gắn với session_id, dataset_id, input_version_id và revision cụ thể. Executor phân giải ID thành input chỉ đọc. Node.js và LLM không được tự chọn filesystem path.
4. LLM nhận schema, thống kê, preview đã giới hạn/che thông tin nhạy cảm và kết quả tool có cấu trúc. Toàn bộ CSV không được đưa vào ngữ cảnh LLM. Nội dung cell/tên cột được coi là dữ liệu, không phải chỉ dẫn hệ thống. Cache profiling gắn với version/hash.
5. Output được ghi vào staging của run, kiểm tra bằng validator rồi commit thành version/artifact. Thất bại hoặc hủy tác vụ không làm thay đổi con trỏ dữ liệu hiện hành. Chỉ file thường trong vùng output được thu nhận, không theo symlink hoặc đường dẫn thoát phạm vi.

**Quyền sở hữu:** AI Service là nguồn chuẩn cho session, dataset, run, version và artifact. SQLite giữ metadata/quan hệ. Filesystem giữ nội dung. Node.js truy cập qua API. Dữ liệu runtime và secret không được đưa vào Git.

### 5.2. Data Versioning & Reproducibility

- Giữ nguyên file CSV upload. Các working version dùng Parquet để giữ schema, bản bàn giao dùng CSV. Mỗi biến đổi đã commit tạo version_id mới và parent_version_id. Version cũ bất biến.
- Metadata phiên bản gồm dataset_id, input/output hash, operation_id, recipe/code hash, tham số, split/seed, schema, thời điểm và dependency/model versions. SQLite là nguồn chuẩn, còn recipe.json là bản xuất để bàn giao.
- Rollback chỉ đổi current_version_id và tăng revision. Biến đổi sau rollback tạo nhánh con mới. Không tái sử dụng ID hoặc ghi đè phiên bản đã có.
- Các bước trung gian tạo candidate version trong staging để tool tiếp theo sử dụng. Khi UN-02 kết thúc hợp lệ, commit cả chuỗi phiên bản theo thứ tự: hoàn tất file → validator kiểm tra → chuẩn bị báo cáo/kết quả → đặt file tại vị trí bất biến → một transaction công bố metadata/con trỏ cuối, kết quả và trạng thái succeeded của run. Nếu crash để lại file chưa có metadata, startup đối soát và dọn artifact mồ côi.
- operation_id được lưu bền vững trước thực thi. Retry cùng operation/recipe nhận lại kết quả đã commit. Dùng lại ID với tham số khác bị từ chối. Trước commit phải kiểm tra expected_revision. Dữ liệu đã đổi thì trả conflict, không áp dụng kết quả trên phiên bản cũ.
- Khi xuất để train, bàn giao cùng recipe.json, pipeline.py, preprocessor.joblib, schema/nhãn và báo cáo. Chỉ nạp joblib trong sandbox. Ghi rõ môi trường cần dùng để tái lập.

### 5.3. Sandbox Security & Execution Limits

| Lớp bảo vệ | Quy tắc |
| --- | --- |
| Trước thực thi | Kiểm tra AST, schema tool và quyền đọc/ghi. Code được sinh chỉ dùng thư viện DS đã cho phép. Chặn import/chạy lệnh hệ thống, eval/exec và truy cập tài nguyên ngoài tác vụ. AST là lớp bổ sung, không thay thế cô lập runtime. |
| Khi thực thi | Container Linux riêng, non-root, cap-drop/no-new-privileges, network off, root filesystem chỉ đọc và input mount chỉ đọc, vùng tạm/output có quota. Không cấp API key, SQLite, thư mục run khác hay Docker socket. Chỉ runner tin cậy điều khiển Docker. |
| Sau thực thi | Giới hạn stdout, sanitize traceback/secret, kiểm tra artifact và dữ liệu bằng chương trình. API/runner không deserialize joblib hoặc thực thi code/HTML do output cung cấp. |

Giới hạn khởi đầu: **1 CPU, 1 GB RAM không swap, 64 process, 60 giây/lần thực thi, stdout 10 KB, output tối đa 50 MB/job**. Một run có tối đa **20 lượt gọi tool tính cả retry**, **3 lần sửa lỗi sau lần thực thi đầu của một thao tác**, tổng thời gian xử lý **10 phút**, không tính thời gian chờ người dùng. Ngân sách được cộng dồn qua retry/resume. Dừng khi chạm giới hạn nào trước. Khi timeout/cancel, phải dừng container và giải phóng tài nguyên. Runner/runtime cưỡng chế giới hạn, không giao cho LLM tự tuân thủ. Image cài sẵn các thư viện và Chrome/Chromium cho Kaleido trước khi tắt mạng.

### 5.4. Tooling & Result Validation

Mỗi tool là một đơn vị gọi độc lập với tên, schema và capability riêng. Mỗi tool được triển khai trong một module thuộc tools/ và có thể dùng nhiều hàm xử lý bên trong để hoàn thành cùng một mục tiêu. Các trách nhiệm khác nhau được LangGraph điều phối thành nhiều tool call.

| Tool / tên gọi | Module | Trách nhiệm | Capability |
| --- | --- | --- | --- |
| DataProfiler / profile_data | data_profiler.py | Trả schema, missing, duplicate, phân phối và tỷ lệ lớp từ dataset/version được chỉ định. | read_data |
| SchemaRecommender / recommend_schema | schema_recommender.py | Đề xuất dtype/date/category, kèm bằng chứng và rủi ro. Không áp dụng chuyển kiểu. | read_data |
| StatisticalTester / test_statistics | statistical_tester.py | Thực hiện kiểm định hoặc tính tương quan theo method/cột được yêu cầu, rồi trả kết quả và giả định. | read_data |
| OutlierDetector / detect_outliers | outlier_detector.py | Phát hiện/đánh dấu bằng IQR, Z-score hoặc Isolation Forest. Không xóa dữ liệu. | read_data |
| Visualization / visualize_data | visualization.py | Tạo figure Plotly JSON và PNG/SVG theo chart_type/cột/nhóm, đồng thời ghi rõ sampling/aggregation. | create_artifact |
| DataCleaner / clean_data | data_cleaner.py | Áp dụng một operation làm sạch: xử lý missing, trùng lặp, chuyển kiểu hoặc xử lý outlier đã xác định, rồi trả candidate version và diff, bảo vệ target/ID. | transform_data — UN-02 |
| FeatureGenerator / engineer_features | feature_generator.py | Áp dụng một operation encoding/scaling/log/binning/tạo đặc trưng số hoặc ngày, rồi trả candidate, recipe và transformer khi có fit. | transform_data — UN-02 |
| DataSplitter / split_data | data_splitter.py | Chia train/test theo strategy, target, seed và ràng buộc nhóm/thời gian, rồi trả split refs/row IDs, không fit preprocessing. | transform_data — UN-02 |
| DataComparator / compare_versions | data_comparator.py | So sánh hai version/candidate: schema, shape, missing và phân phối. Không sửa dữ liệu. | read_data |
| PythonExecutor / execute_python | python_executor.py | Thực thi code cho tác vụ chưa có tool chuyên biệt trong sandbox. Không tự commit version hoặc cập nhật database. | Executor cấp theo mode của run |
| DataExporter / export_results | data_exporter.py | Đóng gói dữ liệu/kết quả đã được kiểm tra thành CSV, báo cáo, recipe và pipeline/transformer. Không tự làm sạch hay tạo đặc trưng. | create_artifact |

**Cách gọi:** các biến thể cùng trách nhiệm dùng tham số enum, ví dụ test_statistics(method="chi_square") hoặc clean_data(operation="fill_missing", columns=[...]). Một call có thể xử lý nhiều cột với cùng operation. Với chuẩn bị train, LangGraph điều phối split_data → clean_data → engineer_features → export_results. Các tham số preprocessing chỉ học trên train rồi áp dụng sang test. Registry đăng ký từng tool riêng, không dùng tên ghép hoặc tự chạy thêm tác vụ ngoài schema. read_data/create_artifact không cấp quyền commit biến đổi dataset. Quyền transform_data chỉ được cấp trong UN-02.

**Hợp đồng chung:** registry chỉ chứa tool đã đăng ký bằng mã nguồn, khai báo input/output Pydantic, capability, timeout và giới hạn output. Tool không giữ DataFrame/state mutable dùng chung. Mỗi lần gọi nhận execution context theo run. LLM không được tự đăng ký tool hoặc nâng capability. ToolResult có tool_call_id, operation_id, success/error, metrics, warnings, artifact_refs và candidate_version_ref.

**Validator:** kiểm tra output đọc được, schema/shape, row identity, target, ràng buộc nghiệp vụ, mức thay đổi và sự phù hợp với recipe. Tính lại các chỉ số cần đối chiếu bằng logic tin cậy, không chỉ dựa vào stdout hoặc LLM tự chấm. Lỗi kỹ thuật có thể sửa trong giới hạn. Thiếu thông tin nghiệp vụ chuyển waiting_input, vi phạm policy bị từ chối. Phân biệt output hợp lệ về xử lý với điều kiện sẵn sàng để train: dữ liệu hợp lệ nhưng còn hạn chế có thể bàn giao với readiness=needs_attention và cảnh báo.

**Quy tắc ML:** kiểm tra target có hai lớp hợp lệ, không tự điền nhãn thiếu. Chia tập trước khi chọn/fit preprocessing dựa trên dữ liệu. Fit chỉ trên train, transform test với cùng pipeline/schema. Giữ nguyên tập mẫu test, không xóa mẫu khó để tăng điểm. Đặc trưng phải có tại thời điểm dự đoán. Loại target khỏi feature inputs. Trong CV phải fit lại từng fold từ dữ liệu train chưa fit preprocessing toàn bộ.

### 5.5. Agentic Routing & Model Adapter

    Input → Resolve Context / Intent → Plan → Policy Check → Tool Executor
                 ↓                     ↑                        ↓
        Direct Answer / Ask Input      └── Next Tool / Repair ← Validator
                                                               ↓
                                                 Synthesis → Finalize

- **Resolve Context / Intent:** xác định dataset/version, nạp memory đúng phạm vi, thông tin còn thiếu và quyền theo yêu cầu. UN-01 chỉ được phân tích, tạo chart/report. UN-02 mới được commit biến đổi. Executor kiểm tra capability trước mọi tool call, kể cả PythonExecutor. Nhánh phân tích không thể tự nâng quyền ghi.
- **Plan / Execute / Validate:** chọn công cụ theo yêu cầu, không chạy pipeline cố định cho mọi câu hỏi. Kết quả hợp lệ có thể dẫn đến tool tiếp theo, tổng hợp hoặc commit. Lỗi có thể khắc phục dẫn đến Repair trong cùng ngân sách run.
- **Ask Input:** lưu câu hỏi và checkpoint, chuyển waiting_input rồi nhả worker. Bổ sung thông tin tiếp tục cùng run/thread. Phải kiểm tra lại version/revision trước khi thực thi. Đây là làm rõ đầu vào, không phải phê duyệt từng bước.
- **Synthesis / Finalize:** chuẩn bị giải thích từ metrics/artifact đã xác thực, phân biệt phát hiện, giả định và lợi ích dự kiến. Sau đó finalize kết quả/trạng thái, đồng thời commit phiên bản nếu UN-02. Chỉ báo hoàn tất sau khi transaction được ghi nhận. Mất kết nối hoặc lỗi gửi phản hồi sau commit không đổi run thành failed và không chạy lại biến đổi.
- **LLM adapter:** chọn Gemini hoặc OpenAI qua LLM_PROVIDER/LLM_MODEL. Mặc định Gemini, bổ sung gpt-6-luna qua Responses API. Chuẩn hóa message, tool call/result, structured output, streaming và token usage. Lưu provider/model/prompt version theo run. Key chỉ ở AI Service. Thay model cần chạy lại kiểm thử tương thích và benchmark.

### 5.6. Session Management, AgentState & Memory

**Ba phần memory:**

| Loại | Cách dùng |
| --- | --- |
| Ngắn hạn | Giữ như hiện tại: lịch sử gần đây, AgentState và checkpoint phục vụ hội thoại/tác vụ đang chạy. Resume dùng cùng thread_id. |
| Dài hạn | Bản tóm tắt cuốn chiếu được lưu trong SQLite theo dataset_id, dùng lại qua nhiều run và session của cùng dataset. Mỗi lần cập nhật gộp bản tóm tắt trước với 5 cặp hỏi–trả lời mới chưa được tóm tắt. |
| Theo phiên bản | Giữ metadata, recipe, kết quả tool và artifact gắn với version_id như hiện tại. Đây là căn cứ đối chiếu dữ liệu của từng phiên bản, không thay bằng lời tóm tắt. |

**Cách cập nhật memory dài hạn:**

```text
Tóm tắt mới = Tóm tắt(tóm tắt trước + 5 cặp hỏi–trả lời mới)

Lần 1: đối thoại 1–5 → tóm tắt S1
Lần 2: S1 + đối thoại 6–10 → tóm tắt S2
Lần 3: S2 + đối thoại 11–15 → tóm tắt S3
```

- Một đối thoại là một cặp câu hỏi của người dùng và phản hồi hoàn tất của agent. Các message gọi tool không được tính thành đối thoại riêng. Chỉ cập nhật sau khi cặp hỏi–trả lời đã lưu, kể cả phản hồi báo lỗi, nhưng phải giữ rõ kết quả thành công/thất bại. Run còn waiting_input hoặc tool call chưa có kết quả không bị cắt để tóm tắt.
- Mỗi dataset có thứ tự đối thoại do server cấp. Lưu mốc đã tóm tắt để chỉ lấy 5 cặp tiếp theo, không gộp lại các cặp đã có trong summary. Chưa đủ 5 thì giữ các cặp còn lại để dùng trực tiếp và gộp ở lần sau.
- Summary giữ mục tiêu, quyết định đã xác nhận, ràng buộc, câu hỏi còn mở và kết quả có bằng chứng. Giữ nguồn session/turn/version để đối chiếu. Không tự biến suy đoán hoặc tác vụ thất bại thành sự thật đã xác nhận.
- Bản tóm tắt mặc định tối đa 1.000 token, có thể cấu hình. Đầu vào vẫn phải kiểm tra ngân sách token, dùng số liệu/refs đã giới hạn thay vì toàn bộ CSV, log hay blob. Nếu 5 cặp quá dài, chia nhỏ phần tóm tắt nhưng chỉ cập nhật mốc khi đã xử lý đủ batch.
- Ghi summary, danh sách nguồn, mốc đối thoại và revision trong cùng transaction. Retry cùng batch không được gộp hai lần. Nếu model tóm tắt lỗi, giữ summary/mốc cũ và lịch sử gốc để thử lại, không đổi một run đã hoàn tất thành failed. Việc cập nhật memory không chạy lại biến đổi dữ liệu.

**Cách đọc memory:** trước mỗi run, lấy summary của dataset đang dùng, các cặp chưa được tóm tắt và lịch sử gần đây của session, loại trùng theo turn ID rồi giới hạn theo token. Phiên mới trên cùng dataset được nạp summary và các cặp còn lại, nên memory không mất khi đổi session hoặc restart. Dataset khác không dùng chung summary.

Thông tin phụ thuộc phiên bản trong summary phải có version_id và được lọc/đối chiếu khi đổi version hoặc rollback. Target, ý nghĩa nhãn, ID và ràng buộc đã xác nhận được đọc từ metadata có cấu trúc. Summary không được ghi đè metadata hoặc tự cấp quyền thực thi. Khi benchmark, memory được cô lập theo từng lần chạy và chỉ nhận thông tin train được phép dùng, không mang kết quả test hoặc kết quả của phương án khác sang lần đánh giá tiếp theo.

Nguồn tham khảo: [LangGraph về tóm tắt hội thoại](https://docs.langchain.com/oss/python/langgraph/add-memory#summarize-messages) và [phạm vi memory ngắn hạn/dài hạn](https://docs.langchain.com/oss/python/concepts/memory). Tóm tắt chỉ nằm trong một thread vẫn thuộc quản lý ngữ cảnh ngắn hạn. Thiết kế ở đây lưu riêng và nạp lại qua session để phục vụ memory dài hạn.

| Dữ liệu | Nơi lưu và nội dung |
| --- | --- |
| Session | SQLite: session_id, active_dataset_id, created_at, last_active. Lịch sử thông điệp có tham chiếu phiên bản liên quan. Phiên bản hiện hành được tra cứu từ Dataset. |
| Dataset | SQLite: dataset_id, original ref/hash, current_version_id, revision và schema metadata. Đây là nguồn chuẩn duy nhất cho con trỏ phiên bản hiện hành. |
| Run | SQLite: run_id, thread_id, input version/revision, mode, status, pending_input, operation IDs, retry/step counters, provider/model, usage và kết quả/lỗi. |
| AgentState | LangGraph checkpoint: messages đã quản lý độ dài, session/run/dataset refs, summary ref/revision, plan/pending tool, capability, counters và refs tới metrics/artifact. Không chứa DataFrame, toàn bộ CSV, secret hoặc blob ảnh. |
| MemorySummary | SQLite: dataset_id, nội dung tóm tắt, source_turn_ids kèm session/version refs, last_summarized_seq, revision và updated_at. Lịch sử gốc được giữ để kiểm tra hoặc tạo lại summary. Memory benchmark thêm evaluation_run_id để tách từng lần đánh giá. |
| Nội dung dữ liệu | Filesystem: original, versions, staging và artifacts. SQLite giữ quan hệ, schema/hash và vị trí do server quản lý. |

Vòng đời run: **queued → running → succeeded/failed/cancelled**, có nhánh **running → waiting_input → queued** khi cần bổ sung. Run queued/waiting_input cũng có thể bị hủy trực tiếp. Run đã finalize giữ nguyên trạng thái, cancel trả trạng thái hiện có. Resume dùng cùng thread_id và một run chỉ có một worker giữ quyền thực thi. Session chọn dataset đang làm việc. Trường input_version của run được cố định khi tạo, context và cache phải được kiểm tra lại khi đổi dataset hoặc rollback.

Startup kiểm tra run dở, container còn chạy, operation đã commit và checkpoint trước khi tiếp tục hoặc đánh dấu lỗi. Không chạy lại mù tác vụ ghi. Giới hạn context theo token và giữ refs tới dữ liệu/bằng chứng khi tóm tắt. Chỉ tự dọn staging của tác vụ đã kết thúc. Xóa session/dataset cần yêu cầu rõ và phải hủy hoặc kết thúc run liên quan trước, không tự xóa dữ liệu đã commit sau 24 giờ. Xóa session thì tạo lại summary từ các nguồn còn được giữ, không tiếp tục dùng nội dung đã yêu cầu xóa. Xóa dataset thì xóa summary tương ứng.

### 5.7. Output Formatter & Visualization Contract

| Schema | Nội dung tối thiểu |
| --- | --- |
| RunResponse | session_id, run_id, status, input/output_version_id, readiness (ready/needs_attention/not_applicable), result: text, tables, charts, artifacts, warnings, suggested_next_steps. Trường error có code/message/retryable khi lỗi. |
| TableData | columns, rows preview hữu hạn hoặc artifact_ref, tổng số dòng và thông tin sampling/pagination. |
| ChartData | chart_id, dataset_version_id, figure_json_ref, title, summary, columns/group, sampling/aggregation và image_artifact_ids. |
| Artifact | artifact_id, loại, filename, MIME, bytes, hash, version/run refs và URL download qua Node.js. Không lộ đường dẫn host. |

React hiển thị markdown đã sanitize, bảng và figure JSON qua react-plotly.js. Hỗ trợ hover, zoom và bật/tắt nhóm. Figure lớn tải theo artifact ID, không nhét vào token stream hoặc stdout. Biểu đồ trước/sau phải ghi rõ version và dùng cách so sánh phù hợp. Lưu PNG/SVG cùng báo cáo. Preview ảnh dùng PNG, SVG tải dạng attachment với MIME cố định và nosniff. Không render HTML/JavaScript tùy ý từ LLM. Code đã thực thi được xem như nội dung để review.

### 5.8. API Design, Streaming & Error Handling

Node.js công bố **/api/v1**, FastAPI cung cấp **/internal/v1** với cùng resource contract cho các endpoint được chuyển tiếp. Pydantic/OpenAPI là nguồn schema. Node.js kiểm tra request bằng JSON Schema, frontend/backend dùng types sinh trong packages/contracts. Request ID xuyên suốt hai dịch vụ. Idempotency key được giữ nguyên cho thao tác ghi.

| API resource | Thao tác |
| --- | --- |
| /sessions, /sessions/{id} | POST tạo, GET xem và DELETE xóa có kiểm tra run liên quan. |
| /datasets, /datasets/{id} | POST stream CSV kèm session/ngữ cảnh, trả dataset_id và run_id nhập dữ liệu, GET metadata/schema/preview sau kiểm tra. |
| /sessions/{id}/messages | POST yêu cầu phân tích/chuẩn bị dữ liệu hoặc câu hỏi tiếp theo, rồi trả run_id. |
| /runs/{id}, /runs/{id}/events | GET trạng thái/kết quả, GET SSE và tiếp tục từ event ID. |
| /runs/{id}/input, /runs/{id}/cancel | POST bổ sung khi waiting_input, POST yêu cầu hủy, có hiệu lực idempotent. |
| /datasets/{id}/versions, /datasets/{id}/restore | GET lịch sử, POST khôi phục với version_id và expected_revision. |
| /artifacts/{id} | GET nội dung/stream download sau khi kiểm tra quan hệ session/run và ID hợp lệ. |

- Tác vụ dài trả **202 Accepted**, không giữ HTTP request chờ toàn bộ pipeline. Upload đang nhập dữ liệu chưa được đánh dấu dataset sẵn sàng.
- SSE gồm status, text_delta, tool_result, chart_ready, artifact_ready, input_required, error và done. Mỗi event có event_id, run_id, type và payload có schema. Lưu thứ tự event để hỗ trợ Last-Event-ID. Event done mang trạng thái cuối, không đồng nghĩa mọi run đều thành công.
- Node.js relay upload/download/SSE có backpressure, không buffer toàn bộ và không làm thay đổi định dạng event. Mất kết nối/reconnect không tạo lại job và không tự hủy job. Hủy qua endpoint riêng.
- Lỗi trả code/message/retryable và chi tiết đã sanitize. Phân biệt file/ngữ cảnh không hợp lệ, conflict phiên bản, policy, provider, timeout và lỗi tool. Không tự sửa nội dung nghiệp vụ để vượt lỗi. Retry provider có backoff trong deadline. Retry code theo giới hạn mục 5.3.
- MVC chỉ xử lý HTTP và điều phối: controller → service → AI client. Tính toán dữ liệu, graph và commit thuộc AI Service/worker. Không chạy Pandas hoặc agent trong Node.js hay HTTP router FastAPI.

### 5.9. DS Evaluation & Future Extensions

**Đánh giá DS:** experiments tái sử dụng processing/recipe, giữ cùng split/seed/cấu hình khi so baseline tối thiểu, notebook tham chiếu và agent. Agent chỉ dùng phần train để chọn preprocessing. Fit lại trong từng fold, giữ test cuối độc lập. Mã/transformer do agent tạo cũng được thực thi/nạp trong sandbox khi đánh giá. Lưu metrics, chất lượng bàn giao, thời gian/công sức và cả trường hợp suy giảm theo overview. Việc huấn luyện ở đây phục vụ benchmark, không đưa thành chức năng training của ứng dụng.

**HITL tương lai:** có thể thêm bước phê duyệt trước thao tác ghi bằng interrupt/resume. Quyết định phải gắn với plan/recipe hash, dataset/version/revision và người dùng. Sửa kế hoạch hoặc đổi dữ liệu làm mất hiệu lực quyết định cũ. Phiên bản đầu tiên không có bước xác nhận này.

**Knowledge Base/RAG và XAI:** chỉ bổ sung khi có yêu cầu và cách đo giá trị. Pattern xử lý hiện được quản lý bằng code/config/recipe có kiểm thử. Không tự coi tác vụ chạy thành công là tri thức đúng. SHAP cần hợp đồng model/hàm dự đoán riêng, chưa thuộc phạm vi hiện tại.

