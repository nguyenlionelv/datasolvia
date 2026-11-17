# Kế hoạch triển khai — AI Agent & Data Science

**Phiên bản:** 1.1 — **Ngày cập nhật:** 17/11/2026.
**Cơ sở:** [Project Overview](</D:/Users/BuiTrongNguyen/CodexProject/Data Analysis AI Agent/docs/project-overview.md>) và [System Design v1.8](</D:/Users/BuiTrongNguyen/CodexProject/Data Analysis AI Agent/docs/system-design.md>).

**Bàn giao:** đầu ra, cách gọi hàm và điều kiện nghiệm thu áp dụng theo [Quy ước bàn giao giữa hai thành viên](handoff-contract.md).

Kế hoạch chia thành hai phần: **Thành viên 1 phụ trách toàn bộ phần ngoài DS. Thành viên 2 phụ trách DS**. Tiến độ đi theo các mốc có kết quả chạy được. Lịch tuần được bổ sung khi xác định thời gian làm thực tế. Các task triển khai dưới đây chưa được đánh dấu hoàn thành.

## 1. Ranh giới công việc

| Công việc | Thành viên 1 — ngoài DS | Thành viên 2 — DS |
| --- | --- | --- |
| Giao diện và backend | React/Vite, Node.js MVC, FastAPI, API/SSE và kiểu dữ liệu dùng chung | Cung cấp ví dụ dữ liệu/kết quả để xây giao diện và kiểm tra API |
| Agent và tool | LangGraph, prompt, model Gemini/GPT-6 Luna, đăng ký tool, tham số, quyền gọi và xử lý lỗi | Viết hàm tính toán để tool gọi. Mô tả ý nghĩa tham số và điều kiện áp dụng |
| Xử lý dữ liệu | Gọi hàm trong sandbox, quản lý file/phiên bản và lưu kết quả | Profiling, schema, kiểm định, outlier, cleaning, chia tập và feature engineering |
| Visualization | Hiển thị trên React, tải/lưu biểu đồ, đóng gói Kaleido/Chrome | Tính số liệu, chọn cách vẽ và tạo figure Plotly kèm diễn giải |
| Kiểm tra và bàn giao | Kiểm tra định dạng, quyền, file, timeout, rollback và xuất/download báo cáo, pipeline | Quy tắc đúng/sai về dữ liệu, chống leakage, tham số đã fit và nội dung giải thích |
| Kiểm chứng | Kiểm thử API/agent/toàn bộ ứng dụng, log thời gian/token, hướng dẫn chạy và demo | Dataset, baseline, benchmark mô hình, phân tích kết quả và báo cáo DS |

**Phần code DS chủ yếu nằm trong processing/, experiments/ và các test DS.** Thành viên 1 phụ trách tools/, agent/, api/, execution/, persistence/, frontend/, backend/, scripts/, contracts và hạ tầng chạy. Hai thành viên review chéo tại các điểm bàn giao. Trách nhiệm chính không thay đổi.

## 2. Thành viên 1 — toàn bộ phần ngoài DS

