# Tổng quan và Business Requirements — Data Analysis AI Agent

| Thuộc tính | Nội dung |
| --- | --- |
| Tên làm việc | Automated Data Analysis & Explainable AI Agent |
| Phiên bản tài liệu | 1.0 |
| Trạng thái | Đã chốt nền tảng yêu cầu và phạm vi phiên bản đầu tiên |
| Ngày tạo | 16/11/2026 |
| Ngày cập nhật | 16/11/2026 |
| Cơ sở xây dựng | Định hướng trong tài liệu architecture hiện có và trao đổi về nhu cầu người dùng |

## 1. Mục đích tài liệu

Tài liệu xác định nền tảng của dự án: vấn đề cần giải quyết, người dùng mục tiêu, giá trị mang lại, mục tiêu, yêu cầu nghiệp vụ và phạm vi ở mức tổng quan. Các nội dung nền tảng đã được thống nhất và là cơ sở để tiếp tục xác định yêu cầu chức năng, yêu cầu phi chức năng và kiến trúc.

Các quyết định về chức năng chi tiết, công nghệ, thiết kế hệ thống, phân công và lịch triển khai sẽ được xác định ở những bước sau. Các giới hạn thử nghiệm và tiêu chí cần đo lường được phân biệt với năng lực đã được kiểm chứng của sản phẩm.

Tài liệu này xác định nền tảng nghiệp vụ. [Yêu cầu chức năng, kiến trúc và tech stack](</D:/Users/BuiTrongNguyen/CodexProject/Data Analysis AI Agent/docs/system-design.md>) cụ thể hóa phạm vi đã thống nhất thành các quyết định triển khai cho phiên bản đầu tiên. Khi thay đổi phạm vi, cần cập nhật hai tài liệu cho nhất quán. [Architecture ban đầu](</D:/Users/BuiTrongNguyen/CodexProject/Data Analysis AI Agent/docs/architecture.md>) được giữ riêng làm tài liệu tham khảo.

## 2. Tổng quan dự án

Data Analysis AI Agent là trợ lý AI hỗ trợ người dùng khám phá, trực quan hóa, phân tích và chuẩn bị dữ liệu theo nhu cầu thông qua tương tác bằng ngôn ngữ tự nhiên.

Phiên bản đầu tiên phục vụ **Data Scientist sử dụng cá nhân**, làm việc với **một bảng dữ liệu đầu vào CSV** và tập trung vào việc chuẩn bị dữ liệu cho **bài toán phân loại nhị phân**. Dữ liệu sau xử lý được xuất dưới định dạng CSV, kèm giải thích và thông tin để tái lập quá trình xử lý.

Dự án có hai hướng sử dụng cốt lõi:

1. **Hiểu và khai thác dữ liệu:** giúp người dùng tìm hiểu đặc điểm dữ liệu, phát hiện vấn đề, phân tích theo câu hỏi và nhận đề xuất đặc trưng có căn cứ.
2. **Chuẩn bị dữ liệu cho mô hình:** tự động thực hiện làm sạch, tiền xử lý và feature engineering phù hợp với yêu cầu, giải thích các thay đổi và xuất dữ liệu CSV để sử dụng trong quá trình huấn luyện mô hình phân loại nhị phân.

Người dùng có thể sử dụng từng hướng độc lập. Một yêu cầu khám phá hoặc phân tích dữ liệu không mặc nhiên dẫn đến việc biến đổi dữ liệu.

“Explainable” trong định hướng hiện tại tập trung vào việc giải thích kết quả phân tích, lý do đề xuất và tác động của các bước xử lý dữ liệu. Nhu cầu giải thích dự đoán của một mô hình cụ thể sẽ được xem xét riêng khi có yêu cầu phù hợp.

## 3. Vấn đề cần giải quyết

Người làm phân tích hoặc xây dựng mô hình thường phải thực hiện nhiều công việc trước khi có thể sử dụng dữ liệu:

