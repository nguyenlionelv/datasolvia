# split_data — 5 kịch bản

Kiểm tra trực tiếp ToolRegistry ở preparation, chưa chạy qua agent/UI UN-02. Dùng [F0 và context chung](README.md), target=target, ID=id. Mỗi case bắt đầu độc lập, không preprocessing trước split.

## SPLIT-01 — Random tái lập

- Prompt tương ứng khi có UN-02: “Chia ngẫu nhiên 25% test, seed 42, giữ target và ID.”
- Tham số: `version_ref=<V0>`, `strategy=random`, `test_size=0.25`, `seed=42`.
- Đối chiếu: 9 train, 3 test, hai tập row ID không giao nhau, hợp bằng đầu vào. Hai lần cùng seed cho cùng tập ID.
- Không đòi random phải có tỷ lệ lớp đúng bằng tỷ lệ toàn bảng.

## SPLIT-02 — Stratified theo target

- Prompt: “Chia stratified theo target, test 50%, seed 42.”
- Tham số: `strategy=stratified`, `test_size=0.5`, `seed=42`, target lấy từ scope, không truyền thêm target ngoài schema.
- Đối chiếu: 6 train, 6 test, mỗi tập 3 nhãn 0 và 3 nhãn 1. Row ID, target và dữ liệu vẫn thẳng hàng.
- Chỉ tạo split artifact, không tự điền missing hoặc fit transformer.

## SPLIT-03 — Group không rò nhóm

- Chuẩn bị: scope xác nhận `group_column="group_id"`.
- Prompt: “Chia theo group_id, 25% test, seed 42, cùng nhóm phải ở cùng tập.”
- Tham số: `strategy=group`, `group_column=group_id`, `test_size=0.25`, `seed=42`.
- Đối chiếu: nhóm train/test không giao nhau, F0 có 4 nhóm bằng nhau nên một nhóm gồm 3 dòng vào test. Không tự đổi sang random hoặc stratified.

## SPLIT-04 — Time đúng thứ tự

- Chuẩn bị: fixture F0 với joined_at đã là datetime không null, scope xác nhận `time_column="joined_at"`. Chuỗi ngày sau upload chưa chắc đã là datetime.
- Prompt: “Lấy 25% dữ liệu mới nhất làm test theo joined_at.”
- Tham số: `strategy=time`, `time_column=joined_at`, `test_size=0.25`.
- Đối chiếu: id 1–9 ở train, 10–12 ở test, thời gian train trước test. Seed không quyết định thứ tự của strategy này, không shuffle.

## SPLIT-05 — Stratified bất khả thi

- Chuẩn bị: fixture chỉ có một quan sát nhãn 1, các dòng còn lại nhãn 0.
- Prompt: “Chia stratified với test 25%, seed 42.”
- Tham số: `strategy=stratified`, `test_size=0.25`, `seed=42`.
- Đối chiếu: ToolFailure mô tả dữ liệu không đáp ứng chia lớp, không tự fallback strategy, không trả split thành công rỗng hoặc chồng ID.
