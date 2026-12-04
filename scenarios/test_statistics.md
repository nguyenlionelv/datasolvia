# test_statistics — 5 kịch bản

Tool đọc của UN-01. Dùng [F0 và quy ước chung](README.md). Mọi kết luận lấy từ results_ref thật, cỡ mẫu nhỏ phải được nêu khi diễn giải.

## STATS-01 — Describe

- Prompt: “Thống kê mô tả age và income, gồm phân vị 25%, 50%, 75%.”
- Tham số: `method=describe`, `columns=["age","income"]`, `parameters={"percentiles":[0.25,0.5,0.75]}`.
- Đối chiếu: số quan sát không null lần lượt 10 và 11, mean/min/max/phân vị tính trên từng cột sau loại null.
- Đạt khi không điền missing ngầm và không dùng một số mẫu chung cho cả hai cột.

## STATS-02 — Pearson

- Prompt: “Tính Pearson giữa age và income, bỏ các cặp thiếu, alpha 0.05.”
- Tham số: `method=pearson`, `columns=["age","income"]`, `parameters={"nan_policy":"omit","alpha":0.05}`.
- Đối chiếu: chỉ 9 cặp đầy đủ tham gia, coefficient và p-value khớp phép tính độc lập trên đúng các cặp đó.
- Diễn giải tương quan, không suy ra quan hệ nhân quả.

## STATS-03 — Spearman

- Prompt: “Tính tương quan Spearman của age và income, so với kết quả Pearson vừa có.”
- Tham số: `method=spearman`, cùng cột và `nan_policy=omit`.
- Đối chiếu: dùng 9 cặp đầy đủ, kết quả phản ánh thứ hạng. Nếu có dùng kết quả Pearson cũ, phải cùng version/phạm vi.
- Không khẳng định hai hệ số bằng nhau hoặc mô hình tốt hơn trước khi tính.

## STATS-04 — Chi-square

- Prompt: “Kiểm tra liên hệ giữa city và target bằng chi-square, bỏ null, alpha 0.05.”
- Tham số: `method=chi_square`, `columns=["city","target"]`, `parameters={"nan_policy":"omit","alpha":0.05,"correction":true}`.
- Đối chiếu: lập bảng chéo từ 11 dòng city không null, Unknown vẫn là một nhãn. Kết quả và cảnh báo ô có expected count nhỏ được phản ánh đúng.
- Kết luận thận trọng với fixture nhỏ, không tự gộp nhãn hiếm để thay đổi kiểm định.

## STATS-05 — Welch t-test

- Prompt: “So sánh income giữa target 0 và 1 bằng Welch t-test, hai phía, alpha 0.05.”
- Tham số: `method=welch_t`, `columns=["income","target"]`, `parameters={"groups":[0,1],"nan_policy":"omit","alternative":"two-sided","alpha":0.05}`.
- Đối chiếu: 5 quan sát income hợp lệ ở nhóm 0 và 6 ở nhóm 1, statistic/p-value khớp hai nhóm này.
- Không dùng kiểm định giả định phương sai bằng nhau thay cho Welch.
