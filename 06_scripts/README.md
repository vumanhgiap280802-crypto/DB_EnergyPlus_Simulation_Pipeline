# 06_scripts

`06_scripts` là nơi lưu các script dùng để setup workspace, đọc dữ liệu, trích inventory, chạy logic điều khiển, chạy hook DesignBuilder và tạo báo cáo.

Nếu cần biết chi tiết một thư mục con trong `06_scripts`, hãy mở thư mục con đó và đọc `README.md` bên trong nếu có.

## Thư mục con hiện tại

| Thư mục | Chức năng |
| --- | --- |
| `setup/` | Script setup cấu trúc lặp lại của workspace, ví dụ `init_model_folder.py`, `init_case_run.py`. |
| `inventory/` | Script trích và so sánh inventory IDF. |
| `mapping/` | Script tạo và kiểm tra mapping riêng theo model. |
| `validation/` | Script kiểm tra dữ liệu workspace theo schema. |
| `importers/` | Script import dữ liệu nguồn từ `01_sources/` sang `04_data_library/`. |
| `schema/` | Script build schema từ dữ liệu workspace. |
| `engine/` | Script engine điều phối dữ liệu, mapping và case chạy. Đọc `engine/README.md` trước khi sửa. |
| `db_python_hooks/` | Python hook dùng trong DesignBuilder. |
| `reporting/` | Script tạo báo cáo từ kết quả simulation. |
| `tests/` | Test kiểm tra script nếu có. |

## Script chính hiện có

| Script | Chức năng |
| --- | --- |
| `setup/init_model_folder.py` | Tạo khung thư mục cho model và kiểm tra IDF base cần có. |
| `setup/init_case_run.py` | Tạo batch/run folder cho case. |
| `inventory/extract_idf_inventory.py` | Đọc `original.idf` và `baseline_export_from_DB.idf`, sau đó xuất inventory cần thiết. |
| `inventory/compare_idf_inventory.py` | So sánh inventory và tạo `idf_diff_summary.csv`. |
| `schema/build_workspace_schema.py` | Build schema workspace từ dữ liệu hiện có. |
| `validation/validate_workspace_schema.py` | Kiểm tra dữ liệu hiện có theo schema và xuất `schema_validation_report.csv`. |
| `importers/import_excel_dataset.py` | Đọc Excel nguồn theo dataset registry, xuất CSV vào `normalized/`, `cases/`, `validation/` và copy snapshot nguồn. |
| `mapping/build_model_mapping.py` | Đọc normalized data và IDF inventory để tạo mapping riêng trong `05_models/<model_id>/mappings_model/`. |
| `mapping/validate_model_mapping.py` | Kiểm tra logic mapping theo model. |
| `engine/designbuilder_apply_planner.py` | Tạo `db_apply_plan.json` và các bảng apply cho active run. |
| `engine/preflight_validator.py` | Kiểm tra điều kiện trước khi chạy hook/simulation. |
| `engine/idf_handoff_preflight.py` | Kiểm tra điều kiện handoff IDF. |
| `engine/import_idf_handoff.py` | Import/chuẩn bị IDF handoff cho run. |
| `db_python_hooks/before_energy_idf_generation.py` | Hook áp dữ liệu đã xác nhận vào DesignBuilder trước khi sinh IDF. |
| `db_python_hooks/before_energy_simulation.py` | Hook patch IDF sau khi DesignBuilder sinh IDF và trước khi EnergyPlus chạy. |
| `db_python_hooks/after_energy_simulation.py` | Hook copy output, kiểm tra lỗi và tính KPI sau simulation. |

## Trạng thái active run

Active run `CH_A_2BR_S0` đã chạy qua các hook chính:

- `before_energy_idf_generation`: có apply và read-back, nhưng còn `WARN`.
- `before_energy_simulation`: đã tạo `patched_input.idf`, nhưng còn `WARN`.
- `after_energy_simulation`: simulation `PASS`, KPI đã ghi vào `results/kpi_summary.csv`.


## Nguyên tắc khi thêm hoặc sửa script

- Đọc `00_reference/` trước khi tạo hoặc sửa script.
- Đặt script đúng nhóm chức năng.
- Không hard-code đường dẫn nếu có thể dùng registry, `active_run.json` hoặc path manager.
- Không ghi kết quả simulation vào `04_data_library/`.
- Không đặt file dữ liệu nguồn vào `06_scripts/`.
- Mọi output runtime nên ghi vào đúng `07_runs/<batch_id>/<run_id>/`.

## Kiểm tra nhanh

```powershell
Get-ChildItem -Recurse .\DB_Generic_Simulation_Workspace\06_scripts
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\active_run.json
```

