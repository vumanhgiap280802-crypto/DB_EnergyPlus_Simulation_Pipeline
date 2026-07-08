# Bao cao prompt va trang thai project - 2026-07-08

## Muc dich

File nay chuyen prompt lam viec hien tai thanh Markdown va ghi lai ket qua doc workspace:

- Project dang dam nhiem cong viec gi.
- Project lam viec theo luong nao.
- Ket qua cua run active moi nhat dang luu trong workspace.

Day khong phai la sua code. Lan nay chi tao them file bao cao Markdown nay, khong sua script, model, data simulation hay ket qua run.

## Prompt da chuyen thanh Markdown

```text
Dua tren AGENTS.md o root workspace, hay doc lai AGENTS.md truoc khi lam.

Toi khong biet code, nen khi thuc hien nhiem vu hay:
1. Giai thich van de bang ngon ngu de hieu.
2. Neu gia dinh, diem chua chac chan, va hoi lai neu yeu cau mo hoac co nhieu cach hieu.
3. Neu cach sua phu thuoc vao phien ban cong cu, thu vien, API, tieu chuan ky thuat, hoac thong tin ben ngoai workspace, hay tham chieu nguon uy tin/chinh goc/dang tin cay truoc khi sua va doi chieu lai sau khi sua.
4. Neu ke hoach sua ngan gon va file du kien sua.
5. Chi sua dung phan can thiet, khong refactor lan rong, khong format lai file khong lien quan.
6. Sau khi sua, liet ke file da sua, noi dung sua, ly do sua.
7. Chi ra lenh hoac cach kiem tra ket qua, va bao ro da chay duoc hay chua.

Nhiem vu: Doc workspace hien tai, chuyen prompt thanh file .md; xac dinh noi dung cong viec ma project dang dam nhiem, chi tiet cach lam viec cua project, ket qua cua lan chay cuoi cung cua project.
```

## Gia dinh va diem chua chac chan

- Toi xem `active_run.json` la nguon chinh de xac dinh project/run dang duoc workspace uu tien.
- "Lan chay cuoi cung" duoc hieu la run active hien tai: `batch_CH_A_S0_single_validation / CH_A_2BR_S0 / run_CH_A_2BR_S0`.
- Toi khong chay lai DesignBuilder hay EnergyPlus. Ket qua ben duoi la ket qua da co san trong file output cua workspace.
- Mot so file README co the chua cap nhat bang file JSON moi nhat. Vi vay, khi co lech nho, bao cao nay uu tien file trang thai truc tiep nhu `simulation_status.json`, `db_apply_status.json`, `db_before_energy_simulation_status.json`.
- Workspace nay khong phai Git repository theo ket qua `git status --short`, nen khong co diff Git de doi chieu thay doi.

## Tom tat de hieu

Project nay la workspace dieu khien mo phong nang luong cong trinh bang DesignBuilder va EnergyPlus.

Noi ngan gon: project lay du lieu dau vao tu Excel va model IDF, chuan hoa thanh CSV/JSON, map du lieu vao model DesignBuilder, sinh/patch IDF cho EnergyPlus, chay mo phong, roi gom ket qua thanh KPI nhu dien nang, EUI, nhiet do van hanh lon nhat va loi/canh bao simulation.

Active run hien tai dang tap trung vao can ho `CH_A_2BR_S0`:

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