- Tìm hiểu cấu trúc, ý nghĩa và chất lượng dữ liệu.
- Phát hiện dữ liệu thiếu, trùng lặp, sai định dạng hoặc có giá trị bất thường.
- Chọn thống kê và biểu đồ phù hợp để trả lời câu hỏi phân tích.
- Cân nhắc phương pháp làm sạch, tiền xử lý và tạo đặc trưng.
- Kiểm tra tác động của các thay đổi và chuẩn bị đầu ra để tiếp tục làm mô hình.

Các công việc này có thể đòi hỏi nhiều thao tác thủ công, kỹ năng lập trình và kiến thức Data Science. Khi các quyết định xử lý không được ghi nhận đầy đủ, người dùng cũng gặp khó khăn trong việc giải thích, kiểm tra và thực hiện lại quy trình.

Dự án hướng tới hỗ trợ những công việc trên theo mục tiêu và ngữ cảnh do người dùng cung cấp. Trong phiên bản hiện tại, yêu cầu chuẩn bị dữ liệu cho phép hệ thống tự động xử lý và xuất kết quả, đi kèm giải thích để người dùng kiểm tra. Mức độ khó khăn thực tế, thời gian có thể tiết kiệm và mức sẵn sàng sử dụng sản phẩm cần được kiểm chứng với người dùng mục tiêu.

## 4. Người dùng và các bên liên quan

**Người dùng ưu tiên của phiên bản đầu tiên là Data Scientist**, sử dụng sản phẩm cho công việc cá nhân nhằm khám phá, phân tích và chuẩn bị dữ liệu bảng cho bài toán phân loại nhị phân.

| Nhóm | Nhu cầu |
| --- | --- |
| Data Scientist — người dùng chính | Tiếp nhận dataset mới, hiểu và kiểm tra dữ liệu, phân tích theo câu hỏi, nhận đề xuất đặc trưng và tự động chuẩn bị dữ liệu để thử mô hình phân loại nhị phân |

Các nhóm từng được nêu trong định hướng ban đầu, như Data Analyst, AI Engineer, sinh viên hoặc người ít kinh nghiệm lập trình, có thể được xem xét khi mở rộng. Yêu cầu cho phiên bản đầu tiên được xây dựng theo nhu cầu của Data Scientist.

Người dùng cần cung cấp mục tiêu và ngữ cảnh nghiệp vụ mà hệ thống không thể suy ra đáng tin cậy chỉ từ dữ liệu. Thông tin đầu vào bắt buộc và bổ sung được xác định tại mục 12.3.

Nhóm phát triển dự kiến gồm hai thành viên với định hướng AI Agent và Data Science. Dự án đồng thời phục vụ việc xây dựng portfolio. Năng lực chuyên môn cần được thể hiện bằng sản phẩm và kết quả thực nghiệm có thể kiểm chứng.

## 5. Mục tiêu và giá trị của dự án

### 5.1. Mục tiêu sản phẩm

- Giảm công sức thực hiện các tác vụ khám phá, phân tích và chuẩn bị dữ liệu trong phạm vi hỗ trợ.
- Giúp người dùng đưa ra quyết định dựa trên bằng chứng từ dữ liệu và hiểu các giả định liên quan.
- Tạo đầu ra phù hợp để tiếp tục sử dụng trong quy trình phân tích hoặc huấn luyện mô hình đã xác định.
- Cho phép người dùng kiểm tra và làm lại quá trình xử lý khi cần.

### 5.2. Mục tiêu chuyên môn

- **AI Agent:** chứng minh khả năng hiểu yêu cầu, lựa chọn và thực hiện tác vụ phù hợp, sử dụng công cụ và phản hồi dựa trên kết quả thực tế.
- **Data Science:** chứng minh cơ sở lựa chọn phương pháp, tính đúng của xử lý dữ liệu và tác động của preprocessing/feature engineering bằng thực nghiệm.

### 5.3. Giả thuyết giá trị cần kiểm chứng

Người dùng có thể hoàn thành một số công việc phân tích và chuẩn bị dữ liệu với ít thao tác thủ công hơn, đồng thời vẫn hiểu, kiểm tra và sử dụng tiếp được kết quả.

