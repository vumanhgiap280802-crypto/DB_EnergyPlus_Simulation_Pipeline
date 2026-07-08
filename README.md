# DB_Generic_Simulation_Workspace

Workspace này quản lý dữ liệu, script, model, run folder, kết quả và báo cáo cho quy trình DesignBuilder / EnergyPlus.

README này là bản đồ tổng quan. Khi cần thao tác chi tiết trong một thư mục, hãy đọc `README.md` bên trong thư mục đó nếu có.

## Trạng thái hiện tại

Active run hiện được khai báo trong `active_run.json`:

| Mục | Giá trị |
| --- | --- |
| Batch | `batch_CH_A_S0_single_validation` |
| Case | `CH_A_2BR_S0` |
| Run | `run_CH_A_2BR_S0` |
| Model | `model_CAN_HO_A` |
| Dataset | `designbuilder_social_housing_hanoi_input_control` |
| Mapping set | `mapping_set_residential_sample` |
| Mode | `single_case_validation` |
| Stage | `engine_build` |

Run folder chính:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/
```

## Kết quả chạy mới nhất

Workspace đã có một vòng chạy thật cho case `CH_A_2BR_S0`:

```text
normalized data
-> model mappings
-> case/batch/run context
-> preflight validation
-> DesignBuilder apply plan
-> before_energy_idf_generation hook
-> before_energy_simulation IDF patch
-> EnergyPlus outputs
-> after_energy_simulation KPI summary
```

Tóm tắt các trạng thái chính:

| Hạng mục | File kiểm tra | Trạng thái |
| --- | --- | --- |
| Schema validation | `02_schema/schema_validation_report.csv` | `79 PASS`, `3 UNBUILDABLE` |
| Preflight active run | `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/validation/preflight_status.json` | `WARN`, gồm `45 PASS`, `7 WARN` |
| Apply trước IDF generation | `generated/db_apply_status.json` | `WARN`, có `92 VERIFIED`, `94 APPLIED`, `12 APPLIED_TO_DESIGNBUILDER_TABLE` |
| Patch trước EnergyPlus | `generated/db_before_energy_simulation_status.json` | `WARN`, có `59 PATCHED`, `18 WARN` |
| Simulation result | `results/simulation_status.json` | `PASS`, `0 Fatal`, `0 Severe`, `42 Warning` |
| Result validation | `results/result_validation_report.csv` | `18 PASS` |

KPI hiện có trong `results/kpi_summary.csv`:

| KPI | Giá trị | Đơn vị |
| --- | --- | --- |
| `electricity_facility_kwh` | `524.33533046` | `kWh` |
| `lighting_kwh` | `524.33533046` | `kWh` |
| `equipment_kwh` | `0` | `kWh` |
| `eui_kwh_m2` | `10.14551301` | `kWh/m2` |
| `max_operative_temp_c` | `45.26625168` | `C` |
| `max_cooling_rate_kw` | `3.55437484` | `kW` |
| `fatal_count` | `0` | `count` |
| `severe_count` | `0` | `count` |

## Điều cần chú ý

- Simulation đã chạy qua EnergyPlus và có KPI, nhưng chưa phải trạng thái sạch hoàn toàn vì còn `42` warning.
- Preflight còn warning do thiếu baseline output cho `model_CAN_HO_A` và mapping logic cần review.
- `before_energy_simulation` còn warning vì một số People/Equipment target của WC/LOGI không tồn tại trong IDF.

## Cấu trúc thư mục chính

```text
DB_Generic_Simulation_Workspace/
|-- 00_reference/
|-- 01_sources/
|-- 02_schema/
|-- 03_registries/
|-- 04_data_library/
|-- 05_models/
|-- 06_scripts/
|-- 07_runs/
|-- 08_reports/
`-- 09_archive/
```

| Thư mục | Chức năng chính |
| --- | --- |
| `00_reference/` | Tài liệu tham chiếu kỹ thuật. Đọc trước khi tạo hoặc sửa script. |
| `01_sources/` | Dữ liệu nguồn thô như Excel, IDF, DSB, EPW. |
| `02_schema/` | Schema và báo cáo kiểm tra cấu trúc dữ liệu. |
| `03_registries/` | Registry kết nối dataset, model, mapping set, batch và case. |
| `04_data_library/` | Dữ liệu đã chuẩn hóa, mapping dùng chung và từ điển dữ liệu. |
| `05_models/` | Model cụ thể, IDF gốc, inventory, mapping riêng theo model và baseline. |
| `06_scripts/` | Script setup, import, inventory, engine, DesignBuilder hooks, reporting và test. |
| `07_runs/` | Các lần chạy simulation, file generated, validation và kết quả từng case. |
| `08_reports/` | Báo cáo tổng hợp sau khi chạy simulation hoặc báo cáo trạng thái workspace. |
| `09_archive/` | File cũ, script cũ, mapping cũ hoặc run lỗi đã loại khỏi luồng chính. |

## Hướng đi tiếp theo

1. Review và giảm warning của `CH_A_2BR_S0`.
   - Ưu tiên `eplusout_err_messages.csv`, output request không hợp lệ và các target IDF object không tồn tại.

2. Hoàn thiện baseline output cho `model_CAN_HO_A`.
   - Bổ sung bộ `baseline_results/designbuilder_baseline_eplusout/` nếu cần dùng preflight/schema đối chiếu cho model này.


3. Khi thêm biến mới, chỉ đưa vào trạng thái ready nếu có đủ:

```text
source_field -> target object/level -> write method -> verify method
```

## Nguyên tắc vận hành

- Không đặt kết quả simulation vào `04_data_library/`.
- Không đặt dữ liệu nguồn thô làm nguồn chính vào `04_data_library/`.
- Không đặt script runtime chính trong `00_reference/`.
- Không hard-code đường dẫn nếu có thể dùng registry hoặc cấu trúc workspace.
- Mỗi output của case nên có `case_id`, log/status riêng và nằm trong `07_runs/`.
- Khi thêm biến mới, phải biết stage áp dụng, object bị tác động, output kiểm tra và quy tắc validation.

## Lệnh kiểm tra nhanh

Kiểm tra active run:

```powershell
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\active_run.json
```

Kiểm tra schema:

```powershell
Import-Csv .\DB_Generic_Simulation_Workspace\02_schema\schema_validation_report.csv | Group-Object status
```

Kiểm tra simulation mới nhất:

```powershell
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\simulation_status.json
```


```powershell
```

