# mapping_set_TEMPLATE

Đây là template cho một mapping set mới trong `04_data_library/mappings_global/`.

Khi tạo mapping set thật, hãy copy thư mục này, đổi tên theo loại mapping cần dùng, cập nhật các file CSV và đăng ký vào `03_registries/mapping_set_registry.csv`.

## File chính

| File | Chức năng |
| --- | --- |
| `parameter_mapping.csv` | Khung ánh xạ tham số dữ liệu sang object hoặc field cần điều khiển. |
| `output_mapping.csv` | Khung ánh xạ output cần lấy sau simulation. |
| `result_kpi_mapping.csv` | Khung ánh xạ kết quả mô phỏng sang KPI. |

## Nguyên tắc

- Mapping global chỉ mô tả logic chung, không nên chứa tên zone/surface chỉ có ở một model cụ thể.
- Mapping riêng theo model phải nằm trong `05_models/<model_id>/mappings_model/`.
- Khi thêm output/KPI mới, cần có cách kiểm tra sau simulation trong `07_runs/<batch_id>/<run_id>/results/`.