Giả thuyết này cần được đánh giá bằng tác vụ thực tế và so sánh với cách làm tham chiếu. Tài liệu chưa khẳng định lợi ích định lượng, nhu cầu trả phí hoặc mô hình kinh doanh thương mại.

## 6. Nhu cầu người dùng đã xác định

### UN-01 — Khám phá và phân tích dữ liệu

> Là Data Scientist, tôi muốn khai phá và trực quan hóa dữ liệu, phân tích theo câu hỏi của mình và nhận đề xuất đặc trưng có giải thích để hiểu dữ liệu và lựa chọn hướng xử lý tiếp theo.

**Kết quả mong muốn:** người dùng có câu trả lời có căn cứ, hiểu đặc điểm/vấn đề liên quan và biết các hướng có thể cân nhắc.

**Mức tự động hóa hiện tại:** hệ thống thực hiện phân tích theo yêu cầu và phản hồi trực tiếp, không yêu cầu phê duyệt từng bước. Việc thảo luận hoặc nhận đề xuất trong UN-01 không tự động áp dụng thay đổi lên dữ liệu làm việc.

### UN-02 — Chuẩn bị dữ liệu để huấn luyện mô hình

> Là Data Scientist, tôi muốn hệ thống tự động thực hiện các bước làm sạch, tiền xử lý và feature engineering phù hợp với bài toán phân loại nhị phân tôi cung cấp, giải thích cụ thể và xuất dữ liệu CSV để sử dụng trong quá trình huấn luyện mô hình.

**Kết quả mong muốn:** người dùng nhận được dữ liệu phù hợp với điều kiện đầu vào đã xác định, hiểu những gì đã thay đổi và có thông tin cần thiết để kiểm tra hoặc thực hiện lại quá trình xử lý. Đầu ra gồm CSV đã làm sạch hoặc bộ CSV train/test theo mục đích bàn giao tại mục 12.4.

**Mức tự động hóa hiện tại:** sau khi có yêu cầu và thông tin cần thiết, hệ thống tự động thực hiện quá trình xử lý và xuất dữ liệu CSV, không dừng để xin phê duyệt từng bước biến đổi. Việc làm rõ thông tin đầu vào khi cần được phân biệt với phê duyệt thao tác.

**Định hướng tương lai:** bổ sung cơ chế phê duyệt để người dùng kiểm soát và chấp thuận từng phần của quá trình thay đổi dữ liệu.

Hai nhu cầu trên là cơ sở để đặc tả chức năng sau này. Danh sách thao tác, màn hình và quy trình tương tác chi tiết chưa nằm trong phạm vi tài liệu này.

## 7. Business Requirements

Các yêu cầu dưới đây được diễn đạt theo kết quả cần đạt và đã được thống nhất làm cơ sở cho phiên bản đầu tiên. Thứ tự không thể hiện lịch triển khai.

