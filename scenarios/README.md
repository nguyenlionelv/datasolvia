# Kịch bản kiểm tra tool và UN-01

Bộ này gồm 55 kịch bản cho 11 tool, một luồng UN-01 tổng hợp và một hội thoại 12 cặp hỏi–đáp. Đây là kịch bản kiểm tra, chưa phải kết quả chạy thực tế hoặc test tự động.

## Cách sử dụng

- Mỗi mục có prompt, tham số trọng tâm và kết quả cần đối chiếu. Prompt gửi qua giao diện, tham số dùng khi kiểm tra trực tiếp ToolRegistry để cô lập hành vi của một tool.
- Agent có thể ghép nhiều tool. Đối chiếu trace để biết tool thực sự được gọi, một prompt không bảo đảm model chọn đúng một tool. Không có endpoint HTTP riêng cho từng tool.
- UN-01 hiện cho phép `profile_data`, `recommend_schema`, `test_statistics`, `detect_outliers`, `visualize_data`, `compare_versions` và `execute_python` với `output_kind=analysis`.
- `split_data`, `clean_data`, `engineer_features`, `export_results` kiểm tra trực tiếp với context hợp lệ. Luồng agent preparation/UI UN-02 còn phụ thuộc SYS-09, không đánh dấu đạt chỉ vì đã viết kịch bản.
- Với case lỗi, kiểm tra ToolFailure của lần gọi đó. Agent có thể sửa tham số rồi hoàn thành run, không đồng nhất lỗi tool với trạng thái cuối của run.
- Chạy mỗi case độc lập từ dữ liệu ban đầu, trừ các bước có yêu cầu tái sử dụng split/candidate/artifact. Ghi prompt, run_id, version, tham số thực tế, kết quả, lỗi và trạng thái đạt/chưa đạt/chưa chạy.

## Dữ liệu chung F0

Dữ liệu tổng hợp nhỏ, không phải dữ liệu cá nhân. Có thể chép khối sau thành CSV để upload. Với kiểm tra trực tiếp, tạo cùng bảng và giữ row ID nội bộ riêng với cột `id`.

```csv
id,age,income,city,joined_at,target,group_id
1,20,100,HN,2026-01-01,0,A
2,21,110,HCM,2026-01-02,1,A
3,22,,Unknown,2026-01-03,0,A
4,23,130,HN,2026-01-04,1,B
5,24,140,HCM,2026-01-05,0,B
6,25,150,HN,2026-01-06,1,B
7,26,160,HCM,2026-01-07,0,C
8,27,170,,2026-01-08,1,C
9,28,180,HN,2026-01-09,0,C
10,200,1000,HCM,2026-01-10,1,D
11,,200,HN,2026-01-11,0,D
12,,210,HCM,2026-01-12,1,D
```

Mốc đối chiếu độc lập từ CSV: 12 dòng, 7 cột, null ở `age=2`, `income=1`, `city=1`, chuỗi `Unknown` xuất hiện một lần ở `city`, target có 6 nhãn 0 và 6 nhãn 1. Với IQR factor 1.5, cả `age` và `income` đánh dấu dòng có `id=10`, số dòng duy nhất bị đánh dấu là 1, không cộng thành 2.

Các giá trị thiếu dạng chuỗi chỉ được tính theo chính sách người dùng đã xác nhận. `profile_data` hiện đếm null thực, `Unknown` không tự trở thành null. Giá trị hiếm hoặc outlier chưa đủ chứng minh là missing.

## Tham chiếu và điều kiện chung

- `<V0>`: version thật sau khi nhập F0, `<S>`: split_ref thật, `<V1>`: candidate/version thật tạo ở bước chuẩn bị, `<A>`: artifact_ref thật. Thay placeholder bằng ID hệ thống cấp.
- Tool đọc dữ liệu dùng `version_ref=<V0>`, `partition=all`, không truyền split_ref. Muốn đọc train/test thì truyền đúng cả split_ref và partition.
- Tool preparation dùng context `mode=preparation`, capability phù hợp và `RunDataContext(target="target", id_columns=("id",), ...)`. Các trường này do hệ thống cấp, không nhét vào arguments.
- Với `handoff=train_test`, chia trước khi preprocessing và truyền/reuse split đúng lineage. Với group/time, context phải xác nhận đúng `group_column`/`time_column`.
- Candidate chỉ dùng trong run sở hữu nó cho đến khi được công bố hợp lệ. Các case tạo rồi so sánh/xuất candidate giữ cùng run/context, không giả định SYS-09 đã commit được version.
- Giá trị thống kê/heuristic không ghi đáp án cố định nếu phụ thuộc dtype, split hoặc thư viện. So sánh với dữ liệu thực và fixture độc lập, không đo chất lượng classifier.

## Danh mục

| Tool / luồng | File |
| --- | --- |
| Profiling | [profile_data.md](profile_data.md) |
| Gợi ý schema | [recommend_schema.md](recommend_schema.md) |
| Thống kê | [test_statistics.md](test_statistics.md) |
| Outlier | [detect_outliers.md](detect_outliers.md) |
| Biểu đồ | [visualize_data.md](visualize_data.md) |
| Chia tập | [split_data.md](split_data.md) |
| Làm sạch | [clean_data.md](clean_data.md) |
| Tạo đặc trưng | [engineer_features.md](engineer_features.md) |
| So sánh | [compare_versions.md](compare_versions.md) |
| Xuất kết quả | [export_results.md](export_results.md) |
| Python | [execute_python.md](execute_python.md) |
| UN-01 tổng hợp | [un01_end_to_end.md](un01_end_to_end.md) |
| Hội thoại dài | [un01_long_conversation.md](un01_long_conversation.md) |
