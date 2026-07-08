# Sơ đồ logic workspace DesignBuilder

File này là sơ đồ logic tổng hợp của `DB_Generic_Simulation_Workspace`, viết bằng tiếng Việt để dễ đọc và dễ chỉnh tay.

## Định dạng được chọn

Định dạng phù hợp nhất cho workspace hiện tại là **Mermaid trong Markdown**:

- Dễ chỉnh tay bằng editor thường vì toàn bộ sơ đồ là text.
- Có thể preview trực tiếp trong VS Code, GitHub, GitLab hoặc Mermaid Live Editor.
- Phù hợp với workspace có nhiều CSV/JSON/Python script vì diff rõ ràng hơn ảnh hoặc file binary.
- Không phụ thuộc phần mềm vẽ riêng như draw.io.

Nếu cần kéo thả bằng UI sau này, có thể copy từng block `mermaid` vào <https://mermaid.live/> rồi export sang SVG/PNG. Bản nguồn nên giữ ở Markdown để sửa tay.

## Phạm vi đọc

Workspace hiện có các nhóm chính: `00_reference`, `01_sources`, `02_schema`, `03_registries`, `04_data_library`, `05_models`, `06_scripts`, `07_runs`, `08_reports`, `09_archive`.

Đã đọc luồng qua README, registry, manifest, schema report, script Python, mapping CSV, apply plan, hook status và output KPI. Các file backup `.zip`, tài liệu `.docx`, workbook `.xlsx`, SQLite `.sql`, IDF lớn và output EnergyPlus thô được xem là artefact/data source; sơ đồ bám theo metadata, schema, file path và output đã normalize thay vì bung toàn bộ nội dung binary.

## 1. Luồng dữ liệu tổng thể

```mermaid
flowchart TD
    ref["00_reference<br/>Tài liệu tham chiếu về hook, API và quy tắc vận hành"] -.-> scripts["06_scripts<br/>Nơi chứa script nhập dữ liệu, kiểm tra, lập kế hoạch và hook"]

    source_excel["01_sources/excel<br/>File Excel gốc chứa dữ liệu case mẫu"]
    source_idf["05_models/model_Apartment_C/base<br/>IDF gốc và IDF baseline xuất từ DesignBuilder"]
    active["active_run.json<br/>Khai báo batch, case và run đang được dùng"]

    registries["03_registries<br/>Bảng đăng ký batch, case, model, dataset và mapping set"]
    data_lib["04_data_library/datasets/dataset_apartment_c_sample<br/>Dữ liệu đã chuẩn hóa, case matrix và báo cáo import"]
    global_mapping["04_data_library/mappings_global/mapping_set_residential_sample<br/>Mapping chung cho parameter, output và KPI"]
    schema["02_schema<br/>Schema kiểm tra cấu trúc dữ liệu và báo cáo validation"]
    inventory["05_models/model_Apartment_C/inventory<br/>Danh mục object lấy từ IDF gốc và baseline"]
    baseline_results["05_models/model_Apartment_C/baseline_results<br/>Kết quả baseline eplusout.* dùng để đối chiếu"]
    model_mapping["05_models/model_Apartment_C/mappings_model<br/>Mapping riêng của model thật: zone, load, schedule, output, KPI"]

    run_generated["07_runs/.../run_SAMPLE_1BR_S0/generated<br/>Context, apply plan, bảng áp dữ liệu và IDF đã patch"]
    run_validation["07_runs/.../run_SAMPLE_1BR_S0/validation<br/>Báo cáo kiểm tra trước khi chạy"]
    db_model["DesignBuilder model/API<br/>Model được ghi attribute, table và sinh in.idf"]
    eplus["EnergyPlus simulation<br/>Chạy mô phỏng và tạo eplusout.sql, err, csv, end"]
    run_results["07_runs/.../run_SAMPLE_1BR_S0/results<br/>Kết quả mô phỏng, KPI và báo cáo sau xử lý"]
    reports["08_reports<br/>Nơi dự kiến gom báo cáo batch/global"]

    source_excel -->|"import_excel_dataset.py<br/>Đọc Excel từ dòng header 4"| data_lib
    source_excel -->|"build_workspace_schema.py<br/>Tạo schema cho workbook Excel"| schema

    source_idf -->|"extract_idf_inventory.py<br/>Trích object trong IDF"| inventory
    inventory -->|"compare_idf_inventory.py<br/>So sánh original và baseline"| inventory

    data_lib -->|"build_workspace_schema.py<br/>Tạo schema cho dữ liệu chuẩn hóa"| schema
    registries -->|"build_workspace_schema.py<br/>Tạo schema cho registry"| schema
    global_mapping -->|"build_workspace_schema.py<br/>Tạo schema cho mapping chung"| schema
    model_mapping -->|"build_workspace_schema.py<br/>Tạo schema cho mapping model"| schema
    baseline_results -->|"build_workspace_schema.py<br/>Tạo schema cho output EnergyPlus"| schema

    active -->|"path_manager.py<br/>Xác định run folder active"| run_generated
    active -->|"case_loader.py<br/>Lấy id batch/case/run"| registries
    registries -->|"case_loader.py<br/>Tra đường dẫn model, dataset, mapping"| run_generated
    data_lib -->|"case_loader.py<br/>Nạp case matrix và manifest dataset"| run_generated
    global_mapping -->|"case_loader.py<br/>Nạp mapping set đang dùng"| run_generated

    data_lib -->|"build_model_mapping.py<br/>Ghép dữ liệu case với model"| model_mapping
    inventory -->|"build_model_mapping.py<br/>Kiểm tra zone/object/schedule tồn tại"| model_mapping
    baseline_results -->|"build_model_mapping.py<br/>Kiểm tra dictionary và nguồn KPI"| model_mapping
    global_mapping -->|"build_model_mapping.py<br/>Áp quy tắc mapping chung"| model_mapping

    model_mapping -->|"preflight_validator.py<br/>Kiểm tra mapping trước khi chạy"| run_validation
    schema -->|"preflight_validator.py<br/>Kiểm tra schema validation"| run_validation
    run_validation -->|"designbuilder_apply_planner.py<br/>Chỉ build plan khi preflight chấp nhận"| run_generated
    model_mapping -->|"designbuilder_apply_planner.py<br/>Tạo bảng dữ liệu cần áp vào DesignBuilder"| run_generated
    data_lib -->|"designbuilder_apply_planner.py<br/>Đưa load và schedule vào apply plan"| run_generated

    run_generated -->|"before_energy_idf_generation.py<br/>Áp dữ liệu vào DesignBuilder trước khi sinh IDF"| db_model
    db_model -->|"DesignBuilder sinh IDF cho run hiện tại"| run_generated
    run_generated -->|"before_energy_simulation.py<br/>Patch output request vào IDF trước mô phỏng"| eplus
    eplus -->|"after_energy_simulation.py<br/>Copy output, normalize và tính KPI"| run_results
    run_results -->|"aggregate_results.py<br/>Chưa có trong workspace hiện tại"| reports
```

