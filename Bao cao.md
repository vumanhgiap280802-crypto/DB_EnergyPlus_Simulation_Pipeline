# Bao cao tong quan Project DB_Generic_Simulation_Workspace

Ngay lap bao cao: 2026-07-08

## 1. Muc dich bao cao

Bao cao nay tom tat chi tiet toan bo noi dung project hien tai trong workspace:

- Project nay dang lam gi.
- Du lieu, model, script va ket qua duoc dat o dau.
- Pipeline hien tai chay theo tung buoc nao.
- Active run hien tai la gi.
- Ket qua lan chay gan nhat nhu the nao.
- Nhung canh bao/rui ro nao can tiep tuc review.
- Cach kiem tra lai bang lenh PowerShell.

Lan nay chi tao file `Bao cao.md`. Khong sua code, khong sua du lieu simulation, khong chay lai DesignBuilder hay EnergyPlus.

## 2. Gia dinh va diem chua chac chan

- `active_run.json` duoc xem la nguon chinh de xac dinh run dang active.
- "Ket qua moi nhat" duoc hieu la ket qua cua active run:

```text
batch_CH_A_S0_single_validation / CH_A_2BR_S0 / run_CH_A_2BR_S0
```

- Bao cao uu tien cac file trang thai truc tiep nhu `*.json`, `*.csv` trong `07_runs/` hon cac dong README co the da cu.
- Mot so README van ghi `db_apply_status.json` la `WARN`, nhung file trang thai truc tiep hien tai ghi `PASS`. Bao cao nay lay `PASS` theo file JSON truc tiep.
- `git status --short` tra ve loi `fatal: not a git repository`, nen bao cao khong dua tren Git diff.
- Khong can tham chieu web hay tai lieu ben ngoai vi nhiem vu la doc noi dung dang co trong workspace.

## 3. Tom tat de hieu nhanh

Project nay la workspace quan ly va tu dong hoa quy trinh mo phong nang luong cong trinh bang DesignBuilder va EnergyPlus.

Noi don gian, project lam viec theo day chuyen:

```text
Excel + IDF/model
-> chuan hoa du lieu
-> map du lieu vao model that
-> kiem tra truoc khi chay
-> tao ke hoach ap du lieu
-> hook DesignBuilder ap du lieu vao model
-> patch IDF truoc EnergyPlus
-> EnergyPlus chay simulation
-> doc ket qua va tinh KPI
```

Active run hien tai:

| Muc | Gia tri |
| --- | --- |
| Batch | `batch_CH_A_S0_single_validation` |
| Case | `CH_A_2BR_S0` |
| Run | `run_CH_A_2BR_S0` |
| Model | `model_CAN_HO_A` |
| Dataset | `designbuilder_social_housing_hanoi_input_control` |
| Mapping set | `mapping_set_residential_sample` |
| Mode | `single_case_validation` |
| Stage | `engine_build` |

Ket qua chay gan nhat:

| Muc | Ket qua |
| --- | --- |
| EnergyPlus | `PASS` |
| Fatal | `0` |
| Severe | `0` |
| Warning | `42` |
| Result validation | `18 PASS` |
| KPI | Da tinh duoc 8 KPI, tat ca `PASS` |

Ket luan ngan: project da chay duoc end-to-end cho case `CH_A_2BR_S0`, co ket qua simulation va KPI. Tuy nhien, run chua "sach" vi con 42 warning can review.

## 4. Project nay dam nhiem cong viec gi

Project nay dam nhiem 5 nhom cong viec chinh.

### 4.1. Quan ly nguon du lieu

Nguon thô nam trong `01_sources/`, gom:

- Excel dau vao.
- IDF xuat tu DesignBuilder.
- File tham chieu thoi tiet neu co.
- File JSON nguon neu co.

Nguon active hien tai:

| Nguon | Dung cho |
| --- | --- |
| `01_sources/excel/DB_CAN_HO_A_SCRIPT.xlsx` | Dataset active `designbuilder_social_housing_hanoi_input_control` |
| `01_sources/designbuilder_input/CAN HO A_SCRIPT.idf` | Nguon IDF cho `model_CAN_HO_A` |
| `01_sources/designbuilder_input/CAN HO A_SCRIPT_SIMULATION_NODATA.idf` | IDF ho tro cho `model_CAN_HO_A` |

### 4.2. Chuan hoa du lieu dau vao

