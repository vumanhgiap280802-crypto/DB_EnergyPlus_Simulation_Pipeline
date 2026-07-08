# 04_data_library

`04_data_library` là nơi lưu dữ liệu đã được chuẩn hóa và các bảng ánh xạ dùng chung cho quá trình chạy workspace DesignBuilder / EnergyPlus.

Thư mục này không dùng để chứa file nguồn thô. File Excel, IDF, DSB, EPW hoặc dữ liệu gốc ban đầu nên nằm ở `01_sources/`. Sau khi dữ liệu được kiểm tra, trích xuất hoặc chuẩn hóa, phần dữ liệu có thể dùng lại mới được đưa vào `04_data_library`.

## Cấu trúc hiện tại

```text
04_data_library/
|-- common/
|-- datasets/
|   |-- dataset_apartment_c_sample/
|   |-- designbuilder_social_housing_hanoi_input_control/
|   `-- dataset_TEMPLATE/
`-- mappings_global/
    |-- mapping_set_residential_sample/
    `-- mapping_set_TEMPLATE/
```

## Dataset hiện có

| Dataset | Model/case liên quan | Trạng thái |
| --- | --- | --- |
| `dataset_apartment_c_sample` | `model_Apartment_C`, `SAMPLE_1BR_S0` | Dataset mẫu đã import và dùng để xây pipeline ban đầu. |
| `designbuilder_social_housing_hanoi_input_control` | `model_CAN_HO_A`, `CH_A_2BR_S0` | Dataset active hiện tại, nhập từ `DB_CAN_HO_A_SCRIPT.xlsx`. |
| `dataset_TEMPLATE` | Template | Chỉ dùng làm khung tạo dataset mới. |

Một dataset thật thường có:

- `dataset_manifest.json`: mô tả dataset, model liên quan, file nguồn, case và trạng thái.
- `source_snapshot/`: bản chụp hoặc bản sao có kiểm soát của dữ liệu nguồn.
- `normalized/`: dữ liệu đã chuẩn hóa, thường là CSV để script đọc.
- `cases/`: danh sách case hoặc ma trận case thuộc dataset.
- `validation/`: kết quả kiểm tra dữ liệu hoặc báo cáo import.

## Mapping set hiện có

| Mapping set | Chức năng |
| --- | --- |
| `mapping_set_residential_sample` | Mapping residential đang dùng cho cả sample và active run `CH_A_2BR_S0`. |
| `mapping_set_TEMPLATE` | Khung mẫu để tạo mapping set mới. |

Các file chính trong một mapping set:

- `parameter_mapping.csv`: ánh xạ tham số dữ liệu sang đối tượng hoặc field cần điều khiển.
- `output_mapping.csv`: ánh xạ các output cần lấy sau simulation.
- `result_kpi_mapping.csv`: ánh xạ kết quả mô phỏng sang các KPI cần báo cáo.

Mapping riêng cho từng model, ví dụ zone mapping hoặc surface mapping của một IDF cụ thể, nên để trong:

```text
05_models/<model_id>/mappings_model/
```

## Common dictionary

`common/` lưu các bảng tra cứu dùng chung:

- `unit_dictionary.csv`
- `idf_object_dictionary.csv`
- `schedule_type_dictionary.csv`

## Dữ liệu nào nên đặt ở đây

- Dữ liệu đã chuẩn hóa từ Excel hoặc nguồn khác.
- Manifest mô tả dataset.
- Bảng case của dataset.
- Báo cáo kiểm tra dữ liệu.
- Mapping tham số dùng chung.
- Mapping output dùng chung.
- Mapping KPI dùng chung.
- Từ điển đơn vị, IDF object và schedule.

## Dữ liệu nào không nên đặt ở đây

- File Excel gốc làm nguồn chính.
- File IDF gốc hoặc IDF sau simulation.
- File kết quả EnergyPlus như `eplusout.sql`, `eplusout.err`, `eplusout.csv`.
- Mapping riêng của một model cụ thể.
- File chạy thử tạm thời.
- Báo cáo cuối cùng cho người dùng.

## Luồng sử dụng dự kiến

```text
01_sources/
-> script import hoặc chuẩn hóa dữ liệu
-> 04_data_library/datasets/<dataset_id>/
-> script đọc dataset và mapping
-> 05_models/<model_id>/ hoặc 07_runs/
```

## Cách kiểm tra nhanh

```powershell
Get-ChildItem .\DB_Generic_Simulation_Workspace\04_data_library\datasets
Get-ChildItem .\DB_Generic_Simulation_Workspace\04_data_library\mappings_global
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\04_data_library\datasets\designbuilder_social_housing_hanoi_input_control\dataset_manifest.json
```

