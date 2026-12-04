# visualize_data — 5 kịch bản

Tool đọc/tạo artifact của UN-01. Dùng [F0 và quy ước chung](README.md). Một lần gọi tạo một chart, một câu trả lời có thể thu thập nhiều chart.

## CHART-01 — Histogram

- Prompt: “Vẽ histogram income với 5 bins, trục tung là số quan sát.”
- Tham số: `chart_type=histogram`, `columns=["income"]`, `parameters={"bins":5,"normalization":"count"}`.
- Đối chiếu: dùng 11 giá trị không null, tổng count bằng 11. Có figure JSON, ảnh và metadata nguồn dữ liệu thật.
- Ảnh tải được và không phải đường dẫn host, nếu xuất ảnh lỗi phải báo đúng lỗi thay vì tạo link giả.

## CHART-02 — Box theo nhóm

- Prompt: “Vẽ boxplot income theo city, hiển thị các điểm outlier.”
- Tham số: `chart_type=box`, `columns=["income"]`, `group_by=["city"]`, `parameters={"points":"outliers"}`.
- Đối chiếu: giá trị/nhóm/missing khớp chính sách được chart metadata ghi nhận, thể hiện id 10 thuộc HCM với income 1000.
- Không đồng nhất quy tắc hiển thị outlier của boxplot với mọi method detect_outliers.

## CHART-03 — Scatter lấy mẫu tái lập

- Prompt: “Vẽ scatter age và income, lấy tối đa 5 điểm với seed 42.”
- Tham số: `chart_type=scatter`, `columns=["age","income"]`, `parameters={"max_points":5,"seed":42}`.
- Đối chiếu: bỏ cặp thiếu trước lấy mẫu, source/used rows và sampling được khai báo. Lặp lại cùng môi trường cho cùng mẫu.
- Không khẳng định toàn bộ 9 cặp hợp lệ đều xuất hiện khi chỉ vẽ 5 điểm.

## CHART-04 — Bar count

- Prompt: “Đếm số dòng theo city và vẽ bar chart, top 10.”
- Tham số: `chart_type=bar`, `columns=["city"]`, `parameters={"aggregation":"count","top_k":10,"include_other":true}`.
- Đối chiếu: HN 5, HCM 5, Unknown 1, một dòng city null được xử lý theo chính sách/cảnh báo thực của chart.
- Unknown là nhãn đang có, không âm thầm cộng vào null hoặc loại bỏ theo giả định nghiệp vụ.

## CHART-05 — Hai biểu đồ trong một yêu cầu

- Prompt: “Cho tôi histogram income 5 bins và heatmap Pearson giữa age, income trong cùng câu trả lời.”
- Lời gọi mong đợi: histogram như case 01 và `chart_type=heatmap`, `columns=["age","income"]`, `parameters={"kind":"correlation","method":"pearson"}`.
- Đối chiếu: hai ChartData riêng, artifact ID/link ảnh riêng, biểu đồ sau không ghi đè biểu đồ trước.
- Có thể gọi thêm tool hỗ trợ nếu cần, nhưng không tạo version biến đổi và không chỉ trả biểu đồ cuối.