## 2. Logic engine và hook theo giai đoạn

```mermaid
flowchart TD
    subgraph control["Lớp điều khiển run"]
        active_run["active_run.json<br/>Chọn batch/case/run đang active"]
        path_manager["path_manager.py<br/>Tạo đường dẫn chuẩn cho generated, results, logs và validation"]
        case_loader["case_loader.py<br/>Ghép active_run với registry, dataset, model và mapping"]
        preflight["preflight_validator.py<br/>Kiểm tra đường dẫn, CSV, schema, inventory và mapping"]
        planner["designbuilder_apply_planner.py<br/>Tạo db_apply_plan.json và các bảng db_apply_tables"]
    end

    subgraph stage1["Giai đoạn 1 - trước khi DesignBuilder sinh IDF"]
        tables["db_apply_tables<br/>Bảng load, schedule và template link cần áp"]
        hook1["before_energy_idf_generation.py<br/>Hook áp dữ liệu vào DesignBuilder model"]
        db_api["DesignBuilder API<br/>Ghi SetAttribute, đọc GetAttribute và ghi table"]
        apply_log["db_apply_log.csv<br/>db_apply_status.json<br/>Bằng chứng dữ liệu đã áp và verify"]
    end

    subgraph stage2["Giai đoạn 2 - sau khi có IDF, trước khi EnergyPlus chạy"]
        output_requests["output_requests_to_apply.csv<br/>Danh sách output cần đảm bảo trong IDF"]
        hook2["before_energy_simulation.py<br/>Hook patch IDF trước mô phỏng"]
        idf_patch["generated/patched_input.idf<br/>IDF bằng chứng sau khi thêm/sửa output request"]
        patch_status["db_before_energy_simulation_log.csv<br/>db_before_energy_simulation_status.json"]
    end

    subgraph stage3["Giai đoạn 3 - sau khi EnergyPlus chạy xong"]
        eplusout["Thư mục EnergyPlus của DesignBuilder<br/>Nguồn eplusout.sql, err, csv và end"]
        kpis_to_collect["kpis_to_collect.csv<br/>Định nghĩa KPI cần đọc/tính"]
        hook3["after_energy_simulation.py<br/>Hook copy output, kiểm tra lỗi và tính KPI"]
        normalized_results["results<br/>Output đã chuẩn hóa từ SQL, table và error log"]
        kpi_summary["kpi_summary.csv<br/>simulation_status.json<br/>Kết quả KPI và trạng thái run"]
    end

    active_run --> path_manager --> case_loader --> preflight --> planner
    planner --> tables --> hook1 --> db_api --> apply_log
    planner --> output_requests --> hook2 --> idf_patch --> patch_status
    idf_patch --> eplusout
    planner --> kpis_to_collect --> hook3
    eplusout --> hook3 --> normalized_results --> kpi_summary
```

