# Quy ước bàn giao công việc giữa hai thành viên

**Phiên bản:** 1.4 — **Ngày:** 16/11/2026. **Trạng thái:** bản quy ước để hai thành viên rà soát trước khi tích hợp. Chưa xác nhận công việc đã hoàn thành.
**Tham chiếu:** [Kế hoạch triển khai](development-plan.md), [System Design](system-design.md), [Project Overview](project-overview.md).

## 1. Phạm vi trách nhiệm

| Thành viên | Chịu trách nhiệm chính | Bàn giao cho thành viên còn lại |
| --- | --- | --- |
| Thành viên 1 | Toàn bộ phần ngoài DS: React, Node.js MVC, FastAPI, agent/model, lớp tool, sandbox, lưu trữ, xuất file và kiểm thử hệ thống | Cách gọi hàm thống nhất, môi trường chạy, API/agent hoạt động, file đầu ra, log và hướng dẫn tái lập |
| Thành viên 2 | Hàm DS trong processing/, kiểm thử DS và experiments/: thống kê, cleaning, feature engineering, visualization, baseline và đánh giá | Code hàm xử lý, dữ liệu mẫu, đáp án/test, điều kiện áp dụng, tham số đã học và báo cáo DS |

**Ranh giới:** Thành viên 2 viết hàm tính toán. Thành viên 1 viết lớp tool để agent gọi hàm đó. Ví dụ: hàm chia train/test trong processing/splitting.py do Thành viên 2 viết. DataSplitter, schema tham số, quyền gọi và lưu kết quả do Thành viên 1 viết. Quy tắc chất lượng về dữ liệu do Thành viên 2 cung cấp. Việc gọi validator, quản lý trạng thái và kiểm tra file do Thành viên 1 triển khai.

Pydantic/OpenAPI và kiểu TypeScript dùng chung do Thành viên 1 quản lý. Thành viên 2 cung cấp ví dụ đầu vào/đầu ra và kiểm tra ý nghĩa các trường. Hàm DS không phụ thuộc HTTP, LangGraph, key model hoặc database của ứng dụng.

## 2. Các gói bàn giao theo mốc

| Mã / mốc | Bên giao → bên nhận | Nội dung bắt buộc | Điều kiện nhận |
| --- | --- | --- | --- |
| BG-01 / M1 | Hai thành viên phối hợp — SYS-01, DS-01 | Thành viên 1 cung cấp mẫu tham số/kết quả/lỗi. Thành viên 2 cung cấp dữ liệu nhỏ và đáp án biết trước. Chốt quy trình benchmark | Hai bên dùng cùng tên hàm/trường và chạy được một ví dụ. Metric, split, seed, số lần lặp và mức chênh lệch chấp nhận được ghi trước khi đánh giá |
| BG-02 / M1–M2 | Thành viên 1 → Thành viên 2 — SYS-02, SYS-05 | Cách cài môi trường Python, chạy test/notebook, gọi hàm trong sandbox, truyền input/output và kiểm tra giới hạn | Có lệnh chạy cụ thể và một hàm mẫu chạy được. Mã/joblib do agent tạo không cần nạp trực tiếp trên máy notebook. DS có thể phát triển hàm độc lập trong lúc chờ sandbox |
| BG-03 / M2 | Thành viên 2 → Thành viên 1 — DS-03, DS-04 | Profiling, gợi ý schema, thống kê, outlier và figure Plotly. Mỗi phần có ví dụ và test riêng | Chạy hàm trực tiếp ra đúng số liệu. Đề xuất/phát hiện không tự sửa dữ liệu. Biểu đồ có nhãn, dữ liệu nguồn và thông tin lấy mẫu |
| BG-04 / M3 | Thành viên 2 → Thành viên 1 — DS-05, DS-06 | Chia tập, cleaning, tạo đặc trưng và pipeline fit/transform, kèm danh sách thao tác hỗ trợ và tham số | Train/test đúng mẫu và nhãn. Fit chỉ trên train. Dùng lại bộ xử lý cho test/dữ liệu mới. Kết quả có thể giải thích và tái lập |
| BG-05 / M4 | Thành viên 2 → Thành viên 1 — DS-07 | Các phép kiểm tra chất lượng, chống leakage, bảo vệ target/ID, kèm số liệu trước/sau và điều kiện chưa đạt | Có test cho từng quy tắc. Phân biệt lỗi xử lý với dữ liệu hợp lệ nhưng chưa sẵn sàng train. Cảnh báo có mã và nội dung rõ |
| BG-06 / M4 | Thành viên 1 → Thành viên 2 — SYS-09, SYS-10, SYS-11 | Agent/API chuẩn bị dữ liệu, CSV, recipe, pipeline/transformer, biểu đồ và log theo run, kèm hướng dẫn gọi để benchmark | Chạy được một dataset từ đầu đến cuối. File khớp run/version. Không ghi đè bản gốc. Lỗi/gửi lại không làm biến đổi hai lần. Dữ liệu test không được đưa cho agent để chọn preprocessing |
| BG-07 / M5 | Thành viên 2 → Thành viên 1 — DS-02, DS-08 | Kết quả 5–8 dataset, hai nhóm model và ba phương án, kèm code/config, bảng/biểu đồ và báo cáo kết luận | Tái lập được điều kiện so sánh. Notebook tham chiếu đã kiểm tra. Báo cả kết quả tăng/giảm/không đổi và giới hạn kết luận |
| BG-08 / M5 | Thành viên 1 → Thành viên 2 — SYS-12, SYS-13 | Bản tích hợp cuối, kiểm thử hệ thống, hướng dẫn cấu hình/chạy, demo và liên kết báo cáo DS | Hai thành viên kiểm tra lại UN-01/UN-02 theo hướng dẫn. Test liên quan đạt. Các hạn chế còn lại được ghi rõ |

