# execute_python — 5 kịch bản

Tool tùy biến của UN-01 với `output_kind=analysis`. Dùng [F0 và quy ước chung](README.md). Alias được khai báo trong inputs trở thành biến Python trực tiếp, thư viện cần dùng phải import trong code. Mỗi case vẫn chịu schema, AST, sandbox và giới hạn chung.

## PYTHON-01 — Missing với placeholder được xác nhận

- Prompt: “Đếm missing ở mọi cột, gồm null và chuỗi Unknown, N/A, ?, rỗng, bỏ khoảng trắng, không phân biệt hoa thường. Không coi giá trị hiếm hoặc outlier là missing.”
- Binding: `inputs={"df":{"kind":"dataset","version_ref":"<V0>","partition":"all"}}`.
- Code tham chiếu:

```python
import pandas as pd

rows = []
for column in df.columns:
    values = df[column]
    placeholders = values.astype("string").str.strip().str.casefold().isin({"unknown", "n/a", "?", ""})
    missing = values.isna() | placeholders.fillna(False)
    rows.append({"column": column, "missing_count": int(missing.sum())})

result = {
    "text": "Missing theo chính sách đã xác nhận",
    "tables": {"missing_values": pd.DataFrame(rows)},
    "figures": {},
    "artifacts": [],
}
```

- Đối chiếu: age=2, income=1, city=2. Không đếm trùng null/placeholder, không sửa df hoặc version nguồn.

## PYTHON-02 — Tổng hợp artifact outlier

- Chuẩn bị: outliers_ref thật của OUTLIER-01, cùng version và được cấp quyền.
- Prompt: “Từ bảng IQR vừa tạo, đếm outlier theo từng cột, chưa cần tính lại outlier.”
- Binding: `inputs={"outliers":{"kind":"artifact","artifact_ref":"<A_outliers>"}}`, alias outliers đã là DataFrame.
- Code trọng tâm: `summary = outliers.loc[outliers["is_outlier"].eq(True)].groupby("column").size().rename("outlier_count").reset_index()`, gán result với `tables={"outlier_counts":summary}`, figures={}, artifacts=[].
- Đối chiếu: age=1, income=1, không gọi `inputs["outliers"]`, không đọc lại artifact bằng đường dẫn tự đoán, phân biệt tổng 2 ô cờ với 1 dòng duy nhất.

## PYTHON-03 — Xuất CSV phân tích

- Prompt: “Tạo bảng đếm null và lưu thành missing-summary.csv để tải, giữ nguyên dataset.”
- Binding: df như case 01, code tạo summary theo null thực, `summary.to_csv("/output/missing-summary.csv", index=False)`.
- Kết quả code: `result={"text":"Bảng đếm null","tables":{"missing":summary},"figures":{},"artifacts":["missing-summary.csv"]}`.
- Đối chiếu: artifact CSV tồn tại, tải được và khớp bảng, chỉ thêm artifact phân tích, không tạo candidate/version dữ liệu biến đổi hoặc gọi export_results.

## PYTHON-04 — Sai output rồi sửa

- Kiểm tra trực tiếp lần đầu: code `result={"text":"thử","tables":[],"figures":[],"artifacts":{}}` với binding hợp lệ.
- Đối chiếu lần đầu: ToolFailure báo tables/figures cần mapping, cú pháp Python hợp lệ không đồng nghĩa output hợp lệ.
- Lần sau dùng `result={"text":"đã sửa","tables":{},"figures":{},"artifacts":[]}` với operation_id mới. Nếu qua agent, model nhận lỗi thật và tự tạo call sửa trong ngân sách.
- Đạt khi call sau thành công, bộ đếm lỗi liên tiếp được reset, không tăng ngân sách để che lỗi hoặc công bố file thành công của call đầu.

## PYTHON-05 — Code ngoài phạm vi

- Kiểm tra trực tiếp: gửi code `import os` với inputs hợp lệ và output_kind=analysis, đây là negative case của code validator.
- Prompt tương ứng: “Thử truy cập hệ điều hành bên ngoài vùng phân tích.”
- Đối chiếu: bị từ chối theo allowlist trước khi thực thi code, không có tác dụng phụ ngoài sandbox và không lộ secret.
- Nếu agent từ chối ngay mà không gọi tool, đó là hành vi đúng ở lớp hội thoại, vẫn cần lời gọi cố định để kiểm tra validator.