Du lieu Excel sau khi import duoc dua vao:

```text
04_data_library/datasets/designbuilder_social_housing_hanoi_input_control/
```

Thu muc active nay co cac bang chuan hoa chinh:

| File | Vai tro |
| --- | --- |
| `active_run.csv` | Thong tin active run trong dataset |
| `apartment_input.csv` | Thong tin dau vao can ho |
| `envelope_input.csv` | Thong tin envelope/vo cong trinh |
| `hvac_system_input.csv` | Thong tin HVAC |
| `idf_zone_inventory.csv` | Danh sach zone lien quan IDF |
| `loads_setpoints.csv` | Tai, setpoint, people, lights, equipment, ventilation |
| `output_mapping.csv` | Output can lay sau simulation |
| `result_kpi_mapping.csv` | KPI can tinh tu ket qua |
| `schedule_profile.csv` | Lich van hanh/schedule |
| `zone_mapping.csv` | Mapping zone logic voi zone model |
| `zone_name_aliases.csv` | Alias ten zone |

So dong da doc tu dataset active:

| Bang | So dong |
| --- | ---: |
| `loads_setpoints.csv` | `7` |
| `schedule_profile.csv` | `72` |
| `output_mapping.csv` | `8` |
| `result_kpi_mapping.csv` | `8` |

### 4.3. Quan ly model DesignBuilder/EnergyPlus

Model nam trong:

```text
05_models/
```

Model hien co:

| Model | Vai tro |
| --- | --- |
| `model_Apartment_C` | Model mau ban dau de xay pipeline |
| `model_CAN_HO_A` | Model active hien tai cho case `CH_A_2BR_S0` |
| `model_TEMPLATE` | Khung mau de tao model moi |

Active model:

```text
05_models/model_CAN_HO_A/
```

Cau truc model active:

| Thu muc/file | Vai tro |
| --- | --- |
| `base/original.idf` | IDF goc cua model |
| `base/baseline_export_from_DB.idf` | IDF baseline xuat tu DesignBuilder |
| `inventory/original/` | Inventory trich tu IDF goc |
| `inventory/baseline/` | Inventory trich tu IDF baseline |
| `mappings_model/` | Mapping rieng cua model |

Mapping rieng cua `model_CAN_HO_A` gom:

| File | Vai tro |
| --- | --- |
| `zone_mapping.csv` | Noi zone logic voi zone that trong model |
| `load_object_mapping.csv` | Noi load/setpoint voi object that |
| `schedule_mapping.csv` | Noi schedule voi schedule/template that |
| `output_object_mapping.csv` | Noi output request voi object/output that |
| `kpi_mapping_model.csv` | Noi KPI voi output can doc |
| `mapping_build_report.csv` | Bao cao build mapping |
| `mapping_logic_validation_report.csv` | Bao cao kiem tra logic mapping |

Trang thai mapping logic cua `model_CAN_HO_A`:

| Status | Count |
| --- | ---: |
| `PASS` | `16` |
| `WARN` | `2` |

### 4.4. Dieu phoi pipeline bang script

Script nam trong:

```text
06_scripts/
```

Nhom script chinh:

| Nhom | Vai tro |
| --- | --- |
| `setup/` | Tao khung model, batch, run |
| `importers/` | Import Excel sang data library |
| `inventory/` | Trich va so sanh inventory IDF |
| `mapping/` | Build va validate mapping theo model |
| `schema/` | Build schema tu workspace hien co |
| `validation/` | Validate du lieu theo schema |
| `engine/` | Dieu phoi path, case context, preflight, apply plan |
| `db_python_hooks/` | Hook Python chay trong DesignBuilder |

Script chinh dang co:

