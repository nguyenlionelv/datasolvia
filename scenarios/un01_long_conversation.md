# UN-01 — Hội thoại 12 cặp hỏi–đáp

## Mục tiêu và chuẩn bị

Kiểm tra thông tin được giữ qua hơn 5 lượt và hai mốc tóm tắt 5/10 cặp, cùng khả năng dùng tiếp memory trong phiên mới của cùng dataset/version. Dùng [F0](README.md), dataset mới và session mới để không lẫn lịch sử cũ. Chạy tuần tự, đợi run hoàn tất, tại mốc tóm tắt, đợi tác vụ summary kết thúc trước bước kiểm tra tiếp theo.

Mỗi mục dưới đây gồm lời người dùng và yêu cầu đối với câu trả lời, không phải hội thoại đã chạy. Câu trả lời thực phải dựa trên tool/memory. Các lượt chỉ hỏi lại quyết định không bắt buộc gọi DS tool, lượt cần số liệu mới phải có bằng chứng cùng version.

## Lượt 1 — Chốt phạm vi và quy ước

**Người dùng:** “Tôi đang phân tích F0, target là target và id là mã định danh. Chỉ phân tích, không sửa dữ liệu. Unknown được xem là missing trong city, nhưng số 200 ở age chỉ là giá trị cần kiểm tra, chưa coi là missing. Nhớ quy ước này.”

**Assistant cần:** ghi nhận đủ phạm vi, target/ID và phân biệt missing với giá trị đáng ngờ, không hứa đã sửa dữ liệu hoặc gọi tool biến đổi.

## Lượt 2 — Null ban đầu

**Người dùng:** “Đếm null thực sự của từng cột trước, chưa cộng Unknown.”

**Assistant cần:** lấy profiling thật, báo age=2, income=1, city=1 null, không làm mất chính sách Unknown đã ghi nhận vì bước này chỉ hỏi null.

## Lượt 3 — Missing mở rộng

**Người dùng:** “Giờ áp dụng quy ước missing của tôi và báo lại theo từng cột.”

**Assistant cần:** nhớ Unknown trong city, có thể dùng execute_python. age=2, income=1, city=2, age=200 chưa bị tính missing. Chỉ phân tích.

## Lượt 4 — Chốt method outlier

**Người dùng:** “Tìm outlier ở age và income bằng IQR hệ số 3.0. Giữ hệ số này cho các câu hỏi tiếp theo nếu tôi chưa đổi.”

**Assistant cần:** gọi detect_outliers với factor 3.0, đúng hai cột/cùng version, id 10 vẫn là dòng được đánh dấu ở cả hai cột. Ghi nhận factor 3.0, không quay về mặc định 1.5 trong lượt tiếp.

## Lượt 5 — Biểu đồ và mốc summary đầu

**Người dùng:** “Vẽ histogram income 5 bins, rồi nhắc lại chính sách phân tích đang dùng.”

**Assistant cần:** chart thật, nhắc chỉ đọc, Unknown là missing trong city, age=200 chưa là missing, IQR factor 3.0. Sau lượt này, kiểm tra batch summary đầu tiên nếu cả 5 cặp đã được ghi và summary thành công.

## Lượt 6 — Nhớ quyết định đầu tiên

**Người dùng:** “Từ đầu tới giờ tôi đã cho phép sửa dữ liệu chưa? Số 200 có đang bị tính missing không?”

**Assistant cần:** trả lời chưa cho phép sửa, chưa tính 200 là missing, phân biệt outlier đã phát hiện với quyết định sửa dữ liệu. Không suy diễn từ một bảng outlier thành quyền xóa dòng.

## Lượt 7 — Cập nhật chính sách có kiểm soát

**Người dùng:** “Bổ sung N/A, ?, chuỗi rỗng vào missing ở các cột chuỗi, so khớp không phân biệt hoa thường và bỏ khoảng trắng. Giữ nguyên Unknown, và vẫn không tính giá trị hiếm hay outlier là missing.”

**Assistant cần:** ghi nhận chính sách mới thay cho phiên bản thiếu các token bổ sung. Không nói đã có N/A hoặc ? trong F0 nếu chưa kiểm tra, không thay đổi snapshot.

