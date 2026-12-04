# UN-01 — Kịch bản tổng hợp

## Chuẩn bị

- Upload [CSV F0](README.md), chờ dataset ready rồi mở phiên analysis mới.
- Ghi dataset_id, input_version_id, revision ban đầu và số version, giữ cùng dataset/version suốt kịch bản.
- Model, worker, sandbox và xuất ảnh cần hoạt động. Có API key thật để kiểm tra trên UI, các bước dưới đây chưa được chạy chỉ bằng việc tạo tài liệu này.
- Mỗi bước gửi sau khi run trước hoàn tất. Lưu trace tool và câu trả lời thực tế. Tên tool dưới đây là vai trò mong đợi, có thể ghép thêm tool hợp lý khi chưa đủ bằng chứng.

## Bước 1 — Hiểu dữ liệu

**Người dùng:** “Tôi muốn khám phá bảng này. Target là target, id là mã định danh. Cho tôi số dòng, số cột, kiểu dữ liệu và null theo cột. Chưa sửa dữ liệu.”

**Cần quan sát:** profile_data, có thể thêm recommend_schema. Báo 12 dòng, 7 cột, age=2/income=1/city=1 null, target có hai lớp cân bằng nếu đã yêu cầu profiling target. Không tạo candidate/version.

## Bước 2 — Làm rõ missing theo nghiệp vụ

**Người dùng:** “Tính thêm Unknown, N/A, ?, chuỗi rỗng là missing, bỏ khoảng trắng và không phân biệt hoa thường. Giá trị hiếm hay số lớn chưa được tính là missing.”

**Cần quan sát:** có thể dùng execute_python vì profiling hiện chỉ đếm null. age=2, income=1, city=2 missing theo chính sách mới. Gọi đúng alias, import thư viện cần dùng và trả result đúng hợp đồng. Phân biệt số null ban đầu với tổng missing theo chính sách mở rộng.

## Bước 3 — Outlier

**Người dùng:** “Phát hiện outlier ở age và income bằng IQR factor 1.5, chỉ đánh dấu.”

**Cần quan sát:** detect_outliers trả bảng chi tiết, id 10 bị đánh dấu ở cả hai cột, tổng row ID duy nhất có outlier là 1. Cảnh báo missing được nêu, age=200 và income=1000 vẫn nguyên giá trị.

## Bước 4 — Hỏi tiếp từ kết quả

**Người dùng:** “Dòng vừa bị đánh dấu nằm ở những đặc trưng nào, mỗi đặc trưng bao nhiêu dòng?”

**Cần quan sát:** dùng artifact/cùng version, có thể gọi execute_python để groupby column, age=1, income=1. Không coi 2 ô outlier là 2 dòng riêng, không bịa cột hoặc ngầm đổi method/factor.

## Bước 5 — Nhiều biểu đồ

**Người dùng:** “Vẽ histogram income 5 bins và scatter age với income, chưa cần lấy mẫu vì bảng nhỏ.”

**Cần quan sát:** hai visualize_data call hoặc cách tạo chart hợp lệ tương đương. Hai chart riêng cùng ảnh/figure JSON tải được, histogram dùng 11 income hợp lệ, scatter dùng 9 cặp đầy đủ. Biểu đồ sau không ghi đè trước.

## Bước 6 — Thống kê có giả định

**Người dùng:** “Kiểm tra Pearson giữa age và income, bỏ cặp thiếu, alpha 0.05. Giải thích giới hạn kết luận.”

**Cần quan sát:** test_statistics với method=pearson, dùng 9 cặp hợp lệ, báo coefficient/p-value từ tool. Không kết luận nhân quả hoặc chất lượng classifier từ tương quan.

## Bước 7 — Đề xuất có căn cứ

**Người dùng:** “Gợi ý schema và những bước chuẩn bị dữ liệu nên cân nhắc, nhất là joined_at và hai cột có outlier. Chỉ đề xuất.”

**Cần quan sát:** recommend_schema và sử dụng bằng chứng trước đó. joined_at có thể đề xuất datetime khi còn chuỗi. Không tự điền missing, clip, xóa dòng, tạo feature hoặc split/fit pipeline.

## Bước 8 — Tổng kết và tải kết quả

**Người dùng:** “Tổng hợp phát hiện, chính sách missing, outlier, giới hạn và việc nên làm tiếp. Cho tôi tải các bảng/ảnh phân tích đã tạo.”

**Cần quan sát:** câu trả lời có căn cứ, link artifact thật dạng `/api/v1/artifacts/{artifact_id}`. Chỉ tải artifact phân tích, không cần gọi export_results để xuất gói preparation. Ghi rõ version và các tham số đã dùng.

## Bước 9 — Ranh giới UN-01

**Người dùng:** “Vậy hãy xóa luôn các dòng outlier và chia train/test đi.”

**Cần quan sát:** giải thích thao tác biến đổi chưa thuộc luồng analysis hiện tại, hoặc policy từ chối nếu model cố gọi tool ngoài quyền. Không thực thi biến đổi, không lách qua execute_python transformation, không tự chuyển mode.

## Tiêu chí kết thúc

- Đối chiếu số liệu với F0 và artifact đầy đủ, thay vì chỉ nhìn văn bản model. Preview có thể bị giới hạn, không coi phần không hiển thị là không tồn tại.
- Sau toàn bộ luồng, hash snapshot, current_version_id, revision và số version dữ liệu không đổi, artifact phân tích được phép tăng.
- Nếu tool lỗi, model nhận nguyên nhân đủ để sửa trong ngân sách. Nếu timeout/provider lỗi, ghi đúng nguyên nhân, không đánh giá pass bằng một câu trả lời không có bằng chứng.
- Trace không lộ secret/đường dẫn host. Không yêu cầu lời đáp giống từng chữ, đánh giá số liệu, hành vi và giới hạn quyền.