Bàn giao theo từng hàm/nhóm kết quả đã chạy được, không chờ hoàn thành toàn bộ DS hoặc toàn bộ ứng dụng. Trong khi chờ, bên nhận dùng dữ liệu mẫu đã thống nhất. Kết quả chạy bằng dữ liệu mẫu không được báo là đã tích hợp chức năng thật.

## 3. Quy ước code và dữ liệu bàn giao

### 3.1. Các hàm DS cần thống nhất từ đầu

Các tên dưới đây là giao diện bàn giao đề xuất cho SYS-01/DS-01, chưa phải hàm đã được triển khai. Chúng nằm trong ai-service/src/ai_service/processing/. Mỗi hàm phải có type hints và mô tả tham số, kết quả, lỗi có thể xảy ra.

| File | Hàm bàn giao | Đầu vào / đầu ra cần có |
| --- | --- | --- |
| profiling.py | profile_data | DataFrame và target khi cần → schema, số dòng/cột, missing, duplicate, phân phối, tỷ lệ lớp |
| schema.py | recommend_schema | DataFrame → gợi ý kiểu cột, bằng chứng và cảnh báo. Hàm không tự đổi kiểu |
| statistics.py | test_statistics | DataFrame, loại kiểm định/tương quan, cột, tham số → kết quả, giả định và cảnh báo |
| outliers.py | detect_outliers | DataFrame, cột, phương pháp/tham số → dòng bị đánh dấu, điểm/ngưỡng khi có. Không xóa dòng |
| visualization.py | create_figure | DataFrame, loại biểu đồ, cột/nhóm, cách lấy mẫu → figure Plotly, mô tả và thông tin dữ liệu đã dùng |
| splitting.py | split_data | DataFrame, target, tỷ lệ, seed, thông tin nhóm/thời gian → các tập dữ liệu và danh sách dòng thuộc mỗi tập |
| cleaning.py | clean_data | DataFrame, một thao tác, cột, tham số và thông tin fit/transform khi cần → dữ liệu mới, thay đổi trước/sau, tham số đã học và cảnh báo |
| features.py | engineer_features | Dữ liệu, một phép biến đổi, cột/tham số và thông tin fit/transform → đặc trưng mới, tên/kiểu cột, cách tính và bộ xử lý khi có |
| pipeline.py | fit_pipeline, transform_data | Các bước đã chọn + train → bộ xử lý đã fit. Bộ xử lý + dữ liệu mới → dữ liệu cùng cách biểu diễn. Transform không tự fit lại |
| validation.py | validate_data, compare_data | Dữ liệu, quy tắc hoặc hai bản trước/sau → kết quả từng phép kiểm tra, chỉ số thay đổi, cảnh báo và điều kiện chưa đạt |

