# DesignBuilder Scripting Reference - Bản rút gọn theo workspace mới

**Mục đích:** Tài liệu tham chiếu ngắn gọn để dựng và vận hành script Python before/after simulation trong DesignBuilder/EnergyPlus.  
**Áp dụng cho:** workspace multi-model có nhiều IDF/DSB, nhiều dataset, nhiều scenario và nhiều batch chạy.  
**Ngày cập nhật:** 05/05/2026.

## 1. Phạm vi bản rút gọn

Bản này được rút gọn từ tài liệu scripting reference dài để phục vụ trực tiếp cho workspace multi-model mới. Trọng tâm là vận hành Python before/after simulation, không phải trình bày toàn bộ lý thuyết EMS, C# hoặc source map.

Nội dung giữ lại:

- Python before/after simulation là lớp automation chính.
- IDF import/export và nguyên tắc không sửa trực tiếp `in.idf` như nguồn lâu dài.
- Mapping, registry, canonical data, manifest và validation.
- Output request, SQL result, KPI và batch reporting.
- EMS/C# chỉ giữ ở mức điều kiện sử dụng.

Nội dung đã lược bỏ hoặc rút gọn:

| Nhóm nội dung | Quyết định | Lý do |
|---|---|---|
| Source map dài | Lược bỏ | Chỉ cần giữ trong reference gốc. |
| EMS chi tiết | Rút xuống decision gate | Pipeline hiện tại ưu tiên Python. |
| C# chi tiết | Rút xuống decision gate | Chỉ dùng khi cần API sâu hoặc plugin. |
| Erl syntax / actuator table dài | Lược bỏ | Chỉ cần khi triển khai EMS thực tế. |
| Glossary / troubleshooting dài | Rút gọn | Giữ thành checklist vận hành. |

## 2. Nguyên tắc vận hành cho workspace mới

1. **Không hard-code Excel:** script không phụ thuộc tên sheet hoặc vị trí cột.
2. **Không hard-code case:** case được điều khiển bằng `case_matrix.csv` và `active_run.json`.
3. **Không hard-code zone:** zone/surface/construction nằm trong `05_models/<model_id>/mappings_model/`.
4. **Data first:** thông số chạy nằm trong `04_data_library/`, không nằm trong script.
5. **Mapping explicit:** mọi quan hệ data -> IDF object phải có file mapping.
6. **Baseline bắt buộc:** mỗi model cần baseline không script để so sánh.
7. **Manifest cho từng run:** mỗi run phải ghi model, dataset, scenario, weather, script version và mapping đã dùng.
8. **Fail fast:** thiếu zone/object/output quan trọng thì dừng case và ghi validation report.

## 3. Luồng dữ liệu mới

```text
01_sources/
  Excel / JSON / IDF / DSB / weather reference
        ↓ import / copy / normalize
04_data_library/
  canonical data + mappings_global + case_matrix
        ↓ case_id từ active_run.json
03_registries/
  tra project_id, model_id, dataset_id, weather_id, batch_id
        ↓
05_models/<model_id>/
  base + inventory + mappings_model + baseline_results
        ↓ before_energy_simulation.py
07_runs/<batch_id>/<run_id>/generated/
  manifest + patched_input.idf + validation_report
        ↓ EnergyPlus simulation
07_runs/<batch_id>/<run_id>/results/
  eplusout.err + eplusout.sql + kpi_summary
        ↓ aggregate_results.py
08_reports/<batch_id>/
  all_cases_kpi_summary + comparison_summary
```

## 4. Workspace tối ưu dùng cho scripting

```text
DB_Generic_Simulation_Workspace/
|
├── 00_reference/
├── 01_sources/
│   ├── excel/
│   ├── json/
│   ├── idf/
│   ├── designbuilder_input/
│   └── weather_reference/
├── 02_schema/
├── 03_registries/
├── 04_data_library/
│   ├── normalized/
│   ├── mappings_global/
│   └── cases/
├── 05_models/
│   ├── model_<model_id>/
│   │   ├── base/
│   │   ├── inventory/
│   │   ├── mappings_model/
│   │   └── baseline_results/
│   └── model_TEMPLATE/
├── 06_scripts/
│   ├── db_python_hooks/
│   ├── engine/
│   ├── importers/
│   ├── inventory/
│   ├── reporting/
│   └── tests/
├── 07_runs/
│   ├── batch_<batch_id>/
│   │   ├── run_<run_id>_<case_id>/
│   │   │   ├── generated/
│   │   │   └── results/
│   │   └── batch_manifest.json
│   └── batch_TEMPLATE/
├── 08_reports/
├── 09_archive/
├── config.json
├── active_run.json
├── workspace_manifest.json
├── environment_lock.json
├── README.md
└── run_notes.md
```

## 5. Vai trò các lớp dữ liệu trong workspace

