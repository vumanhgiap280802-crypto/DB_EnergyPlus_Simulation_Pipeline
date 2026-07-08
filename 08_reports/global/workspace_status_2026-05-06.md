# Bao cao tinh hinh workspace - 2026-05-06

## Muc dich

Report nay ghi lai tien trinh va ket qua hien tai cua workspace sau khi doc lai cau truc hien co.

Day khong phai la sua loi code. Thao tac da lam trong lan nay chi gom:

- Tao 1 file zip backup cho workspace hien tai.
- Tao report moi de ghi lai trang thai, ket qua, va cach kiem tra.

Khong sua script, khong sua model, khong sua data simulation.

## Gia dinh khi backup

Backup duoc tao truoc khi report nay duoc them vao workspace. Cach nay giup file zip chup lai trang thai workspace truoc khi co tai lieu moi, va tranh viec backup tu chua chinh report moi.

Pham vi backup:

- `AGENTS.md`
- `prompt.txt`
- `DB_Generic_Simulation_Workspace/`

File backup:

```text
C:\Users\ASUS\Desktop\Design Builder\Script\workspace_backup_20260506_114948.zip
```

Thong tin kiem tra backup:

| Muc | Gia tri |
| --- | --- |
| Kich thuoc zip | `6,388,248 bytes` |
| So entry trong zip | `300` |
| SHA256 | `88CF3A52219A8284343E22A5783C708840B2CCD8BF7B3D3B547CA24AF8E0FE5A` |

## Tom tat de hieu

Workspace hien tai da co du lieu mau, mapping, schema, script hook, run folder, ket qua EnergyPlus, va KPI tong hop cho case mau.

Noi cach ngan gon: workspace khong con chi la khung thu muc. Luong chay mau da di den ket qua simulation va da tinh duoc KPI. Phan can tiep tuc chu yeu la review warning, mo rong/chay them case, va chi ap dung them cac thao tac DesignBuilder khi da duoc kiem chung ro.

## Kich thuoc workspace da doc

Tinh rieng `DB_Generic_Simulation_Workspace/` truoc khi tao report moi:

| Muc | Gia tri |
| --- | --- |
| So file | `265` |
| So thu muc | `99` |
| Tong dung luong file | `56,299,746 bytes` |

Thu muc goc `Script` khong phai Git repository, nen khong co `git status` de doi chieu thay doi.

## Active run hien tai

Doc tu `active_run.json`:

| Muc | Gia tri |
| --- | --- |
| Batch | `batch_20260505_apartment_c_sample` |
| Case | `SAMPLE_1BR_S0` |
| Run | `run_SAMPLE_1BR_S0` |
| Mode | `sample` |
| Stage | `engine_build` |
| Fail fast | `true` |

Run folder chinh:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/
```

## Tien trinh hien tai

### 1. Schema va data validation

File:

```text
02_schema/schema_validation_report.csv
```

Ket qua:

| Status | Count |
| --- | --- |
| `PASS` | `79` |
| `UNBUILDABLE` | `3` |

Y nghia:

- Cac schema/data chinh dang pass.
- `UNBUILDABLE` la cac muc chua the build schema trong workspace hien tai, gom output/tai lieu tham chieu chua co hoac can parser chuyen dung. Day khong phai loi simulation hien tai.

### 2. Preflight run

File:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/validation/preflight_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| PASS count | `52` |

Y nghia:

- Run folder, file dau vao, mapping, va cac dieu kien truoc khi chay da dat check.

### 3. DesignBuilder discovery

File:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/generated/db_discovery_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| READ_OK | `35` |
| READ_FAIL | `85` |
| MISSING_OBJECT | `432` |

Y nghia:

- Script discovery doc duoc cac attribute/table da co trong model hien tai.
- Cac muc fail/missing la bang chung nhung duong API/object khong co san hoac khong doc duoc, nen khong nen tu y ap dung vao model.

### 4. Write-method probe

File:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/generated/db_write_method_probe_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| allow_write | `true` |
| WRITE_PASS | `4` |
| TABLE_READ_OK | `4` |
| METHOD_FOUND | `38` |
| METHOD_MISSING | `120` |

Y nghia:

- Da co bang chung DesignBuilder co mot so method doc/ghi cho cac table nhu `LightingTemplates`, `ActivityTemplates`, `Schedules`, `Profiles`.
- Van can tiep tuc can than khi ap dung that vao model chinh, vi probe chi xac nhan duong method, khong tu dong dam bao moi logic template/schedule deu dung.

### 5. Hook truoc IDF generation

File:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/generated/db_apply_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| APPLIED | `19` |
| DEFERRED_TO_BEFORE_ENERGY_SIMULATION | `24` |
| SKIPPED | `3` |

Y nghia:

- Cac attribute DesignBuilder da xac nhan duoc ap dung o stage truoc IDF generation.
- Cac phan chi tiet hon nhu lighting power, schedules, output requests, IAQ/EMS duoc de sang stage patch IDF truoc simulation.

### 6. Hook truoc EnergyPlus simulation

File:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/generated/db_before_energy_simulation_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| PATCHED | `28` |
| SKIPPED | `9` |
| Patched IDF | `07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/generated/patched_input.idf` |

Y nghia:

- IDF sinh ra tu DesignBuilder da duoc patch truoc khi EnergyPlus chay.
- Schedules va cac object link duoc xu ly o muc IDF, phu hop voi huong di an toan hon cho nhung phan DesignBuilder API chua nen ghi truc tiep.

### 7. Ket qua simulation va KPI

File:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/results/simulation_status.json
```

