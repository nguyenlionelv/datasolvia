# Kế hoạch triển khai — AI Agent & Data Science

**Phiên bản:** 1.2 — **Ngày cập nhật:** 18/11/2026.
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
| Chạy thử DS local | Nối tool tới cùng logic DS và đối chiếu kết quả khi tích hợp | Viết class PipelineExperiment trong experiments/, chạy thử từng phần từ sớm và lưu kết quả |

**Phần code DS chủ yếu nằm trong processing/, experiments/ và các test DS.** Thành viên 1 phụ trách tools/, agent/, api/, execution/, persistence/, frontend/, backend/, scripts/, contracts và hạ tầng chạy. Hai thành viên review chéo tại các điểm bàn giao. Trách nhiệm chính không thay đổi.

## 2. Thành viên 1 — toàn bộ phần ngoài DS

| Task | Công việc | Khi nào coi là xong? | Cần trước |
| --- | --- | --- | --- |
| SYS-01 | Chốt cách gọi hàm DS và mẫu kết quả cho tool, bảng, biểu đồ, lỗi. Xác định API cơ bản | Có ví dụ đầu vào/đầu ra. Phân biệt phân tích chỉ đọc và xử lý dữ liệu. Quy định sinh kiểu TypeScript từ Pydantic/OpenAPI | Làm đầu tiên, phối hợp DS-01 |
| SYS-02 | Dựng monorepo, React/Vite, Node.js MVC, FastAPI, môi trường Python/Node và Docker Compose | Ba phần khởi động được. React gọi Node.js rồi đến FastAPI. Có cấu hình mẫu và kiểm tra kết nối | SYS-01 |
| SYS-03 | Upload CSV, SQLite, session, dataset, file gốc và phiên bản ban đầu | Giới hạn 10 MB/50.000 dòng/100 cột được kiểm tra. File sai bị từ chối. File gốc giữ nguyên. Metadata còn sau restart | SYS-02 và dữ liệu mẫu từ DS-01 |
| SYS-04 | Worker, hàng đợi một tác vụ tại một thời điểm, trạng thái, SSE, hủy và trả lời thông tin bổ sung | API trả run_id ngay. Giao diện theo dõi được. Chờ người dùng không chiếm worker. Reconnect không tạo job trùng | SYS-03 |
| SYS-05 | Sandbox, PythonExecutor, giới hạn tài nguyên và xuất ảnh trong container | Code sinh không chạy ở API/worker. Kiểm tra chặn mạng/đọc ngoài phạm vi, timeout, hủy, giới hạn output. Plotly xuất PNG/SVG khi tắt mạng | SYS-02 |
| SYS-06 | Viết base_tool, registry và từng lớp tool riêng. Nối tới hàm DS | Đăng ký riêng đủ 11 tool trong system-design. Gọi lại cùng logic processing/ đã thử local. Với cùng dữ liệu, recipe và seed, đầu ra DS qua tool khớp với chạy local theo tiêu chí/ngưỡng đã chốt. Kiểm tra tham số/quyền, trả lỗi thống nhất. Không dùng chung DataFrame mutable | SYS-01, SYS-05 và kết quả bàn giao lần lượt từ DS-03 đến DS-06 |
| SYS-07 | Adapter Gemini/GPT-6 Luna và cấu hình model | Cả hai gọi tool, trả dữ liệu có cấu trúc và stream đúng. Key chỉ ở AI Service. Ghi model/token theo run | SYS-01, SYS-02 |
| SYS-08 | Agent cho UN-01: hiểu câu hỏi, gọi tool đọc, phân tích, biểu đồ, hỏi bổ sung và quản lý memory | Câu hỏi thống kê/biểu đồ cho kết quả đúng. Câu hỏi chỉ đọc không tạo bản dữ liệu đã biến đổi. Giữ memory ngắn hạn và memory theo version. Summary dài hạn cập nhật từ summary cũ + 5 cặp hỏi–trả lời mới, lưu SQLite và dùng lại qua session của cùng dataset | SYS-04, SYS-07, nhóm tool đọc/biểu đồ của SYS-06 và DS-03, DS-04 |
| SYS-09 | Agent cho UN-02, lưu phiên bản, rollback, retry và khôi phục sau lỗi | Tự xử lý theo yêu cầu. Chia tập trước khi fit. Kiểm tra bằng quy tắc DS. Gửi lại/crash không sửa hai lần. Lỗi/hủy trước hoàn tất không đổi bản đang dùng | SYS-08 và DS-05, DS-06, DS-07 |
| SYS-10 | Đóng gói kết quả: CSV, report.md, recipe.json, pipeline.py, transformer và biểu đồ | Tải được file đúng run/version. Có giải thích/cảnh báo. Giữ schema/nhãn. Mở transformer trong sandbox và áp dụng lại được. Chưa đạt thì không báo sẵn sàng để train | SYS-06, SYS-09 và kết quả từ DS-06, DS-07 |
| SYS-11 | Hoàn thiện React và Node.js: chat, upload, bảng, biểu đồ, tiến độ, lịch sử và download | Chạy được UN-01 và UN-02 xuyên suốt. Hiển thị đúng lỗi, chờ bổ sung, hủy và kết quả. Có thể tận dụng AI Coding. Thành viên 1 review và kiểm tra tích hợp | Bắt đầu bằng dữ liệu mẫu sau SYS-01. Hoàn tất sau SYS-10 |
| SYS-12 | Kiểm thử tích hợp, khả năng khôi phục, giới hạn và tương thích model | Có test cho upload sai/vượt giới hạn, lỗi model/tool, timeout, hủy, restart, gửi trùng và rollback. Đối chiếu kết quả DS local với đường gọi tool trên cùng cấu hình, đồng thời kiểm tra agent chọn tool và tham số hợp lệ. Kiểm tra memory ở cặp 4/5/6/10, mở session mới, restart, lỗi summary/retry và đổi version. Không dùng nhầm memory giữa dataset hoặc các lần benchmark. Log truy được theo run. Không lộ key/đường dẫn host | SYS-05 đến SYS-11 |
| SYS-13 | Đóng gói demo, hướng dẫn chạy và bằng chứng kết quả | Môi trường được khóa phiên bản. Có hướng dẫn cấu hình model, chạy ứng dụng/test. Demo được hai nhu cầu. Công bố giới hạn đã đo | SYS-12, DS-08 |

