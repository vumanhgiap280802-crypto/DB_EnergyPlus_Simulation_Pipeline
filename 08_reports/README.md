# 08_reports

`08_reports` là nơi lưu báo cáo được tạo sau khi xử lý kết quả simulation.

Nếu cần biết chi tiết một thư mục con trong `08_reports`, hãy mở thư mục con đó và đọc `README.md` bên trong nếu có.

## Thư mục con hiện tại

| Thư mục | Chức năng |
| --- | --- |
| `global/` | Nơi lưu báo cáo tổng quan hoặc báo cáo gộp nhiều batch. |
| `batch_TEMPLATE/` | Khung mẫu cho báo cáo theo từng batch. |

## Báo cáo hiện có

| File | Chức năng |
| --- | --- |
| `global/workspace_status_2026-05-06.md` | Báo cáo trạng thái workspace tại thời điểm sample run cũ. Hữu ích để xem lịch sử, nhưng active run hiện tại đã là `CH_A_2BR_S0`. |

Kết quả runtime mới nhất hiện nằm trong:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/
```

Nếu cần báo cáo tổng hợp mới, nên tạo report mới trong `08_reports/global/` hoặc `08_reports/<batch_id>/`, không sửa trực tiếp kết quả thô trong `07_runs/`.

## Nên đặt ở đây

- Báo cáo tổng hợp KPI.
- Bảng so sánh kết quả giữa các case.
- Báo cáo validation sau khi chạy.
- Báo cáo trạng thái workspace.
- Biểu đồ hoặc file trình bày kết quả cuối cùng.

## Không nên đặt ở đây

- File EnergyPlus gốc như `eplusout.sql`, `eplusout.err`, `eplusout.csv`. Các file đó nên nằm ở `07_runs/`.
- Dữ liệu nguồn.
- Script tạo báo cáo.
- Mapping hoặc schema.

## Luồng dùng thông thường

```text
07_runs/
-> script reporting
-> 08_reports/
```

## Kiểm tra nhanh

```powershell
Get-ChildItem -Recurse .\DB_Generic_Simulation_Workspace\08_reports
Get-ChildItem .\DB_Generic_Simulation_Workspace\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results
```