Ket qua:

| Muc | Gia tri |
| --- | --- |
| Overall status | `PASS` |
| Fatal | `0` |
| Severe | `0` |
| Warning | `31` |
| SQL fresh | `true` |
| Output:SQLite trong IDF | `1` |

File KPI:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/results/kpi_summary.csv
```

KPI hien tai:

| KPI | Gia tri | Don vi |
| --- | --- | --- |
| `electricity_facility_kwh` | `684.39055995` | `kWh` |
| `lighting_kwh` | `303.41523995` | `kWh` |
| `equipment_kwh` | `380.97532` | `kWh` |
| `eui_kwh_m2` | `20.88861976` | `kWh/m2` |
| `max_operative_temp_c` | `47.13209126` | `C` |
| `max_cooling_rate_kw` | `4.5575518` | `kW` |
| `fatal_count` | `0` | `count` |
| `severe_count` | `0` | `count` |

File result validation:

```text
07_runs/batch_20260505_apartment_c_sample/run_SAMPLE_1BR_S0/results/result_validation_report.csv
```

Ket qua:

| Status | Count |
| --- | --- |
| `PASS` | `18` |

## Ket luan hien tai

Workspace hien tai da co mot vong chay mau tu data den ket qua:

```text
normalized data
-> model mappings
-> case/batch/run context
-> DesignBuilder discovery
-> apply plan
-> before_energy_idf_generation hook
-> before_energy_simulation IDF patch
-> EnergyPlus outputs
-> KPI summary
```

Trang thai hien tai co the coi la dat moc sample-run PASS, vi:

- Preflight pass.
- Hook apply pass.
- IDF patch pass.
- Simulation output pass.
- Result validation pass.
- KPI da duoc tinh va ghi vao run folder.

Nhung chua nen coi la hoan tat san xuat cho nhieu case, vi:

- EnergyPlus van co `31` warning can review.
- Workspace moi ghi nhan case mau `SAMPLE_1BR_S0`.
- Schema report co `3` muc `UNBUILDABLE` do thieu dau vao hoac can parser chuyen dung.
- Cac thao tac ghi template/schedule trong DesignBuilder van nen tiep tuc lam tung buoc tren ban copy model truoc khi dung rong.

## File da tao trong lan nay

| File | Noi dung | Ly do |
| --- | --- | --- |
| `workspace_backup_20260506_114948.zip` | Zip backup cua `AGENTS.md`, `prompt.txt`, va `DB_Generic_Simulation_Workspace/` | Chot lai trang thai workspace truoc khi tao report moi |
| `DB_Generic_Simulation_Workspace/08_reports/global/workspace_status_2026-05-06.md` | Report tien trinh, ket qua hien tai, thong tin backup, va lenh kiem tra | De co tai lieu moi ve hien trang workspace |

## Cach kiem tra

Kiem tra file backup ton tai:

```powershell
Get-Item .\workspace_backup_20260506_114948.zip
```

Kiem tra hash backup:

```powershell
Get-FileHash -Algorithm SHA256 .\workspace_backup_20260506_114948.zip
```

Kiem tra so entry trong zip:

```powershell
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::OpenRead((Resolve-Path '.\workspace_backup_20260506_114948.zip')).Entries.Count
```

Mo report moi:

```powershell
Get-Content .\DB_Generic_Simulation_Workspace\08_reports\global\workspace_status_2026-05-06.md
```

Kiem tra schema workspace:

```powershell
python .\DB_Generic_Simulation_Workspace\06_scripts\validation\validate_workspace_schema.py
```

Kiem tra result validation hien tai:

```powershell
Import-Csv .\DB_Generic_Simulation_Workspace\07_runs\batch_20260505_apartment_c_sample\run_SAMPLE_1BR_S0\results\result_validation_report.csv | Group-Object status
```
