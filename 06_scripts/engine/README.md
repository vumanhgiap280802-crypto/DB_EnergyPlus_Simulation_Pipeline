# 06_scripts/engine

`engine/` là nơi build logic chạy chung cho workspace. Hook trong `06_scripts/db_python_hooks/` nên mỏng: đọc `active_run.json`, gọi engine hoặc đọc output engine, rồi ghi kết quả đúng run folder.

## Active run hiện tại

```text
batch_CH_A_S0_single_validation / CH_A_2BR_S0 / run_CH_A_2BR_S0
```

Run này dùng:

| Mục | Giá trị |
| --- | --- |
| Model | `model_CAN_HO_A` |
| Dataset | `designbuilder_social_housing_hanoi_input_control` |
| Mapping set | `mapping_set_residential_sample` |
| Mode | `single_case_validation` |

## Output hiện có của active run

| Output | Vị trí | Trạng thái |
| --- | --- | --- |
| `path_context.json` | `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/` | Đã có |
| `case_context.json` | `generated/` | Đã có |
| `preflight_status.json` | `validation/` | `WARN` |
| `db_apply_plan.json` | `generated/` | Đã có |
| `db_apply_tables/*.csv` | `generated/db_apply_tables/` | Đã có |
| `db_apply_status.json` | `generated/` | `WARN` |
| `patched_input.idf` | `generated/` | Đã có |
| `db_before_energy_simulation_status.json` | `generated/` | `WARN` |
| `simulation_status.json` | `results/` | `PASS`, `0 Fatal`, `0 Severe`, `42 Warning` |
| `kpi_summary.csv` | `results/` | Đã có |
| `result_validation_report.csv` | `results/` | `18 PASS` |

## Nguyên tắc output đúng

IDF không phải là nguồn chứa toàn bộ data của workspace.

- Data như people, lights, equipment, infiltration, setpoint và schedule nên được áp vào DesignBuilder model ở hook `before_energy_idf_generation()` nếu API/attribute/table đã xác nhận được.
- IDF đã sinh bởi DesignBuilder chỉ nên được patch ở hook `before_energy_simulation()` cho các phần phù hợp như output request, schedule fallback, object EnergyPlus chi tiết hoặc diagnostics.
- `patched_input.idf` là bằng chứng đầu vào EnergyPlus sau patch, không phải nguồn dữ liệu lâu dài.
- Kết quả thô của từng run luôn nằm trong `07_runs/<batch_id>/<run_id>/results/`.
- Báo cáo tổng hợp sau cùng nằm trong `08_reports/`.

## Quy trình engine hiện tại

| Bước | Script | Chạy ở đâu | Output chính |
| --- | --- | --- | --- |
| 1 | `path_manager.py` | Ngoài DB hoặc trong hook | Đường dẫn chuẩn cho run folder. |
| 2 | `case_loader.py` | Ngoài DB hoặc trong hook | `case_context.json`. |
| 3 | `preflight_validator.py` | Ngoài DB hoặc trong hook | `validation/preflight_report.csv`, `preflight_status.json`. |
| 4 | `designbuilder_apply_planner.py` | Ngoài DB | `generated/db_apply_plan.json`, `generated/db_apply_tables/*.csv`. |
| 5 | `db_python_hooks/before_energy_idf_generation.py` | Trong DesignBuilder | `generated/db_apply_log.csv`, `db_apply_status.json`. |
| 6 | `db_python_hooks/before_energy_simulation.py` | Trong DesignBuilder | `generated/patched_input.idf`, `db_before_energy_simulation_log.csv`, status JSON. |
| 7 | `db_python_hooks/after_energy_simulation.py` | Trong DesignBuilder | `results/eplusout.*`, `kpi_summary.csv`, `simulation_status.json`. |

## Việc cần làm tiếp theo

1. Giảm warning của active run:
   - output request không hợp lệ trong `eplusout.err`;
   - target IDF object không tồn tại cho một số WC/LOGI People/Equipment;
   - baseline output thiếu cho `model_CAN_HO_A`.


2. Khi mở rộng nhiều case:
   - tạo batch/case bằng registry;
   - chạy preflight;
   - build apply plan;
   - chạy hook trong DesignBuilder;
   - kiểm tra `results/simulation_status.json` và `result_validation_report.csv`.

## Kiểm tra nhanh

```powershell
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\active_run.json
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\generated\db_apply_plan.json
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\simulation_status.json
```


