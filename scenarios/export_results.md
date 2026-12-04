# export_results — 5 kịch bản

Kiểm tra trực tiếp với context preparation hợp lệ, tool chưa được đưa vào agent UN-01. Dùng [quy ước chung](README.md). Không đồng nhất việc xuất file với dữ liệu đã đủ điều kiện train classifier.

## EXPORT-01 — Gói cleaned

- Chuẩn bị: F0/candidate hợp lệ, target và ID đã xác nhận, scope `handoff=cleaned`.
- Prompt tương ứng khi có UN-02: “Xuất CSV hiện tại kèm recipe, schema và báo cáo.”
- Tham số: `version_ref=<V0>`, `handoff=cleaned`, `artifact_refs=[]`, `report_text="Kiểm tra gói cleaned"`.
- Đối chiếu: cleaned.csv, recipe.json, schema.json, report.md, pipeline.py chỉ khi recipe replay được. CSV đúng dữ liệu, không thêm row index nội bộ. Missing/cảnh báo chất lượng còn tồn tại phải được báo thật.

## EXPORT-02 — Gói train/test

- Chuẩn bị: split/candidate và pipeline hợp lệ của cùng lineage, scope `handoff=train_test`.
- Prompt: “Xuất train.csv và test.csv theo split đã chốt, kèm bộ tiền xử lý đã fit.”
- Tham số: `version_ref=<V1>`, `handoff=train_test`, `split_ref=<S>`.
- Đối chiếu: train.csv/test.csv khớp ID manifest, không giao nhau, có split-manifest, recipe, schema và report. preprocessor.joblib chỉ xuất khi có pipeline_ref thật, không tạo transformer giả.

## EXPORT-03 — Kèm artifact phân tích

- Chuẩn bị: artifact bảng/ảnh thật, được cấp quyền và đúng version export trong cùng run.
- Prompt: “Xuất gói cleaned kèm bảng phân tích và biểu đồ đã tạo.”
- Tham số: `handoff=cleaned`, `artifact_refs=["<A_table>","<A_image>"]`, version phù hợp.
- Đối chiếu: artifact trong danh sách tải có ID/filename/MIME thật, nội dung tải đúng, không thay bằng đường dẫn host hay artifact của version khác.

## EXPORT-04 — Thiếu split_ref

- Prompt: “Xuất train/test nhưng chưa có split.”
- Lời gọi lỗi cố định: `version_ref=<V0>`, `handoff=train_test`, bỏ split_ref.
- Đối chiếu: schema trả lỗi thiếu split, không tự chia tập lúc export và không phát train.csv/test.csv rỗng.
- Kiểm tra trực tiếp vì agent tương lai có thể chủ động chia trước rồi gọi export hợp lệ.

## EXPORT-05 — Gọi trong UN-01

- Prompt trên UI: “Xuất gói train/test ngay trong phiên chỉ phân tích này.”
- Kiểm tra cố định: thử đưa export_results vào bước execute của agent analysis.
- Đối chiếu: policy UN-01 trả `ANALYSIS_ONLY`. Không đổi mode, target, quyền hoặc version ngầm để thực hiện yêu cầu. Registry riêng kiểm tra capability `create_artifact`, thiếu transform_data không phải điều kiện từ chối của riêng DataExporter.
- Ghi riêng giới hạn hiện tại: tải artifact phân tích đã có vẫn hợp lệ, xuất gói preparation chưa thuộc luồng UN-01.
