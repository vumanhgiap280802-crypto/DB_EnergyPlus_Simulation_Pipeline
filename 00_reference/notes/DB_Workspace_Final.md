# BẢN WORKSPACE HOÀN THIỆN CUỐI CÙNG

**Pipeline DesignBuilder / EnergyPlus dùng Python before & after simulation**

Áp dụng cho nhiều IDF, nhiều DesignBuilder model, nhiều bộ data, nhiều batch chạy

_Ngày cập nhật: 05/05/2026_

> **Kết luận chỉnh sửa**
> - Giữ cấu trúc dạng simulation engine tổng quát, không xây workspace quanh một Excel hoặc một IDF sample.
> - Đổi thư mục weather thành weather_reference để phản ánh vai trò lưu vết, không ép DesignBuilder đọc EPW từ workspace.
> - Tách rõ registry, canonical data, mapping global, mapping riêng theo model, baseline và run output.
> - Gộp active_case.json và active_batch.json thành active_run.json để điều khiển batch/case/run rõ hơn.
> - Các thư mục tests và archive được giữ nhưng đánh dấu là hỗ trợ, không phải thành phần bắt buộc để EnergyPlus chạy.

## 1. Đánh giá lại sự cần thiết của từng thư mục

Bảng dưới đây đánh giá từng thư mục trong bản workspace hiện có theo tiêu chí: có cần cho quá trình chạy thật không, có cần cho tái lập kết quả không, và có cần cho mở rộng nhiều model không.

| Mục | Quyết định | Lý do |
| --- | --- | --- |
| 00_reference | Giữ | Không trực tiếp chạy simulation nhưng cần để tra cứu hook, API, output và quy trình validation. Được xem là tài liệu chỉ đọc. |
| 01_sources | Giữ, sửa nhẹ | Cần để lưu file gốc. Đổi weather/ thành weather_reference/; chỉ lưu bản tham chiếu EPW, không ép DesignBuilder dùng đường dẫn này. |
| 02_schema | Giữ | Cần cho validate data khi có nhiều Excel/JSON. Có thể ít dùng ở sample nhưng cần cho workflow lâu dài. |
| 03_registries | Giữ | Bắt buộc khi có nhiều model, dataset, weather và batch. Tránh script tự quét folder rồi đoán file. |
| 04_data_library | Giữ | Là nơi chứa canonical data, mapping global và case_matrix. Đây là nguồn dữ liệu chính mà script engine đọc. |
| 05_models | Giữ | Bắt buộc. Mỗi IDF/DSB cần inventory, mapping riêng và baseline riêng. Không dùng chung zone_mapping cho nhiều model. |
| 06_scripts | Giữ, phân vai rõ | Là engine chung. db_python_hooks gọi engine; engine không hard-code 1BR/2BR/S0. tests là hỗ trợ, không bắt buộc cho run production. |
| 07_runs | Giữ | Bắt buộc để lưu generated input và results theo batch/run. Tránh ghi đè eplusout.sql và KPI của lần chạy cũ. |
| 08_reports | Giữ | Không cần cho EnergyPlus chạy, nhưng cần để tổng hợp KPI theo batch và toàn cục. |
| 09_archive | Giữ dạng hỗ trợ | Không phải runtime folder. Dùng lưu bản cũ hoặc failed runs; script chính không đọc từ đây. |
| active_case.json + active_batch.json | Gộp lại | Thay bằng active_run.json gồm active_batch_id, active_case_id và run_id để giảm nhầm lẫn. |
| weather/ | Đổi tên | Đổi thành weather_reference/. Weather thật có thể đã set trong DesignBuilder model; workspace chỉ cần lưu vết bằng weather_registry.csv. |
| workspace_manifest.json | Bổ sung | Ghi version/cấu trúc workspace, ngày cập nhật và phạm vi dùng. Hữu ích khi chuyển workspace qua máy khác. |
| environment_lock.json | Bổ sung | Ghi DesignBuilder, EnergyPlus, Python, eppy/db_eplusout_reader version nếu có. Giúp tái lập kết quả. |

## 2. Cấu trúc workspace hoàn thiện cuối cùng