| Lớp | Vai trò | Script xử lý thế nào |
|---|---|---|
| `01_sources` | Lưu nguồn gốc Excel/JSON/IDF/DSB/EPW. | Không patch trực tiếp; chỉ import hoặc copy có kiểm soát. |
| `03_registries` | Đăng ký project/model/dataset/weather/batch. | Script tra từ `case_id` để xác định input. |
| `04_data_library/normalized` | Data chuẩn hóa từ Excel/JSON. | Script đọc loads, schedules, setpoints, scenarios. |
| `04_data_library/mappings_global` | Mapping chung giữa data và object/field IDF. | Script biết parameter/output/KPI cần xử lý. |
| `05_models/<model_id>/mappings_model` | Mapping riêng theo IDF/model. | Script map zone/surface/construction thật. |
| `07_runs` | Input đã patch và output từng run. | Script ghi manifest, validation, patched IDF và KPI. |
| `08_reports` | Tổng hợp kết quả. | Reporting gom KPI theo batch/global. |

## 6. Registry tối thiểu cần có

| File | Trường tối thiểu | Mục đích |
|---|---|---|
| `project_registry.csv` | `project_id, project_name, location, note` | Quản lý dự án hoặc nhóm nghiên cứu. |
| `model_registry.csv` | `model_id, project_id, source_idf, source_dsb, baseline_idf, status` | Đăng ký IDF/DSB/model. |
| `dataset_registry.csv` | `dataset_id, source_file, version, status, note` | Đăng ký data sau khi import từ Excel/JSON. |
| `weather_registry.csv` | `weather_id, weather_mode, epw_name, city, db_set_directly, status` | Lưu vết weather; không bắt buộc DesignBuilder đọc EPW từ workspace. |
| `script_version_registry.csv` | `script_version, date, hash_or_tag, note` | Truy vết version script. |
| `batch_registry.csv` | `batch_id, description, case_matrix, status, created_date` | Đăng ký batch chạy mô phỏng. |

## 7. File điều khiển active run

`active_run.json` thay cho `active_case.json` và `active_batch.json`.

```json
{
  "active_batch_id": "batch_001_apartment_C",
  "active_case_id": "C_SAMPLE_1BR_S0",
  "run_id": "run_001",
  "mode": "normal",
  "fail_fast": true
}
```

Script hook chỉ cần đọc `active_run.json`, sau đó tra `case_matrix.csv` và registry để lấy đầy đủ model, dataset, scenario, weather và output mapping.

## 8. Case matrix là trung tâm điều khiển

`case_matrix.csv` nên trỏ bằng ID thay vì hard-code đường dẫn.

```csv
case_id,project_id,model_id,dataset_id,unit_type,scenario_id,weather_id,status
C_SAMPLE_1BR_S0,social_housing_hanoi,model_Apartment_C,dataset_v001,1BR,S0,Hanoi_IWEC,ready
C_SAMPLE_1BR_S1,social_housing_hanoi,model_Apartment_C,dataset_v001,1BR,S1,Hanoi_IWEC,ready
APT_A_2BR_S0,social_housing_hanoi,model_Apartment_A,dataset_v001,2BR,S0,Hanoi_IWEC,pending_mapping
```

Chỉ case có `status = ready` mới được đưa vào batch chính thức.

## 9. Mapping bắt buộc

### 9.1 Mapping global

| Mapping | Chức năng |
|---|---|
| `parameter_mapping.csv` | Quy định canonical field nào patch vào object/field IDF nào. |
| `output_mapping.csv` | Quy định Output:SQLite, Output:Variable, Output:Meter cần bật. |
| `result_kpi_mapping.csv` | Quy định KPI đọc từ meter/variable nào và đổi đơn vị thế nào. |

### 9.2 Mapping riêng theo model

| Mapping | Chức năng |
|---|---|
| `zone_mapping.csv` | Map zone_group/unit_type với zone thật trong IDF/DesignBuilder. |
| `surface_mapping.csv` | Map surface/opening với nhóm envelope hoặc zone. |
| `construction_mapping.csv` | Map construction hiện có với envelope variant. |
| `schedule_mapping.csv` | Map schedule thật trong IDF/DB với schedule_id trong data library. |

Không dùng chung `zone_mapping.csv` cho nhiều IDF trừ khi đã kiểm chứng tên zone và chức năng phòng giống nhau hoàn toàn.

## 10. Vai trò các script trong workspace

```text
06_scripts/
├── db_python_hooks/
│   ├── before_energy_idf_generation.py
│   ├── before_energy_simulation.py
│   └── after_energy_simulation.py
├── engine/
│   ├── case_loader.py
│   ├── model_loader.py
│   ├── dataset_loader.py
│   ├── mapping_loader.py
│   ├── idf_patcher.py
│   ├── output_requester.py
│   ├── result_reader.py
│   ├── kpi_calculator.py
│   ├── validator.py
│   ├── manifest_writer.py
│   └── path_manager.py
├── importers/
├── inventory/
├── reporting/
└── tests/
```

