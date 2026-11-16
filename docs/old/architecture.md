# Project System Architecture: Data Analysis AI Agent

## 1. Project Overview
* **Tên dự án:** Automated Data Analysis & Explainable AI Agent
* **Mục tiêu:** Xây dựng một trợ lý AI có khả năng tự động hóa quy trình làm việc của một Data Scientist, từ việc khám phá dữ liệu (Data Profiling), làm sạch (Cleaning), kỹ thuật đặc trưng (Feature Engineering) đến việc cung cấp đầu ra là tập dữ liệu tối ưu nhất (Clean Data) cho AI Engineer tiến hành huấn luyện mô hình, đồng thời hỗ trợ phân tích và giải thích dữ liệu một cách trực quan, dễ hiểu bằng hình ảnh, bảng biểu và ngôn ngữ tự nhiên.
* **Phạm vi dự án:** Trọng tâm vào Agentic Workflow & Tool Calling. **KHÔNG** làm nhiệm vụ huấn luyện mô hình (Model Training).
* **Đối tượng sử dụng:** Data Analyst, AI Engineer, sinh viên, người dùng không chuyên về code.
* **Triết lý thiết kế:** Demand-driven — Agent chỉ thực hiện đúng những gì người dùng yêu cầu, không tự ý chạy pipeline cố định.

## 2. Core Architecture Concept
Hệ thống áp dụng kiến trúc **Monorepo**, phân tách hoàn toàn giữa Client (Giao diện) và Server (Lõi AI). Lõi AI tuân theo chuẩn **Agentic Workflow** sử dụng mô hình ReAct (Reason + Act).

### 2.1. Tech Stack
* **Frontend (UI):** Streamlit (Tối ưu tốc độ phát triển giao diện, stream text mượt mà). Có thể nâng cấp lên Chainlit/Gradio nếu cần UI phức tạp hơn.
* **Backend (API Server):** FastAPI (Xử lý bất đồng bộ - async HTTP requests).
* **AI Orchestration:** LangChain / LangGraph (Quản lý luồng Agent và Tools).
* **Data Science Engine (Tools):** Pandas, Scikit-learn, SHAP (dùng cho Explainable AI).
* **Visualization:** Matplotlib, Seaborn, Plotly (biểu đồ interactive trên Streamlit).
* **Model Routing:** Factory Pattern hỗ trợ cấu hình qua `.env`:
    * `local`: Ollama (Llama 3 / Mistral) để test offline.
    * `production`: Gemini API / Groq API.
* **Deployment:** Khởi chạy bằng Docker-compose. Triển khai backend/frontend lên Render.

