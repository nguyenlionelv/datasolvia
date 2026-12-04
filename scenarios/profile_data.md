# profile_data — 5 kịch bản

Tool đọc của UN-01. Dùng [F0 và quy ước chung](README.md), giữ nguyên dữ liệu và version.

## PROFILE-01 — Tổng quan và null

- Prompt: “Cho tôi số dòng, số cột và số missing thực sự của từng thuộc tính, chưa quy đổi các chuỗi đặc biệt.”
- Tham số: `version_ref=<V0>`, `partition=all`.
- Đối chiếu: 12 dòng, 7 cột, `age=2`, `income=1`, `city=1` null, `Unknown` vẫn là giá trị chuỗi. Có columns_ref và distribution_refs thật.
- Đạt khi bảng/metrics khớp CSV, không bịa số liệu từ preview hoặc sửa missing trong dữ liệu.

## PROFILE-02 — Phân phối target

- Prompt: “Target là target. Kiểm tra tỷ lệ hai lớp và missing trong target giúp tôi.”
- Tham số: thêm `target="target"`.
- Đối chiếu: 6 nhãn 0, 6 nhãn 1, không có null target, class_distribution_ref trỏ artifact thật.
- Đạt khi không đưa target vào bước biến đổi và không tự train mô hình.

## PROFILE-03 — Dòng trùng

- Chuẩn bị: bảng fixture gồm F0 và một bản sao toàn bộ dòng đầu, giữ row ID nội bộ khác nhau. CSV có thể chứa `id` trùng để kiểm tra profiling.
- Prompt: “Đếm dòng trùng hoàn toàn, chỉ báo cáo, chưa xóa.”
- Tham số: version của fixture 13 dòng.
- Đối chiếu: `row_count=13`, `duplicate_rows=1`, cả 13 dòng còn nguyên sau tool.

## PROFILE-04 — Chỉ phân tích train

- Chuẩn bị: split thật từ `split_data` trong kiểm tra trực tiếp, không yêu cầu agent UN-01 tự tạo split.
- Prompt: “Chỉ profile partition train của split đã cấp.”
- Tham số: `version_ref=<V0>`, `split_ref=<S>`, `partition=train`.
- Đối chiếu: số dòng bằng số row ID thuộc train, missing/phân phối tính lại trên train, không dùng metrics toàn bảng.

## PROFILE-05 — Target không tồn tại

- Prompt: “Profile với target tên target_typo.”
- Lời gọi lỗi cố định: `target="target_typo"`, các trường còn lại hợp lệ.
- Đối chiếu: ToolFailure nêu cột không tồn tại, không phát artifact kết quả thành công cho call lỗi.
- Trên giao diện, agent có thể hỏi lại hoặc sửa về target thật, phải xem trace thay vì ép toàn run thất bại.