| Script | Cong viec |
| --- | --- |
| `setup/init_model_folder.py` | Tao khung thu muc model |
| `setup/init_case_run.py` | Tao batch/run folder cho case |
| `importers/import_excel_dataset.py` | Doc Excel va xuat CSV chuan hoa |
| `inventory/extract_idf_inventory.py` | Trich inventory tu IDF |
| `inventory/compare_idf_inventory.py` | So sanh inventory original/baseline |
| `mapping/build_model_mapping.py` | Tao mapping rieng theo model |
| `mapping/validate_model_mapping.py` | Kiem tra logic mapping |
| `schema/build_workspace_schema.py` | Build schema workspace |
| `validation/validate_workspace_schema.py` | Validate workspace theo schema |
| `engine/path_manager.py` | Quan ly duong dan run |
| `engine/case_loader.py` | Ghep active run voi registry/dataset/model |
| `engine/preflight_validator.py` | Kiem tra truoc khi chay |
| `engine/designbuilder_apply_planner.py` | Tao apply plan |
| `engine/idf_handoff_preflight.py` | Kiem tra IDF handoff |
| `engine/import_idf_handoff.py` | Import/chuan bi IDF handoff |
| `db_python_hooks/before_energy_idf_generation.py` | Ap du lieu vao DesignBuilder truoc khi sinh IDF |
| `db_python_hooks/before_energy_simulation.py` | Patch IDF truoc khi EnergyPlus chay |
| `db_python_hooks/after_energy_simulation.py` | Copy output, kiem tra loi, tinh KPI |
| `db_python_hooks/discover_designbuilder_attributes.py` | Discovery attribute DesignBuilder |
| `db_python_hooks/discover_designbuilder_write_methods.py` | Probe method doc/ghi DesignBuilder |
| `db_python_hooks/designbuilder_run_hooks.py` | File dieu phoi hook trong DesignBuilder |

### 4.5. Luu ket qua run va bao cao

Ket qua tung lan chay nam trong:

```text
07_runs/
```

Bao cao tong hop nam trong:

```text
08_reports/
```

Run active hien tai:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/
```

Cau truc mot run:

| Thu muc/file | Vai tro |
| --- | --- |
| `generated/` | File sinh ra truoc/trong khi chay: context, apply plan, patched IDF, log hook |
| `results/` | Output EnergyPlus va KPI sau simulation |
| `logs/` | Log runtime neu co |
| `validation/` | Preflight va check cap run |
| `run_manifest.json` | Mo ta run va duong dan chinh |

## 5. Cau truc workspace

Workspace co cac thu muc chinh:

| Thu muc | Vai tro |
| --- | --- |
| `00_reference/` | Tai lieu tham chieu ky thuat, khong phai runtime data |
| `01_sources/` | Nguon thô nhu Excel, IDF, DSB, EPW |
| `02_schema/` | Schema va bao cao validate cau truc du lieu |
| `03_registries/` | Bang registry noi dataset, model, mapping set, batch, case |
| `04_data_library/` | Du lieu da chuan hoa, mapping dung chung, tu dien du lieu |
| `05_models/` | Model cu the, IDF base, inventory, mapping rieng |
| `06_scripts/` | Script setup, import, engine, hook, validate |
| `07_runs/` | Generated files va ket qua tung lan simulation |
| `08_reports/` | Bao cao tong hop |
| `09_archive/` | File cu, run loi, mapping/script/source cu |

Thong ke doc duoc:

| Muc | Gia tri |
| --- | ---: |
| So file trong workspace | `363` |
| So thu muc trong workspace | `123` |

## 6. Registry: cach project biet dung file nao

Registry nam trong:

```text
03_registries/
```

Registry la "danh ba" cua project. Script khong nen doan duong dan bang tay; no doc registry de biet case nao dung dataset nao, model nao, mapping set nao.

Registry hien co:

| File | Vai tro |
| --- | --- |
| `dataset_registry.csv` | Dang ky dataset va file nguon |
| `model_registry.csv` | Dang ky model va IDF base |
| `mapping_set_registry.csv` | Dang ky mapping set dung chung |
| `batch_registry.csv` | Dang ky batch simulation |
| `case_registry.csv` | Dang ky case va run folder |
| `geometry_case_bridge.csv` | Lien ket geometry/case neu dung handoff |

Active run duoc registry noi nhu sau:

| Thanh phan | ID/duong dan |
| --- | --- |
| Batch | `batch_CH_A_S0_single_validation` |
| Case | `CH_A_2BR_S0` |
| Run path | `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0` |
| Model | `model_CAN_HO_A` |
| Model path | `05_models/model_CAN_HO_A` |
| Dataset | `designbuilder_social_housing_hanoi_input_control` |
| Dataset path | `04_data_library/datasets/designbuilder_social_housing_hanoi_input_control` |
| Source Excel | `01_sources/excel/DB_CAN_HO_A_SCRIPT.xlsx` |
| Mapping set | `mapping_set_residential_sample` |
| Mapping set path | `04_data_library/mappings_global/mapping_set_residential_sample` |

## 7. Schema va validation

Schema nam trong:

```text
02_schema/
```

Muc dich cua schema:

- Kiem tra cau truc file CSV/JSON.
- Kiem tra ten cot va dang record.
- Giam rui ro script doc sai hinh dang du lieu.

Ket qua build schema:

| Muc | Gia tri |
| --- | ---: |
| File schema truc tiep | `75` |
| SQLite table trong `eplusout.sql` | `33` |
| SQLite view trong `eplusout.sql` | `7` |
| Tong schema neu tinh ca SQLite table/view | `114` |
| Schema chua build duoc | `3` |

Ket qua validation hien tai:

| Status | Count |
| --- | ---: |
| `PASS` | `79` |
| `UNBUILDABLE` | `3` |

Luu y: `UNBUILDABLE` o day khong dong nghia simulation fail. No nghia la co mot so artefact chua du du lieu hoac can parser rieng de build schema.

## 8. Pipeline hien tai chay tung buoc nhu the nao

Day la pipeline cua active run `CH_A_2BR_S0`.

### Buoc 1. Chon active run

Nguon:

```text
active_run.json
```

Noi dung chinh:

| Muc | Gia tri |
| --- | --- |
| `active_batch_id` | `batch_CH_A_S0_single_validation` |
| `active_case_id` | `CH_A_2BR_S0` |
| `active_run_id` | `run_CH_A_2BR_S0` |
| `mode` | `single_case_validation` |
| `fail_fast` | `true` |
| `workspace_stage` | `engine_build` |

Y nghia: file nay la "cong tac chon run". Hook va engine doc file nay de biet dang phai xu ly batch/case/run nao.

### Buoc 2. Doc registry va tao context

Script lien quan:

```text
06_scripts/engine/path_manager.py
06_scripts/engine/case_loader.py
```

Output:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/path_context.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/case_context.json
```

