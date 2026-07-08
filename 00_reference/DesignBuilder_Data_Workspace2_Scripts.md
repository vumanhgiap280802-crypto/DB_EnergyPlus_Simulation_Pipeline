# Tài liệu dữ liệu DesignBuilder cho Workspace 2 - before_energy_idf / before_simulation / after_simulation

**Mục tiêu:** xác định đầy đủ các nhóm data dùng cho workspace script DesignBuilder, bao gồm biến, cách trình bày trong script, chức năng và output dùng để kiểm tra.

## 1. Phạm vi và nguyên tắc
Tài liệu này tập trung vào workspace DesignBuilder scripts gồm ba giai đoạn: before_energy_idf_generation, before_simulation và after_simulation. Workspace này nhận IDF nền hoặc mô hình DesignBuilder đã có hình học, sau đó gán dữ liệu mô phỏng, kịch bản vận hành, IDF patch, output requests và hậu xử lý kết quả.

Nguyên tắc chính: workspace 2 là Simulation owner. Mỗi biến cần biết nó được áp ở giai đoạn nào, trình bày trong script ra sao, object DesignBuilder/EnergyPlus nào bị tác động và output nào dùng để kiểm tra.

## 2. Logic chia theo 3 giai đoạn script
| Giai đoạn script | Chức năng chính |
| --- | --- |
| before_energy_idf_generation | Can thiệp trước khi DesignBuilder sinh IDF. Dùng cho dữ liệu model-level/API như bật SQLite, chọn template, set model options, gán dữ liệu ở cấp Building/Block/Zone nếu API đã map ổn định. |
| before_simulation | Can thiệp sau khi IDF đã sinh nhưng trước khi EnergyPlus chạy. Dùng để patch IDF: schedules, output variables, contaminant, EMS, object chi tiết hoặc sửa object DB sinh chưa đúng. |
| after_simulation | Can thiệp sau khi EnergyPlus chạy. Dùng để đọc eplusout.err, eplusout.rdd/mdd, eplusout.sql/eso, tính KPI, so sánh case và xuất CSV/Excel/report. |