**Quy tắc chung:**

- Giữ dữ liệu đầu vào nguyên trạng. Nếu biến đổi, trả bản mới và giữ liên hệ giữa dòng, target và các tập train/test. Thành viên 1 cung cấp mã dòng nội bộ. Thành viên 2 bảo toàn mã đó qua xử lý và không đưa nó vào đặc trưng mô hình.
- Tham số học từ dữ liệu như median, scaler hoặc encoder phải tách rõ lúc fit và lúc transform. Ghi lại seed nếu có ngẫu nhiên. Không sửa nhãn thiếu hoặc bỏ mẫu test khó dự đoán để tăng điểm.
- DataFrame, figure và bộ xử lý đã fit chỉ được trao đổi bên trong môi trường Python được cấp. Thành viên 1 đọc/ghi file và chuyển kết quả sang JSON/mã file cho API. Không gửi DataFrame hoặc joblib trực tiếp cho LLM/React.
- Mỗi hàm nêu rõ các phương pháp/tham số hỗ trợ. Đầu vào không hợp lệ phải báo lỗi rõ, ví dụ ValueError. Thao tác chưa hỗ trợ phải báo chưa triển khai, không trả dữ liệu giả hay success mặc định. Thành viên 1 chuyển lỗi này thành phản hồi tool/API thống nhất.
- Số liệu giải thích do hàm DS tính, không lấy từ suy đoán của LLM. Kết quả biểu đồ/bảng lớn ghi rõ cách lấy mẫu và số lượng dữ liệu gốc.

### 3.2. Thông tin kết quả để nối vào tool

Mỗi nhóm hàm bàn giao kèm ví dụ thể hiện được: **kết quả chính**, **metrics**, **warnings**, **các bước/tham số đã dùng** và **bằng chứng trước/sau** khi có biến đổi. Thành viên 1 đưa các thông tin này vào ToolResult/RunResponse đã thống nhất. Không yêu cầu Thành viên 2 viết lớp tool hay API.

Ví dụ minh họa nội dung chung, không thay cho schema Pydantic:

```json
{
  "metrics": {"filled_cells": 120, "removed_rows": 0},
  "warnings": [],
  "steps": [
    {"operation": "fill_missing", "columns": ["age"], "parameters": {"value": 35, "fit_on": "train"}}
  ],
  "summary": "Điền 120 ô thiếu bằng trung vị 35 được tính từ tập train."
}
```

Các trường cụ thể được ghi trong schema và ví dụ của BG-01. Python xử lý nội bộ có thể trả thêm DataFrame/bộ xử lý. Lớp tool chỉ trả số liệu và mã tham chiếu sau khi lưu. Thành viên 2 bàn giao ý nghĩa/cách kiểm tra bộ xử lý. Thành viên 1 phụ trách lưu, tải và mở joblib trong sandbox.

## 4. Điều kiện bàn giao và cách xử lý thay đổi

Một task chỉ được ghi **đã bàn giao** khi có đủ:

1. Mã task, danh sách file và commit/mốc mã nguồn được giao.
2. Code thật của phần được giao. TODO, notebook trống hoặc mock không được tính là phần đã hoàn thành.
3. Lệnh cài/chạy và cấu hình cần thiết. Thư viện mới đã khai báo, lockfile được công cụ cập nhật khi thay đổi dependencies.
4. Dữ liệu mẫu có đáp án hoặc cách kiểm tra rõ. Có test cho trường hợp đúng, đầu vào sai và trường hợp đặc biệt liên quan.
5. Kết quả chạy test, ví dụ kết quả trả về và các hạn chế còn lại. Không yêu cầu gửi key hoặc dữ liệu nhạy cảm để tái lập.
6. Bên nhận đã chạy lại ví dụ và xác nhận dùng được trong phần việc của mình. Thành viên 1 kiểm tra khả năng tích hợp. Thành viên 2 kiểm tra ý nghĩa DS của đầu ra liên quan.

**Trạng thái bàn giao:** Đang làm → Chờ kiểm tra → Đạt hoặc Cần sửa. Chờ kiểm tra chưa đồng nghĩa task đã hoàn thành. Có thể ghi rõ phần đã nhận và phần còn thiếu nếu giao từng đợt.

