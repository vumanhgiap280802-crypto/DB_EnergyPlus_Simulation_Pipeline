# normalized

Thư mục này lưu dữ liệu đã được chuẩn hóa để script đọc.

Với dataset thật, nên đặt các file CSV hoặc bảng trung gian đã được làm sạch tại đây. Không đặt file nguồn thô làm nguồn chính trong thư mục này.

## File thường có

- `active_run.csv`
- `apartment_input.csv` hoặc bảng input tương đương theo dự án
- `loads_setpoints.csv`
- `schedule_profile.csv`
- `zone_mapping.csv`
- `output_mapping.csv`
- `result_kpi_mapping.csv`
- Các bảng normalized khác mà script engine đã được thiết kế để đọc

## Nguyên tắc

- Tên cột phải khớp schema trong `02_schema/` nếu schema đã có.
- Không lưu file Excel gốc ở đây.
- Nếu đổi cấu trúc bảng, cập nhật schema và importer tương ứng.

