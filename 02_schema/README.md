# 02_schema

`02_schema` là nơi lưu schema dùng để kiểm tra cấu trúc dữ liệu trước khi chạy workspace.

Schema trong thư mục này được rebuild từ dữ liệu hiện có trong workspace: registry, data library, Excel nguồn, inventory IDF, mapping theo model và bộ output DesignBuilder / EnergyPlus baseline.

## Kết quả build hiện tại

Theo `schema_build_manifest.json`:

| Mục | Giá trị |
| --- | --- |
| File schema trực tiếp | `75` |
| SQLite table trong `eplusout.sql` | `33` |
| SQLite view trong `eplusout.sql` | `7` |
| Tổng định nghĩa schema khi tính cả SQLite table/view | `114` |
| Schema chưa build được | `3` |

Theo `schema_validation_report.csv`:

| Status | Count |
| --- | --- |
| `PASS` | `79` |
| `UNBUILDABLE` | `3` |

`UNBUILDABLE` là các mục chưa có đủ dữ liệu nguồn hoặc cần parser chuyên dụng. Đây không đồng nghĩa với lỗi simulation của active run.

## Nhóm schema

| Nhóm | Chức năng |
| --- | --- |
| `registry/` | Schema cho các file CSV trong `03_registries`. |
| `data_library/` | Schema cho common dictionary, mapping global, dataset manifest, normalized dataset, case và validation CSV. |
| `excel/` | Schema cho từng sheet trong file Excel nguồn. |
| `idf_inventory/` | Schema cho inventory trích từ IDF. |
| `model_mapping/` | Schema cho mapping riêng của từng model trong `05_models/<model_id>/mappings_model`. |
| `energyplus/` | Schema cho output DesignBuilder / EnergyPlus baseline, gồm SQL catalog và các file `eplusout.*` cần thiết. |

## Nguyên tắc quan trọng

Schema chỉ kiểm tra cấu trúc, tên cột, kiểu dữ liệu cơ bản và hình dạng record. Schema không khóa cứng số lượng zone, tên zone, số lượng surface, tên surface hay số lượng output object của model hiện tại.

Thông tin riêng theo model vẫn nằm ở:

```text
05_models/<model_id>/inventory/
05_models/<model_id>/mappings_model/
```

## File tổng hợp

| File | Chức năng |
| --- | --- |
| `schema_build_manifest.json` | Tổng hợp số lượng schema đã build, số table/view SQLite và ghi chú build. |
| `schema_build_summary.csv` | Liệt kê từng schema đã build, nguồn dữ liệu và vị trí file schema. |
| `schema_validation_report.csv` | Báo cáo kết quả kiểm tra dữ liệu hiện có theo schema. |
| `unbuildable_schema_report.csv` | Liệt kê schema chưa thể build và dữ liệu cần bổ sung. |

## Cách rebuild và kiểm tra

```powershell
python .\DB_Generic_Simulation_Workspace\06_scripts\schema\build_workspace_schema.py
python .\DB_Generic_Simulation_Workspace\06_scripts\validation\validate_workspace_schema.py
Import-Csv .\DB_Generic_Simulation_Workspace\02_schema\schema_validation_report.csv | Group-Object status | Select-Object Name, Count
```