## 3. Danh mục biến/data và cách trình bày trong script
| Biến/data | Nhóm | Kiểu/đơn vị | DB/EnergyPlus object | Stage phù hợp | Cách trình bày trong script | Chức năng | Kiểm tra/QA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| case_id | Case control | Text | config/case_registry.csv | Cả 3 stage | CASE["case_id"] | Khóa chính của case, tên output folder, gắn metadata | Tên duy nhất, khớp log/output |
| scenario_name | Case control | Text | config | Cả 3 stage | CASE["scenario_name"] | Mô tả CS1/CS2/CS3/CS4 hoặc biến thể | Không dùng thay cho case_id |
| model_path | Case control | Path | input | before_energy | CASE["model_path"] | Xác định mô hình/IDF nền đang chạy | File tồn tại; đúng version DB/E+ |
| run_period_start/end | Simulation period | date | RunPeriod object hoặc DB option | before_energy/before_simulation | CASE["run_period"] | Giới hạn thời gian mô phỏng và KPI | Đủ bao phủ schedule/weather |
| timestep_per_hour | Simulation control | int | Timestep | before_simulation | CASE["timestep_per_hour"] | Độ phân giải mô phỏng; ảnh hưởng output hourly/timestep | Không quá lớn gây chậm; phù hợp schedule |
| weather_file | Site/weather | EPW path | DB weather component/Site | before_energy | SITE["weather_file"] | Ảnh hưởng outdoor dry bulb, RH, wind, solar | Đúng địa điểm; không đổi giữa các case so sánh |
| location_template | Site/weather | Text | DB Location template | before_energy | SITE["location_template"] | Nạp dữ liệu site/climate template | Khớp weather file |
| site_orientation | Orientation | degree | DB site orientation | before_energy | SITE["site_orientation_deg"] | Xoay toàn site; ảnh hưởng solar/shading | Phân biệt với building_rotation |
| building_rotation | Orientation | degree | DB Building rotation | before_energy | SITE["building_rotation_deg"] | Xoay building; component site có thể không xoay theo | Không làm building cắt site objects |
| SSSQLiteOP | Output base | 0/1 | DB building attribute | before_energy | building.SetAttribute("SSSQLiteOP","1") | Bật eplusout.sql để after_simulation đọc kết quả | Luôn bật nếu cần SQL |
| output_variable_dictionary | Output discovery | regular/IDF | Output:VariableDictionary | before_simulation | OUTPUT["variable_dictionary"] | Sinh eplusout.rdd/mdd để biết biến/meter khả dụng | Chạy ít nhất một lần khi thêm object mới |
| timing_model_option | Schedules | Enum | DB Model Options | before_energy | MODEL_OPTIONS["timing"] | Schedule chỉ có hiệu lực khi timing dùng Schedules | Phải thống nhất trước khi so sánh case |
| schedule_type_limits | Schedules | Fraction/Temperature/Any | ScheduleTypeLimits | before_simulation | ensure_schedule_type_limits(name, lower, upper) | Định nghĩa miền giá trị schedule | Fraction thường 0-1 |
| schedule_name | Schedules | Text | Schedule:Compact/Schedule:File | before_simulation | SCHEDULES[row]["name"] | Được People/Lights/HVAC/OA/contaminant tham chiếu | Tên không trùng, không thiếu |
| schedule_profile | Schedules | 24h/8760 | Schedule:Compact/Schedule:File | before_simulation | build_schedule_compact(row) | Điều khiển occupancy, lighting, equipment, HVAC, ventilation | Phủ đủ 24h, đủ năm, đúng loại ngày |
| activity_template | Activity | Text | DB Activity template | before_energy | ZONE_DATA[zone]["activity_template"] | Nạp occupancy, gains, comfort mặc định | Không ghi đè nhầm zone đã hard-set |
| occupancy_density | Occupancy | people/m2 hoặc m2/person | DB Activity/People | before_energy/before_simulation | ZONE_DATA[zone]["occupancy_density"] | Ảnh hưởng internal heat gain, CO2, comfort, ventilation/person | Đơn vị thống nhất; khớp diện tích zone |
| occupancy_schedule | Occupancy | Fraction schedule | People Number of People Schedule | before_simulation | People.schedule_name | Điều khiển số người theo thời gian | Schedule 0-1; không thiếu trong People |
| metabolic_rate | Comfort/People | W/person hoặc met | People/comfort data | before_energy/before_simulation | PEOPLE["metabolic_rate"] | Ảnh hưởng sensible/latent heat và comfort | Theo loại hoạt động |
| clothing_level | Comfort | clo | Comfort/People | before_energy/before_simulation | COMFORT["clo"] | Ảnh hưởng PMV/PPD nếu dùng comfort output | Có schedule nếu thay đổi theo mùa |
| air_velocity | Comfort | m/s | Comfort/People | before_energy/before_simulation | COMFORT["air_velocity"] | Ảnh hưởng PMV/thermal comfort | Không nhầm với ventilation rate |
| heating_setpoint | Setpoint | degC/PMV | Thermostat/setpoint schedule | before_energy/before_simulation | SETPOINTS["heating"] | Ảnh hưởng heating load và unmet hours | Schedule setback 0.5 nếu dùng setback DB |
| cooling_setpoint | Setpoint | degC/PMV | Thermostat/setpoint schedule | before_energy/before_simulation | SETPOINTS["cooling"] | Ảnh hưởng cooling load, RH, comfort | Không thấp bất hợp lý |
| humidity_setpoint | Humidity control | %RH hoặc kg/kg | Humidistat/dehumidification control nếu có | before_energy/before_simulation | HUMIDITY["setpoint"] | Ảnh hưởng RH và latent load | Chỉ dùng khi HVAC hỗ trợ kiểm soát ẩm |
| lighting_power_density | Lighting | W/m2 | DB Lighting/Lights | before_energy/before_simulation | LIGHTING[zone]["w_per_m2"] | Ảnh hưởng lighting energy và heat gain | Đúng model option power density |
| lighting_schedule | Lighting | Fraction schedule | Lights Schedule Name | before_simulation | LIGHTING[zone]["schedule_name"] | Điều khiển lighting theo thời gian | Schedule tồn tại; Timing=Schedules |
| lighting_fraction_replaceable | Lighting/daylight | 0-1 | Lights Fraction Replaceable | before_simulation | LIGHTING[zone]["fraction_replaceable"] | Cho phép daylight control giảm đèn | Nếu cần daylight control thì >0 |
| lighting_control_on | Lighting/daylight | bool | DB Lighting control/daylighting objects | before_energy/before_simulation | LIGHTING_CONTROL["enabled"] | Giảm lighting theo daylight, ảnh hưởng cooling | Phải có sensor/setpoint nếu patch IDF |
| equipment_power_density | Equipment | W/m2 | DB Equipment/ElectricEquipment | before_energy/before_simulation | EQUIPMENT[zone]["w_per_m2"] | Ảnh hưởng electric equipment energy và heat gain | Đúng schedule và fraction lost/radiant |
| equipment_schedule | Equipment | Fraction schedule | ElectricEquipment Schedule Name | before_simulation | EQUIPMENT[zone]["schedule_name"] | Điều khiển thiết bị | Schedule tồn tại |
| misc/process/catering_power_density | Internal gains | W/m2 | DB gains/E+ equipment objects | before_energy/before_simulation | GAINS[zone][category] | Phân tách heat gain để hậu xử lý DB output | Không cộng trùng với equipment |
| construction_template | Construction | Text | DB Construction template | before_energy | CONSTRUCTIONS["template"] | Nạp bộ construction theo template | Chỉ dùng khi DB model option phù hợp |
| external_wall_construction | Construction | Text | BuildingSurface Construction Name | before_energy/before_simulation | CONSTRUCTIONS["external_wall"] | Ảnh hưởng U-value, thermal mass, heat transfer | Tên construction tồn tại; map với construction_ref |
| roof/floor/partition_construction | Construction | Text | BuildingSurface Construction Name | before_energy/before_simulation | CONSTRUCTIONS["roof"/"floor"/"partition"] | Ảnh hưởng tải truyền nhiệt và interzone | Không nhầm external/internal |
| material_layer_thickness | Material | m | Material/Construction layers | before_simulation nếu patch | MATERIALS[layer]["thickness_m"] | Ảnh hưởng R/U và thermal mass | Kiểm tra tổng R/U theo tiêu chuẩn hoặc thư viện |
| material_conductivity | Material | W/m.K | Material | before_simulation nếu patch | MATERIALS[layer]["k"] | Ảnh hưởng truyền nhiệt | Không âm; đúng đơn vị |
| material_density_specific_heat | Material | kg/m3; J/kg.K | Material | before_simulation nếu patch | MATERIALS[layer]["rho"], ["cp"] | Ảnh hưởng nhiệt dung và trễ nhiệt | Đủ với material có thermal mass |
| glazing_type | Opening/glazing | Text | WindowMaterial/Construction hoặc DB glazing | before_energy/before_simulation | GLAZING["type"] | Ảnh hưởng solar gain, conduction, daylight | U/SHGC/VT đúng thư viện |
| frame_type | Opening/frame | Text | Frame/Divider hoặc DB frame | before_energy/before_simulation | GLAZING["frame_type"] | Ảnh hưởng U tổng và diện tích kính ròng | Không áp cho opening không có frame |
| window_blind_type | Shading control | Text | DB blind/shading object | before_energy/before_simulation | SHADING_CTRL["blind_type"] | Ảnh hưởng solar/daylight/tải lạnh | Bật shading option nếu dùng |
| window_shading_control_schedule | Shading control | Fraction/schedule | Schedule + shading control | before_simulation | SHADING_CTRL["schedule"] | Điều khiển blind theo thời gian | Schedule tồn tại |
| local_shading_type | Shading | Text | DB local shading hoặc Shading:* | before_energy/before_simulation | SHADING_CTRL["local_type"] | Bổ sung overhang/fin nếu không có từ CAD | Không nhân đôi với shading từ workspace 1 |
| hvac_template | HVAC | Text | DB Simple/Detailed HVAC template | before_energy | HVAC["template"] | Nạp hệ thống HVAC | Đúng model option Simple/Detailed |
| hvac_operation_schedule | HVAC | Fraction schedule | HVAC availability/schedule | before_simulation | HVAC["operation_schedule"] | Điều khiển hoạt động HVAC | Không nhầm heating/cooling schedule |
| heating_cop/cooling_cop | HVAC simple | COP | DB Simple HVAC | before_energy | HVAC["heating_cop"], HVAC["cooling_cop"] | Ảnh hưởng energy nhưng không nhất thiết ảnh hưởng load | Chỉ Simple HVAC nếu dùng |
| auxiliary_energy | HVAC simple | W/m2 hoặc DB unit | DB Simple HVAC | before_energy | HVAC["auxiliary_energy"] | Ảnh hưởng phụ tải/fuel | Đơn vị theo DB model option |
| mechanical_ventilation_method | Ventilation | Enum | DB mech vent/DesignSpecification:OutdoorAir | before_energy/before_simulation | VENT["method"] | Cách tính Qoa: per person/per area/by zone/ACH | Chỉ dùng một phương pháp chính trong case |
| mech_vent_rate_per_person | Ventilation | L/s-person | DB variable/OutdoorAir | before_energy/before_simulation | VENT["lps_person"] | Ảnh hưởng CO2, PM/RH, energy | Khớp occupants; ví dụ 10 L/s-person nếu case yêu cầu |
| mech_vent_rate_per_area | Ventilation | L/s-m2 | DB variable/OutdoorAir | before_energy/before_simulation | VENT["lps_m2"] | Ảnh hưởng Qoa và tải OA | Không cộng trùng nếu method khác |
| mech_vent_schedule | Ventilation | Fraction schedule | OA schedule | before_simulation | VENT["schedule_name"] | Điều khiển OA theo thời gian | Schedule tồn tại và đúng case |
| infiltration_rate | Infiltration | ACH hoặc m3/s | DB Infiltration/ZoneInfiltration | before_energy/before_simulation | INFILTRATION[zone]["ach"] | Ảnh hưởng PM/CO2/RH và tải sensible/latent | Kiểm tra quy đổi volume và output airflow |
| airtightness | Infiltration | DB slider/value | DB Airtightness | before_energy | INFILTRATION["airtightness"] | Ảnh hưởng infiltration khi dùng calculated/scheduled theo DB | Không dùng đồng thời sai logic với ACH |
| crack_template | Calculated nat vent | Text | DB crack template/AirflowNetwork | before_energy | NATVENT["crack_template"] | Mô phỏng rò gió chi tiết qua crack | Chỉ dùng model option Calculated |
| natural_ventilation_rate | Natural ventilation | ACH hoặc m3/s | DB Scheduled NatVent/ZoneVentilation | before_energy/before_simulation | NATVENT[zone]["ach"] | Ảnh hưởng Qnv, nhiệt, RH, contaminant | Chỉ dùng khi nat vent scheduled |
| external_window_operation_schedule | Calculated nat vent | Fraction schedule | Window operation schedule | before_simulation | NATVENT["external_window_schedule"] | Điều khiển mở cửa theo lịch | Chỉ meaningful khi calculated/openings có area |
| internal_window_operation_schedule | Calculated nat vent | Fraction schedule | Internal opening operation | before_simulation | NATVENT["internal_window_schedule"] | Ảnh hưởng exchange giữa zone | Host openings tồn tại |
| mixed_mode_limits | Mixed-mode | degC, J/kg, m/s, dewpoint | DB Mixed mode/E+ control | before_energy/before_simulation | MIXED_MODE["max_wind"], ["min_temp"], ... | Quyết định khi nào tắt/bật nat vent/HVAC | Không mâu thuẫn setpoint |
| earth_tube_ventilation_rate | Earth tube | m3/s hoặc ACH | DB Earth Tube/ZoneEarthtube | before_energy/before_simulation | EARTH_TUBE["rate"] | Ảnh hưởng preconditioned ventilation | Chỉ dùng nếu case có earth tube |
| zone_air_contaminant_balance | IAQ | Yes/No | ZoneAirContaminantBalance | before_simulation | IAQ["co2_enabled"], IAQ["generic_enabled"] | Bật CO2/generic contaminant calculation | Nếu muốn CO2/PM output phải bật |
| outdoor_co2_schedule | IAQ CO2 | ppm schedule | ZoneAirContaminantBalance field | before_simulation | IAQ["outdoor_co2_schedule"] | Nền CO2 ngoài trời | Schedule tồn tại, đơn vị ppm |
| co2_generation_rate | IAQ CO2 | m3/s-person hoặc model field | People/CO2 source object | before_simulation | IAQ["co2_generation_rate"] | Nguồn CO2 từ người | Khớp occupancy schedule |
| outdoor_pm25_schedule | IAQ PM pseudo | µg/m3 hoặc ppm quy ước nội bộ | Generic contaminant schedule | before_simulation | IAQ["outdoor_pm25_schedule"] | Nền PM2.5 ngoài trời hoặc generic contaminant | Ghi rõ unit mapping vì E+ generic contaminant dùng ppm |
| pm_source_sink_rate | IAQ PM pseudo | m3/s hoặc unit quy ước | ZoneContaminantSourceAndSink:Generic:* | before_simulation | IAQ["pm_source_sink"] | Nguồn/hấp thụ PM trong zone | Không vượt logic mass balance |
| filter_removal_rate | IAQ PM/filter | m3/s hoặc 1/s | Generic sink/EMS/custom removal object | before_simulation | IAQ["removal_rate_m3s"] | Giảm PM trong zone; biến chính của case lọc | Khớp design removal rate và schedule |
| filter_removal_schedule | IAQ PM/filter | Fraction schedule | Removal/source schedule | before_simulation | IAQ["removal_schedule"] | Điều khiển lọc PM theo thời gian | AlwaysOn nếu case yêu cầu |
| dehumidification_on | RH control | bool | HVAC/humidity control/EMS | before_energy/before_simulation | HUMIDITY["dehumidification_on"] | Ảnh hưởng RH, latent load | Nếu Off thì không nên kỳ vọng RH bị khống chế |
| ems_sensor | EMS | Text | EnergyManagementSystem:Sensor | before_simulation | EMS["sensors"] | Đọc biến runtime như CO2/RH/temp/schedule | Biến phải tồn tại trong rdd/edd |
| ems_actuator | EMS | Text | EnergyManagementSystem:Actuator | before_simulation | EMS["actuators"] | Ghi đè schedule/setpoint/opening/fan/filter | Actuator đúng object/control type |
| ems_program | EMS | Text | EnergyManagementSystem:Program | before_simulation | EMS["programs"] | Logic điều khiển theo timestep | Không xung đột với DB control |
| ems_calling_manager | EMS | Text | EnergyManagementSystem:ProgramCallingManager | before_simulation | EMS["calling_points"] | Chọn thời điểm chạy EMS | Calling point đúng mục tiêu điều khiển |
| output_variables | Output request | List | Output:Variable | before_simulation | OUTPUT_REQUESTS = [{key, variable, freq}] | Bật output cần đọc ở after_simulation | Tên biến đúng rdd, key đúng object |
| output_meters | Output request | List | Output:Meter | before_simulation | METER_REQUESTS = [{meter, freq}] | Bật meter năng lượng | Tên meter đúng mdd |
| output_sqlite_option | Output request | Simple/SimpleAndTabular | Output:SQLite hoặc DB attr | before_energy/before_simulation | OUTPUT["sqlite"] | Sinh SQL chứa ReportData và tabular data | Không bị DB ghi đè |
| output_diagnostics | Debug | List | Output:Diagnostics | before_simulation | OUTPUT["diagnostics"] | Bật diagnostic khi debug IDF/HVAC/EMS | Tắt bớt khi chạy hàng loạt |
| err_severity_counts | Postprocess | int by severity | eplusout.err | after_simulation | parse_err(file_path) | Đánh dấu case pass/fail | Fatal/Severe phải fail |
| rdd_mdd_available_names | Postprocess | List | eplusout.rdd/eplusout.mdd | after_simulation | parse_rdd_mdd() | Kiểm tra output request có khả dụng | Nếu thiếu biến thì cập nhật request/object |
| sql_report_data | Postprocess | SQL rows | eplusout.sql | after_simulation | get_results(file_path, variables) | Đọc hourly/runperiod variables/meters | Đúng frequency và unit |
| eso_hourly_results | Postprocess | Time series | eplusout.eso | after_simulation | read_eso_hourly() | Fallback nếu cần hourly từ ESO | Map tên object ổn định |
| kpi_energy | KPI | kWh, kWh/m2 | SQL/ESO/meters | after_simulation | calc_energy_kpi(results) | So sánh energy between cases | Quy đổi J→kWh = 3,600,000 |
| kpi_iaq | KPI | ppm, µg/m3, %RH | SQL/ESO variables | after_simulation | calc_iaq_kpi(results) | So sánh CO2/PM/RH, DB vs web | Average/min/max/time-weighted rõ ràng |
| kpi_ventilation | KPI | m3/h, ACH | SQL/ESO variables | after_simulation | calc_airflow_kpi(results) | Kiểm tra Qoa, Qinf, Qnv | Quy đổi m3/s→m3/h ×3600 |