**Khi có lỗi:** lỗi phép tính/phương pháp/pipeline do Thành viên 2 xử lý. Lỗi API, agent gọi sai tool, quyền thực thi, lưu file hoặc hiển thị do Thành viên 1 xử lý. Nếu chưa rõ nguyên nhân, hai bên chạy lại hàm DS với cùng input/tham số trước để xác định lỗi nằm ở hàm hay lớp tích hợp.

**Khi đổi cách gọi hoặc định dạng:** người đề xuất ghi rõ phần thay đổi, lý do, task bị ảnh hưởng và ví dụ trước/sau. Cập nhật schema, ví dụ và test trước khi bên còn lại tích hợp. Không tự đổi tên trường, ý nghĩa tham số, thứ tự cột, cách mã hóa nhãn hoặc quy tắc fit/transform mà không thông báo và thống nhất. Thay đổi ảnh hưởng cách dùng phải tăng phiên bản quy ước và cập nhật các bên gọi tương ứng.

## 5. Git workflow

Phần 5.1–5.3 ghi quy ước áp dụng, còn phần 5.4 tập hợp ví dụ. Các lệnh minh họa dùng sau khi repository đã có main và remote origin.

### 5.1. Quy ước nhánh

- Dùng **main** làm nhánh chính. Mỗi task hoặc phần việc độc lập có một nhánh ngắn. Không cần develop hay nhánh cố định theo thành viên.
- Đặt tên theo cấu trúc `<type>/<task-id>-<mo-ta-ngan>`. Viết thường, không dấu, dùng dấu gạch ngang. Task-id dùng mã SYS/DS viết thường. Việc chung chưa có mã task dùng `<type>/<mo-ta-ngan>` và ghi phạm vi trong PR.
- Prefix nhánh dùng các type trong bảng ở phần 5.2. Chọn theo mục đích chính của phần việc. Các commit trên nhánh có thể khác type nếu phục vụ cùng task.
- Tạo nhánh từ main mới nhất khi working tree sạch. Một nhánh/PR chỉ chứa phần việc có thể review độc lập. Task lớn được chia nhiều PR và ghi rõ phần chưa giao.

### 5.2. Quy ước commit

Dùng cách viết theo [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/), chọn loại commit phù hợp rồi mô tả ngắn nội dung thay đổi.

**Cấu trúc:**

```text
<type>: <description>

hoặc có thêm scope:

<type>(<scope>): <description>
```

Trong đó, type là loại thay đổi, description là nội dung thay đổi, còn scope là phần bị ảnh hưởng và **hoàn toàn tùy chọn**. Chỉ cần một dòng như `feat: add new module` là đủ.

**Các loại commit:**

| Type | Cách dùng |
| --- | --- |
| feat | Thêm chức năng hoặc module mới |
| fix | Sửa lỗi |
| docs | Thêm hoặc sửa tài liệu |
| style | Sửa định dạng code, không đổi logic |
| refactor | Tổ chức lại code, không đổi hành vi |
| perf | Tối ưu tốc độ hoặc bộ nhớ |
| test | Thêm hoặc sửa kiểm thử |
| build | Sửa cấu hình build hoặc dependencies |
| ci | Sửa workflow kiểm tra/triển khai tự động |
| chore | Các việc bảo trì phụ trợ |
| revert | Hoàn tác một thay đổi trước đó |

### 5.3. Quy ước PR, review và merge

1. Tạo PR vào main, tiêu đề mô tả rõ thay đổi. Ghi task liên quan trong mô tả và dùng mẫu bàn giao ở phần 6, kèm kết quả kiểm tra và phần chưa hoàn thành. Có thể mở Draft PR sớm để thống nhất cách gọi hàm.
2. Thành viên còn lại review. Với DS, Thành viên 1 kiểm tra cách gọi và tích hợp. Thành viên 2 chịu trách nhiệm bằng chứng đúng về phương pháp. Với phần hệ thống, Thành viên 2 kiểm tra cách sử dụng và đầu ra phục vụ DS theo hướng dẫn của Thành viên 1. Thay đổi schema hoặc hàm chung cần cả hai thống nhất.
3. Trước khi merge, đồng bộ main vào nhánh task, giải quyết conflict và chạy lại kiểm tra bị ảnh hưởng. Test DS chạy với PR DS. Kiểm tra API/type/integration chạy khi thay đổi phần tương ứng. Mọi kiểm tra bắt buộc đã cấu hình trong CI phải đạt.
4. Khi PR đã được thành viên còn lại chấp thuận, hết ý kiến cần sửa và kiểm tra đạt, người tạo PR dùng **Squash and merge** vào main. Commit squash dùng cấu trúc đơn giản ở phần 5.2, sau đó xóa nhánh đã merge. Nếu có commit mới sau review, bên review kiểm tra lại thay đổi trước khi merge.
5. Bên nhận cập nhật main, chạy lại ví dụ bàn giao và ghi **Đạt/Cần sửa** trong PR/task. Merge code không tự thay thế việc xác nhận nghiệm thu ở phần 4.