```text

DB_Generic_Simulation_Workspace/
|
├── 00_reference/
│   ├── DesignBuilder_Scripting_Reference_Report.docx
│   ├── DesignBuilder_Script_Data_Control_Reference_Report.docx
│   └── notes/
│
├── 01_sources/
│   ├── excel/
│   ├── json/
│   ├── idf/
│   ├── designbuilder_input/
│   └── weather_reference/
│       ├── *.epw
│       └── README_weather.md
│
├── 02_schema/
│   ├── canonical_data_schema.json
│   ├── model_registry_schema.json
│   ├── dataset_registry_schema.json
│   ├── case_matrix_schema.json
│   ├── zone_mapping_schema.json
│   ├── parameter_mapping_schema.json
│   ├── output_mapping_schema.json
│   └── result_kpi_mapping_schema.json
│
├── 03_registries/
│   ├── project_registry.csv
│   ├── model_registry.csv
│   ├── dataset_registry.csv
│   ├── weather_registry.csv
│   ├── script_version_registry.csv
│   └── batch_registry.csv
│
├── 04_data_library/
│   ├── normalized/
│   │   ├── apartment_types.csv
│   │   ├── zone_groups.csv
│   │   ├── loads.csv
│   │   ├── schedules.csv
│   │   ├── setpoints.csv
│   │   ├── envelope_options.csv
│   │   ├── hvac_options.csv
│   │   ├── simulation_controls.csv
│   │   └── scenarios.csv
│   │
│   ├── mappings_global/
│   │   ├── parameter_mapping.csv
│   │   ├── output_mapping.csv
│   │   └── result_kpi_mapping.csv
│   │
│   └── cases/
│       ├── case_matrix.csv
│       └── batch_case_matrix.csv
│
├── 05_models/
│   ├── model_<model_id>/
│   │   ├── base/
│   │   │   ├── original.idf
│   │   │   ├── imported_model.dsb
│   │   │   └── baseline_export_from_DB.idf
│   │   │
│   │   ├── inventory/
│   │   │   ├── idf_zone_inventory.csv
│   │   │   ├── idf_surface_inventory.csv
│   │   │   ├── idf_opening_inventory.csv
│   │   │   ├── idf_construction_inventory.csv
│   │   │   ├── idf_schedule_inventory.csv
│   │   │   ├── idf_load_inventory.csv
│   │   │   └── idf_output_inventory.csv
│   │   │
│   │   ├── mappings_model/
│   │   │   ├── zone_mapping.csv
│   │   │   ├── surface_mapping.csv
│   │   │   ├── construction_mapping.csv
│   │   │   └── schedule_mapping.csv
│   │   │
│   │   └── baseline_results/
│   │       ├── eplusout.err
│   │       ├── eplusout.sql
│   │       ├── eplusout.rdd
│   │       ├── eplusout.mdd
│   │       ├── baseline_kpi_summary.csv
│   │       └── baseline_manifest.json
│   │
│   └── model_TEMPLATE/
│
├── 06_scripts/
│   ├── db_python_hooks/
│   │   ├── before_energy_idf_generation.py
│   │   ├── before_energy_simulation.py
│   │   └── after_energy_simulation.py
│   │
│   ├── engine/
│   │   ├── case_loader.py
│   │   ├── model_loader.py
│   │   ├── dataset_loader.py
│   │   ├── mapping_loader.py
│   │   ├── idf_patcher.py
│   │   ├── output_requester.py
│   │   ├── result_reader.py
│   │   ├── kpi_calculator.py
│   │   ├── validator.py
│   │   ├── manifest_writer.py
│   │   └── path_manager.py
│   │
│   ├── importers/
│   ├── inventory/
│   ├── reporting/
│   └── tests/
│
├── 07_runs/
│   ├── batch_<batch_id>/
│   │   ├── run_<run_id>_<case_id>/
│   │   │   ├── generated/
│   │   │   │   ├── manifest.json
│   │   │   │   ├── patched_input.idf
│   │   │   │   ├── validation_report.csv
│   │   │   │   └── patch_log.txt
│   │   │   │
│   │   │   └── results/
│   │   │       ├── eplusout.err
│   │   │       ├── eplusout.sql
│   │   │       ├── kpi_summary.csv
│   │   │       ├── result_validation_report.csv
│   │   │       └── simulation_status.json
│   │   └── batch_manifest.json
│   │
│   └── batch_TEMPLATE/
│
├── 08_reports/
│   ├── batch_<batch_id>/
│   │   ├── all_cases_kpi_summary.csv
│   │   ├── comparison_summary.xlsx
│   │   └── script_run_log.csv
│   │
│   └── global/
│       ├── all_batches_summary.csv
│       └── model_comparison_summary.xlsx
│
├── 09_archive/
│   ├── old_sources/
│   ├── old_mappings/
│   ├── old_scripts/
│   └── failed_runs/
│
├── config.json
├── active_run.json
├── workspace_manifest.json
├── environment_lock.json
├── README.md
└── run_notes.md

```

## 3. Vai trò vận hành của từng nhóm chính