Run folder:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/
```

## Project dang dam nhiem cong viec gi

Workspace nay dang lam 4 nhom viec chinh:

1. Quan ly nguon du lieu va model
   - Excel goc nam trong `01_sources/excel/`.
   - IDF goc va baseline cua model nam trong `05_models/<model_id>/base/`.
   - Dataset da chuan hoa nam trong `04_data_library/datasets/`.

2. Ket noi du lieu voi model that
   - Registry trong `03_registries/` noi batch, case, model, dataset va mapping set voi nhau.
   - Mapping chung nam trong `04_data_library/mappings_global/`.
   - Mapping rieng theo model nam trong `05_models/<model_id>/mappings_model/`.

3. Dieu phoi run simulation
   - `active_run.json` chon run dang active.
   - `06_scripts/engine/` doc registry, tao context, preflight va apply plan.
   - `06_scripts/db_python_hooks/` la hook chay trong DesignBuilder.

4. Luu ket qua va bao cao
   - File sinh ra trong qua trinh chay nam trong `07_runs/<batch>/<run>/generated/`.
   - Ket qua EnergyPlus va KPI nam trong `07_runs/<batch>/<run>/results/`.
   - Bao cao tong hop nam trong `08_reports/`.

## Cach project lam viec

Luong lam viec hien tai co the hieu nhu mot day chuyen:

```text
Excel + IDF/model
-> normalized data
-> registry + case context
-> model mapping
-> preflight validation
-> apply plan
-> DesignBuilder hook truoc khi sinh IDF
-> patch IDF truoc khi EnergyPlus chay
-> EnergyPlus output
-> KPI summary va result validation
```

Chi tiet tung buoc:

| Buoc | File/script chinh | Y nghia de hieu |
| --- | --- | --- |
| 1 | `active_run.json` | Chon batch/case/run hien tai. |
| 2 | `03_registries/*.csv` | Khai bao run nay dung model, dataset va mapping set nao. |
| 3 | `04_data_library/datasets/.../normalized/*.csv` | Du lieu Excel da duoc chuyen sang dang de script doc. |
| 4 | `05_models/model_CAN_HO_A/mappings_model/*.csv` | Noi ten vung, load, schedule, output trong du lieu voi object that trong model. |
| 5 | `06_scripts/engine/preflight_validator.py` | Kiem tra truoc khi chay de tranh thieu file, sai mapping, sai schema. |
| 6 | `06_scripts/engine/designbuilder_apply_planner.py` | Tao goi viec can ap vao DesignBuilder va EnergyPlus. |
| 7 | `06_scripts/db_python_hooks/before_energy_idf_generation.py` | Ap du lieu vao DesignBuilder truoc khi DesignBuilder sinh IDF. |
| 8 | `06_scripts/db_python_hooks/before_energy_simulation.py` | Patch IDF sau khi co IDF va truoc khi EnergyPlus chay. |
| 9 | `06_scripts/db_python_hooks/after_energy_simulation.py` | Copy output, doc loi/canh bao, tinh KPI sau simulation. |

Apply plan cua active run gom:

| Hang muc | So dong | Stage |
| --- | ---: | --- |
| Zone loads | `30` | `before_energy_idf_generation` |
| Schedules | `8` | `before_energy_idf_generation` |
| Template links | `35` | `before_energy_idf_generation` |
| Output requests | `8` | `before_energy_simulation` |
| KPIs to collect | `8` | `after_energy_simulation` |

## Ket qua cua run active

### 1. Schema workspace

Nguon doc:

```text
02_schema/schema_validation_report.csv
```

Ket qua:

| Status | Count |
| --- | ---: |
| `PASS` | `79` |
| `UNBUILDABLE` | `3` |

Y nghia: phan lon cau truc du lieu da pass schema. `UNBUILDABLE` la cac muc schema chua build duoc tu artefact hien co, khong dong nghia simulation bi fail.

### 2. Preflight truoc run

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/validation/preflight_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Generated at | `2026-05-12T16:45:53` |
| Overall status | `WARN` |
| PASS | `45` |
| WARN | `7` |

Y nghia: run co du dieu kien de review/build tiep, nhung van con canh bao can xem lai.

### 3. Apply plan

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_plan.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Generated at | `2026-05-12T16:45:53` |
| Plan status | `WARN` |
| Warning count | `3` |

3 canh bao chinh:

- Preflight van co WARN, apply plan duoc build de bootstrap/review.
- Can co discovery report tu DesignBuilder cho template-aware lighting/schedule.
- Mot so dong template-aware van can DesignBuilder link discovery.

### 4. Hook truoc khi DesignBuilder sinh IDF

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_apply_status.json
```

Ket qua truc tiep tu JSON:

| Muc | Gia tri |
| --- | --- |
| Generated at | `2026-05-13T09:32:20` |
| Hook | `before_energy_idf_generation` |
| Overall status | `PASS` |
| APPLIED | `94` |
| VERIFIED | `92` |
| APPLIED_TO_DESIGNBUILDER_TABLE | `12` |
| SKIPPED | `2` |

Y nghia: hook da ap du lieu vao DesignBuilder va phan lon da doc lai duoc de xac minh.

Diem can luu y: mot so README trong workspace van ghi stage nay la `WARN`, nhung file trang thai truc tiep hien tai ghi `PASS`.

### 5. Hook truoc EnergyPlus simulation

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/db_before_energy_simulation_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Generated at | `2026-05-13T09:32:24` |
| Hook | `before_energy_simulation` |
| Overall status | `WARN` |
| PATCHED | `53` |
| SKIPPED | `45` |
| WARN | `18` |
| PASS | `2` |
| Patched IDF | `07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/generated/patched_input.idf` |

Y nghia: IDF da duoc patch truoc khi mo phong, nhung co 18 canh bao can review.

### 6. Ket qua EnergyPlus

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/simulation_status.json
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/eplusout.end
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Generated at | `2026-05-09T17:11:46` |
| Source output time | `2026-05-09T17:11:30` |
| Overall status | `PASS` |
| Fatal | `0` |
| Severe | `0` |
| Warning | `42` |
| SQL fresh | `true` |
| Output:SQLite count trong IDF | `1` |

Ket luan: EnergyPlus da chay thanh cong. Khong co Fatal hay Severe, nen run khong bi fail. Tuy nhien con 42 warning, nen chua nen xem la trang thai "sach".

### 7. Result validation

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/result_validation_report.csv
```

Ket qua:

| Status | Count |
| --- | ---: |
| `PASS` | `18` |

Y nghia: cac check sau simulation deu pass.

### 8. KPI

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/kpi_summary.csv
```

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

## Cac warning dang can review

Nguon doc:

```text
07_runs/batch_CH_A_S0_single_validation/run_CH_A_2BR_S0/results/eplusout_err_messages.csv
```

Nhom warning thay duoc:

- Timestep nho hon muc goi y.
- Dien tich san va the tich zone nhap vao khac voi gia tri EnergyPlus tinh.
- Co construction khai bao nhung khong dung.
- People co comfort schedule nhung chua chon thermal comfort model.
- Mot so zone co design heating/cooling load bang 0.
- Co canh bao ve humidity ratio/partial vapor pressure khong hop le.
- Mot so `Output:Meter` khong hop le, vi key nhu `NaturalGas:Facility` hoac electric equipment theo zone khong tim thay.
- Mot so monthly report variable duoc request nhung khong tao ra.

Diem lech can luu y:

- `simulation_status.json` va `eplusout.end` ghi `42 Warning`.
- `eplusout_err_messages.csv` hien co 41 dong `Warning` sau khi normalize.
- Vi `eplusout.end` la ket luan truc tiep cua EnergyPlus va `simulation_status.json` cung ghi 42, bao cao nay dung `42 Warning` la so chinh.

## Ket luan

Project hien tai da co mot luong chay end-to-end cho case `CH_A_2BR_S0`:

```text
du lieu Excel/IDF
-> mapping va apply plan
-> hook DesignBuilder
-> patch IDF
-> EnergyPlus PASS
-> KPI summary PASS
```

Trang thai tot nhat co the ket luan tu workspace hien tai:

- Run active da chay EnergyPlus thanh cong.
- Khong co Fatal va Severe.
- KPI da tinh duoc va deu PASS.
- Van can review warning, nhat la output request/meter khong hop le, zone geometry/load warning, va cac warning humidity.

## File da sua trong lan nay

| File | Noi dung sua | Ly do |
| --- | --- | --- |
| `08_reports/global/workspace_prompt_and_run_review_2026-07-08.md` | Tao moi bao cao Markdown gom prompt, gia dinh, mo ta project, luong lam viec, active run va ket qua run cuoi | Dap ung yeu cau chuyen prompt thanh `.md` va tong hop workspace hien tai |

## Cach kiem tra lai

Doc active run:

```powershell
Get-Content -Raw -Encoding UTF8 .\active_run.json
```

Doc simulation status:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\simulation_status.json
```

Doc KPI:

```powershell
Get-Content -Raw -Encoding UTF8 .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\kpi_summary.csv
```

Dem result validation:

```powershell
Import-Csv .\07_runs\batch_CH_A_S0_single_validation\run_CH_A_2BR_S0\results\result_validation_report.csv | Group-Object status
```

Doc file bao cao nay:

```powershell
Get-Content -Raw -Encoding UTF8 .\08_reports\global\workspace_prompt_and_run_review_2026-07-08.md
```

Da chay duoc trong lan nay:

- Doc `AGENTS.md`: da chay duoc.
- Doc README, registry, context, apply plan, status JSON, KPI va warning CSV: da chay duoc.
- Tao file Markdown nay: da chay duoc.
- Khong chay lai DesignBuilder/EnergyPlus, vi nhiem vu chi yeu cau doc workspace va tong hop ket qua da co.