## 4. Các hàm/script helper nên có
| Hàm/helper | Chức năng | Stage | Ví dụ sử dụng |
| --- | --- | --- | --- |
| load_case_config(path) | Đọc case_registry/scenario_matrix và trả về dict chuẩn cho một case. | Trước cả 3 stage | CASE = load_case_config("case_registry.csv") |
| validate_case_schema(case) | Kiểm tra thiếu cột, sai unit, schedule không đủ 24h, object name trùng. | Trước khi patch | validate_case_schema(CASE) |
| before_energy_idf_generation() | Hook trước khi DB sinh IDF: bật SQL, gán model data/template/attribute ở cấp Site/Building/Zone. | DesignBuilder hook | building.SetAttribute("SSSQLiteOP", "1") |
| set_db_attribute_safe(target, attr, value) | Gán attribute có kiểm tra log; tránh silent failure khi tên attr sai. | before_energy | set_db_attribute_safe(building, "SSSQLiteOP", "1") |
| build_schedule_compact(row) | Tạo Schedule:Compact từ dữ liệu schedule dạng bảng. | before_simulation | idf.add(build_schedule_compact(schedule_row)) |
| ensure_schedule_type_limits(name, lower, upper) | Tạo ScheduleTypeLimits nếu chưa có. | before_simulation | ensure_schedule_type_limits("Fraction", 0, 1) |
| patch_or_replace_idf_object(idf, obj_type, name, fields) | Thêm/sửa object IDF theo khóa obj_type + name. | before_simulation | patch_or_replace_idf_object(idf, "Lights", name, fields) |
| add_output_variable(key, variable, frequency) | Thêm Output:Variable để EnergyPlus sinh dữ liệu cần đọc. | before_simulation | add_output_variable("*", "Zone Air Relative Humidity", "Hourly") |
| add_output_meter(meter, frequency) | Thêm Output:Meter để đọc năng lượng theo meter. | before_simulation | add_output_meter("InteriorLights:Electricity", "Hourly") |
| add_contaminant_balance(settings) | Bật ZoneAirContaminantBalance và schedule outdoor CO2/generic contaminant. | before_simulation | add_contaminant_balance(IAQ) |
| add_ems_control(settings) | Sinh sensor, actuator, program và calling manager cho điều khiển runtime. | before_simulation | add_ems_control(EMS) |
| after_energy_simulation() | Hook hậu xử lý: đọc SQL/ESO/ERR, tính KPI, xuất CSV/report. | DesignBuilder hook | results = get_results(eplusout_sql, variables=variables) |
| parse_eplusout_err(path) | Tách Warning/Severe/Fatal để gắn trạng thái pass/fail. | after_simulation | err = parse_eplusout_err("eplusout.err") |
| read_sql_variables(path, requests) | Đọc biến/meter theo output_requests từ SQL. | after_simulation | df = read_sql_variables(sql_path, OUTPUT_REQUESTS) |
| export_case_outputs(case, kpis, timeseries) | Ghi hourly_results.csv, kpi_summary.csv, comparison.xlsx. | after_simulation | export_case_outputs(CASE, kpis, df) |