**Cách làm:** dựng UI bằng dữ liệu mẫu từ sớm. Nối chức năng thật dần khi AI Service và hàm DS sẵn sàng. Chỉ cho phép chạy Python do LLM sinh sau khi SYS-05 đạt. Không cần chờ cả bộ tool hoàn thiện mới tích hợp tool đầu tiên.

## 3. Thành viên 2 — Data Science

| Task | Công việc | Khi nào coi là xong? | Cần trước |
| --- | --- | --- | --- |
| DS-01 | Chốt quy trình đánh giá, giao diện bộ chạy local và dữ liệu mẫu có đáp án | Có ví dụ missing, trùng, sai kiểu, outlier hợp lệ, target/ID và category mới. Có đáp án cho thống kê/biến đổi. Chốt đầu vào/đầu ra của PipelineExperiment, split, metric, số lần lặp và mức chênh lệch chấp nhận trước khi test | Làm đầu tiên, phối hợp SYS-01 |
| DS-02 | Chọn dataset/notebook, tái lập baseline và dựng PipelineExperiment để thử local | Bộ chạy nhận dataset, recipe và cấu hình model, chạy được pipeline tham chiếu/đối chứng đầu tiên, lưu kết quả và gọi dần các hàm processing/ khi được bàn giao. Có nguồn/version/điều kiện sử dụng notebook, target/ý nghĩa nhãn, hash dataset và cấu hình tái lập. Mở rộng dần tới 8–10 dataset và tổng cộng 20–30 notebook, kiểm tra leakage và ghi lại điều chỉnh khi tái lập | DS-01. Dựng bộ chạy trước, tích hợp lần lượt hàm DS-03 đến DS-07 |
| DS-03 | Viết hàm profiling và đề xuất schema | Hàm trong processing/ tính đúng schema, missing, trùng, phân phối, tỷ lệ lớp. Gợi ý đổi kiểu có căn cứ. Có test với dữ liệu mẫu | DS-01 và định dạng từ SYS-01 |
| DS-04 | Viết thống kê, phát hiện outlier và visualization | Có lựa chọn phương pháp/điều kiện áp dụng. Phát hiện không tự xóa. Biểu đồ đúng dữ liệu, có nhãn/diễn giải và ghi rõ lấy mẫu. Bàn giao figure JSON và test DS | DS-03 |
| DS-05 | Viết hàm chia tập và làm sạch | Giữ tỷ lệ lớp/seed khi phù hợp. Nhận biết trường hợp nhóm/thời gian hoặc không đủ mẫu. Không tự điền target. Xử lý missing/trùng/kiểu theo tham số và giữ đúng dòng/nhãn. Kiểm tra ngay bằng fixture và chạy phần đã có trong bộ chạy local | DS-01, DS-03 |
| DS-06 | Viết feature engineering, bước đặc thù theo bài toán và pipeline fit/transform | Encoding/scaling/log/binning/đặc trưng số-ngày chạy đúng. Pipeline nhận thêm transformer tạo đặc trưng riêng theo từng case khi cần. Fit chỉ trên train, dùng lại cho test/dữ liệu mới và xử lý category chưa gặp theo chính sách rõ. PipelineExperiment chạy được recipe và các bước riêng, train model thử nghiệm rồi lưu metric. Bàn giao code, công thức, điều kiện áp dụng và tham số | DS-05 |
| DS-07 | Viết quy tắc kiểm tra chất lượng, chống leakage và giải thích trước/sau | Có test chứng minh thay đổi test không làm đổi tham số đã học từ train. Kiểm tra target/ID, schema, dòng/cột và thông tin mất đi. Trả số liệu/cảnh báo để ứng dụng giải thích | DS-04, DS-05, DS-06 |
| DS-08 | So sánh pipeline local, chạy benchmark tổng thể qua agent và viết báo cáo DS | Đủ 8–10 dataset nhị phân và tổng cộng 20–30 notebook tham chiếu. So sánh pipeline tham chiếu với pipeline ứng dụng, giữ preprocessing tối thiểu làm đối chứng, dùng Logistic Regression/Random Forest theo cấu hình chung. Tách kết quả local và kết quả agent, fit lại từng fold, giữ test độc lập. Lưu bằng chứng tái lập, kết quả tăng/giảm/không đổi, thời gian, can thiệp thủ công và giới hạn kết luận | DS-02 và các hàm DS đã có để thử local từ sớm. Nghiệm thu tổng thể cần DS-07 và agent/export thật từ SYS-09, SYS-10 |

