# engineer_features — 5 kịch bản

Kiểm tra trực tiếp ở preparation, chưa có agent/UI UN-02. Dùng [quy ước chung](README.md), giữ ID/target/index và không đưa chúng vào feature inputs. Với operation học tham số, dùng split thật và transformer fit trên train.

## FEATURE-01 — One-hot và category mới

- Chuẩn bị: fixture F0, split được bố trí để Unknown chỉ có ở test, city null được điền constant trước theo cùng recipe.
- Prompt: “One-hot city, category mới ở test dùng chính sách ignore.”
- Tham số: `operation=one_hot`, `columns=["city"]`, `parameters={"handle_unknown":"ignore","drop":"none"}`, `split_ref=<S>`.
- Đối chiếu: tên/thứ tự feature do train quyết định, Unknown không tạo cột mới khi transform test. Không refit và không làm mất row alignment.

## FEATURE-02 — Standard scaling

- Chuẩn bị: F0 và split thật, nếu cần dữ liệu đầy đủ thì điền missing bằng transformer học từ train trước.
- Prompt: “Standard scale age và income, chỉ fit trên train.”
- Tham số: `operation=scale`, `columns=["age","income"]`, `parameters={"method":"standard"}`, `split_ref=<S>`.
- Đối chiếu: mean/scale của train khớp phép tính độc lập. Mean của test sau biến đổi không bị ép bằng 0, đổi test không đổi state fit.

## FEATURE-03 — Ordinal có thứ tự khai báo

- Chuẩn bị: fixture thêm cột level gồm low, medium, high, một nhãn other chỉ nằm ở test.
- Prompt: “Mã hóa level theo low, medium, high, nhãn lạ thành -1.”
- Tham số: `operation=ordinal`, `columns=["level"]`, `parameters={"categories":{"level":["low","medium","high"]},"handle_unknown":"use_encoded_value","unknown_value":-1}`, `split_ref=<S>`.
- Đối chiếu: low=0, medium=1, high=2, other=-1. Không tự suy thứ tự alphabet hoặc thêm category test vào state.

## FEATURE-04 — Ratio có mẫu số 0

- Chuẩn bị: fixture age được điền hợp lệ và có một dòng age=0, scope `handoff=cleaned`.
- Prompt: “Tạo income_per_age bằng income chia age, mẫu số 0 trả missing.”
- Tham số: `operation=numeric_feature`, `columns=["income","age"]`, `parameters={"formula":"ratio","output_column":"income_per_age","zero_policy":"missing"}`.
- Đối chiếu: thứ tự phép chia đúng, dòng age=0 có giá trị thiếu thay vì infinity. Hai cột nguồn, ID và target giữ nguyên.

## FEATURE-05 — Đặc trưng thời gian

- Chuẩn bị: joined_at đã chuyển datetime trong fixture/candidate hợp lệ, scope `handoff=cleaned`.
- Prompt: “Tạo year, month, day_of_week từ joined_at và giữ cột ngày gốc.”
- Tham số: `operation=datetime_features`, `columns=["joined_at"]`, `parameters={"components":["year","month","day_of_week"],"drop_original":false}`.
- Đối chiếu: năm 2026, tháng 1 và thứ đúng theo ngày nguồn, tên/thứ tự feature ổn định. Không bỏ joined_at hay thay ngày đầu vào.