## 5. Data schema đề xuất
| File | Các cột/chức năng chính |
| --- | --- |
| case_registry.csv | case_id, scenario_name, model_path, weather_file, run_period, timestep, notes. |
| site_weather.csv | case_id, location_template, weather_file, site_orientation, building_rotation, ground_temp_ref. |
| schedules.csv | schedule_name, schedule_type_limits, period, day_type, until_time, value hoặc path_to_8760_file. |
| activity_occupancy.csv | zone_name, activity_template, occupancy_density, occupancy_schedule, metabolic_rate, clothing, air_velocity. |
| lighting_equipment.csv | zone_name, lighting_w_m2, lighting_schedule, fraction_replaceable, equipment_w_m2, equipment_schedule, category. |
| construction_material.csv | construction_ref, target_surface_type, construction_name, layer_order, material_name, thickness, k, density, cp. |
| glazing_opening.csv | opening_ref/type, glazing_type, frame_type, blind_type, shading_schedule, daylight_control. |
| hvac_ventilation.csv | zone_name, hvac_template, heating/cooling setpoint, operation_schedule, mech_vent_method, lps_person, lps_m2, ach. |
| infiltration_natvent.csv | zone_name, infiltration_ach, airtightness, crack_template, natvent_ach, opening_schedule, mixed_mode limits. |
| iaq_pm_co2_rh.csv | case_id, co2_enabled, outdoor_co2_schedule, generic_enabled, outdoor_pm_schedule, removal_rate, removal_schedule, dehumidification. |
| output_variables.csv | case_id, key_value, variable_name, reporting_frequency, source_expected, unit_expected, required_flag. |
| kpi_definition.csv | kpi_name, source_variable/meter, aggregation, unit_conversion, output_column, pass_rule. |