| ID | Yêu cầu nghiệp vụ | Kết quả mong muốn |
| --- | --- | --- |
| BR-01 | Hỗ trợ người dùng hiểu dữ liệu trong ngữ cảnh câu hỏi hoặc mục tiêu của họ. | Người dùng nắm được đặc điểm, vấn đề và thông tin liên quan để quyết định bước tiếp theo. |
| BR-02 | Giảm công sức thực hiện các tác vụ phân tích và chuẩn bị dữ liệu được hỗ trợ. | Người dùng hoàn thành tác vụ với ít thao tác thủ công hơn mà vẫn kiểm tra được kết quả. |
| BR-03 | Cung cấp đề xuất tiền xử lý và đặc trưng có cơ sở, phù hợp với ngữ cảnh được cung cấp. | Người dùng hiểu lý do, điều kiện áp dụng và hạn chế của đề xuất. Khi yêu cầu xử lý, hệ thống thực hiện theo phạm vi tự động hóa đã xác định. |
| BR-04 | Tự động chuẩn bị và xuất dữ liệu CSV phục vụ bài toán phân loại nhị phân theo yêu cầu và điều kiện đầu vào mô hình đã xác định. | Dữ liệu CSV bàn giao đáp ứng các tiêu chí đã thống nhất, kèm giải thích và thông tin về những điều kiện còn chưa đáp ứng. Quá trình xử lý hiện tại không yêu cầu phê duyệt từng bước. |
| BR-05 | Giải thích kết quả phân tích và các thay đổi dữ liệu bằng bằng chứng có thể đối chiếu. | Người dùng biết đã phát hiện gì, thực hiện gì, vì sao và tác động ra sao. |
| BR-06 | Bảo đảm hoạt động của hệ thống phù hợp mục tiêu và phạm vi yêu cầu của người dùng. | UN-01 phục vụ thảo luận/phân tích mà không tự áp dụng biến đổi. UN-02 tự động xử lý và xuất kết quả có giải thích. Phê duyệt từng phần là định hướng tương lai. |
| BR-07 | Bảo toàn khả năng đối chiếu với dữ liệu ban đầu và truy nguyên kết quả. | Người dùng kiểm tra được dữ liệu đã thay đổi thế nào và có cơ sở thực hiện lại quá trình xử lý. |
| BR-08 | Bảo vệ dữ liệu người dùng theo phạm vi sử dụng đã thống nhất. | Dữ liệu được truy cập và sử dụng đúng mục đích. Người dùng được biết khi tác vụ cần gửi dữ liệu đến dịch vụ bên ngoài. |
| BR-09 | Cung cấp bằng chứng thực nghiệm về chất lượng của cách chuẩn bị dữ liệu. | Nhóm phát triển đánh giá được khi nào phương pháp của ứng dụng hữu ích, không cải thiện hoặc làm giảm chất lượng so với tham chiếu. |

BR-09 phục vụ kiểm chứng giá trị sản phẩm và chiều sâu Data Science của dự án. Yêu cầu này chưa đồng nghĩa với việc ứng dụng phải cung cấp chức năng huấn luyện mô hình cho người dùng.

## 8. Định nghĩa làm việc: dữ liệu “tốt” và “sẵn sàng để train”

**Dữ liệu “tốt” là dữ liệu phù hợp với mục đích sử dụng, đáp ứng những tiêu chí chất lượng đã xác định và có quá trình xử lý có thể giải thích, kiểm tra.** Định nghĩa này không mặc định dữ liệu phải hết mọi missing value, không còn outlier hoặc được áp dụng tất cả kỹ thuật preprocessing.

Đối với đầu ra phục vụ huấn luyện, các khía cạnh cần xem xét gồm:

| Khía cạnh | Cách hiểu ở mức nghiệp vụ |
| --- | --- |
| Tính hợp lệ và nhất quán | Kiểu dữ liệu, đơn vị, định dạng và giá trị đáp ứng các quy tắc liên quan. |
| Phù hợp với bài toán | Cột và đặc trưng có ý nghĩa đối với mục tiêu, với các giả định được nêu rõ. |
| Phù hợp đầu vào mô hình | Dữ liệu đáp ứng những điều kiện đầu vào đã thống nhất cho nhóm mô hình dự kiến. |
| Bảo toàn thông tin cần thiết | Việc loại bỏ hoặc thay đổi dữ liệu có lý do và được kiểm tra tác động. |
| Tính hợp lệ của đánh giá | Quá trình chuẩn bị dữ liệu tôn trọng ranh giới train/validation/test và thông tin có tại thời điểm dự đoán. |
| Khả năng giải thích và tái lập | Có thông tin về các bước xử lý, tham số và điều kiện để kiểm tra hoặc áp dụng lại. |

“Sẵn sàng để train” là một cam kết có điều kiện: cần xác định bài toán, cột mục tiêu khi áp dụng, yêu cầu đầu vào và cách tổ chức dữ liệu huấn luyện/đánh giá. Khi thiếu thông tin quan trọng, kết quả cần nêu rõ phần chưa thể xác nhận.

Chất lượng dự đoán trên dữ liệu đánh giá độc lập là một bằng chứng về hiệu quả preprocessing đối với bài toán và mô hình cụ thể. Khi chưa có thực nghiệm, lời giải thích cần phân biệt lợi ích kỳ vọng với hiệu quả đã đo được. Dự án không cam kết mọi phép biến đổi đều tăng điểm hoặc tạo ra một tập dữ liệu tối ưu cho mọi mô hình.