Hook DesignBuilder nên càng mỏng càng tốt. Hook gọi engine; engine đọc case/mapping/data và xử lý chi tiết.

## 11. Hook dùng trong workflow hiện tại

| Hook | Mức ưu tiên | Việc nên làm |
|---|---|---|
| `before_energy_idf_generation()` | Tùy chọn | Bật output cấp DesignBuilder nếu cần, ví dụ SQLite/RDD. |
| `before_energy_simulation()` | Bắt buộc | Mở IDF đã sinh, patch data, thêm Output:SQLite/Variable/Meter, ghi validation. |
| `after_energy_simulation()` | Bắt buộc | Kiểm tra err/sql/end, đọc KPI, ghi result validation và report. |

Lưu ý: nếu mới `SetAttribute` model trong `before_energy_simulation()`, thay đổi có thể không đi vào IDF hiện tại vì IDF đã được tạo. Với hook này, ưu tiên sửa IDF đã sinh.

## 12. Luồng Python before simulation

1. Đọc `config.json` và `active_run.json`.
2. Kiểm tra case status trong `case_matrix.csv`.
3. Tra `model_id`, `dataset_id`, `scenario_id`, `weather_id` trong registry.
4. Load canonical data và scenario.
5. Load `mappings_global` và `mappings_model`.
6. Mở IDF do DesignBuilder vừa sinh.
7. Validate zone/object/schedule/construction/output tồn tại.
8. Patch IDF theo `parameter_mapping`.
9. Thêm `Output:SQLite`, `Output:Variable`, `Output:Meter` theo `output_mapping`.
10. Ghi `manifest.json`, `patched_input.idf`, `validation_report.csv`, `patch_log.txt`.
11. Nếu validation fail nghiêm trọng thì dừng case.

## 13. Luồng Python after simulation

1. Kiểm tra `eplusout.err`, `eplusout.end` và `eplusout.sql`.
2. Đếm Fatal/Severe/Warning.
3. Đọc `result_kpi_mapping.csv`.
4. Đọc meter/variable từ `eplusout.sql`.
5. Đổi đơn vị, ví dụ J -> kWh.
6. Tính KPI tổng hợp: EUI, cooling, heating, lighting, equipment, unmet/overheat nếu có.
7. So sánh với baseline nếu có.
8. Ghi `kpi_summary.csv`, `result_validation_report.csv`, `simulation_status.json`.
9. Gửi dữ liệu cho `reporting/aggregate_results.py` sau batch.

## 14. Output và KPI tối thiểu

### Output bắt buộc

| Output | Lý do |
|---|---|
| `Output:SQLite` | Cần để đọc KPI ổn định từ `eplusout.sql`. |
| `Output:Meter` | Cần cho electricity, cooling, heating, lights, equipment. |
| `Output:Variable` | Cần cho temperature, humidity, comfort, unmet/overheat nếu phân tích chi tiết. |
| `Output:VariableDictionary` | Nên bật trong giai đoạn discovery để tạo `.rdd/.mdd`. |

### KPI tối thiểu

| KPI | Nguồn khuyến nghị |
|---|---|
| `electricity_facility_kwh` | Meter `Electricity:Facility` trong SQL. |
| `cooling_kwh` | Cooling meter/variable tùy HVAC model. |
| `heating_kwh` | Heating meter/variable tùy HVAC model. |
| `lighting_kwh` | `InteriorLights:Electricity`. |
| `equipment_kwh` | `InteriorEquipment:Electricity`. |
| `eui_kwh_m2_year` | Tổng năng lượng / diện tích sàn. |
| `unmet_hours` | Summary output hoặc variable phù hợp. |
| `overheating_hours` | Python post-process zone temp hoặc EMS output nếu có. |

## 15. IDF import/export: quy tắc cần giữ

- IDF import vào DesignBuilder chủ yếu đáng tin cho geometry, zone, material/construction chính.
- Schedule, loads, output, HVAC đặc thù và EMS nên được tái thiết lập bằng data layer/script.
- Không sửa trực tiếp `in.idf` như nguồn lâu dài vì file này có thể bị ghi đè trước simulation tiếp theo.
- Khi cần bản lưu, dùng IDF export từ DesignBuilder hoặc bản `patched_input.idf` trong `07_runs/<batch>/<run>/generated/`.
- Mỗi model phải có `baseline_export_from_DB.idf` và `baseline_results` trước khi chạy batch chính thức.

## 16. Khi nào dùng EMS hoặc C#

### EMS chỉ dùng khi có logic runtime