**Cách làm:** notebook dùng để thử và giải thích phương pháp. Hàm đã chọn đưa vào processing/ để app và benchmark dùng chung. Thành viên 2 bàn giao hàm, test, đầu vào/đầu ra và giới hạn phương pháp. FastAPI, registry và giao diện do Thành viên 1 phụ trách. Mã hoặc transformer do agent tạo phải được thử trong sandbox, không nạp trực tiếp vào máy chạy notebook.

### 3.1. Chạy thử DS local từ sớm

Thành viên 2 xây class **PipelineExperiment**, dự kiến đặt tại experiments/pipeline_experiment.py. Class nhận dataset, recipe, cấu hình split/model và các transformer riêng theo bài toán khi cần, gọi các hàm DS, train model thử nghiệm rồi lưu metric, biểu đồ và lỗi. Bộ chạy không phụ thuộc FastAPI hoặc LangGraph và được mở rộng dần theo phần DS đã viết. Không chờ đủ toàn bộ pipeline mới kiểm tra từng hàm.

| Cách chạy | Luồng xử lý |
| --- | --- |
| Thử nghiệm local | PipelineExperiment → các hàm dùng chung trong processing/ và transformer riêng của case → train/đánh giá/lưu kết quả trong experiments/ |
| Ứng dụng tích hợp | Agent → tool calling → executor/sandbox → cùng các hàm trong processing/ → xuất kết quả |

Logic có thể tái sử dụng như cleaning, encoding, scaling và khung fit/transform nằm trong processing/. PipelineExperiment điều phối thử nghiệm và huấn luyện phục vụ benchmark, có chỗ nhận thêm bước đặc thù. Tool của ứng dụng gọi logic DS tương ứng, không đưa phần train/benchmark vào luồng người dùng. Pipeline tham chiếu giữ cách xử lý riêng để làm đối chứng.

**Các bước tùy bài toán, ví dụ feature construction:**