## 9. Phạm vi dự án ở mức tổng quan

### 9.1. Phạm vi cốt lõi

- Khám phá, trực quan hóa và phân tích dữ liệu theo yêu cầu.
- Đề xuất hướng xử lý và đặc trưng có giải thích.
- Làm sạch, tiền xử lý và feature engineering phục vụ mục tiêu được xác định.
- Kiểm tra, giải thích tác động của quá trình xử lý và bàn giao dữ liệu CSV.
- Kiểm chứng chất lượng chuẩn bị dữ liệu bằng thực nghiệm tham chiếu.

Phạm vi khởi đầu đã chốt là một bảng dữ liệu đầu vào CSV, phục vụ Data Scientist sử dụng cá nhân. Phần chuẩn bị dữ liệu và thực nghiệm chất lượng tập trung vào bài toán phân loại nhị phân. Giới hạn thử nghiệm ban đầu là tối đa 10 MB, 50.000 dòng và 100 cột, đồng thời đáp ứng cả ba giới hạn. Năng lực thực tế phải được xác nhận bằng đo lường.

### 9.2. Ranh giới với huấn luyện mô hình

Theo định hướng hiện có, sản phẩm tập trung vào phân tích và chuẩn bị dữ liệu. Huấn luyện, tối ưu và triển khai mô hình dự đoán cho người dùng chưa thuộc phạm vi cốt lõi.

Hoạt động nghiên cứu của dự án có thể huấn luyện mô hình để đánh giá dữ liệu sau transform, bao gồm so sánh với pipeline từ notebook Kaggle hoặc các nguồn tham chiếu phù hợp. Đây là hoạt động kiểm chứng, có thể được tổ chức riêng với luồng sử dụng sản phẩm.

### 9.3. Phạm vi đã xác định cho phiên bản đầu tiên

| Nội dung | Quyết định |
| --- | --- |
| Người dùng ưu tiên | Data Scientist |
| Ngữ cảnh sử dụng | Data Scientist tiếp nhận dataset mới, cần hiểu dữ liệu và chuẩn bị để thử mô hình phân loại. Lĩnh vực nghiệp vụ cụ thể chưa được giới hạn. |
| Loại bài toán đầu tiên | Phân loại nhị phân (binary classification) |
| Phạm vi dữ liệu | Một bảng. Việc kết hợp nhiều bảng hoặc nguồn chưa thuộc phạm vi phiên bản đầu tiên. |
| File đầu vào | CSV |
| Định dạng xuất dữ liệu | CSV đã làm sạch hoặc bộ train/test CSV theo mục đích bàn giao, kèm giải thích và thông tin tái lập. |
| Tự động hóa UN-01 | Thực hiện thảo luận, khám phá và phân tích theo yêu cầu, không cần phê duyệt từng bước và không tự áp dụng thay đổi dữ liệu từ nội dung thảo luận. |
| Tự động hóa UN-02 | Tự động thực hiện xử lý và xuất dữ liệu sau khi có đủ thông tin cần thiết, không yêu cầu phê duyệt từng bước biến đổi. |
| Chế độ sử dụng | Cá nhân |
| Quy mô dữ liệu thử nghiệm | Tối đa 10 MB, 50.000 dòng và 100 cột. Một file phải đồng thời đáp ứng cả ba giới hạn. |

Giới hạn trên là phạm vi thử nghiệm ban đầu để phát triển và đo lường, chưa phải cam kết hiệu năng đã được kiểm chứng. Điều kiện xử lý đặc thù của từng phép biến đổi sẽ được xác định trong yêu cầu chi tiết.

### 9.4. Định hướng mở rộng

Trong tương lai, UN-02 có thể bổ sung cơ chế phê duyệt để người dùng xem xét và chấp thuận từng phần của quá trình biến đổi dữ liệu. Cơ chế này chưa là yêu cầu bắt buộc của phiên bản đầu tiên. Quy tắc phân chia thao tác, sửa hoặc từ chối từng phần sẽ được đặc tả khi triển khai phạm vi mở rộng.