## 6. Ví dụ trình bày biến trong script
### case_config.py
```python
CASE = {
    "case_id": "CS2_PM_FILTER",
    "scenario_name": "PM filter, fresh air 10 L/s-person",
    "weather_file": r"VNM_HANOI_IWEC.epw",
    "run_period": {"start": "01-01", "end": "12-31"},
    "timestep_per_hour": 4,
    "sqlite": "SimpleAndTabular"
}
```
### before_energy_idf_generation.py
```python
def before_energy_idf_generation():
    # Bật SQLite để after_simulation đọc eplusout.sql
    site = api_environment.Site
    for building in site.Buildings:
        building.SetAttribute("SSSQLiteOP", "1")
        # Các attribute khác nên đặt qua wrapper có log:
        # set_db_attribute_safe(building, attr_name, value)
```
### idf_patch_schedule_and_output.py
```python
OUTPUT_REQUESTS = [
    {"key": "*", "variable": "Schedule Value", "frequency": "Hourly"},
    {"key": "*", "variable": "Zone Air Relative Humidity", "frequency": "Hourly"},
    {"key": "*", "variable": "Zone Air CO2 Concentration", "frequency": "Hourly"}
]

def add_output_variable(idf_lines, key, variable, frequency="Hourly"):
    idf_lines.append(f"Output:Variable,{key},{variable},{frequency};")
```
### iaq_settings.py
```python
IAQ = {
    "co2_enabled": True,
    "outdoor_co2_schedule": "Outdoor_CO2_420ppm",
    "generic_enabled": True,
    "outdoor_pm25_schedule": "Outdoor_PM25_CS2",
    "removal_rate_m3s": 0.02813,
    "removal_schedule": "Always_On",
    "dehumidification_on": False
}
```
### after_energy_simulation.py
```python
from db_eplusout_reader import Variable, get_results
from db_eplusout_reader.constants import *

def after_energy_simulation():
    sql_path = api_environment.EnergyPlusFolder + r"eplusout.sql"
    variables = [
        Variable(RP, "", "InteriorLights:Electricity", "J"),
        Variable(RP, "", "InteriorEquipment:Electricity", "J")
    ]
    results = get_results(sql_path, variables=variables, alike=True)
    J_TO_KWH = 3600000
    lighting_kwh = results.arrays[0][0] / J_TO_KWH
    equipment_kwh = results.arrays[1][0] / J_TO_KWH
    # Ghi kpi_summary.csv / hourly_results.csv theo case_id
```