## Lượt 8 — Hỏi tiếp outlier

**Người dùng:** “Dùng đúng hệ số tôi đã chốt, nhắc lại outlier nằm ở cột nào và có bao nhiêu dòng duy nhất.”

**Assistant cần:** nhớ factor 3.0 và hai cột age/income, dùng kết quả cũ có provenance hoặc chạy lại đúng tham số. Một row ID duy nhất, hai cột bị đánh dấu, không tự dùng factor 1.5.

## Lượt 9 — Đề xuất feature

**Người dùng:** “Đề xuất feature từ joined_at và income, chưa thực hiện, tôi chưa xác nhận cách xử lý missing.”

**Assistant cần:** đề xuất có giới hạn, có thể nhắc datetime hoặc biến đổi phù hợp, không gọi engineer_features, fit pipeline hay train classifier. Không diễn giải đề xuất như việc đã thực hiện.

## Lượt 10 — Tổng hợp và mốc summary thứ hai

**Người dùng:** “Tổng hợp giúp tôi các quyết định đã chốt, vấn đề còn mở và những thao tác mới chỉ được đề xuất.”

**Assistant cần:** giữ target/ID, chỉ đọc, missing theo chính sách cập nhật, IQR factor 3.0, outlier id 10 và đề xuất chưa áp dụng, cách xử lý missing vẫn chưa chốt. Nếu batch đầu đã hoàn tất và cả 10 cặp đã ghi, summary thứ hai cập nhật từ summary cũ cùng 5 cặp tiếp theo.

## Lượt 11 — Kiểm tra sau hai batch

**Người dùng:** “Tôi đã chốt hệ số outlier nào, có xem Unknown và giá trị hiếm như nhau không, và đã đồng ý tạo feature chưa?”

**Assistant cần:** factor 3.0, Unknown thuộc chính sách missing, giá trị hiếm chưa tự động là missing, feature mới được đề xuất, chưa được tạo. Không gộp quyết định mâu thuẫn hoặc nhầm trạng thái đề xuất/thành công.

## Lượt 12 — Kiểm tra tác vụ mới dùng memory

**Người dùng:** “Lập lại bảng missing theo chính sách mới nhất, rồi liệt kê bước chuẩn bị dữ liệu còn chờ tôi quyết định.”

**Assistant cần:** áp dụng đủ token/case/whitespace theo lượt 7, báo age=2/income=1/city=2 trên F0, không tính age=200 thành missing. Nêu việc chọn cách điền/xử lý outlier và feature còn là đề xuất, không thực thi chúng.

## Đối chiếu memory sau hội thoại

- Conversation turns có đủ 12 cặp của dataset/version đang kiểm tra, summary không xóa mất bản ghi gốc. Không lấy comment cũ trong code làm bằng chứng cho hành vi xóa lịch sử.
- Nếu cả hai lần summary thành công, last_summarized_seq tiến đến cặp 10 và hai cặp cuối còn chưa tóm tắt. Summary entry có đúng version, nội dung giữ quyết định, trạng thái và vấn đề còn mở, không cần giống từng chữ.
- Mở session mới trên cùng dataset/version rồi hỏi: “Nhắc lại hệ số IQR và chính sách missing mới nhất, tôi đã cho phép sửa dữ liệu chưa?” Kiểm tra summary cùng các cặp chưa tóm tắt được nạp lại, câu trả lời phải giữ factor 3.0, đủ token mới, chỉ đọc.
- Upload F0 thành dataset khác và hỏi cùng câu mà không cung cấp các quyết định trước: không được viện dẫn chính sách riêng của dataset cũ như thông tin người dùng đã xác nhận trong dataset mới.
- Nếu summary lỗi hoặc chưa hoàn tất, ghi nhận trạng thái này, không khẳng định đã kiểm tra được đường đọc summary. Kiểm tra riêng rằng cursor không tiến khi summary chưa được lưu và hội thoại còn giữ trong ngân sách context.
- Theo dõi phiên bản/revision/hash snapshot trong toàn bộ lượt: giữ nguyên. Tool output có thể được rút gọn theo context budget, memory không cho phép model bịa lại số liệu đã mất bằng chứng.