## 3. Directory Structure
Dự án tuân theo cấu trúc module hóa nghiêm ngặt:
```text
ai-agent-project/
│
├── .env
├── .env.example                  # Mẫu biến môi trường (LLM_PROVIDER, API_KEY)
├── .gitignore                    # Bỏ qua node_modules, .env, __pycache__, temp_data/
├── docker-compose.yml            # File cấu hình chạy đồng thời Streamlit và FastAPI
├── README.md                     # Tài liệu mô tả dự án và hướng dẫn chạy
│
├── frontend/                     # FRONTEND (Streamlit)
│   ├── app.py                    # File chính chứa giao diện chat và upload file
│   ├── components/               # Các component UI tái sử dụng
│   │   ├── chat_message.py       # Render tin nhắn (text + charts + tables)
│   │   ├── file_uploader.py      # Upload và preview file CSV/Excel
│   │   └── sidebar.py            # Sidebar hiển thị session info, data versions
│   ├── utils.py                  # Các hàm phụ trợ gọi request sang FastAPI
│   └── requirements.txt          # Thư viện cho Frontend (streamlit, requests, pandas, plotly)
│
├── backend/                      # BACKEND (FastAPI & AI Core)
│   ├── main.py                   # Điểm khởi chạy của FastAPI server
│   ├── requirements.txt          # Thư viện Backend (fastapi, langchain, langgraph, pandas...)
│   │
│   ├── api/                      # Lớp giao tiếp HTTP
│   │   ├── __init__.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py           # Endpoint xử lý tin nhắn và stream kết quả
│   │   │   ├── upload.py         # Endpoint nhận file CSV và lưu vào session folder
│   │   │   └── session.py        # Endpoint quản lý session (create, get, delete)
│   │   └── dependencies.py       # Khởi tạo model, authentication (nếu có)
│   │
│   ├── core/                     # Cấu hình lõi của hệ thống
│   │   ├── __init__.py
│   │   ├── config.py             # Load biến môi trường từ .env
│   │   ├── exceptions.py         # Định nghĩa các lỗi (File quá lớn, Code lỗi...)
│   │   └── logger.py             # Cấu hình log để debug
│   │
│   ├── agents/                   # Định nghĩa các Agent chuyên biệt
│   │   ├── __init__.py
│   │   ├── base_agent.py         # Class gốc định nghĩa các thuộc tính chung
│   │   └── data_prep_agent.py    # System Prompt và Persona cho Data Prep Agent
│   │
│   ├── orchestration/            # Quản lý luồng (LangGraph)
│   │   ├── __init__.py
│   │   ├── graph.py              # Xây dựng StateGraph (Nodes & Edges)
│   │   ├── nodes.py              # Định nghĩa các Node: Router, Reasoning, HITL, Validator...
│   │   └── state.py              # Định nghĩa AgentState (Working Memory)
│   │
│   ├── tools/                    # Hộp công cụ thực thi
│   │   ├── __init__.py
│   │   ├── base_tool.py          # Class gốc cho các tool
│   │   ├── tool_registry.py      # Tool Registry (decorator pattern) quản lý các tool
│   │   └── implementations/
│   │       ├── __init__.py
│   │       ├── data_profiler.py  # Tool đọc schema, info(), missing values, unique counts
│   │       ├── python_repl.py    # Sandbox chạy code Pandas (có AST validation)
│   │       ├── visualization.py  # Tool tạo biểu đồ (matplotlib/seaborn/plotly)
│   │       ├── feature_gen.py    # Tool tự động tạo đặc trưng mới
│   │       ├── data_comparator.py # Tool so sánh 2 version dữ liệu
│   │       ├── statistical_tester.py # Tool kiểm định thống kê
│   │       ├── outlier_detector.py   # Tool phát hiện outlier (IQR, Z-score, IF)
│   │       ├── xai_explorer.py   # Tool tính toán SHAP values
│   │       ├── data_exporter.py  # Tool xuất file CSV/Excel/Parquet
│   │       └── schema_recommender.py # Tool gợi ý dtype tối ưu
│   │
│   ├── sandbox/                  # Bảo mật cho Python REPL
│   │   ├── __init__.py
│   │   ├── code_validator.py     # AST parsing + whitelist/blacklist imports
│   │   ├── restricted_executor.py # Thực thi code trong môi trường giới hạn
│   │   └── output_sanitizer.py   # Lọc và giới hạn output
│   │
│   ├── models/                   # Lớp trừu tượng hóa LLM
│   │   ├── __init__.py
│   │   ├── llm_factory.py        # Factory Pattern: Đọc .env để gọi Ollama hoặc Gemini
│   │   ├── parsers.py            # Chuyển đổi output của LLM thành JSON an toàn
│   │   ├── model_routers.py      # Model routers để định tuyến request
│   │   └── callbacks.py          # Custom callbacks để stream output
│   │
│   ├── session/                  # Quản lý phiên làm việc
│   │   ├── __init__.py
│   │   ├── session_manager.py    # SessionManager: tạo, lấy, xóa, dọn dẹp sessions
│   │   └── session_context.py    # SessionContext: state của mỗi phiên
│   │
│   ├── memory/                   # Quản lý ngữ cảnh
│   │   ├── __init__.py
│   │   └── history_manager.py    # Quản lý Short-term memory (Message History)
│   │
│   ├── knowledge/                # Pipeline RAG (ChromaDB / FAISS)
│   │   ├── __init__.py
│   │   ├── vector_store.py       # Khởi tạo và quản lý vector store
│   │   └── domain_patterns.py    # Lưu trữ các pattern data cleaning đã học
│   │
│   ├── formatters/               # Chuẩn hóa đầu ra
│   │   ├── __init__.py
│   │   └── output_formatter.py   # Format response: text + charts + tables + suggestions
│   │
│   ├── utils/                    # Các hàm hỗ trợ dùng chung
│   │   ├── __init__.py
│   │   ├── helpers.py            # Các hàm hỗ trợ (nếu cần)
│   │   ├── validators.py         # Các hàm validation (nếu cần)
│   │   └── file_handler.py       # Hàm tạo UUID, lưu file, xóa file tạm
│   │
│   └── temp_data/                # Thư mục gốc lưu trữ file theo session
│       └── .gitkeep              # Giữ thư mục khi push GitHub (bỏ qua file data)
│
├── tests/                        # Test cho backend và frontend
│   ├── test_api/                 # Test cho API endpoints
│   ├── test_agents/              # Test cho agents
│   ├── test_tools/               # Test tools
│   └── test_sandbox/             # Test sandbox security
│
└── docs/                         # Tài liệu
    ├── architecture.md           # Sơ đồ luồng đi của hệ thống
    ├── development_guide.md      # Hướng dẫn phát triển
    └── user_guide.md             # Hướng dẫn sử dụng
```

