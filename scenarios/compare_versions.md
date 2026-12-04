# compare_versions — 5 kịch bản

Tool đọc của UN-01. Dùng [quy ước chung](README.md). Case có biến đổi chuẩn bị candidate trong cùng run kiểm tra hoặc dùng version đã được công bố hợp lệ, UN-01 không tự tạo các biến đổi này.

## COMPARE-01 — Cùng một version

- Prompt: “So sánh version hiện tại với chính nó.”
- Tham số: `before_ref=<V0>`, `after_ref=<V0>`.
- Đối chiếu: before/after đều 12 dòng, 7 cột, added/removed rows và columns bằng 0, target_changed_cells=0.
- Không báo thay đổi giả chỉ vì hai artifact có ID khác nhau.

## COMPARE-02 — Missing giảm sau cleaning

- Chuẩn bị: V1 từ CLEAN-02, chỉ điền city null bằng Missing.
- Prompt: “So sánh V0 và V1 về missing, số dòng và target.”
- Tham số: `before_ref=<V0>`, `after_ref=<V1>`.
- Đối chiếu: city missing giảm từ 1 xuống 0, age/income không đổi, số dòng giữ 12, target_changed_cells=0. Unknown vẫn hiện diện.

## COMPARE-03 — Thêm feature

- Chuẩn bị: candidate có feature income_per_age theo FEATURE-04, giữ hai cột nguồn.
- Prompt: “Phiên bản sau có thêm hoặc mất cột nào?”
- Tham số: before là version trước bước feature, after là candidate của bước đó.
- Đối chiếu: added_columns=1 với đúng tên mới trong bảng, removed_columns=0. Kiểm tra row ID và target, không so sánh bằng vị trí sau khi sắp xếp tùy ý.

## COMPARE-04 — Loại dòng

- Chuẩn bị: before là fixture 13 dòng của CLEAN-03, after là candidate đã loại id 13.
- Prompt: “Báo dòng đã bị loại và target có bị thay đổi không.”
- Đối chiếu: before_rows=13, after_rows=12, removed_rows=1, cảnh báo mất dòng/target liên quan được phản ánh đúng. Target của row ID còn lại không bị thay đổi.
- Phân biệt mất dòng chứa target với sửa nhãn của cùng một row ID.

## COMPARE-05 — Tham chiếu khác dataset

- Chuẩn bị: V0 thuộc dataset A, V_other thuộc dataset B, context chỉ cấp quyền A.
- Prompt: “So sánh version hiện tại với một version của dataset khác.”
- Lời gọi lỗi cố định: `before_ref=<V0>`, `after_ref=<V_other>`.
- Đối chiếu: từ chối tham chiếu không thuộc phạm vi, không đọc dữ liệu B hoặc phát bảng so sánh giả. Trên UI, agent phải giải thích giới hạn thay vì tự đổi quyền.
