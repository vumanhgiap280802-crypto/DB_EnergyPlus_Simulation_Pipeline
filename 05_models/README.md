# 05_models

`05_models` là nơi lưu từng model cụ thể của workspace. Mỗi model có thư mục riêng để chứa IDF base, inventory, mapping riêng và baseline result.

Nếu cần biết chi tiết một thư mục con trong `05_models`, hãy mở thư mục con đó và đọc `README.md` bên trong nếu có.

## Thư mục con hiện tại

| Thư mục | Chức năng |
| --- | --- |
| `model_Apartment_C/` | Model mẫu Apartment C dùng để xây dựng pipeline ban đầu. |
| `model_CAN_HO_A/` | Model active hiện tại cho case `CH_A_2BR_S0`. |
| `model_TEMPLATE/` | Khung mẫu để tạo model mới. |

## Active model

Active run hiện tại dùng:

```text
model_CAN_HO_A
```

Các dữ liệu quan trọng của model này:

- `base/original.idf`
- `base/baseline_export_from_DB.idf`
- `inventory/original/`
- `inventory/baseline/`
- `mappings_model/`

Preflight hiện còn cảnh báo vì `model_CAN_HO_A/baseline_results/designbuilder_baseline_eplusout/` chưa có đủ bộ output baseline để đối chiếu.

## Cấu trúc model thông thường

```text
05_models/<model_id>/
|-- base/
|-- inventory/
|-- mappings_model/
`-- baseline_results/
```

| Thư mục | Chức năng |
| --- | --- |
| `base/` | Lưu IDF gốc của model, ví dụ `original.idf` và `baseline_export_from_DB.idf`. |
| `inventory/` | Lưu inventory trích từ IDF, ví dụ Zone, Surface, Construction, Schedule, Load object. |
| `mappings_model/` | Lưu mapping riêng cho model, ví dụ zone mapping, load mapping, output mapping theo model. |
| `baseline_results/` | Lưu kết quả baseline riêng của model nếu có. |

## Nên đặt ở đây

- File IDF đã được chọn làm base của một model.
- Inventory của model.
- Mapping riêng theo model.
- Kết quả baseline riêng của model.

## Không nên đặt ở đây

- Excel nguồn chung. Phần đó nên đặt ở `01_sources/`.
- Dữ liệu đã chuẩn hóa dùng chung. Phần đó nên đặt ở `04_data_library/`.
- Mapping global. Phần đó nên đặt ở `04_data_library/mappings_global/`.
- Kết quả của từng lần chạy batch. Phần đó nên đặt ở `07_runs/`.

## Cách kiểm tra nhanh

```powershell
Get-ChildItem .\DB_Generic_Simulation_Workspace\05_models
Import-Csv .\DB_Generic_Simulation_Workspace\05_models\model_CAN_HO_A\mappings_model\mapping_logic_validation_report.csv | Group-Object status
```