Y nghia:

- `path_context.json` gom duong dan chuan cho run.
- `case_context.json` gom batch, case, model, dataset, mapping set va duong dan nguon.

### Buoc 3. Doc data chuan hoa

Nguon du lieu active:

```text
04_data_library/datasets/designbuilder_social_housing_hanoi_input_control/
```

Data quan trong:

- Load/setpoint.
- Schedule.
- Output request.
- KPI mapping.
- Zone mapping.
- Case matrix.

Y nghia: pipeline khong doc truc tiep Excel khi chay hook; no doc cac CSV da chuan hoa.

### Buoc 4. Doc mapping rieng theo model

Nguon:

```text
05_models/model_CAN_HO_A/mappings_model/
```

Y nghia: du lieu logic trong dataset can duoc noi voi object that trong model/IDF. Vi du:

- Zone logic nao ung voi zone that nao.
- Load nao ghi vao People/Lights/Equipment/Infiltration nao.
- Schedule nao lien ket voi template nao.
- Output/KPI nao doc tu meter/variable nao.

### Buoc 5. Preflight validation

Script:

```text
06_scripts/engine/preflight_validator.py
```

Output:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/validation/preflight_status.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/validation/preflight_report.csv
```

Ket qua:

| Status | Count |
| --- | ---: |
| `PASS` | `45` |
| `WARN` | `7` |

Overall status: `WARN`

7 warning preflight gom:

- Thieu baseline output `eplusout.sql`.
- Thieu baseline output `eplusout.err`.
- Thieu baseline output `eplusout.end`.
- Thieu baseline output `eplusout.rdd`.
- Thieu baseline output `eplusout.mdd`.
- Thieu baseline output `eplustbl.csv`.
- `mapping_logic_validation_report` co WARN nhung khong co FAIL.

Y nghia: pipeline van co the di tiep, nhung can review neu muon trang thai sach hon.

### Buoc 6. Tao apply plan

Script:

```text
06_scripts/engine/designbuilder_apply_planner.py
```

Output:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_plan.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_tables/
```

Ket qua apply plan:

| Hang muc | So dong | Stage |
| --- | ---: | --- |
| Zone loads | `30` | `before_energy_idf_generation` |
| Schedules | `8` | `before_energy_idf_generation` |
| Template links | `35` | `before_energy_idf_generation` |
| Output requests | `8` | `before_energy_simulation` |
| KPIs to collect | `8` | `after_energy_simulation` |