## 3. Chi tiết biến đổi dữ liệu của active run

```mermaid
flowchart LR
    excel["Excel nguồn<br/>case_matrix, zone_mapping, loads_setpoints,<br/>schedule_profile, output_mapping, result_kpi_mapping"]
    normalized["Dataset đã chuẩn hóa<br/>4 dòng load<br/>24 dòng schedule<br/>8 dòng output<br/>8 dòng KPI"]
    idf_inventory["Inventory từ IDF baseline<br/>Zone, load, HVAC, schedule và output object"]
    baseline_output["Output baseline<br/>rdd, mdd, sql và err để kiểm tra biến/meter"]
    mapping["Mapping riêng cho model<br/>4 zone<br/>20 load<br/>13 schedule<br/>8 output<br/>8 KPI"]
    apply_plan["Gói dữ liệu để chạy hook<br/>20 zone_loads<br/>13 schedules<br/>24 template_links<br/>8 output_requests<br/>8 KPI"]
    db_changes["Thay đổi áp vào DesignBuilder<br/>Người, thiết bị, infiltration, fresh air, setpoint<br/>Đèn và schedule đi qua template/table"]
    idf_changes["Thay đổi áp vào IDF<br/>4 output request được patch<br/>4 dòng bỏ qua vì đã có hoặc chỉ dùng khi cần"]
    results["Kết quả run<br/>0 Severe<br/>0 Fatal<br/>35 Warning<br/>8 KPI đều PASS"]

    excel -->|"import_excel_dataset.py<br/>Chuyển sheet Excel thành CSV chuẩn"| normalized
    normalized -->|"build_model_mapping.py<br/>Ghép data với object thật trong model"| mapping
    idf_inventory -->|"Kiểm tra object có tồn tại hay không"| mapping
    baseline_output -->|"Kiểm tra biến/meter có trong dictionary hay không"| mapping
    mapping -->|"designbuilder_apply_planner.py<br/>Chuyển mapping thành apply package"| apply_plan
    apply_plan -->|"before_energy_idf_generation.py<br/>Áp data trước khi sinh IDF"| db_changes
    apply_plan -->|"before_energy_simulation.py<br/>Patch output sau khi có IDF"| idf_changes
    db_changes -->|"DesignBuilder sinh IDF từ model đã cập nhật"| idf_changes
    idf_changes -->|"EnergyPlus chạy mô phỏng"| results
```

## 4. Trình tự runtime trong DesignBuilder

```mermaid
sequenceDiagram
    participant User as Người dùng/DesignBuilder
    participant HookFile as designbuilder_run_hooks.py
    participant H1 as before_energy_idf_generation.py
    participant DB as DesignBuilder API
    participant H2 as before_energy_simulation.py
    participant EP as EnergyPlus
    participant H3 as after_energy_simulation.py
    participant Run as 07_runs/run_SAMPLE_1BR_S0

    User->>HookFile: Bắt đầu chạy hook
    HookFile->>H1: Gọi run_before_energy_idf_generation()
    H1->>Run: Đọc db_apply_plan.json và db_apply_tables
    H1->>DB: Ghi attribute/table rồi đọc lại để verify
    H1->>Run: Ghi db_apply_log.csv và db_apply_status.json
    DB->>EP: Sinh file in.idf cho EnergyPlus
    HookFile->>H2: Gọi run_before_energy_simulation()
    H2->>EP: Đọc file in.idf vừa sinh
    H2->>Run: Ghi patched_input.idf và trạng thái patch
    EP->>EP: Chạy mô phỏng EnergyPlus
    HookFile->>H3: Gọi run_after_energy_simulation()
    H3->>EP: Copy eplusout.* từ thư mục EnergyPlus
    H3->>Run: Chuẩn hóa SQL, error log và table output
    H3->>Run: Tính kpi_summary.csv và simulation_status.json
```

## 5. Logic để một biến được xem là sẵn sàng chạy tự động