Phân loại đa lớp được dành cho phạm vi tiếp theo. Phạm vi phiên bản đầu tiên và bộ thực nghiệm ban đầu tập trung vào phân loại nhị phân.

## 10. Nguyên tắc định hướng

1. **Theo nhu cầu người dùng:** hệ thống thực hiện công việc phù hợp với yêu cầu. Người dùng có thể chỉ khám phá hoặc phân tích mà không biến đổi dữ liệu.
2. **Giải thích dựa trên bằng chứng:** kết quả và nhận định phải có cơ sở từ dữ liệu hoặc thực nghiệm. Các giả định và giới hạn cần được nêu rõ.
3. **Tôn trọng ý nghĩa nghiệp vụ:** giá trị bất thường hoặc dữ liệu thiếu cần được xem xét trong ngữ cảnh. Khi không đủ thông tin, hệ thống cần làm rõ thay vì tự khẳng định.
4. **Thực hiện đúng mức tự động hóa đã thống nhất:** UN-01 phản hồi phân tích trực tiếp. UN-02 tự động xử lý và xuất dữ liệu theo yêu cầu, kèm giải thích. Phê duyệt từng phần được dành cho phạm vi mở rộng trong tương lai.
5. **Bảo toàn dữ liệu ban đầu và khả năng truy nguyên:** kết quả xử lý phải có cơ sở để đối chiếu và tái lập.
6. **Đánh giá trung thực:** công bố cả kết quả cải thiện, không thay đổi và suy giảm. Chỉ đưa ra kết luận trong phạm vi bằng chứng có được.

## 11. Đánh giá thành công

### 11.1. Ba mặt đánh giá chính

| Mặt đánh giá | Bằng chứng cần thu thập |
| --- | --- |
| Tính đúng của ứng dụng | Phân tích và biến đổi đúng yêu cầu. Số liệu và lời giải thích đối chiếu được. CSV xuất hợp lệ. Quá trình xử lý có thể kiểm tra và thực hiện lại. |
| Chất lượng Data Science | Chất lượng dự đoán sau preprocessing được so sánh công bằng với baseline tối thiểu và pipeline tham chiếu. |
| Công sức sử dụng | Thời gian hoàn thành, số thao tác thủ công và mức can thiệp của người dùng so với cách làm tham chiếu. |

### 11.2. Phạm vi thực nghiệm ban đầu

- Sử dụng **5–8 dataset phân loại nhị phân**, mỗi dataset có dạng một bảng, với các đặc điểm khác nhau như missing values, categorical, mất cân bằng lớp và giá trị bất thường.
- Có thể lựa chọn dataset và cấu hình từ notebook Kaggle. Cần kiểm tra tính hợp lệ của notebook tham chiếu và điều kiện sử dụng dữ liệu trước khi đưa vào benchmark.
- Đánh giá trên **hai nhóm mô hình: tuyến tính và cây**. Mô hình cụ thể được ghi nhận trong tài liệu thực nghiệm.
- So sánh ba phương án: **preprocessing tối thiểu**, **pipeline notebook tham chiếu** và **pipeline do agent tạo/thực hiện**.
- Giữ cùng split, cấu hình mô hình, seed và điều kiện huấn luyện giữa các phương án trong phép so sánh tác động của preprocessing. Nếu có tuning, ngân sách phải tương đương và được công bố.
- Xác định metric trước khi chạy: sử dụng F1-macro làm lựa chọn mặc định và bổ sung average precision (AP) khi quan tâm đến lớp dương hiếm. Ý nghĩa lớp dương phải được ghi nhận.
- Phát triển và lựa chọn phương án bằng validation/cross-validation trên phần train, fit preprocessing trong từng fold. Giữ test cuối độc lập và không dùng phản hồi từ test để điều chỉnh phương án.
- Ghi nhận cả kết quả cải thiện, không thay đổi và suy giảm. Phân tích nguyên nhân và điều kiện áp dụng.

