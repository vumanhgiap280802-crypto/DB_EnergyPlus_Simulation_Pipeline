# 07_runs

`07_runs` là nơi lưu dữ liệu sinh ra trong từng lần chạy simulation.

Nếu cần biết chi tiết một batch, hãy mở thư mục batch đó và đọc `README.md` hoặc manifest bên trong.

## Thư mục hiện tại

| Thư mục | Chức năng |
| --- | --- |
| `batch_CH_A_S0_single_validation/` | Batch active hiện tại cho `CH_A_2BR_S0`, model `model_CAN_HO_A`, dataset `designbuilder_social_housing_hanoi_input_control`. |
| `batch_20260505_apartment_c_sample/` | Batch mẫu ban đầu cho `SAMPLE_1BR_S0`, model `model_Apartment_C`. |
| `batch_TEMPLATE/` | Khung mẫu cho một batch chạy simulation, không chạy trực tiếp. |

## Active run hiện tại

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/
```

Kết quả mới nhất:

- `validation/preflight_status.json`: `WARN`.
- `generated/db_apply_status.json`: `WARN`.
- `generated/db_before_energy_simulation_status.json`: `WARN`.
- `results/simulation_status.json`: `PASS`, `0 Fatal`, `0 Severe`, `42 Warning`.
- `results/result_validation_report.csv`: `18 PASS`.

## Cấu trúc một run

```text
07_runs/<batch_id>/<run_id>/
|-- generated/
|-- results/
|-- logs/
|-- validation/
`-- run_manifest.json
```

Ý nghĩa:

- `generated/`: file sinh ra trước hoặc trong quá trình chạy, ví dụ apply plan, patched IDF, log hook.
- `results/`: kết quả EnergyPlus / DesignBuilder sau khi chạy, ví dụ `eplusout.sql`, `eplusout.err`, KPI.
- `logs/`: log chạy và lỗi runtime nếu có.
- `validation/`: kết quả kiểm tra ở cấp run.
- `run_manifest.json`: mô tả run và các đường dẫn chính.

## Không nên đặt ở đây

- IDF base của model. Phần đó nên đặt ở `05_models/<model_id>/base/`.
- Dữ liệu nguồn Excel. Phần đó nên đặt ở `01_sources/`.
- Dữ liệu đã chuẩn hóa. Phần đó nên đặt ở `04_data_library/`.
- Báo cáo tổng hợp cuối cùng. Phần đó nên đặt ở `08_reports/`.

## Luồng dùng thông thường

```text
03_registries/
-> 06_scripts/engine/
-> 07_runs/<batch_id>/<run_id>/
-> 08_reports/
```

## Kiểm tra nhanh

```powershell
Get-ChildItem .\DB_Generic_Simulation_Workspace\07_runs
Get-Content -Raw -Encoding UTF8 .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\simulation_status.json
```