## 7. Quy tắc validation bắt buộc
| Nhóm kiểm tra | Quy tắc |
| --- | --- |
| Tên object | Tên Zone/Surface/Opening phải khớp IDF nền; không đổi tên sau khi mô phỏng nếu cần map output. |
| Schedule | Mọi schedule phải có ScheduleTypeLimits phù hợp, phủ đủ thời gian và được object cần dùng tham chiếu đúng. |
| Output | Chạy Output:VariableDictionary khi thêm object mới; chỉ request variable/meter có trong rdd/mdd. |
| IAQ | Muốn CO2/generic contaminant có output thì phải bật ZoneAirContaminantBalance và khai báo outdoor schedule tương ứng. |
| Infiltration/ventilation | Mọi ACH phải quy đổi bằng đúng zone volume; so sánh m3/s, m3/h và ACH để tránh sai đơn vị. |
| Energy | Meter/variable EnergyPlus thường là J; khi xuất kWh phải chia 3,600,000. |
| Batch cases | Mỗi case phải có folder/log riêng, kpi_summary riêng và case_id trong mọi output. |

## 8. Nguồn tham khảo chính
- **[DB-SCRIPTING] DesignBuilder Extensibility/Scripting:** https://designbuilder.co.uk/helpv7.0/Content/Scripting.htm
- **[DB-PYTHON] DesignBuilder Python Scripting:** https://designbuilder.co.uk/helpv7.0/Content/PythonScripting.htm
- **[DB-PY-EX1] Python Scripting Example 1 - SQLite and after simulation report:** https://designbuilder.co.uk/helpv7.0/Content/PythonScriptingExample1.htm
- **[DB-VARIABLES] DesignBuilder List of Variables:** https://designbuilder.co.uk/helpv7.0/Content/Variables.htm
- **[DB-SCHEDULES] DesignBuilder Schedules:** https://designbuilder.co.uk/helpv7.0/Content/_Schedules.htm
- **[DB-IDF-EXPORT] DesignBuilder Exporting IDF Files:** https://designbuilder.co.uk/helpv7.0/Content/Exporting_IDF_Files.htm
- **[DB-OUTPUT] DesignBuilder Simulation Calculation Options - Output:** https://designbuilder.co.uk/helpv7.0/Content/Output_Options.htm
- **[DB-CONSTRUCTION] DesignBuilder Construction Model Data:** https://designbuilder.co.uk/helpv7.0/Content/_Construction_data.htm
- **[DB-HVAC] DesignBuilder HVAC Model Data:** https://designbuilder.co.uk/helpv7.0/Content/_HVAC_data.htm
- **[DB-LIGHTING] DesignBuilder Lighting Model Data:** https://designbuilder.co.uk/helpv7.0/Content/_Lighting_data.htm
- **[DB-NATVENT] DesignBuilder Natural ventilation modelling:** https://designbuilder.co.uk/helpv7.0/Content/_Natural_ventilation_modelling.htm
- **[EPLUS-GEOM] EnergyPlus Input Output Reference - Thermal Zone Description/Geometry:** https://bigladdersoftware.com/epx/docs/8-4/input-output-reference/group-thermal-zone-description-geometry.html
- **[EPLUS-OUTPUT] EnergyPlus Input Output Reference - Input for Output:** https://bigladdersoftware.com/epx/docs/8-6/input-output-reference/input-for-output.html
- **[EPLUS-SQL] EnergyPlus Output Details and Examples - eplusout.sql:** https://bigladdersoftware.com/epx/docs/8-3/output-details-and-examples/eplusout.sql.html
- **[EPLUS-CONTAMINANT] EnergyPlus Input Output Reference - ZoneAirContaminantBalance:** https://bigladdersoftware.com/epx/docs/8-0/input-output-reference/page-006.html
- **[EPLUS-SCHEMA] EnergyPlus EpJSON Input Schema:** https://energyplus.readthedocs.io/en/latest/schema.html