# batch_CH_A_S0_single_validation

Batch này là batch active hiện tại cho case `CH_A_2BR_S0`.

## Nội dung

| Mục | Giá trị |
| --- | --- |
| Batch ID | `batch_CH_A_S0_single_validation` |
| Model | `model_CAN_HO_A` |
| Dataset | `designbuilder_social_housing_hanoi_input_control` |
| Mapping set | `mapping_set_residential_sample` |
| Case | `CH_A_2BR_S0` |
| Run | `run_CH_A_2BR_S0` |
| Trạng thái registry | `ready` |

## Kết quả hiện tại

Run chính:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/
```

Tóm tắt:

| Hạng mục | File | Trạng thái |
| --- | --- | --- |
| Preflight | `validation/preflight_status.json` | `WARN` |
| Apply trước IDF generation | `generated/db_apply_status.json` | `WARN` |
| Patch trước simulation | `generated/db_before_energy_simulation_status.json` | `WARN` |
| Simulation | `results/simulation_status.json` | `PASS`, `0 Fatal`, `0 Severe`, `42 Warning` |
| KPI | `results/kpi_summary.csv` | Đã có |
| Result validation | `results/result_validation_report.csv` | `18 PASS` |

## Việc cần làm tiếp theo

- Review `results/eplusout_err_messages.csv` để giảm warning.
- Bổ sung baseline output cho `model_CAN_HO_A` nếu muốn preflight sạch hơn.

## Kiểm tra nhanh

```powershell
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\batch_manifest.json
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\simulation_status.json
```