| Task | Công việc | Khi nào coi là xong? | Cần trước |
| --- | --- | --- | --- |
| SYS-01 | Chốt cách gọi hàm DS và mẫu kết quả cho tool, bảng, biểu đồ, lỗi. Xác định API cơ bản | Có ví dụ đầu vào/đầu ra. Phân biệt phân tích chỉ đọc và xử lý dữ liệu. Quy định sinh kiểu TypeScript từ Pydantic/OpenAPI | Làm đầu tiên, phối hợp DS-01 |
| SYS-02 | Dựng monorepo, React/Vite, Node.js MVC, FastAPI, môi trường Python/Node và Docker Compose | Ba phần khởi động được. React gọi Node.js rồi đến FastAPI. Có cấu hình mẫu và kiểm tra kết nối | SYS-01 |
| SYS-03 | Upload CSV, SQLite, session, dataset, file gốc và phiên bản ban đầu | Giới hạn 10 MB/50.000 dòng/100 cột được kiểm tra. File sai bị từ chối. File gốc giữ nguyên. Metadata còn sau restart | SYS-02 và dữ liệu mẫu từ DS-01 |
| SYS-04 | Worker, hàng đợi một tác vụ tại một thời điểm, trạng thái, SSE, hủy và trả lời thông tin bổ sung | API trả run_id ngay. Giao diện theo dõi được. Chờ người dùng không chiếm worker. Reconnect không tạo job trùng | SYS-03 |
| SYS-05 | Sandbox, PythonExecutor, giới hạn tài nguyên và xuất ảnh trong container | Code sinh không chạy ở API/worker. Kiểm tra chặn mạng/đọc ngoài phạm vi, timeout, hủy, giới hạn output. Plotly xuất PNG/SVG khi tắt mạng | SYS-02 |
| SYS-06 | Viết base_tool, registry và từng lớp tool riêng. Nối tới hàm DS | Đăng ký riêng đủ 11 tool trong system-design. Kiểm tra tham số/quyền, trả lỗi thống nhất. Không dùng chung DataFrame mutable | SYS-01, SYS-05 và kết quả bàn giao lần lượt từ DS-03 đến DS-06 |
| SYS-07 | Adapter Gemini/GPT-6 Luna và cấu hình model | Cả hai gọi tool, trả dữ liệu có cấu trúc và stream đúng. Key chỉ ở AI Service. Ghi model/token theo run | SYS-01, SYS-02 |
| SYS-08 | Agent cho UN-01: hiểu câu hỏi, gọi tool đọc, phân tích, biểu đồ, hỏi bổ sung và quản lý memory | Câu hỏi thống kê/biểu đồ cho kết quả đúng. Câu hỏi chỉ đọc không tạo bản dữ liệu đã biến đổi. Giữ memory ngắn hạn và memory theo version. Summary dài hạn cập nhật từ summary cũ + 5 cặp hỏi–trả lời mới, lưu SQLite và dùng lại qua session của cùng dataset | SYS-04, SYS-07, nhóm tool đọc/biểu đồ của SYS-06 và DS-03, DS-04 |
| SYS-09 | Agent cho UN-02, lưu phiên bản, rollback, retry và khôi phục sau lỗi | Tự xử lý theo yêu cầu. Chia tập trước khi fit. Kiểm tra bằng quy tắc DS. Gửi lại/crash không sửa hai lần. Lỗi/hủy trước hoàn tất không đổi bản đang dùng | SYS-08 và DS-05, DS-06, DS-07 |
| SYS-10 | Đóng gói kết quả: CSV, report.md, recipe.json, pipeline.py, transformer và biểu đồ | Tải được file đúng run/version. Có giải thích/cảnh báo. Giữ schema/nhãn. Mở transformer trong sandbox và áp dụng lại được. Chưa đạt thì không báo sẵn sàng để train | SYS-06, SYS-09 và kết quả từ DS-06, DS-07 |
| SYS-11 | Hoàn thiện React và Node.js: chat, upload, bảng, biểu đồ, tiến độ, lịch sử và download | Chạy được UN-01 và UN-02 xuyên suốt. Hiển thị đúng lỗi, chờ bổ sung, hủy và kết quả. Có thể tận dụng AI Coding. Thành viên 1 review và kiểm tra tích hợp | Bắt đầu bằng dữ liệu mẫu sau SYS-01. Hoàn tất sau SYS-10 |
| SYS-12 | Kiểm thử tích hợp, khả năng khôi phục, giới hạn và tương thích model | Có test cho upload sai/vượt giới hạn, lỗi model/tool, timeout, hủy, restart, gửi trùng và rollback. Kiểm tra memory ở cặp 4/5/6/10, mở session mới, restart, lỗi summary/retry và đổi version. Không dùng nhầm memory giữa dataset hoặc các lần benchmark. Log truy được theo run. Không lộ key/đường dẫn host | SYS-05 đến SYS-11 |
| SYS-13 | Đóng gói demo, hướng dẫn chạy và bằng chứng kết quả | Môi trường được khóa phiên bản. Có hướng dẫn cấu hình model, chạy ứng dụng/test. Demo được hai nhu cầu. Công bố giới hạn đã đo | SYS-12, DS-08 |

**Cách làm:** dựng UI bằng dữ liệu mẫu từ sớm. Nối chức năng thật dần khi AI Service và hàm DS sẵn sàng. Chỉ cho phép chạy Python do LLM sinh sau khi SYS-05 đạt. Không cần chờ cả bộ tool hoàn thiện mới tích hợp tool đầu tiên.

## 3. Thành viên 2 — Data Science