```mermaid
flowchart TD
    var["Biến trong Excel/data<br/>Ví dụ people_per_m2, lighting_w_m2,<br/>fresh_air_l_s_person, cooling_setpoint_c"]
    source["1. Biết nguồn dữ liệu<br/>Biến nằm ở sheet/cột nào, thuộc case, zone hay schedule nào"]
    canonical["2. Có tên chuẩn thống nhất<br/>Khớp giữa Excel, normalized data, mapping và script"]
    target["3. Biết nơi cần ghi<br/>DesignBuilder attribute/table hoặc EnergyPlus IDF object"]
    unit["4. Biết đơn vị và quy đổi<br/>W/m2, ACH, L/s-person, degC, fraction"]
    scope["5. Biết phạm vi áp dụng<br/>Zone nào được áp, dòng nào optional, required hoặc default"]
    model_map["6. Map được với model thật<br/>IDF zone, object hoặc schedule tồn tại trong model"]
    write_path["7. Có đường ghi ổn định<br/>SetAttribute, ghi DesignBuilder table hoặc patch IDF"]
    verify["8. Có cách kiểm tra sau ghi<br/>GetAttribute, đọc lại table, kiểm tra patched IDF hoặc SQL/log"]
    status["Trạng thái biến<br/>ready / pending_mapping / discovery_required / unsupported"]

    var --> source --> canonical --> target --> unit --> scope --> model_map --> write_path --> verify --> status
```

## 6. Nguồn dữ liệu đúng theo từng loại thông tin

| Loại thông tin | Nguồn đúng hiện tại | Script đọc/ghi chính | Output kiểm chứng |
| --- | --- | --- | --- |
| Batch/case/run đang active | `active_run.json` + `03_registries/*.csv` | `path_manager.py`, `case_loader.py` | `generated/path_context.json`, `generated/case_context.json` |
| Data case và schedule | `04_data_library/datasets/dataset_apartment_c_sample/normalized/*.csv` | `import_excel_dataset.py`, `designbuilder_apply_planner.py` | `db_apply_tables/*.csv` |
| Mapping với model thật | `05_models/model_Apartment_C/mappings_model/*.csv` | `build_model_mapping.py`, `validate_model_mapping.py` | `mapping_logic_validation_report.csv` |
| Cấu trúc/schema dữ liệu | `02_schema/**/*.schema.json` | `build_workspace_schema.py`, `validate_workspace_schema.py` | `schema_validation_report.csv` |
| Inventory của model | `05_models/model_Apartment_C/inventory/**/idf_*_inventory.csv` | `extract_idf_inventory.py`, `compare_idf_inventory.py` | `idf_diff_summary.csv` |
| Kế hoạch áp dữ liệu | `07_runs/.../generated/db_apply_plan.json` | `designbuilder_apply_planner.py` | `apply_plan_summary.csv` |
| Kết quả áp vào DesignBuilder | DesignBuilder model + `generated/db_apply_log.csv` | `before_energy_idf_generation.py` | `db_apply_status.json` |
| Kết quả patch IDF | `generated/patched_input.idf` | `before_energy_simulation.py` | `db_before_energy_simulation_status.json` |
| Kết quả mô phỏng | `results/eplusout.*` | `after_energy_simulation.py` | `simulation_status.json`, `kpi_summary.csv` |

## 7. Trạng thái active run đã quan sát

```mermaid
flowchart TD
    preflight_status["preflight_status.json<br/>Tổng trạng thái: WARN<br/>51 kiểm tra PASS, 2 kiểm tra WARN"]
    apply_plan_status["db_apply_plan.json<br/>Trạng thái plan: WARN<br/>3 cảnh báo cần lưu ý"]
    apply_status["db_apply_status.json<br/>Tổng trạng thái: WARN<br/>56 dòng verified<br/>56 dòng applied<br/>12 lần ghi table"]
    patch_status["db_before_energy_simulation_status.json<br/>Tổng trạng thái: PASS<br/>4 dòng patched, 4 dòng skipped"]
    sim_status["simulation_status.json<br/>Tổng trạng thái: PASS<br/>0 Severe, 0 Fatal, 35 Warning"]
    kpi_status["kpi_summary.csv<br/>8 dòng KPI đều PASS"]

    preflight_status --> apply_plan_status --> apply_status --> patch_status --> sim_status --> kpi_status
```

Các cảnh báo chính hiện tại:

- `case_matrix.csv` không có đúng `case_id` là `SAMPLE_1BR_S0`; planner đang dùng fallback là dòng `ready` duy nhất.
- Một số dòng `template_links` vẫn cần DesignBuilder link discovery.
- Preflight đang ở trạng thái bootstrap/review nên cho phép build apply plan dù có WARN.

## 8. Cách chỉnh tay sơ đồ

1. Sửa trực tiếp các block `mermaid` trong file này.
2. Giữ ID node ngắn, không dấu, ví dụ `active_run`, `model_mapping`, `run_results`.
3. Sửa phần mô tả bên trong dấu ngoặc kép, ví dụ `active_run["active_run.json<br/>..."]`.
4. Muốn thêm node: thêm một dòng node và một dòng arrow.
5. Muốn đổi luồng: sửa arrow `A -->|"nhãn tiếng Việt"| B`.
6. Preview bằng Markdown Mermaid extension trong VS Code hoặc paste block vào Mermaid Live Editor.

