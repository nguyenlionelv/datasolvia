# detect_outliers — 5 kịch bản

Tool đọc của UN-01. Dùng [F0 và quy ước chung](README.md), phát hiện không đồng nghĩa xóa/clip hoặc coi giá trị là missing.

## OUTLIER-01 — IQR mặc định

- Prompt: “Phát hiện outlier ở age và income bằng IQR hệ số 1.5, không sửa dữ liệu.”
- Tham số: `method=iqr`, `columns=["age","income"]`, `parameters={"factor":1.5}`.
- Đối chiếu: id 10 bị đánh dấu ở cả hai cột, `outlier_rows=1` vì đếm row ID duy nhất. Có outliers_ref thật, có cảnh báo missing đầu vào.
- Đối chiếu id nghiệp vụ với row ID nội bộ qua dữ liệu nguồn, không mặc định chúng trùng nhau.

## OUTLIER-02 — Đổi hệ số, giữ phạm vi

- Prompt: “Giữ hai cột đó, chạy lại IQR với hệ số 3.0 và so với 1.5.”
- Tham số: như case 01, chỉ đổi `factor=3.0`.
- Đối chiếu: dùng lại cùng version/cột, tính lại ngưỡng. Với F0, id 10 vẫn bị đánh dấu, không buộc số outlier phải giảm chỉ vì hệ số tăng.
- Số liệu so sánh phải lấy từ hai lần tính thực tế.

## OUTLIER-03 — Z-score

- Prompt: “Dùng z-score threshold 2.5, ddof 0 cho age và income, missing không chấm điểm.”
- Tham số: `method=zscore`, cùng cột, `parameters={"threshold":2.5,"ddof":0}`.
- Đối chiếu: mean/std chỉ trên dữ liệu hợp lệ của từng cột, id 10 bị đánh dấu. Dòng thiếu có cờ/score chưa xác định phù hợp đầu ra.
- Không thay null bằng 0 trước khi tính.

## OUTLIER-04 — Isolation Forest tái lập

- Prompt: “Phát hiện bất thường đa biến bằng Isolation Forest trên age và income, seed 42, 100 cây, contamination 0.1.”
- Tham số: `method=isolation_forest`, `parameters={"seed":42,"n_estimators":100,"contamination":0.1}`.
- Đối chiếu: chạy hai lần cùng dữ liệu/tham số cho cùng cờ và score trong cùng môi trường, chỉ các dòng đầy đủ được chấm điểm.
- Đây là bất thường đa biến, không tự quy một dòng bị đánh dấu cho riêng age hoặc income.

## OUTLIER-05 — Chọn nhầm cột chuỗi

- Prompt: “Tìm IQR outlier cho city.”
- Lời gọi lỗi cố định: `method=iqr`, `columns=["city"]`, `parameters={"factor":1.5}`.
- Đối chiếu: ToolFailure báo yêu cầu cột số, không tự mã hóa city rồi tính IQR.
- Trên giao diện, agent có thể giải thích, hỏi lại hoặc chọn cột số sau khi làm rõ, dữ liệu không bị sửa.