| Thư mục | Vai trò | Script có cần đọc/ghi? | Ghi chú vận hành |
| --- | --- | --- | --- |
| 00_reference | Tham chiếu kỹ thuật | Không | Giữ chỉ đọc. Không dùng làm input trực tiếp cho case. |
| 01_sources | Lưu file gốc | Không trực tiếp | Excel/JSON/IDF/DSB/EPW gốc phải được import hoặc copy vào model folder trước khi chạy. |
| 02_schema | Kiểm soát cấu trúc data | Có, khi validate | Giúp ngăn lỗi trước khi patch IDF. Có thể bỏ qua ở thử nghiệm nhỏ nhưng nên giữ cho multi-model. |
| 03_registries | Đăng ký project/model/dataset/weather/batch | Có | Script tra registry từ case_id để biết phải dùng model, dataset, weather và batch nào. |
| 04_data_library | Nguồn data chuẩn hóa và mapping global | Có | Script đọc canonical data, parameter mapping, output mapping và KPI mapping từ đây. |
| 05_models | Quản lý từng IDF/DSB/model | Có | Mỗi model có baseline, inventory và mapping riêng. Đây là lớp chống nhầm zone/object giữa các IDF. |
| 06_scripts | Engine Python dùng chung | Có | Hook DesignBuilder chỉ gọi engine; engine đọc case/mapping/data, patch IDF và đọc kết quả. |
| 07_runs | Kết quả từng lần chạy | Có | Lưu patched_input, manifest, validation, eplusout và KPI theo batch/run. Không ghi đè. |
| 08_reports | Tổng hợp kết quả | Sau run | Gom KPI theo batch và global. Không chứa eplusout thô. |
| 09_archive | Lưu trữ bản cũ/lỗi | Không | Chỉ để truy vết; script chính không đọc từ đây. |

## 4. Registry tối thiểu cần có

| Registry | Trường tối thiểu | Vai trò |
| --- | --- | --- |
| project_registry.csv | project_id, project_name, location, note | Quản lý dự án hoặc nhóm nghiên cứu. |
| model_registry.csv | model_id, project_id, source_idf, source_dsb, baseline_idf, status | Đăng ký từng IDF/DSB/model. |
| dataset_registry.csv | dataset_id, source_file, version, status, note | Đăng ký từng bộ data sau khi import từ Excel/JSON. |
| weather_registry.csv | weather_id, weather_mode, epw_name, city, workspace_copy, db_set_directly, status | Lưu vết weather. Không bắt buộc DesignBuilder đọc EPW từ workspace. |
| script_version_registry.csv | script_version, date, hash_or_tag, note | Truy vết version script khi kết quả thay đổi. |
| batch_registry.csv | batch_id, description, case_matrix, status, created_date | Đăng ký batch chạy mô phỏng. |

> **Quy tắc weather sau khi chỉnh**
> - Nếu weather đã chọn trực tiếp trong DesignBuilder model, đặt weather_mode = designbuilder_model_setting.
> - Nếu script cần ép/patch weather, đặt weather_mode = workspace_epw và trỏ tới weather_reference.
> - case_matrix.csv chỉ nên gọi weather_id, không hard-code đường dẫn EPW.
> - manifest.json phải ghi weather_id và weather_mode đã dùng cho từng run.

## 5. Mapping global và mapping riêng theo model

| File mapping | Vị trí cuối cùng | Vai trò |
| --- | --- | --- |
| parameter_mapping.csv | 04_data_library/mappings_global/ | Quy định canonical field hoặc json_path sẽ patch vào object/field IDF nào. |
| output_mapping.csv | 04_data_library/mappings_global/ | Quy định Output:SQLite, Output:Variable, Output:Meter cần bật. |
| result_kpi_mapping.csv | 04_data_library/mappings_global/ | Quy định KPI đọc từ meter/variable nào và đổi đơn vị thế nào. |
| zone_mapping.csv | 05_models/<model_id>/mappings_model/ | Nối unit_type/zone_group với idf_zone_name/db_zone_name của model cụ thể. |
| surface_mapping.csv | 05_models/<model_id>/mappings_model/ | Nối surface/window/opening với zone hoặc envelope group. |
| construction_mapping.csv | 05_models/<model_id>/mappings_model/ | Nối construction hiện có trong IDF với envelope_variant. |
| schedule_mapping.csv | 05_models/<model_id>/mappings_model/ | Nối schedule trong IDF/DB với schedule_id trong data library. |

## 6. active_run.json và case_matrix.csv

Bản cuối cùng thay active_case.json và active_batch.json bằng active_run.json. Thiết kế này giúp DesignBuilder hook xác định đúng batch, case và run mà không phải sửa code.

```json

{
  "active_batch_id": "batch_001_apartment_C",
  "active_case_id": "C_SAMPLE_1BR_S0",
  "active_run_id": "run_001_C_SAMPLE_1BR_S0",
  "mode": "production",
  "fail_fast": true
}

```