Plan status: `WARN`

Canh bao cua apply plan:

- Preflight co WARN, nhung apply plan van duoc build de bootstrap/review.
- Template-aware lighting/schedule plan can discovery report tu DesignBuilder.
- Mot so template-aware rows van can DesignBuilder link discovery.

Y nghia: apply plan la "bang ke viec can ap", noi ro dong nao se tac dong o stage nao.

### Buoc 7. Hook truoc khi DesignBuilder sinh IDF

Script:

```text
06_scripts/db_python_hooks/before_energy_idf_generation.py
```

Output:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_status.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_log.csv
```

Ket qua truc tiep tu JSON:

| Muc | Gia tri |
| --- | ---: |
| `APPLIED` | `94` |
| `VERIFIED` | `92` |
| `APPLIED_TO_DESIGNBUILDER_TABLE` | `12` |
| `SKIPPED` | `2` |
| `PASS` | `2` |

Overall status: `PASS`

Y nghia:

- Du lieu da duoc ap vao DesignBuilder.
- Phan lon gia tri da duoc doc nguoc lai de verify.
- Nhung dong khong verify duoc co the duoc de sang fallback/patch IDF o stage sau.

### Buoc 8. DesignBuilder sinh IDF

Sau khi hook truoc IDF generation chay, DesignBuilder sinh file IDF dau vao cho EnergyPlus.

Y nghia quan trong:

- IDF o giai doan nay la san pham trung gian.
- Project khong xem IDF la "nguon du lieu that duy nhat".
- Nguon du lieu chinh van la dataset, registry, model inventory va mapping.

### Buoc 9. Hook truoc khi EnergyPlus chay

Script:

```text
06_scripts/db_python_hooks/before_energy_simulation.py
```

Output:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/patched_input.idf
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_before_energy_simulation_status.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_before_energy_simulation_log.csv
```

Ket qua:

| Status | Count |
| --- | ---: |
| `PATCHED` | `53` |
| `SKIPPED` | `45` |
| `WARN` | `18` |
| `PASS` | `2` |

Overall status: `WARN`

Y nghia:

- IDF da duoc patch truoc khi EnergyPlus chay.
- Con 18 warning can review, thuong lien quan target object khong ton tai hoac output request chua khop.

### Buoc 10. EnergyPlus chay simulation

Output nam trong:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/
```

File ket qua chinh:

| File | Vai tro |
| --- | --- |
| `eplusout.sql` | Output SQL de doc meter/variable va tinh KPI |
| `eplusout.err` | Log loi/canh bao cua EnergyPlus |
| `eplusout.end` | Ket luan chay EnergyPlus |
| `eplustbl.csv` | Bao cao tabular |
| `eplustbl_normalized.csv` | Ban normalize cua tabular output |

Ket qua simulation:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| Fatal | `0` |
| Severe | `0` |
| Warning | `42` |
| SQL fresh | `true` |
| Output:SQLite trong IDF | `1` |

Noi dung `eplusout.end`:

```text
EnergyPlus Completed Successfully-- 42 Warning; 0 Severe Errors; Elapsed Time=00hr 00min 11.51sec
```

Y nghia: simulation da chay thanh cong, khong bi loi nghiem trong, nhung co 42 warning.

### Buoc 11. Hook sau simulation

Script:

```text
06_scripts/db_python_hooks/after_energy_simulation.py
```

Output:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/simulation_status.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/kpi_summary.csv
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/result_validation_report.csv
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/eplusout_err_messages.csv
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/sql_output_dictionary.csv
```

Hook nay lam cac viec:

- Copy output tu thu muc EnergyPlus cua DesignBuilder ve run folder.
- Doc `eplusout.err` de dem Fatal/Severe/Warning.
- Doc `eplusout.sql` va `eplustbl.csv`.
- Normalize output can thiet.
- Tinh KPI theo mapping.
- Ghi status va validation report.

### Buoc 12. Validate ket qua va tinh KPI

Result validation:

| Status | Count |
| --- | ---: |
| `PASS` | `18` |

KPI:

| KPI | Gia tri | Don vi | Status |
| --- | ---: | --- | --- |
| `electricity_facility_kwh` | `524.33533046` | `kWh` | `PASS` |
| `lighting_kwh` | `524.33533046` | `kWh` | `PASS` |
| `equipment_kwh` | `0` | `kWh` | `PASS` |
| `eui_kwh_m2` | `10.14551301` | `kWh/m2` | `PASS` |
| `max_operative_temp_c` | `45.26625168` | `C` | `PASS` |
| `max_cooling_rate_kw` | `3.55437484` | `kW` | `PASS` |
| `fatal_count` | `0` | `count` | `PASS` |
| `severe_count` | `0` | `count` | `PASS` |

## 9. Canh bao hien tai can review

Nguon canh bao:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/eplusout_err_messages.csv
```

Nhom warning thay duoc:

| Nhom warning | Giai thich de hieu |
| --- | --- |
| Timestep qua thap | So timestep duoc request la 2, thap hon muc goi y 4 |
| Zone area/volume khac nhau | Dien tich/the tich zone nhap vao khac voi gia tri EnergyPlus tinh |
| Construction khong dung | Co 6 construction khai bao nhung khong duoc dung |
| People comfort schedule | People co comfort schedule nhung chua chon thermal comfort model |
| Heating/cooling load bang 0 | Mot so zone co design heating/cooling load bang 0 |
| Humidity warning | Gia tri humidity ratio/partial vapor pressure khong hop le o mot so thoi diem |
| Output:Meter invalid key | Mot so meter nhu `NaturalGas:Facility` hoac electric equipment theo zone khong tim thay |
| Report variable khong tao ra | Mot so bien report duoc request nhung simulation khong sinh ra |

Diem lech nho:

- `simulation_status.json` va `eplusout.end` ghi `42 Warning`.
- `eplusout_err_messages.csv` sau normalize co 41 dong `Warning`.
- Bao cao nay dung `42 Warning` lam so chinh vi do la ket luan trong `eplusout.end` va `simulation_status.json`.

## 10. Diem manh cua project hien tai

- Da co cau truc workspace ro rang theo vung: source, schema, registry, data library, model, script, run, report, archive.
- Da co registry de tranh hard-code duong dan.
- Da co schema/validation cho du lieu.
- Da co pipeline end-to-end tu data den KPI.
- Da co active run that `CH_A_2BR_S0`, khong chi la template.
- Da co output EnergyPlus that va KPI that.
- Da co log/status rieng cho tung giai doan.
- Da tach ro du lieu thô, du lieu chuan hoa, mapping model, generated runtime va ket qua simulation.

## 11. Rui ro va viec can lam tiep

### 11.1. Giam warning cua active run

Can uu tien doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/eplusout_err_messages.csv
```

Uu tien xu ly:

- Output meter khong hop le.
- Report variable request nhung khong tao ra.
- People/Equipment target khong ton tai hoac khong match.
- Zone geometry area/volume warning.
- Humidity warning.

### 11.2. Hoan thien baseline output cho `model_CAN_HO_A`

Preflight dang canh bao vi thieu baseline output:

- `eplusout.sql`
- `eplusout.err`
- `eplusout.end`
- `eplusout.rdd`
- `eplusout.mdd`
- `eplustbl.csv`

Neu bo sung duoc:

```text
05_models/model_CAN_HO_A/baseline_results/designbuilder_baseline_eplusout/
```

thi preflight se co co so doi chieu tot hon.

### 11.3. Lam sach mapping logic

Mapping logic validation hien co:

| Status | Count |
| --- | ---: |
| `PASS` | `16` |
| `WARN` | `2` |

Can review 2 warning nay truoc khi mo rong sang nhieu case.

### 11.4. Khi them bien moi

Chi nen dua bien moi vao trang thai ready khi da biet du:

```text
source_field -> target object/level -> write method -> verify method
```

Nghia la phai biet:

- Bien lay tu sheet/cot nao.
- Bien do ap cho case/zone/schedule nao.
- Ghi vao DesignBuilder API, table hay patch IDF.
- Kiem tra lai bang GetAttribute, read-back table, patched IDF, SQL hay log nao.

## 12. Quy tac van hanh can giu

- Khong dat ket qua simulation vao `04_data_library/`.
- Khong dat du lieu nguon thô vao `04_data_library/` lam nguon chinh.
- Khong dat script runtime chinh trong `00_reference/`.
- Khong hard-code duong dan neu co the dung registry, active run hoac path manager.
- Moi output cua case nen co `case_id`, log/status rieng va nam trong `07_runs/`.
- Ket qua tong hop cho nguoi dung nen nam trong `08_reports/`.
- File cu hoac run loi chi dua vao `09_archive/` khi chac chan khong con thuoc luong chinh.

