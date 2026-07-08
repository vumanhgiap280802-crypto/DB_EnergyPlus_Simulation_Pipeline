# 03_registries

`03_registries` là nơi lưu các bảng registry để workspace biết dataset, model, mapping set, batch và case nào đang được dùng.

Registry giống như danh bạ của workspace. Thay vì script phải đoán hoặc hard-code đường dẫn, registry chỉ rõ dataset, model, mapping set, batch và case.

## Registry hiện có

| File | Chức năng |
| --- | --- |
| `dataset_registry.csv` | Liệt kê dataset, model liên quan, case mẫu, đường dẫn dataset và file nguồn. |
| `model_registry.csv` | Liệt kê model, thư mục model, thư mục `base/` và các IDF base cần có. |
| `mapping_set_registry.csv` | Liệt kê mapping set dùng chung và các file mapping chính. |
| `batch_registry.csv` | Liệt kê batch chạy simulation. |
| `case_registry.csv` | Liệt kê case và run folder tương ứng. |
| `geometry_case_bridge.csv` | Liên kết dữ liệu hình học/case nếu cần dùng trong luồng geometry handoff. |

## Mục đang đăng ký

| Nhóm | ID chính |
| --- | --- |
| Model thật | `model_Apartment_C`, `model_CAN_HO_A` |
| Dataset thật | `dataset_apartment_c_sample`, `designbuilder_social_housing_hanoi_input_control` |
| Mapping set thật | `mapping_set_residential_sample` |
| Batch thật | `batch_20260505_apartment_c_sample`, `batch_CH_A_S0_single_validation` |
| Case thật | `SAMPLE_1BR_S0`, `CH_A_2BR_S0` |
| Template | `model_TEMPLATE`, `dataset_TEMPLATE`, `batch_TEMPLATE`, `case_TEMPLATE`, `mapping_set_TEMPLATE` |

Active run hiện tại là:

```text
batch_CH_A_S0_single_validation / CH_A_2BR_S0 / run_CH_A_2BR_S0
```

## Ý nghĩa trạng thái

- `ready`: đã đủ thông tin để script đọc và dùng trong pipeline hiện tại.
- `template`: chỉ là khung mẫu để tạo bản thật sau này, không nên chạy trực tiếp.
- `placeholder` hoặc `draft`: nếu xuất hiện, cần kiểm tra thêm trước khi chạy thật.

## Khi nào cần cập nhật registry

Cần cập nhật registry khi:

- thêm dataset mới trong `04_data_library/datasets/`;
- thêm model mới trong `05_models/`;
- thêm mapping set mới trong `04_data_library/mappings_global/`;
- tạo batch chạy mới trong `07_runs/`;
- thêm case mới để chạy simulation;
- đổi active model/dataset/case hoặc đường dẫn run.

## Không nên đặt ở đây

- Dữ liệu nguồn.
- Dữ liệu đã chuẩn hóa.
- Mapping chi tiết.
- Script xử lý.
- Kết quả simulation.

## Cách kiểm tra nhanh

```powershell
Import-Csv .\DB_Generic_Simulation_Workspace\03_registries\dataset_registry.csv
Import-Csv .\DB_Generic_Simulation_Workspace\03_registries\model_registry.csv
Import-Csv .\DB_Generic_Simulation_Workspace\03_registries\batch_registry.csv
Import-Csv .\DB_Generic_Simulation_Workspace\03_registries\case_registry.csv
Import-Csv .\DB_Generic_Simulation_Workspace\03_registries\mapping_set_registry.csv
```