| Phần | Cách tổ chức |
| --- | --- |
| Thao tác dùng chung | Hàm trong processing/, được cấu hình cột và tham số qua recipe |
| Quy tắc theo bài toán | Công thức và giả định cụ thể, ví dụ tỷ lệ nợ/thu nhập trong bài toán tín dụng, chỉ áp dụng khi có cột và ý nghĩa phù hợp |
| Transformer riêng để thử nghiệm | Thành viên 2 viết theo từng case, dự kiến tại `experiments/cases/<case_id>/features.py`, rồi truyền vào PipelineExperiment. Không thêm nhánh if/else theo tên dataset vào bộ xử lý chung |

Ví dụ hai dataset có thể dùng chung phép tính tỷ lệ nhưng khác cột nguồn và ý nghĩa nghiệp vụ. Nếu một bước chưa biểu diễn được bằng thao tác có sẵn, có thể viết transformer riêng với giao diện fit/transform để lắp vào pipeline. Bước không học tham số chỉ thực hiện công thức đã xác định, còn bước có học thống kê phải fit trên train và fit lại trong từng fold. Mỗi bước có test cho phép tính, trường hợp thiếu cột/giá trị không hợp lệ và chính sách xử lý lỗi, ví dụ mẫu số bằng 0.

Khi tích hợp agent, dùng FeatureGenerator cho thao tác đã hỗ trợ, hoặc PythonExecutor trong sandbox cho công thức/mã đặc thù chưa có tool chuyên biệt. Registry vẫn giữ các tool đã đăng ký, không tự tạo tool mới theo dataset hoặc import tùy ý mã trong experiments/. Ghi công thức hoặc mã transformer/hash, cột nguồn, tham số đã học và giả định vào recipe/artifact để chạy lại trên dữ liệu mới và đối chiếu local với đường tool trên cùng bước xử lý.

Đặc trưng chỉ dùng thông tin có tại thời điểm dự đoán và không lấy target/test để chọn công thức. Báo cáo ghi rõ bước do Thành viên 2 viết/chọn thủ công hay do agent tạo. Phần chạy thủ công phục vụ phát triển DS được lưu riêng với kết quả đánh giá khả năng tự xử lý của agent.

### 3.2. Ba mức kiểm tra

| Mức | Thực hiện khi nào? | Kết quả cần xác nhận |
| --- | --- | --- |
| Hàm DS | Ngay khi viết từng hàm, kể từ DS-03 | Fixture có đáp án biết trước, phép tính đúng, giữ dòng/nhãn, xử lý đầu vào sai và trường hợp biên |
| Pipeline local | Ngay khi có các bước đủ để chạy một cấu hình nhỏ | Các bước phối hợp đúng, fit trên train, transform được test/dữ liệu mới, chạy lại được cùng cấu hình và lưu kết quả |
| Agent tích hợp | Tích hợp từng tool từ M2, sau đó UN-01/UN-02 ở M3–M4 | Agent chọn đúng tool/tham số, kết quả DS qua tool khớp chạy local trên cùng cấu hình, xử lý lỗi và xuất đúng artifact |

Điểm mô hình cần đi cùng kiểm tra tính đúng và leakage. Chất lượng của pipeline local được kiểm chứng trước, sau đó bộ benchmark tổng thể phải chạy lại qua agent/tool calling. Ghi rõ cấu hình do Thành viên 2 chọn thủ công hay do agent tạo và mọi can thiệp thủ công khi đánh giá agent.

### 3.3. Thực nghiệm so sánh và bằng chứng giá trị

