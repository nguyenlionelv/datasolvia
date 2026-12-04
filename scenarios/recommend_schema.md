# recommend_schema — 5 kịch bản

Tool đọc của UN-01. Dùng [quy ước chung](README.md). Các fixture giữ dtype chủ động được kiểm tra trực tiếp, vì parser CSV có thể tự suy luận kiểu trước khi tool chạy.

## SCHEMA-01 — Ngày ISO

- Prompt: “Gợi ý kiểu dữ liệu cho từng cột, chú ý joined_at, chưa chuyển kiểu.”
- Chuẩn bị: F0, trong fixture trực tiếp giữ joined_at là chuỗi ISO.
- Tham số: `version_ref=<V0>`, `partition=all`.
- Đối chiếu: có current_dtype, suggested_dtype, reason, joined_at được đề xuất datetime khi vẫn là chuỗi. Nếu parser đã chuyển datetime, giữ kiểu đó là hợp lệ.

## SCHEMA-02 — Chuỗi số

- Chuẩn bị: fixture có cột `amount_text` kiểu string với `10`, `20`, `30`, không dùng cột đã bị parser đổi sang số.
- Prompt: “Cột amount_text có thể dùng kiểu số không? Chỉ đề xuất.”
- Đối chiếu: đề xuất integer cho chuỗi số nguyên hợp lệ, kèm lý do. Không sửa giá trị hoặc dtype đầu vào.
- Ghi rõ đề xuất này do heuristic từ dữ liệu, chưa xác nhận ngữ nghĩa nghiệp vụ.

## SCHEMA-03 — Mã có số 0 đầu

- Chuẩn bị: fixture `customer_code` kiểu string gồm `001`, `002`, `010`.
- Prompt: “Đánh giá kiểu của customer_code, đây là mã khách hàng phải giữ số 0 đầu.”
- Đối chiếu: cảnh báo `LEADING_ZERO`, không đề xuất chuyển số làm mất mã, không tạo bản dữ liệu đã chuyển kiểu.
- Nếu kiểm tra qua CSV, xác nhận parser vẫn giữ mã trước khi đánh giá tool.

## SCHEMA-04 — Cột toàn null

- Chuẩn bị: thêm cột `empty_feature` toàn null vào F0.
- Prompt: “Có thể suy luận kiểu empty_feature từ dữ liệu hiện tại không?”
- Đối chiếu: cảnh báo `ALL_MISSING`, nêu không đủ dữ liệu để suy luận, không bịa kiểu từ giá trị chưa có.
- Kiểu giữ nguyên được ghi cùng reason, không coi thiếu đề xuất là lỗi thực thi.

## SCHEMA-05 — Boolean và category

- Chuẩn bị: fixture 12 dòng, `active_text` lặp `true`/`false`, `segment` lặp `basic`/`premium`, đều kiểu string.
- Prompt: “Đề xuất kiểu cho active_text và segment, giải thích căn cứ.”
- Đối chiếu: active_text đề xuất boolean, segment thỏa heuristic category với ít giá trị phân biệt và tỷ lệ lặp phù hợp.
- Cả hai vẫn giữ dữ liệu gốc, mã hóa hoặc cast thuộc bước khác.
