# processing

Hàm DS độc lập với HTTP/agent để app và benchmark dùng chung.

**Phụ trách:** Thành viên 2.

## File và thư mục

Các file trong thư mục con không có README cũng được liệt kê tại đây.

| Tên | Chức năng |
| --- | --- |
| README.md | Hướng dẫn của thư mục này |
| [__init__.py](__init__.py) | Đánh dấu package Python. Không chạy nghiệp vụ khi import |
| [cleaning.py](cleaning.py) | Xử lý missing, trùng và sai kiểu theo tham số. Thành viên 2 phụ trách — chưa triển khai |
| [features.py](features.py) | Encoding, scaling, log/binning, đặc trưng số-ngày. Thành viên 2 phụ trách — chưa triển khai |
| [outliers.py](outliers.py) | Phát hiện outlier. Thành viên 2 phụ trách — chưa triển khai |
| [pipeline.py](pipeline.py) | Fit trên train, transform test/dữ liệu mới. Thành viên 2 phụ trách — chưa triển khai |
| [profiling.py](profiling.py) | Thống kê dữ liệu. Thành viên 2 phụ trách — chưa triển khai |
| [schema.py](schema.py) | Gợi ý kiểu dữ liệu. Thành viên 2 phụ trách — chưa triển khai |
| [splitting.py](splitting.py) | Chia tập theo nhãn, nhóm hoặc thời gian. Thành viên 2 phụ trách — chưa triển khai |
| [statistics.py](statistics.py) | Thống kê, tương quan, kiểm định. Thành viên 2 phụ trách — chưa triển khai |
| [validation.py](validation.py) | Quy tắc chất lượng, target/ID và leakage. Thành viên 2 phụ trách — chưa triển khai |
| [visualization.py](visualization.py) | Tạo figure Plotly, nhãn và diễn giải. Thành viên 2 phụ trách — chưa triển khai |

## Cách bắt đầu / lưu ý

Các file hiện chỉ mô tả việc cần làm. Chia train/test trước khi fit. Không tự sửa target/ID. Dùng cùng hàm trong notebook và ứng dụng.

File có TODO hoặc ghi “chưa triển khai” mới là vị trí để tiếp tục viết code, chưa phải tính năng hoàn chỉnh.