## 4. Component Details & Rules

### 4.1. Data Flow & File Handling
* **Tuyệt đối KHÔNG đưa toàn bộ file CSV vào Prompt/Context Window.**
* Quản lý file upload: Các file CSV người dùng tải lên được lưu vào thư mục riêng của session (`temp_data/{session_id}/`) với UUID riêng biệt, tránh xung đột giữa các phiên làm việc.
* Agent State (Working Memory) chỉ lưu trữ Đường dẫn file (File Path) của tệp CSV đó.
* LLM chỉ nhận được Meta-data (Tên cột, kiểu dữ liệu, 5 dòng đầu tiên).
* Agent sử dụng tool `Python_REPL` để viết và thực thi code Pandas trong Sandbox. Kết quả đầu ra (stdout) hoặc traceback lỗi sẽ được gửi ngược lại cho LLM để đánh giá và sửa sai (Self-Correction, tối đa 3 lần retry).

### 4.2. Data Versioning (Quản lý phiên bản dữ liệu)
Mỗi lần Agent thực hiện thao tác biến đổi dữ liệu, hệ thống tạo một version mới thay vì ghi đè file gốc:
```text
temp_data/{session_id}/
├── original.csv          # File gốc — KHÔNG BAO GIỜ bị sửa
├── v1_cleaned.csv        # Sau bước cleaning
├── v2_featured.csv       # Sau bước feature engineering
└── manifest.json         # Metadata: version history, operations log
```

Cấu trúc `manifest.json`:
```json
{
  "session_id": "abc-123",
  "original_filename": "sales_data.csv",
  "versions": [
    {
      "version": 0,
      "filename": "original.csv",
      "created_at": "2026-07-12T10:00:00Z",
      "operation": "upload",
      "description": "File gốc được tải lên"
    },
    {
      "version": 1,
      "filename": "v1_cleaned.csv",
      "created_at": "2026-07-12T10:05:00Z",
      "operation": "drop_missing",
      "description": "Xóa 45 dòng có missing values ở cột price, quantity"
    }
  ],
  "current_version": 1
}
```
Người dùng có thể nói: *"Quay lại phiên bản trước khi xóa outlier"* và Agent sẽ rollback bằng cách chuyển `current_version`.

### 4.3. Sandbox Security (Bảo mật cho Python REPL)
`Python_REPL` là tool có rủi ro bảo mật cao nhất (Code Injection). Áp dụng **3 tầng bảo vệ**:

**Tầng 1 — Code Validation (Pre-execution):**
* Whitelist imports: chỉ cho phép `pandas`, `numpy`, `sklearn`, `matplotlib`, `seaborn`, `scipy`, `plotly`.
* Blacklist: cấm `os.system`, `subprocess`, `open()` (ngoài pandas), `eval`, `exec`, `__import__`, `shutil`, `pathlib`, `socket`, `requests`.
* AST Parsing: phân tích cú pháp Python trước khi chạy để phát hiện pattern nguy hiểm.

**Tầng 2 — Restricted Execution Environment:**
* Giới hạn memory: max 512MB per execution.
* Giới hạn CPU time: max 30 giây.
* Chỉ cho phép đọc/ghi file trong thư mục `temp_data/{session_id}/`.
* Pre-inject `pandas` và `numpy` vào namespace, không cho import thêm ngoài whitelist.

**Tầng 3 — Output Sanitization (Post-execution):**
* Giới hạn kích thước stdout: max 10KB (truncate nếu vượt quá).
* Strip thông tin nhạy cảm từ traceback (đường dẫn server, biến môi trường).
* Validate output format trước khi trả về LLM.

### 4.4. Tooling (Bộ công cụ)
Các công cụ (Tools) được LLM gọi phải tự đọc file vật lý thông qua File Path lưu trong State. Bộ công cụ bao gồm:

| # | Tool | Mô tả | Priority |
|---|------|--------|----------|
| 1 | `DataProfiler` | Sinh báo cáo: schema, info(), describe(), missing values, unique counts, data types | 🔴 Core |
| 2 | `PythonREPL` | Sandbox chạy code Pandas với 3 tầng bảo vệ | 🔴 Core |
| 3 | `Visualization` | Tạo biểu đồ: histogram, boxplot, scatter, heatmap, bar, line, pair_plot, violin, missing_value_matrix | 🔴 Core |
| 4 | `FeatureGenerator` | Encoding, scaling, log transform, tạo cột mới, binning | 🔴 Core |
| 5 | `DataComparator` | So sánh 2 version dữ liệu: thay đổi dòng/cột, distribution shift, schema changes | 🟡 Important |
| 6 | `StatisticalTester` | Kiểm định thống kê: normality (Shapiro-Wilk), correlation (Pearson/Spearman), chi-square, KS test | 🟡 Important |
| 7 | `OutlierDetector` | Phát hiện outlier: IQR, Z-score, Isolation Forest | 🟡 Important |
| 8 | `XAIExplorer` | Tính toán và visualize SHAP values, feature importance | 🟢 Nice-to-have |
| 9 | `DataExporter` | Xuất file cleaned CSV/Excel/Parquet cho người dùng download | 🟢 Nice-to-have |
| 10 | `SchemaRecommender` | Gợi ý dtype tối ưu, phát hiện cột date/categorical bị lưu sai type | 🟢 Nice-to-have |

**Tool Registry Pattern:**
```python
class ToolRegistry:
    _tools: dict[str, BaseTool] = {}

    @classmethod
    def register(cls, name: str):
        def wrapper(tool_cls):
            cls._tools[name] = tool_cls()
            return tool_cls
        return wrapper

    @classmethod
    def get_tools(cls) -> list[BaseTool]:
        return list(cls._tools.values())

# Sử dụng:
@ToolRegistry.register("data_profiler")
class DataProfiler(BaseTool):
    ...
```

### 4.5. Agentic Routing Logic (LangGraph)
* LLM phải tự suy luận (Reasoning) dựa trên yêu cầu của người dùng.
* Nếu người dùng chỉ hỏi thông tin (VD: "Dữ liệu có sạch không?"), LLM gọi `DataProfiler` hoặc trả lời trực tiếp từ lịch sử, **KHÔNG tự ý gọi tool làm sạch**.
* Sử dụng Conditional Edges trong LangGraph để định tuyến theo multi-node flow.

**LangGraph Flow (Multi-node Architecture):**
```
User Input → Router Node → [Direct Answer | Reasoning | Action Planning]

- Direct Answer Node → Output Formatter → User
- Reasoning Node → Tool Executor → Result Validator → Synthesis Node → Output Formatter → User
- Action Planning Node → [Safe: Tool Executor | Destructive: HITL Confirmation] → ...
- Result Validator → [Error] → Self-Correction Node (max 3 retries) → Tool Executor
```