- **Quy mô:** 8–10 dataset phân loại nhị phân, một bảng CSV và phù hợp giới hạn ứng dụng, với **tổng cộng 20–30 notebook tham chiếu**. Chọn nhiều cách xử lý khác nhau trên mỗi dataset. Đây là số notebook của toàn bộ thực nghiệm, không phải số notebook cho từng dataset.
- **Chuẩn bị từ sớm:** bắt đầu bằng một dataset và pipeline tham chiếu chạy được, hoàn thiện bộ chạy tự động rồi mở rộng dần. Đọc, tái lập và chuẩn hóa notebook xuyên suốt DS-02, không dồn vào mốc M5.
- **So sánh công bằng:** trên mỗi dataset, pipeline tham chiếu và pipeline ứng dụng dùng cùng dữ liệu gốc, target, model/hyperparameter, split, seed và metric. Chỉ khác cách tiền xử lý/tạo đặc trưng. Metric và quy trình đánh giá được chốt trong DS-01. Fit preprocessing trong từng fold train, giữ test cuối độc lập và cô lập memory giữa các lần đánh giá agent.
- **Notebook tham chiếu:** lưu nguồn, version và điều kiện sử dụng. Nếu phải sửa để chạy được hoặc loại leakage, ghi rõ thay đổi. Điểm tham chiếu là điểm tái lập theo quy trình chung, không so trực tiếp với điểm công bố trên notebook có điều kiện khác.
- **Lưu bằng chứng:** nguồn/hash dataset, notebook nguồn, recipe/pipeline, cấu hình model/split/seed, phiên bản môi trường, loại lần chạy local/agent, metric từng lần, thời gian, log lỗi và can thiệp thủ công. Giữ kết quả thô tại experiments/results/. Báo cáo tổng hợp và biểu đồ được chọn để chứng minh giá trị được đưa vào docs/ để lưu cùng repository.
- **Kết luận:** báo cáo theo từng dataset rồi tổng hợp chất lượng, thời gian/công sức và độ ổn định. Ghi cả kết quả tăng, giảm, không đổi và trường hợp không tái lập được. Nhiều notebook trên cùng dataset không được tính thành nhiều dataset độc lập. Kết quả dùng trong báo cáo, demo và CV phải truy về cấu hình/lần chạy cụ thể.

## 4. Các mốc phối hợp

| Mốc | Thành viên 1 | Thành viên 2 | Kết quả cần thấy |
| --- | --- | --- | --- |
| M1 — Có nền tảng | SYS-01, SYS-02 và bắt đầu UI mẫu trong SYS-11 | DS-01, bắt đầu DS-02 và dựng bộ chạy local ban đầu | Thống nhất cách gọi hàm, ba phần ứng dụng chạy được, có fixture, giao diện PipelineExperiment và baseline đầu tiên |
| M2 — Có luồng dữ liệu thật | SYS-03 đến SYS-05, kết hợp nối các tool đọc/biểu đồ của SYS-06 và UI tương ứng | DS-03, DS-04, chạy test ngay và mở rộng bộ chạy local/notebook tham chiếu | Upload → thống kê → biểu đồ → xem/tải kết quả chạy được bằng hàm DS thật. Đối chiếu từng phần với chạy local. Chưa cần agent tự chọn tool |
| M3 — Agent phân tích được | SYS-07, SYS-08, hoàn thiện SYS-06 khi nhận hàm DS, đồng thời xây UI chat/SSE | DS-05, DS-06, chạy pipeline local và so sánh chất lượng ban đầu | UN-01 chạy được. Chỉ hỏi thông tin thì dữ liệu không bị biến đổi. Pipeline local đã train/đánh giá được trên cấu hình thử nghiệm |
| M4 — Agent chuẩn bị dữ liệu được | SYS-09, SYS-10 và hoàn tất SYS-11 | DS-07, đối chiếu pipeline local với đầu ra agent và hoàn thiện bộ tham chiếu | UN-02 tự chia tập/xử lý/xuất file, giải thích được và dùng lại được preprocessing. Bắt đầu kiểm chứng tổng thể qua agent |
| M5 — Có bằng chứng và bản demo | SYS-12, SYS-13 | Hoàn tất DS-08 | Kiểm thử toàn luồng đạt. Có kết quả 8–10 dataset, tổng cộng 20–30 notebook tham chiếu, benchmark agent tái lập và báo cáo giá trị kèm demo |

M2 là phiên bản ứng dụng chạy được đầu tiên để phát hiện lỗi tích hợp sớm. Phần DS thử local từ khi có hàm đầu tiên, DS-02 và các phép so sánh local được mở rộng song song qua các mốc. Phần đánh giá agent cuối cùng dùng bản tích hợp từ M4. Khi một thành viên chưa bàn giao xong, thành viên còn lại dùng đúng mẫu đầu vào/đầu ra đã thống nhất để tiếp tục làm.

**Trước khi coi dự án hoàn thành:** chạy lại được từ môi trường đã khóa phiên bản. UN-01 không sửa dữ liệu. UN-02 bàn giao đúng file và cảnh báo. Không fit preprocessing từ test. Lỗi/retry không ghi đè hay nhân đôi thay đổi. Model Gemini/GPT-6 Luna được kiểm tra. Benchmark và giới hạn hỗ trợ có bằng chứng thực tế. Các phạm vi HITL từng phần, đa lớp, nhiều bảng, RAG và SHAP không nằm trong kế hoạch này.
