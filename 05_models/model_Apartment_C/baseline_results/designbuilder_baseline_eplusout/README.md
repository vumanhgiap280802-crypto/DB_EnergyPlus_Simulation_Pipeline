# designbuilder_baseline_eplusout

Thư mục này lưu bản copy output baseline từ DesignBuilder / EnergyPlus cho `model_Apartment_C`.

Nguồn copy ban đầu:

```text
C:\Users\ASUS\AppData\Local\DesignBuilder\EnergyPlus
```

Thời điểm bộ file nguồn: khoảng `2026-05-05 15:05`.

Mục đích của bộ file này là làm dữ liệu tham chiếu để tạo schema output, kiểm tra lỗi simulation, đọc output dictionary và đối chiếu báo cáo baseline của model.

## Lưu ý hiện tại

- Bộ baseline này thuộc `model_Apartment_C`, không phải `model_CAN_HO_A`.
- Active run hiện tại dùng `model_CAN_HO_A`, nên preflight vẫn có cảnh báo thiếu baseline output cho `model_CAN_HO_A`.
- Nếu cần preflight sạch cho active model, cần tạo/copy bộ baseline tương tự vào `05_models/model_CAN_HO_A/baseline_results/designbuilder_baseline_eplusout/`.

## File đã copy

| File | Mục đích |
| --- | --- |
| `eplusout.audit` | Nhật ký audit của EnergyPlus. |
| `eplusout.bnd` | Thông tin node/branch, hữu ích cho kiểm tra HVAC topology. |
| `eplusout.dxf` | File hình học DXF do EnergyPlus xuất ra. |
| `eplusout.edd` | EnergyPlus Data Dictionary cho EMS/internal variable nếu được bật. |
| `eplusout.eio` | Thông tin mô hình sau xử lý, dùng để đọc summary zone/surface/system. |
| `eplusout.end` | Dấu hiệu kết thúc run. |
| `eplusout.err` | Lỗi và cảnh báo simulation. |
| `eplusout.eso` | Output time-series dạng ESO. |
| `eplusout.mdd` | Meter Data Dictionary, dùng để tạo schema meter output. |
| `eplusout.mtd` | Thông tin chi tiết liên kết giữa output và meter. |
| `eplusout.mtr` | Output meter result. |
| `eplusout.rdd` | Report Data Dictionary, dùng để tạo schema output variable. |
| `eplusout.shd` | Thông tin shading output. |
| `eplusout.sql` | SQLite output, dùng để tạo schema SQL và đọc kết quả bằng công cụ SQLite. |
| `eplustbl(Filtered).htm` | Báo cáo HTML đã lọc từ EnergyPlus. |
| `eplustbl.csv` | Báo cáo tabular dạng CSV. |
| `eplustbl.htm` | Báo cáo HTML đầy đủ từ EnergyPlus. |
| `epluszsz.csv` | Kết quả zone sizing dạng CSV. |
| `RunEPDLL.err` | Log lỗi của wrapper chạy EnergyPlus từ DesignBuilder. |

## File chưa có trong nguồn

Tại thời điểm copy, thư mục nguồn chưa có:

- `eplusout.csv`

Nếu cần output time-series dạng CSV trực tiếp, cần bật cấu hình output tương ứng trong DesignBuilder/EnergyPlus rồi chạy lại simulation.