### 11.3. Cơ sở kết luận giá trị

Kết quả có giá trị khi chứng minh được một trong hai hướng: cải thiện chất lượng dự đoán trong điều kiện so sánh hợp lệ, hoặc duy trì chất lượng trong mức chấp nhận đã định trước với ít công sức sử dụng hơn.

Tên dataset/model, metric theo từng bài toán, số lần lặp, cách đo công sức và mức chênh lệch chất lượng chấp nhận được sẽ được ghi rõ trong tài liệu thực nghiệm trước khi đánh giá. Những thông số đó là phần đặc tả đánh giá tiếp theo, không phải kết quả đã có của dự án.

## 12. Các quyết định nền tảng đã chốt

### 12.1. Tình huống sử dụng chính

Data Scientist tiếp nhận một dataset mới để thực hiện bài toán phân loại nhị phân. Người dùng cần hiểu đặc điểm dữ liệu, phát hiện vấn đề, khám phá mối liên hệ với target, nhận đề xuất đặc trưng và chuẩn bị dữ liệu để thử mô hình.

UN-01 phục vụ tìm hiểu và thảo luận. UN-02 tự động thực hiện yêu cầu chuẩn bị dữ liệu do người dùng đưa ra. Người dùng có thể sử dụng hai nhu cầu độc lập.

### 12.2. Loại bài toán và dữ liệu

- Phiên bản đầu tiên tập trung vào phân loại nhị phân.
- Mỗi đầu vào là một bảng dữ liệu CSV. Chưa bao gồm kết hợp nhiều bảng hoặc nguồn dữ liệu.
- Bộ dữ liệu kiểm chứng cần có đặc điểm đa dạng trong phạm vi này để đánh giá điều kiện phù hợp và giới hạn của cách xử lý.
- Phân loại đa lớp thuộc phạm vi mở rộng tiếp theo.

### 12.3. Thông tin người dùng cung cấp

| Thông tin | Mức yêu cầu |
| --- | --- |
| File CSV | Bắt buộc cho cả UN-01 và UN-02. |
| Câu hỏi hoặc mục tiêu phân tích | Bắt buộc với UN-01. |
| Cột target và ý nghĩa các nhãn | Bắt buộc với UN-02. |
| Ý nghĩa một dòng dữ liệu | Bắt buộc với UN-02. |
| Cột ID, quan hệ nhóm hoặc thông tin thời gian | Người dùng khai báo khi có để xác định cách xử lý và chia tập phù hợp. |
| Cột cần giữ nguyên, đơn vị đo và quy tắc nghiệp vụ | Bổ sung khi có. |
| Nhóm mô hình dự kiến | Người dùng có thể chọn hoặc sử dụng cấu hình preprocessing mặc định được công bố rõ. |

Agent có thể gợi ý target, kiểu dữ liệu hoặc hướng xử lý. Ý nghĩa nghiệp vụ chưa rõ cần được người dùng làm rõ. Hệ thống không tự xác nhận bằng suy đoán.

### 12.4. Đầu ra và điều kiện bàn giao

| Mục đích sử dụng | Đầu ra |
| --- | --- |
| Khám phá, thảo luận và phân tích — UN-01 | Câu trả lời, thống kê, biểu đồ và đề xuất có giải thích theo yêu cầu. Không tự áp dụng biến đổi lên dữ liệu làm việc. |
| Chỉ yêu cầu làm sạch trong UN-02 | CSV đã xử lý và báo cáo thay đổi. Chưa mặc nhiên xác nhận dữ liệu đã sẵn sàng cho mọi mô hình. |
| Chuẩn bị dữ liệu để train trong UN-02 | Bộ `train.csv`, `test.csv`, báo cáo xử lý và thông tin cần thiết để áp dụng lại preprocessing. |

Với các mẫu độc lập và phân bố nhãn cho phép, cách chia mặc định là **80% train, 20% test, giữ tỷ lệ lớp và sử dụng seed cố định được ghi nhận**. Dữ liệu có quan hệ nhóm hoặc thời gian cần chiến lược chia phù hợp riêng. Khi chưa đủ thông tin thì hệ thống hỏi bổ sung.