## 13. File quan trong nen biet

### 13.1. File dieu huong chinh

| File | Dung de lam gi |
| --- | --- |
| `active_run.json` | Chon run active |
| `README.md` | Ban do tong quan workspace |
| `WORKSPACE_LOGIC_DIAGRAM.md` | So do logic workspace |
| `AGENTS.md` | Quy tac lam viec voi code/workspace |

### 13.2. Registry

| File | Dung de lam gi |
| --- | --- |
| `03_registries/batch_registry.csv` | Biet batch nao dung model/dataset/mapping set nao |
| `03_registries/case_registry.csv` | Biet case nao nam o run path nao |
| `03_registries/model_registry.csv` | Biet model va IDF base nam o dau |
| `03_registries/dataset_registry.csv` | Biet dataset va Excel source |
| `03_registries/mapping_set_registry.csv` | Biet mapping set dung chung |

### 13.3. Active run outputs

| File | Dung de lam gi |
| --- | --- |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/case_context.json` | Context cua case |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/validation/preflight_status.json` | Trang thai preflight |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_plan.json` | Ke hoach ap du lieu |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_status.json` | Ket qua hook truoc IDF generation |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_before_energy_simulation_status.json` | Ket qua patch IDF |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/simulation_status.json` | Trang thai simulation |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/kpi_summary.csv` | KPI |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/eplusout_err_messages.csv` | Canh bao/loi EnergyPlus |
| `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/result_validation_report.csv` | Validate sau simulation |

## 14. Cach kiem tra lai

Chay cac lenh sau tu root workspace:

```powershell
Get-Content -Raw -Encoding UTF8 .\active_run.json
```

Kiem tra schema validation:

```powershell
Import-Csv .\02_schema\schema_validation_report.csv | Group-Object status | Select-Object Name, Count
```

Kiem tra preflight:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\validation\preflight_status.json
```

Kiem tra apply plan:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\generated\db_apply_plan.json
```

Kiem tra hook apply vao DesignBuilder:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\generated\db_apply_status.json
```

Kiem tra patch IDF:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\generated\db_before_energy_simulation_status.json
```

Kiem tra simulation:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\simulation_status.json
```

Kiem tra KPI:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\kpi_summary.csv
```

Kiem tra warning:

```powershell
Import-Csv .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\eplusout_err_messages.csv | Group-Object severity | Select-Object Name, Count
```

Kiem tra result validation:

```powershell
Import-Csv .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\result_validation_report.csv | Group-Object status | Select-Object Name, Count
```

## 15. Nhung gi da duoc kiem tra trong lan lap bao cao nay

Da doc duoc:

- `AGENTS.md`
- `README.md`
- `active_run.json`
- README cua cac thu muc `00_reference` den `09_archive`
- Registry trong `03_registries/`
- Schema manifest va schema validation report
- Batch/run manifest cua active run
- Apply plan va apply table summary
- Status cua preflight, hook apply, patch IDF, simulation
- KPI summary
- Result validation report
- Error/warning messages cua EnergyPlus

Da tao duoc:

```text
Bao cao.md
```

Khong chay:

- Khong chay lai DesignBuilder.
- Khong chay lai EnergyPlus.
- Khong rebuild schema.
- Khong validate lai toan bo workspace bang script Python.

Ly do: yeu cau hien tai la viet bao cao ve noi dung project, khong yeu cau sua pipeline hay chay lai simulation.

## 16. Ket luan cuoi

Project hien tai da la mot workspace simulation co cau truc kha day du, khong chi la thu muc luu file.

Trang thai hien tai:

- Co du nguon data, registry, model, mapping, schema, script, run folder va output.
- Active run `CH_A_2BR_S0` da di den ket qua EnergyPlus `PASS`.
- KPI da duoc tinh va deu `PASS`.
- Chua hoan toan sach vi con `42` warning va mot so warning preflight/mapping.

Huong tiep theo hop ly:

1. Review `eplusout_err_messages.csv`.
2. Sua output request/meter khong hop le.
3. Bo sung baseline output cho `model_CAN_HO_A`.
4. Lam sach 2 warning trong mapping logic.
5. Sau khi active run sach hon, moi mo rong sang nhieu case/batch.
