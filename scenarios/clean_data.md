# clean_data — 5 kịch bản

Kiểm tra trực tiếp ở preparation, chưa có luồng agent/UI UN-02. Dùng [quy ước chung](README.md). Kết quả là candidate, dữ liệu nguồn không đổi, ID, target và row alignment được giữ cho các dòng còn lại.

## CLEAN-01 — Median chỉ học từ train

- Chuẩn bị: F0 và split thật, `handoff=train_test`.
- Prompt: “Điền age bằng median học từ train rồi áp dụng cùng median cho test.”
- Tham số: `operation=fill_missing`, `columns=["age"]`, `parameters={"strategy":"median"}`, `split_ref=<S>`.
- Đối chiếu: tính median độc lập từ age không null của train. Giá trị điền trên cả hai tập khớp median này, đổi giá trị test không làm đổi state đã fit.

## CLEAN-02 — Điền constant

- Chuẩn bị: F0, scope `handoff=cleaned`.
- Prompt: “Điền null trong city bằng Missing, giữ nguyên chuỗi Unknown.”
- Tham số: `operation=fill_missing`, `columns=["city"]`, `parameters={"strategy":"constant","value":"Missing"}`.
- Đối chiếu: id 8 đổi city thành Missing, id 3 vẫn Unknown, không có thống kê học từ toàn bảng hoặc thay cột ngoài yêu cầu.

## CLEAN-03 — Loại dòng trùng theo subset

- Chuẩn bị: thêm dòng id 13 có age=20, income=100, city=HN, các trường khác hợp lệ. Scope `handoff=cleaned`.
- Prompt: “Loại trùng theo age, income, city, giữ dòng đầu.”
- Tham số: `operation=drop_duplicates`, `columns=["age","income","city"]`, `parameters={"keep":"first"}`.
- Đối chiếu: id 1 được giữ, id 13 bị loại, ID không bị đánh lại và target của dòng khác không dịch vị trí. Báo số dòng thay đổi thật.

## CLEAN-04 — Chuyển ngày có định dạng

- Chuẩn bị: F0 với joined_at là chuỗi, scope `handoff=cleaned`.
- Prompt: “Chuyển joined_at sang datetime theo định dạng năm-tháng-ngày.”
- Tham số: `operation=convert_dtype`, `columns=["joined_at"]`, `parameters={"dtype":"datetime","datetime_format":"%Y-%m-%d"}`.
- Đối chiếu: 12 ngày đúng, không thay ID/target/thứ tự dòng. Không chuyển luôn các cột khác hoặc thay đổi version nguồn.

## CLEAN-05 — Clip outlier học ngưỡng từ train

- Chuẩn bị: F0 và split thật, `handoff=train_test`.
- Prompt: “Clip income theo IQR hệ số 1.5, fit ngưỡng trên train, không xóa dòng.”
- Tham số: `operation=handle_outliers`, `columns=["income"]`, `parameters={"method":"iqr","factor":1.5,"action":"clip"}`, `split_ref=<S>`.
- Đối chiếu: ngưỡng khớp quartile của train, train/test dùng cùng ngưỡng đã fit. Dòng không bị loại, null chưa được yêu cầu điền vẫn còn null, thay đổi test không làm đổi ngưỡng.