Các phép biến đổi học tham số từ dữ liệu phải được fit trên train rồi áp dụng sang test. Khi thực hiện validation/cross-validation, nguyên tắc này được áp dụng trong từng fold. Việc khám phá dữ liệu không cho phép lấy thông tin từ test để lựa chọn hoặc điều chỉnh preprocessing của một thí nghiệm được công bố là độc lập.

Báo cáo bàn giao tối thiểu cần thể hiện:

- Vấn đề được phát hiện, phép biến đổi đã thực hiện và lý do lựa chọn.
- Số dòng/cột/giá trị bị ảnh hưởng và đối chiếu trước/sau phù hợp với thao tác.
- Tham số, cách chia tập và thông tin cần thiết để kiểm tra hoặc thực hiện lại xử lý.
- Trạng thái đáp ứng điều kiện bàn giao, các hạn chế còn lại và phần chưa thể xác nhận.
- Phân biệt lợi ích kỳ vọng với hiệu quả đã được đo bằng thực nghiệm.

Định dạng cụ thể của báo cáo và thông tin tái lập sẽ được quyết định khi đặc tả yêu cầu chi tiết.

### 12.5. Giới hạn thử nghiệm ban đầu

Một file đầu vào phải đồng thời đáp ứng:

- Dung lượng tối đa **10 MB**.
- Tối đa **50.000 dòng**.
- Tối đa **100 cột**.

Đây là phạm vi khởi đầu để phát triển và kiểm thử. Cần đo thời gian xử lý và mức sử dụng tài nguyên trên môi trường chạy thực tế trước khi công bố năng lực hỗ trợ chính thức. Số đặc trưng và mức sử dụng tài nguyên sau biến đổi, đặc biệt sau encoding, cần được xem xét trong yêu cầu chi tiết.

### 12.6. Tự động hóa và xử lý ngoại lệ

| Tình huống | Hành vi đã thống nhất |
| --- | --- |
| UN-01: thảo luận hoặc phân tích | Thực hiện và phản hồi trực tiếp theo yêu cầu, không cần phê duyệt từng bước. |
| UN-02: đủ thông tin cần thiết | Tự động xử lý và xuất kết quả, không dừng để xin phê duyệt từng phép biến đổi. |
| Thiếu thông tin cần thiết | Hỏi bổ sung trước khi thực hiện phần xử lý phụ thuộc vào thông tin đó. |
| Một phép biến đổi gặp lỗi | Thử khắc phục trong giới hạn. Nếu không giải quyết được thì thông báo rõ phần thất bại và trạng thái kết quả. |
| Kết quả chưa đạt điều kiện bàn giao | Nêu rõ điều kiện chưa đạt. Không đánh dấu dữ liệu là sẵn sàng để train. |
| Có thể xuất dữ liệu nhưng còn hạn chế | Cho phép nhận kết quả cùng trạng thái và thông tin về các hạn chế cụ thể. |

Hỏi làm rõ thông tin đầu vào là một phần của quá trình đáp ứng yêu cầu, khác với xin phê duyệt từng thao tác. Giới hạn khắc phục lỗi sẽ được quy định trong yêu cầu chi tiết. Cơ chế phê duyệt từng phần được dành cho tương lai.

### 12.7. Đánh giá và bước đặc tả tiếp theo

Ba mặt đánh giá đã chốt là tính đúng của ứng dụng, chất lượng mô hình và công sức sử dụng. Phạm vi benchmark ban đầu và cơ sở kết luận được xác định tại mục 11.

Tài liệu này là cơ sở nghiệp vụ cho phiên bản đầu tiên. Các yêu cầu chức năng, kiến trúc và tech stack hiện tại được chốt trong tài liệu system-design. Yêu cầu phi chức năng và quy trình đánh giá sẽ được cụ thể hóa khi triển khai. Các đặc tả tiếp theo tuân theo phạm vi này. Phê duyệt từng phần, phân loại đa lớp và dịch vụ nhiều người dùng thuộc phạm vi mở rộng.