| Trường trong case_matrix.csv | Ý nghĩa |
| --- | --- |
| case_id | Mã case duy nhất. Ví dụ C_SAMPLE_1BR_S0. |
| project_id | Dự án hoặc nhóm nghiên cứu. |
| model_id | Model sẽ dùng; trỏ tới 05_models/<model_id>. |
| dataset_id | Bộ data chuẩn hóa sẽ dùng. |
| unit_type | Loại căn hoặc loại không gian: 1BR, 2BR, studio, office, v.v. |
| scenario_id | Kịch bản như S0, S1, low_load, better_glass, v.v. |
| weather_id | Trỏ tới weather_registry.csv. |
| status | ready, pending_mapping, pending_baseline, hold_mapping_check, disabled. |

## 7. Cấu trúc một run và điều kiện pass

| File | Vai trò |
| --- | --- |
| generated/manifest.json | Ghi case_id, model_id, dataset_id, scenario_id, weather_id, script_version, mapping đã dùng. |
| generated/patched_input.idf | IDF sau khi patch trước simulation. Đây là bằng chứng đầu vào cho EnergyPlus. |
| generated/validation_report.csv | Kiểm tra trước simulation: thiếu zone/object/output, lỗi đơn vị, lỗi mapping. |
| generated/patch_log.txt | Nhật ký các thay đổi script đã áp vào IDF. |
| results/eplusout.err | Log lỗi/cảnh báo. Fatal thì case fail. Severe phải review. |
| results/eplusout.sql | Nguồn chính để đọc KPI nếu Output:SQLite đã bật. |
| results/kpi_summary.csv | KPI cuối cùng của case. |
| results/result_validation_report.csv | Kiểm tra sau simulation: null, NaN, âm bất thường, lệch baseline. |
| results/simulation_status.json | Trạng thái pass/fail, số Fatal/Severe/Warning, thời gian chạy. |

## 8. Bản tối thiểu và bản đầy đủ

| Mức triển khai | Thành phần |
| --- | --- |
| Bản tối thiểu để chạy sample | 01_sources, 03_registries, 04_data_library, 05_models, 06_scripts, 07_runs, config.json, active_run.json |
| Bản đầy đủ cho production/multi-model | Thêm 00_reference, 02_schema, 08_reports, 09_archive, workspace_manifest.json, environment_lock.json |
| Không nên bỏ | 03_registries, 04_data_library, 05_models, 07_runs. Đây là các lớp chống hard-code và chống ghi đè. |
| Có thể để trống lúc đầu | weather_reference, tests, archive, reports/global. Nhưng vẫn nên giữ khung thư mục. |

## 9. Quy trình vận hành cuối cùng

- Đưa file nguồn vào 01_sources và đăng ký trong registry tương ứng.

- Import Excel/JSON thành canonical data trong 04_data_library/normalized.

- Tạo model folder trong 05_models cho từng IDF/DSB.

- Extract inventory cho model mới.

- Import vào DesignBuilder, chạy baseline không script và export baseline IDF.

- Tạo mappings_model cho model mới, đặc biệt là zone_mapping.csv.

- Thêm case vào case_matrix.csv với status = ready sau khi mapping pass.

- Tạo active_run.json cho case đang chạy.

- Chạy output-only test trước khi patch data lớn.

- Chạy một case nhỏ, validate, sau đó mới chạy batch.

- Gom kết quả vào 08_reports theo batch và global.

## 10. Quy tắc chốt cho bản workspace cuối

- Không sửa trực tiếp file trong 01_sources bằng script.

- Không dùng chung zone_mapping cho nhiều IDF nếu chưa kiểm chứng giống nhau hoàn toàn.

- Không hard-code Excel, sheet, zone, case, output hoặc KPI trong script.

- Không ghi đè run cũ; nếu chạy lại thì tạo run_id mới hoặc batch_id mới.

- case_matrix chỉ được chạy batch khi status = ready.

- Mỗi run bắt buộc có manifest, validation_report, patch_log, simulation_status và kpi_summary.

- Weather được quản lý bằng weather_registry; EPW trong workspace chỉ là bản reference nếu DesignBuilder đã set weather trong model.

- Archive là vùng lưu trữ, không phải input của script chính.

> **Kết luận cuối cùng**
> - Workspace sau khi sửa là một simulation engine tổng quát, không còn phụ thuộc vào sample Excel/IDF.
> - Các lớp bắt buộc để chạy có kiểm soát là registries, data_library, models, scripts và runs.
> - Các lớp hỗ trợ là reference, schema, reports và archive; nên giữ để đảm bảo tái lập, kiểm tra và vận hành lâu dài.
> - Khi thêm file mới, không sửa script chính; chỉ thêm source, registry entry, model folder, mapping model và case trong case_matrix.