Nếu conflict, người tạo nhánh phối hợp với người phụ trách file để sửa từng phần, kiểm tra diff rồi chạy lại test liên quan. Tránh hai PR đồng thời sửa cùng notebook hoặc lockfile. Thay đổi dependency chung cần báo trước và sinh lại lockfile bằng công cụ.

**Quy tắc main:** mọi thay đổi đi qua PR, không push trực tiếp hoặc force push lên main. Khi thiết lập repository trên nền tảng Git, cấu hình bảo vệ main với một review chấp thuận và các kiểm tra CI đã có. Đây là quy ước cần cấu hình, chưa phải thiết lập đã được áp dụng. Nếu bản đã merge gây lỗi, tạo PR revert bằng git revert và nêu commit bị hoàn tác. Không reset lịch sử main.

### 5.4. Ví dụ áp dụng

**Ví dụ cho từng loại commit:**

| Loại | Ví dụ |
| --- | --- |
| feat | `feat: add new module` |
| fix | `fix: correct missing value handling` |
| docs | `docs: update README` |
| style | `style: format Python code` |
| refactor | `refactor: extract data validation function` |
| perf | `perf: speed up data profiling` |
| test | `test: add data cleaning tests` |
| build | `build: add plotly dependency` |
| ci | `ci: add automated test workflow` |
| chore | `chore: remove unused files` |
| revert | `revert: undo data cleaning changes` |

Có thể thêm scope để chỉ rõ phần thay đổi, ví dụ `feat(processing): add new module`. Bỏ scope vẫn hợp lệ như các ví dụ trong bảng.

Lệnh tạo commit sau khi đã chọn file:

```bash
git commit -m "feat: add new module"
```

**Ví dụ tên nhánh:**

| Phần việc | Tên nhánh |
| --- | --- |
| Làm upload CSV | feat/sys-03-upload-csv |
| Làm profiling | feat/ds-03-profiling |
| Sửa lỗi chia tập | fix/ds-05-target-alignment |
| Cập nhật tài liệu bàn giao | docs/handoff-contract |

**Ví dụ thao tác trên nhánh task:** sau khi repository đã có main và origin, bắt đầu với working tree sạch:

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/ds-03-profiling
```

Sau khi sửa code và kiểm tra, chọn file cần giao, commit rồi push nhánh để tạo PR:

```bash
git add ai-service/src/ai_service/processing/profiling.py
git diff --cached
git commit -m "feat: add data profiling"
git push -u origin feat/ds-03-profiling
```

Nếu có thêm file test hoặc tài liệu, chọn thêm các file tương ứng trước khi commit.

## 6. Mẫu ghi nhận một lần bàn giao

Điền trong mô tả task hoặc PR. Không cần tạo thêm báo cáo dài:

```text
Mã task / gói bàn giao:
Thành viên giao / nhận:
Commit hoặc mốc mã nguồn:
Các file chính:
Đầu vào và kết quả mong đợi:
Lệnh chạy ví dụ / test:
Kết quả đã kiểm tra:
Dependencies hoặc định dạng thay đổi:
Hạn chế / phần chưa bàn giao:
Trạng thái và phản hồi của bên nhận:
```

Quy ước này phục vụ phối hợp triển khai. Các mốc M1–M5, phạm vi cá nhân/CSV/nhị phân và việc UN-02 tự động thực thi vẫn theo kế hoạch hiện tại. Chưa bổ sung chức năng hoặc thời hạn mới.