Các Node chính:
1. **Router Node:** Phân loại intent — hỏi thông tin, cần phân tích, hay cần hành động.
2. **Reasoning Node:** LLM suy luận và chọn tool phù hợp.
3. **Action Planning Node:** Lập kế hoạch cho các thao tác phức tạp.
4. **HITL Confirmation Node:** Hỏi xác nhận người dùng trước thao tác destructive.
5. **Tool Executor Node:** Gọi tool và thu kết quả.
6. **Result Validator Node:** Kiểm tra kết quả tool (success/error).
7. **Self-Correction Node:** Nhận traceback, sửa code và retry (max 3 lần).
8. **Synthesis Node:** Tổng hợp kết quả thành ngôn ngữ tự nhiên.
9. **Output Formatter Node:** Chuẩn hóa đầu ra (text + charts + tables + suggestions).

### 4.6. Human-in-the-Loop (HITL)
Trước khi thực hiện các thao tác có tác động lớn đến dữ liệu, Agent phải hỏi xác nhận:

**Danh sách thao tác cần xác nhận:**
* Xóa cột (`drop_columns`)
* Xóa dòng (`drop_rows`)
* Điền missing values (`fill_missing`)
* Xóa outliers (`remove_outliers`)
* Encoding features (`encode_features`)
* Bất kỳ thao tác nào thay đổi shape/schema của dữ liệu

**Ví dụ flow:**
```
User: "Xóa các cột có hơn 50% missing values"
Agent: "Tôi tìm thấy 3 cột cần xóa: [col_A (72%), col_B (65%), col_C (58%)].
        Bạn có muốn tiếp tục không? Bạn cũng có thể chỉ định giữ lại cột nào."
User: "Đồng ý, nhưng giữ lại col_B"
Agent: → Thực hiện xóa col_A, col_C → Tạo version mới
```

Triển khai bằng LangGraph **Interrupt/Resume** pattern:
```python
def should_confirm(state: AgentState) -> str:
    destructive_actions = [
        "drop_columns", "drop_rows", "fill_missing",
        "remove_outliers", "encode_features"
    ]
    if state["pending_action"] in destructive_actions:
        return "ask_confirmation"
    return "execute"
```

### 4.7. Session Management (Quản lý phiên)
Backend duy trì `SessionManager` để quản lý đa người dùng đồng thời.

**SessionContext — State của mỗi phiên:**
```python
@dataclass
class SessionContext:
    session_id: str
    file_path: Optional[str]          # Path đến file CSV đang làm việc
    file_metadata: Optional[dict]     # Schema, dtypes, shape (cached)
    message_history: list             # Chat history
    data_versions: list[dict]         # Version history (từ manifest.json)
    current_version: int              # Version đang active
    created_at: datetime
    last_active: datetime
```

**SessionManager:**
* Lưu trữ in-memory (dict) cho development, Redis cho production.
* Auto-cleanup: xóa session + file tạm sau 24h không hoạt động.
* API endpoints: `POST /session` (tạo), `GET /session/{id}` (lấy), `DELETE /session/{id}` (xóa).

### 4.8. AgentState Schema (LangGraph)
```python
from typing import TypedDict, Annotated, Optional
from langgraph.graph import add_messages

class AgentState(TypedDict):
    # === Conversation ===
    messages: Annotated[list, add_messages]

    # === Data Context ===
    session_id: str
    current_file_path: Optional[str]
    data_versions: list[dict]
    file_metadata: Optional[dict]

    # === Execution Context ===
    pending_action: Optional[str]
    pending_action_params: Optional[dict]
    retry_count: int
    max_retries: int                      # Default: 3

    # === Output ===
    charts: list[str]                     # Paths to generated charts
    tables: list[dict]                    # Table data for frontend
    suggested_next_steps: list[str]       # Gợi ý bước tiếp theo
```

### 4.9. Output Formatter (Chuẩn hóa đầu ra)
Mọi response từ Agent đều đi qua `OutputFormatter` để chuẩn hóa:

```python
class FormattedResponse(BaseModel):
    text: str                             # Giải thích bằng ngôn ngữ tự nhiên
    charts: list[ChartData]               # Biểu đồ (base64 hoặc file path)
    tables: list[TableData]               # Bảng dữ liệu (JSON)
    code_blocks: list[str]                # Code đã thực thi (để user review)
    data_version: Optional[int]           # Version dữ liệu hiện tại
    suggested_next_steps: list[str]       # Gợi ý bước tiếp theo
```

Frontend nhận `FormattedResponse` và render tương ứng: text → markdown, charts → `st.plotly_chart()` hoặc `st.image()`, tables → `st.dataframe()`.

### 4.10. API Design (FastAPI)
* Sử dụng `async/await` cho các endpoint.
* `StreamingResponse` (Server-Sent Events) để Streamlit hiển thị text mượt mà.
* Error Handling: Code Python do LLM sinh ra chạy trong Sandbox phải được bọc `try-except`. Traceback được sanitize rồi gửi về Context Window để Agent tự sửa sai.
* Tách biệt logic (Decoupling): Code LangGraph/LangChain nằm gọn trong `agents/`, `orchestration/`, `tools/`, không viết trộn logic AI vào file router.

### 4.11. Knowledge Base (RAG) — Tùy chọn mở rộng
* **Vector Store:** ChromaDB hoặc FAISS cho embedding.
* **Domain Patterns:** Lưu trữ các pattern data cleaning đã thành công. VD: *"Cột có dạng `dd/mm/yyyy` → parse bằng `pd.to_datetime(format='%d/%m/%Y')`"*.
* **Best Practices:** Embed tài liệu về data cleaning, feature engineering để Agent tham khảo khi cần.
* Sử dụng LangChain `RetrievalQA` chain để truy vấn knowledge base.

## 5. Development Workflow (Quy tắc khi generate code)
Khi hỗ trợ viết code cho dự án này, AI Assistant cần tuân thủ:
1. **No Monolith:** Không gộp logic của LangChain vào file router của FastAPI. Router chỉ nhận request và gọi hàm từ thư mục `agents/`.
2. **Robust Error Handling:** Mọi tác vụ chạy code Python sinh ra từ LLM phải đi qua Sandbox (AST validation → Restricted execution → Output sanitization) và giới hạn retry 3 lần.
3. **Type Hinting:** Sử dụng Pydantic cho mọi Data Models trả về từ API và khai báo Type Hints rõ ràng cho các hàm Python.
4. **Data Safety:** Không bao giờ ghi đè file gốc. Mọi biến đổi tạo version mới trong manifest.
5. **HITL First:** Mọi thao tác destructive phải qua xác nhận người dùng trước khi thực thi.

## 6. Development Phases

### Phase 1 — Foundation (Tuần 1-2)
- [ ] Project setup, config, .env
- [ ] LLM Factory + Model Routing (Ollama/Gemini)
- [ ] Basic LangGraph flow (ReAct loop)
- [ ] DataProfiler tool
- [ ] FastAPI endpoints + SSE streaming
- [ ] Streamlit Chat UI cơ bản

### Phase 2 — Core Tools (Tuần 3-4)
- [ ] PythonREPL + Sandbox Security (3 tầng)
- [ ] Visualization tool (matplotlib/seaborn/plotly)
- [ ] Session Management (backend)
- [ ] Data Versioning + manifest.json

### Phase 3 — Advanced Features (Tuần 5-6)
- [ ] FeatureGenerator tool
- [ ] HITL Confirmation flow (LangGraph Interrupt)
- [ ] DataComparator tool
- [ ] StatisticalTester tool
- [ ] OutlierDetector tool

### Phase 4 — Polish & Deploy (Tuần 7-8)
- [ ] Output Formatter (chuẩn hóa response)
- [ ] XAI Explorer (SHAP)
- [ ] Knowledge Base (ChromaDB + domain patterns)
- [ ] Docker-compose + deployment lên Render
- [ ] Documentation + User Guide