Dùng EMS khi control phụ thuộc trạng thái trong lúc EnergyPlus chạy, ví dụ:

- natural ventilation theo nhiệt độ/CO2;
- shading/window/fan control theo sensor;
- optimum start;
- custom output runtime.

Trước khi triển khai EMS phải tạo và kiểm tra `.rdd`, `.mdd`, `.edd` của model thật. Không giả định actuator có sẵn cho mọi IDF.

### C# chỉ dùng khi Python không đủ

Dùng C# khi cần:

- truy cập sâu DesignBuilder API/Object Model;
- plugin hoặc menu nội bộ;
- robust code cho nhiều người dùng;
- thư viện .NET/EpNet hoặc logic cần typing chặt.

Trong giai đoạn hiện tại, Python before/after là đủ để xây pipeline data-driven.

## 17. Quy trình triển khai theo workspace mới

| Phase | Công việc | Output cần có |
|---|---|---|
| 0 | Khóa workspace và source | `workspace_manifest.json`, `environment_lock.json`. |
| 1 | Import/normalize Excel/JSON | canonical data trong `04_data_library/normalized/`. |
| 2 | Onboard model | `05_models/<model_id>/base/`, inventory, baseline. |
| 3 | Tạo mapping | mappings_global + mappings_model. |
| 4 | Output-only test | SQL tồn tại, meter đọc được, validation pass. |
| 5 | Chạy một case nhỏ | manifest, patched IDF, KPI, status. |
| 6 | Chạy batch | `07_runs/<batch_id>/...` đầy đủ. |
| 7 | Tổng hợp báo cáo | `08_reports/<batch_id>/all_cases_kpi_summary.csv`. |

## 18. Checklist trước simulation

- `active_run.json` đúng batch/case/run.
- `case_matrix.csv` có `status = ready`.
- `model_registry.csv` và `dataset_registry.csv` có entry hợp lệ.
- Model có baseline không script.
- Model có inventory đầy đủ.
- `zone_mapping.csv` khớp zone thật trong IDF/DB.
- `parameter_mapping.csv` không trỏ tới object/field thiếu.
- `output_mapping.csv` có `Output:SQLite`.
- `validation_report.csv` không có lỗi fatal.
- Script đã được enable trong DesignBuilder Script Manager.

## 19. Checklist sau simulation

- `eplusout.err` không có Fatal.
- Severe đã được review.
- `eplusout.end` báo run hoàn thành.
- `eplusout.sql` tồn tại nếu KPI đọc SQL.
- KPI không null, NaN hoặc âm bất thường.
- Kết quả không lệch vô lý so với baseline.
- `kpi_summary.csv`, `result_validation_report.csv`, `simulation_status.json` đã ghi đúng run folder.
- Nếu batch xong, đã chạy `aggregate_results.py`.

## 20. Starter files tối thiểu

### `output_mapping.csv`

```csv
object_type,key_value,variable_name,frequency,required
Output:SQLite,,SimpleAndTabular,,yes
Output:Variable,*,Zone Mean Air Temperature,Hourly,yes
Output:Variable,*,Zone Air Relative Humidity,Hourly,no
Output:Meter,,Electricity:Facility,RunPeriod,yes
Output:Meter,,InteriorLights:Electricity,RunPeriod,yes
Output:Meter,,InteriorEquipment:Electricity,RunPeriod,yes
```

### `result_kpi_mapping.csv`

```csv
kpi_name,source_file,source_type,key_value,variable_or_meter,frequency,unit_in,unit_out,conversion
electricity_facility_kwh,eplusout.sql,Meter,,Electricity:Facility,RunPeriod,J,kWh,/3600000
lighting_kwh,eplusout.sql,Meter,,InteriorLights:Electricity,RunPeriod,J,kWh,/3600000
equipment_kwh,eplusout.sql,Meter,,InteriorEquipment:Electricity,RunPeriod,J,kWh,/3600000
eui_kwh_m2_year,calculated,KPI,,,Annual,kWh,kWh/m2,energy/floor_area
```

### `zone_mapping.csv`

```csv
unit_type,zone_group,idf_zone_name,db_zone_name,apply_load,apply_schedule,apply_hvac,note
1BR,living_bedroom,BLOCK1:ZONE1,,yes,yes,yes,example only
1BR,wc,BLOCK1:WC,,no,yes,no,example only
```

## 21. Kết luận sử dụng

Tài liệu này là bản vận hành rút gọn. Khi triển khai workspace mới, không cần đọc toàn bộ reference gốc ở mỗi bước. Trình tự đúng là:

```text
workspace -> normalize data -> onboard model -> inventory -> mapping -> output-only test -> one case -> batch -> report
```

Khi thêm IDF, Excel hoặc dự án mới, không sửa script chính. Chỉ thêm source, registry entry, model folder, mapping riêng và case trong `case_matrix.csv`.