| Task | Công việc | Khi nào coi là xong? | Cần trước |
| --- | --- | --- | --- |
| DS-01 | Chốt quy trình đánh giá và tạo dữ liệu mẫu nhỏ có kết quả biết trước | Có ví dụ missing, trùng, sai kiểu, outlier hợp lệ, target/ID và category mới. Có đáp án cho thống kê/biến đổi. Xác định split, metric, số lần lặp và mức chênh lệch chấp nhận trước khi test | Làm đầu tiên, phối hợp SYS-01 |
| DS-02 | Chọn dataset và notebook tham chiếu. Tái lập baseline | Có nguồn/điều kiện sử dụng, target/ý nghĩa nhãn, hash, split/seed và cấu hình. Chạy trước một dataset, sau đó mở rộng. Kiểm tra leakage và ghi lại điều chỉnh notebook nếu cần | DS-01 |
| DS-03 | Viết hàm profiling và đề xuất schema | Hàm trong processing/ tính đúng schema, missing, trùng, phân phối, tỷ lệ lớp. Gợi ý đổi kiểu có căn cứ. Có test với dữ liệu mẫu | DS-01 và định dạng từ SYS-01 |
| DS-04 | Viết thống kê, phát hiện outlier và visualization | Có lựa chọn phương pháp/điều kiện áp dụng. Phát hiện không tự xóa. Biểu đồ đúng dữ liệu, có nhãn/diễn giải và ghi rõ lấy mẫu. Bàn giao figure JSON và test DS | DS-03 |
| DS-05 | Viết hàm chia tập và làm sạch | Giữ tỷ lệ lớp/seed khi phù hợp. Nhận biết trường hợp nhóm/thời gian hoặc không đủ mẫu. Không tự điền target. Xử lý missing/trùng/kiểu theo tham số và giữ đúng dòng/nhãn | DS-01, DS-03 |
| DS-06 | Viết feature engineering và pipeline fit/transform | Encoding/scaling/log/binning/đặc trưng số-ngày chạy đúng. Fit chỉ trên train. Dùng lại cho test/dữ liệu mới. Xử lý category chưa gặp theo chính sách rõ. Bàn giao code và tham số | DS-05 |
| DS-07 | Viết quy tắc kiểm tra chất lượng, chống leakage và giải thích trước/sau | Có test chứng minh thay đổi test không làm đổi tham số đã học từ train. Kiểm tra target/ID, schema, dòng/cột và thông tin mất đi. Trả số liệu/cảnh báo để ứng dụng giải thích | DS-04, DS-05, DS-06 |
| DS-08 | Chạy benchmark đầy đủ và viết báo cáo DS | Đủ 5–8 dataset nhị phân, Logistic Regression/Random Forest và ba phương án đã chốt. So sánh cùng điều kiện, fit lại từng fold, giữ test độc lập. Báo cả kết quả giảm điểm, thời gian/công sức, nguyên nhân và cách tái lập | DS-02, DS-07 và agent/export thật từ SYS-09, SYS-10 |

**Cách làm:** notebook dùng để thử và giải thích phương pháp. Hàm đã chọn đưa vào processing/ để app và benchmark dùng chung. Thành viên 2 bàn giao hàm, test, đầu vào/đầu ra và giới hạn phương pháp. FastAPI, registry và giao diện do Thành viên 1 phụ trách. Mã hoặc transformer do agent tạo phải được thử trong sandbox, không nạp trực tiếp vào máy chạy notebook.

## 4. Các mốc phối hợp

| Mốc | Thành viên 1 | Thành viên 2 | Kết quả cần thấy |
| --- | --- | --- | --- |
| M1 — Có nền tảng | SYS-01, SYS-02 và bắt đầu UI mẫu trong SYS-11 | DS-01, bắt đầu DS-02 | Thống nhất cách gọi hàm, ba phần ứng dụng chạy được, có dữ liệu mẫu và baseline đầu tiên |
| M2 — Có luồng dữ liệu thật | SYS-03 đến SYS-05, kết hợp nối các tool đọc/biểu đồ của SYS-06 và UI tương ứng | DS-03, DS-04 và tiếp tục baseline | Upload → thống kê → biểu đồ → xem/tải kết quả chạy được bằng hàm DS thật. Chưa cần agent tự chọn tool |
| M3 — Agent phân tích được | SYS-07, SYS-08, hoàn thiện SYS-06 khi nhận hàm DS, đồng thời xây UI chat/SSE | DS-05, DS-06 và kiểm tra kết quả phân tích trên dataset thật | UN-01 chạy được. Chỉ hỏi thông tin thì dữ liệu không bị biến đổi |
| M4 — Agent chuẩn bị dữ liệu được | SYS-09, SYS-10 và hoàn tất SYS-11 | DS-07, kết hợp kiểm tra pipeline và đầu ra | UN-02 tự chia tập/xử lý/xuất file, giải thích được và dùng lại được preprocessing |
| M5 — Có bằng chứng và bản demo | SYS-12, SYS-13 | DS-08 | Kiểm thử toàn luồng đạt, có benchmark tái lập và demo chạy theo hướng dẫn |

M2 là phiên bản chạy được đầu tiên để phát hiện lỗi tích hợp sớm. DS-02 được mở rộng song song qua các mốc. Phần so sánh cuối cùng chờ M4. Khi một thành viên chưa bàn giao xong, thành viên còn lại dùng đúng mẫu đầu vào/đầu ra đã thống nhất để tiếp tục làm.

**Trước khi coi dự án hoàn thành:** chạy lại được từ môi trường đã khóa phiên bản. UN-01 không sửa dữ liệu. UN-02 bàn giao đúng file và cảnh báo. Không fit preprocessing từ test. Lỗi/retry không ghi đè hay nhân đôi thay đổi. Model Gemini/GPT-6 Luna được kiểm tra. Benchmark và giới hạn hỗ trợ có bằng chứng thực tế. Các phạm vi HITL từng phần, đa lớp, nhiều bảng, RAG và SHAP không nằm trong kế hoạch này.
