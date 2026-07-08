# DesignBuilder Script Data Control Knowledge Base

**Ngày tạo:** 2026-04-29

**Mục đích:** Tài liệu dữ liệu tham chiếu cho việc xây dựng script trong DesignBuilder: loại dữ liệu có thể tác động, hook before/after/runtime, hàm thao tác API/script, output có thể bật/tắt, và cách discovery các output/actuator theo model.


## Ghi chú phạm vi và độ đầy đủ

Tài liệu này tổng hợp từ nguồn chính thức DesignBuilder và EnergyPlus. Danh sách dưới đây được tổ chức theo taxonomy và function groups. Với EnergyPlus EMS, **không tồn tại một danh sách actuator/output cố định đúng cho mọi model**: actuator khả dụng phụ thuộc vào IDF do DesignBuilder sinh ra, component đang có trong model, version EnergyPlus và các object đầu vào. Vì vậy quy trình đúng là dùng `.rdd/.mdd` để khám phá output variables/meters và `.edd` để khám phá EMS actuators/internal variables cho từng model cụ thể.


## Data path tổng quát

```text
Before IDF generation: data sample -> Python/C# -> DesignBuilder attributes/tables -> generated IDF
Before simulation: generated IDF -> Python/C#/eppy/EpNet -> patched IDF -> EnergyPlus
Runtime simulation: EMS Sensor/InternalVariable -> Erl logic -> EMS Actuator/OutputVariable -> EnergyPlus state/results
After simulation: eplusout.sql/eso/err/html/csv -> Python/C# -> KPI/report/ParamResultsTmp/custom files
```


## 1. Hook points và loại dữ liệu nên tác động
| C# hook | Python hook | Thời điểm | Dữ liệu nên tác động | Lưu ý |
| --- | --- | --- | --- | --- |
| BeforeEnergyIdfGeneration | before_energy_idf_generation() | Ngay trước khi DesignBuilder tạo EnergyPlus IDF | Tốt nhất để thay đổi DesignBuilder model attributes/tables, bật/tắt output options DB, set design data sẽ được đưa vào IDF hiện tại. | Chưa có IN.IDF cuối cùng để sửa trực tiếp. Không đọc kết quả mô phỏng ở hook này. |
| BeforeEnergySimulation | before_energy_simulation() | Ngay trước khi EnergyPlus simulation bắt đầu | Tốt nhất để sửa IDF đã sinh bằng eppy/EpNet, thêm Output:Variable, Output:Meter, EMS objects, thay object IDF do DB sinh. | Nếu mới SetAttribute model ở đây, thay đổi có thể không đi vào IDF hiện tại vì IDF đã được tạo. Hãy dùng IDF path. |
| AfterEnergySimulation | after_energy_simulation() | Ngay sau khi annual/runperiod simulation kết thúc | Đọc eplusout.sql/eso/err/html/csv, tạo KPI/report, ghi ParamResultsTmp, so sánh baseline, xuất CSV/JSON/Excel. | Không tác động được kết quả của simulation vừa chạy; chỉ tác động cho báo cáo hoặc lần chạy sau. |
| BeforeHeatingIdfGeneration | before_heating_idf_generation() | Trước IDF heating design | Set dữ liệu phục vụ sizing heating: setpoint sizing, internal gains design, output sizing. | Áp cho heating design, không phải annual run. |
| BeforeHeatingSimulation | before_heating_simulation() | Trước EnergyPlus heating design run | Sửa IDF heating design, output sizing, diagnostics. | Tương tự before_energy_simulation nhưng cho heating design. |
| AfterHeatingSimulation | after_heating_simulation() | Sau heating design run | Đọc sizing results, errors/warnings, report sizing. | Không dùng cho annual energy KPI. |
| BeforeCoolingIdfGeneration | before_cooling_idf_generation() | Trước IDF cooling design | Set dữ liệu phục vụ sizing cooling, weather design day, internal gains design. | Áp cho cooling design. |
| BeforeCoolingSimulation | before_cooling_simulation() | Trước EnergyPlus cooling design run | Sửa IDF cooling design, bật sizing reports. | Tương tự before_energy_simulation nhưng cho cooling design. |
| AfterCoolingSimulation | after_cooling_simulation() | Sau cooling design run | Đọc sizing reports, unmet/sizing errors. | Không dùng cho annual energy KPI. |
| BeforeOptimisationStudy | before_optimization() | Trước một optimisation study | Tạo thư mục kết quả, seed data, kiểm tra biến thiết kế, reset log. | Không nhận từng giá trị design variable. |
| OnDesignVariableChanged | on_design_variable_changed(id, value) | Khi Custom Script design variable đổi trước một optimisation simulation | Áp value vào active_building hoặc IDF strategy; ví dụ heating/cooling setpoint, LPD, infiltration, WWR. | active_building là model clone/parametric context; cần map id/name biến rõ ràng. |
| AfterOptimisationStudy | after_optimisation() | Sau optimisation study | Tổng hợp kết quả, gom KPI, tạo report multi-case. | Tên Python trong tài liệu dùng optimisation kiểu Anh. |
| BeforeCfdSimulation | before_cfd_simulation() | Trước CFD simulation | Set CFD boundary/mesh/refinement data, kiểm tra vùng CFD. | Chỉ dùng khi module CFD liên quan. |
| AfterCfdSimulation | after_cfd_simulation() | Sau CFD simulation | Đọc trạng thái/residuals/results, log hội tụ. | Không phải EnergyPlus output. |
| BeforeDaylightSimulation | before_daylight_simulation() | Trước daylight simulation | Set daylight output, sensor, grid, working plane, shading state. | Dùng cho daylight workflows. |
| AfterDaylightSimulation | after_daylight_simulation() | Sau daylight simulation | Đọc daylight reports/maps, lưu KPI daylight. | Không phải annual EnergyPlus SQL trừ khi output được tích hợp. |
| BeforeCostAndCarbon | before_cost_and_carbon() | Trước cost/carbon report | Set cost/carbon inputs, templates, rates, factors. | Cần kiểm tra table/source của cost data. |
| AfterCostAndCarbon | after_cost_and_carbon() | Sau cost/carbon report | Đọc report, tổng hợp embodied/operational cost/carbon. | Tùy module/version. |
| AtCommandLine | at_command_line(arg) | Khi DesignBuilder chạy với /process=ExternalCommand_<arg> | Batch entry point để mở workflow bên ngoài, nhận argument. | Phù hợp automation nhưng cần test command-line environment. |


## 2. Taxonomy dữ liệu có thể thay đổi/tác động bằng script
| Nhóm data | Hook phù hợp | Đối tượng/field điển hình | Hàm/công cụ | Ví dụ tác động |
| --- | --- | --- | --- | --- |
| Site / project / building metadata | Before IDF generation; before simulation nếu sửa IDF | Site/Building attributes, Site.Azimuth, location/weather-related attributes, IDF Site:Location/RunPeriod/ShadowCalculation | api_environment.Site, site.SetAttribute, site.Azimuth, building.SetAttribute, eppy/EpNet | Đổi hướng nhà, tên building, run period, terrain, weather-linked options, simulation control. |
| Geometry hierarchy | Before IDF generation; geometry update before run | BuildingBlocks, Zones, Surfaces, Openings, ComponentBlocks, AssemblyInstances, planes, voids, default openings | Site.RebuildModel, Building.UpdateGeometry, Building.ResetDefaultOpenings, Environment.GotoModelObject, Zone/Surface/Openings collections | Tạo/điều chỉnh zone, WWR/opening, reset openings, cập nhật geometry sau thay đổi construction/thickness. |
| Zone data / activity | Before IDF generation | OccupancyValue, schedules, metabolic, work pattern, People, Lights, Equipment, zone type | zone.SetAttribute, building.GetZoneFromIdfName, template tables | People density, LPD, equipment W/m2, zone use type, occupancy schedules. |
| Schedules | Before IDF generation hoặc before simulation IDF patch | DB schedule attributes/tables, Schedule:Compact, Schedule:File, schedule values as EMS sensors | SetAttribute schedule refs, Site/Building tables, eppy newidfobject, EMS Sensor for Schedule Value | Tạo lịch occupancy/lighting/HVAC, override schedule runtime bằng EMS actuator nếu actuator có sẵn. |
| Constructions / materials / glazing | Before IDF generation; before simulation IDF patch | Construction tables, material layers, glazing systems, frames, thickness, thermal bridging | ApiEnvironment.ApplicationComponents/ApplicationTemplates, Site.GetTable('Constructions'), eppy/EpNet Material/Construction objects | Đổi tường/mái/kính, U-value/SHGC, layer vật liệu, window type, frame. |
| Openings / facade / shading | Before IDF generation; EMS runtime for dynamic controls | Window/door/opening attributes, shading components, WindowShadingControl, Construction/MaterialProperty objects | SetAttribute, ResetDefaultOpenings, EMS Actuator for shading control status, eppy IDF patch | WWR, cửa, blinds, electrochromic/thermochromic logic, facade states. |
| Infiltration / ventilation / natural ventilation | Before IDF generation; EMS runtime for control | Infiltration rates, ventilation rates, natural ventilation opening controls, CO2/moisture variables | SetAttribute, IDF ZoneInfiltration/ZoneVentilation/AirflowNetwork objects, EMS sensors/actuators | ACH, outdoor air, natural ventilation based on temperature/CO2/humidity. |
| Setpoints / controls | Before IDF generation; on_design_variable_changed; EMS runtime | HeatingDesignSetPointTemperature, ActiveCoolingDesignSetPointTemperature, schedules, thermostats, setpoint managers, node setpoints | zone.SetAttribute, on_design_variable_changed, EMS Actuator: System Node Setpoint / Schedule Value / availability managers | Parametric setpoint, supply air temp reset, night cycle, rule-based controls. |
| HVAC simple / detailed | Before IDF generation; before simulation IDF patch; EMS runtime | Simple AHU/boiler/chiller components, detailed HVAC network/loops/components/nodes, EnergyPlus HVAC objects | Building.AddAhuHvacComponent, AddBoilerHvacComponent, AddChillerHvacComponent, ImportHvacSystem, WriteHVACSystemToIDF, eppy/EpNet, EMS | Đổi coil/fan/pump, thêm object chưa có GUI, thay Pump bằng headered pumps, chỉnh loop branch/node logic. |
| Lighting / daylight | Before IDF generation; before/after daylight hooks; EMS runtime | Lighting power, dimming, daylight sensors, daylight map/grid, reference points | zone.SetAttribute, Zone.GetDaylightSensorLocation, output attributes SSDaylightingMapOP/SSDaylightReferencePointsOP, EMS lighting actuators | LPD, daylight dimming, output daylight map, custom lighting control. |
| Simulation options / algorithms | Before IDF generation hoặc IDF patch | SimulationControl, Timestep, shadow options, convection algorithms, output frequencies, diagnostics | SetAttribute, eppy/EpNet Output:* and SimulationControl objects | Bật/tắt sizing, solver/report options, Output:Diagnostics, convection algorithms. |
| Output requests / reports | Before IDF generation for DB attributes; before simulation for IDF output objects | SS* output attributes, Output:Variable, Output:Meter, Output:SQLite, Output:Table:SummaryReports, Output:VariableDictionary | building.SetAttribute('SSSQLiteOP','1'), eppy/EpNet newidfobject, Output:EnergyManagementSystem | Bật SQL, bật/tắt summary/monthly/comfort/system outputs, tạo custom EMS outputs. |
| Runtime EMS state | Trong quá trình EnergyPlus simulation | EnergyManagementSystem:Sensor, Actuator, InternalVariable, GlobalVariable, TrendVariable, OutputVariable, ProgramCallingManager | Erl SET/IF/RUN, EMS calling points, EDD/RDD/MDD discovery | Đọc temp/CO2/schedule/node, ghi actuator, tính custom variable, log output. |
| Results / KPI / reports | After simulation hoặc after optimisation | eplusout.sql, eplusout.eso, eplusout.err, eplustbl.htm/csv, ParamResultsTmp, custom CSV/JSON/TXT | db_eplusout_reader Variable/get_results, eppy results.readhtml, site.GetTable('ParamResultsTmp'), table.AddRecord | EUI, energy by end-use, comfort hours, unmet hours, custom KPI, optimisation objectives. |
| CFD data | Before/after CFD | CFD boundary conditions, opening flow boundary, mesh/refinement regions, residuals/status | api_environment.CfdOperations, CFD* attributes, before_cfd_simulation, after_cfd_simulation | Set mesh/refinement, run validation, read residuals/status. |
| Cost and carbon | Before/after cost and carbon | Cost/carbon templates, component cost data, carbon factors, report tables | before_cost_and_carbon, after_cost_and_carbon, tables/templates | Tính cost/carbon variants, output lifecycle/capital/operational KPIs. |


## 3. Function catalog: các hàm thao tác chính và chức năng
| Hàm/property | Đối tượng | Chức năng |
| --- | --- | --- |
| api_environment | Python global | Root API object. Dùng để truy cập Site, EnergyPlusFolder, EnergyPlusInputIdfPath, ApplicationComponents, HvacOperations, CfdOperations. |
| active_building | Python global | Building hiện hành trước mỗi hook; có thể null. Trong optimisation/custom variable thường là clone parametric đang được chạy. |
| ApiEnvironment | C# property | Root API object tương đương api_environment trong Python. |
| ActiveBuilding | C# property | Building hiện hành trong C# hook. |
| SetAttribute(attributeName, value) | Site/Building/Zone/... | Ghi attribute DesignBuilder dạng string. Dùng trước IDF generation để thay dữ liệu model đi vào IDF. |
| GetAttribute(attributeName) | Site/Building/Zone/... | Đọc attribute dạng string. |
| GetAttributeAsInt / GetIntegerAttribute | Site/Building/Zone/... | Đọc attribute dạng integer; chỉ dùng khi biết chắc attribute là integer. |
| GetAttributeAsDouble | Site/Building/Zone/... | Đọc attribute dạng double; chỉ dùng khi biết chắc giá trị là số thực. |
| GetAttributeDataObject | Building/Zone/... | Lấy DataObject gắn với attribute để thao tác sâu hơn trên hard/inherited attribute. |
| IsAttributeTrue(attributeName) | Site/Building/Zone/... | Đọc boolean attribute. |
| AddAttribute(attributeName, value) | Site | Thêm attribute mới ở site level. Hữu ích cho metadata/cấu hình pipeline nếu được DB chấp nhận. |
| AddTable(tableName, fieldCount) | Site/Building/Zone | Tạo table rỗng với số cột chỉ định. |
| AddTableFromFile(tableName, filePath) | Site | Tạo và populate table từ file .DAT theo format DesignBuilder. |
| GetTable(tableName) | Site/Building/Zone | Lấy table để đọc/sửa records. Dùng cho results, components/templates, ParamResultsTmp. |
| RemoveTable / RemoveAllTables / ClearTable | Site/Building/Zone | Xóa table hoặc xóa nội dung table. |
| CopyTable / CopyTableToComponents / CopyTableToTemplates | Site | Copy site table, hoặc copy sang component/template database. |
| Table.AddRecord() | Table | Thêm dòng mới và trả về Record. |
| Table.RemoveRecordByIndex(index) | Table | Xóa record theo index. |
| Table.RemoveRecordByHandle(handle) | Table | Xóa record theo ID/handle ở field đầu. |
| Table.AddField(key, value) | Table | Thêm field/cột mới, set default cho mọi record. |
| Table.SaveToFile(dstPath) | Table | Lưu table ra text ASCII. |
| Table.GetUniqueId() | Table | Lấy ID/handle chưa dùng trong table. |
| Record[index] / Record[key] | Record | Đọc/ghi cell theo index hoặc field name. |
| Record.GetKeyFromIndex(index) | Record | Lấy tên field từ index. |
| Record.IncrementDataByValueAtIndex(data, index) | Record | Cộng giá trị số dạng string vào field theo index. |
| Site.CreateBuilding() | Site | Tạo building rỗng, gán default attribute, thêm vào site. |
| Site.RebuildModel() | Site | Rebuild geometry, zones và adjacencies từ primary geometry. |
| Site.ExportXMLFile / ImportXMLFile | Site | Xuất/nhập model XML DesignBuilder. |
| Site.ExportZonesToDxfFile / ExportSlabGeometryToDxfFile | Site | Xuất geometry zones/slabs sang DXF. |
| Building.GetZoneFromIdfName(idfName) | Building | Tìm Zone theo IDF name; hữu ích khi mapping data sample với IDF/SQL/EMS. |
| Building.GetZoneFromHandle(zoneHandle) | Building | Tìm Zone theo handle. |
| Building.CreateObjectIdfNames() | Building | Tạo IDF names duy nhất cho objects trước khi cần mapping IDF. |
| Building.UpdateGeometry() | Building | Regenerate inner surfaces/default openings sau thay construction/thickness. |
| Building.UpdateTileAttributes() | Building | Regenerate graphical components bị ảnh hưởng bởi attributes. |
| Building.UpdateLumping() | Building | Cập nhật liên kết zone đã merged/lumped. |
| Building.ResetDefaultOpenings() | Building | Xóa custom openings và reset default openings toàn building. |
| Building.WriteHVACSystemToIDF(filePath) | Building | Append detailed HVAC system IDF data vào file IDF. |
| Building.ImportHvacSystem(filePath) | Building | Import Sketch binary HVAC system file. |
| Building.AddAhuHvacComponent / AddBoilerHvacComponent / AddChillerHvacComponent | Building | Thêm simple HVAC component dạng attribute data. |
| Building.RemoveAhuHvacComponent / RemoveBoilerHvacComponent / RemoveChillerHvacComponent | Building | Xóa simple HVAC component theo index. |
| Building.ImportComponentBlocksFromXMLFile(filePath) | Building | Import component blocks từ DesignBuilder XML. |
| Zone.GetChildZones(parentBuilding) | Zone | Lấy child zones khi zone đã merge/lump. |
| Zone.GetDaylightSensorLocation(idx) | Zone | Lấy tọa độ sensor daylight 1/2. |
| Zone.UpdateGeometry / UpdateTileAttributes / ResetDefaultOpenings | Zone | Cập nhật geometry/tiles/openings ở zone level nếu API class hỗ trợ trong version. |
| Environment.GotoSite/GotoBuilding/GotoBuildingBlock/GotoZone/GotoSurface/GotoModelObject | Environment | Điều hướng đến object/level trong model hierarchy; GotoModelObject là lựa chọn tổng quát. |
| Environment.ImportProject(path, projectMode) | Environment | Import model từ .DSB khác vào model hiện tại hoặc bookmark. |
| Environment.DeleteSelectedObjects() | Environment | Xóa objects đang được chọn trên edit screen. |
| Environment.UndoOperation / RedoOperation | Environment | Undo/redo Sketch process; không áp cho mọi attribute changes UI. |
| Environment.ZoneCurrentBlock() | Environment | Re-zone current block khi automatic zoning tắt hoặc cần ép zoning. |
| Environment.SaveImageToFile(path) | Environment | Lưu edit screen ra bitmap. |
| Environment.EnergyPlusFolder | Environment property | Folder chứa eplusout.sql/eso/err và file simulation output hiện tại. |
| Environment.EnergyPlusInputIdfPath | Environment property | Path tới IN.IDF được DesignBuilder sinh ra cho run hiện tại. |
| Environment.EnergyPlusInputIddPath | Environment property | Path tới ENERGY+.IDD, dùng cho IDF parser eppy/EpNet. |
| Environment.DsbFilePath | Environment property | Path file .DSB hiện tại. |


## 4. DesignBuilder output attributes có thể bật/tắt bằng script

Cách dùng thông dụng: `building.SetAttribute("SSSQLiteOP", "1")` để bật và `"0"` để tắt. Một số attributes là enum hoặc phụ thuộc context nên cần kiểm tra tooltip/attribute value trong model thật trước khi batch lớn.



### Core output / identity / custom
| Attribute | Ý nghĩa / nhóm output |
| --- | --- |
| SSAllowCustomOutputs | Cho phép custom outputs trong simulation settings |
| SSEPObjectNameInOP | Ghi object name vào output |
| SSEPObjectAreaInOP | Ghi object area vào output |
| SSEPObjectIDCInOP | Ghi object ID/class vào output |
| IDFName | Tên object dùng trong IDF; cần cho mapping EnergyPlus/SQL/EMS |
| SSSQLiteOP | Bật/tắt EnergyPlus SQLite output |
| SSDXFOP | Bật/tắt DXF output |
| SSConstructionsOP | Bật/tắt construction output |
| SSRDDOP | Bật/tắt RDD/variable dictionary output |


### Main simulation result toggles
| Attribute | Ý nghĩa / nhóm output |
| --- | --- |
| SSSurfaceOP | Surface-related results |
| SSTemperatureOP | Temperature outputs |
| SSGainsOP | Heat/internal gains outputs |
| SSEnergyOP | Energy outputs |
| SSLatentOP | Latent outputs |
| SSFreshAirOP | Fresh air / outdoor air outputs |
| SSTemperatureDistributionOP | Temperature distribution outputs |
| SSSaveSurfaceOP | Save surface outputs |
| SSSaveOpeningOP | Save opening outputs |
| SSAirflowInOP | Airflow into zone/opening |
| SSAirflowOutOP | Airflow out of zone/opening |
| SSSolarTransOP | Solar transmission outputs |
| SSIntSurfaceTempOP | Inside surface temperature |
| SSExtSurfaceTempOP | Outside surface temperature |
| SSIntConvectionCoeffOP | Inside convection coefficient |
| SSExtConvectionCoeffOP | Outside convection coefficient |
| SSSurfaceGainOP | Surface gain output |
| SSSolarIncidentOP | Incident solar output |
| SSExtSunlitFractionOP | External sunlit fraction |


### Comfort outputs
| Attribute | Ý nghĩa / nhóm output |
| --- | --- |
| SSFangerComfortOP | Fanger comfort outputs |
| SSPierceComfortOP | Pierce comfort outputs |
| SSKSUComfortOP | KSU comfort outputs |
| SSAdaptiveASH55ComfortOP | Adaptive ASHRAE 55 comfort |
| SSAdaptiveCEN15251ComfortOP | Adaptive CEN 15251 comfort |
| SSCIBSETM52ComfortOP | CIBSE TM52 comfort |
| SSCIBSETM52SuggestedAcceptableRange | TM52 suggested acceptable range |
| SSCIBSETM59ComfortOP | CIBSE TM59 comfort |
| SSCIBSETM59MechVentOP | TM59 mechanical ventilation option |
| SSCIBSETM59VunerableOccOP | TM59 vulnerable occupants option |
| SSCIBSETM59CorridorOP | TM59 corridor option |
| SSCIBSETM59Vent | TM59 ventilation setting |
| SSSimpleASH55ComfortOP | Simple ASHRAE 55 comfort |


### Summary reports
| Attribute | Ý nghĩa / nhóm output |
| --- | --- |
| AllSummary | All summary reports |
| LEEDSummary | LEED summary |
| AnnualBuildingUtilityPerformanceSummary | Annual utility performance |
| DemandEndUseComponentsSummary | Demand/end-use components |
| SensibleHeatGainSummary | Sensible heat gain summary |
| InputVerificationandResultsSummary | Input verification/results summary |
| SourceEnergyEndUseComponentsSummary | Source energy/end-use |
| AdaptiveComfortSummary | Adaptive comfort summary |
| ZoneComponentLoadSummary | Zone component load summary |
| Standard621Summary | ASHRAE 62.1 summary |
| EnergyMeters | Energy meters summary |
| ClimaticDataSummary | Climatic data summary |
| EquipmentSummary | Equipment summary |
| EnvelopeSummary | Envelope summary |
| SurfaceShadowingSummary | Surface shadowing summary |
| ShadingSummary | Shading summary |
| LightingSummary | Lighting summary |
| HVACSizingSummary | HVAC sizing summary |
| SystemSummary | System summary |
| ComponentSizingSummary | Component sizing summary |
| OutdoorAirSummary | Outdoor air summary |
| ObjectCountSummary | Object count summary |
| ComponentCostEconomicsSummary | Component cost/economics summary |


### Monthly reports
| Attribute | Ý nghĩa / nhóm output |
| --- | --- |
| AllMonthly | All monthly reports |
| ZoneHeatingSummaryMonthly | Monthly zone heating summary |
| ZoneCoolingSummaryMonthly | Monthly zone cooling summary |
| ZoneElectricSummaryMonthly | Monthly zone electric summary |
| SpaceGainsMonthly | Monthly space gains |
| PeakSpaceGainsMonthly | Monthly peak space gains |
| SpaceGainComponentsAtCoolingPeakMonthly | Cooling peak gain components |
| EnergyConsumptionElectricityNaturalGasMonthly | Monthly electricity/natural gas consumption |
| EnergyConsumptionElectricityGeneratedPropaneMonthly | Monthly electricity generated/propane consumption |
| EnergyConsumptionDieselFuelOilMonthly | Monthly diesel/fuel oil consumption |
| EnergyConsumptionDistrictHeatingCoolingMonthly | Monthly district heating/cooling consumption |
| EnergyConsumptionCoalGasolineMonthly | Monthly coal/gasoline consumption |
| EndUseEnergyConsumptionElectricityMonthly | Monthly electricity end-use |
| EndUseEnergyConsumptionNaturalGasMonthly | Monthly natural gas end-use |
| EndUseEnergyConsumptionDieselMonthly | Monthly diesel end-use |
| EndUseEnergyConsumptionFuelOilMonthly | Monthly fuel oil end-use |
| EndUseEnergyConsumptionCoalMonthly | Monthly coal end-use |
| EndUseEnergyConsumptionPropaneMonthly | Monthly propane end-use |
| EndUseEnergyConsumptionGasolineMonthly | Monthly gasoline end-use |
| EndUseEnergyConsumptionOtherFuelsMonthly | Monthly other fuel end-use |
| PeakEnergyEndUseElectricityPart1Monthly | Monthly peak electricity end-use part 1 |
| PeakEnergyEndUseElectricityPart2Monthly | Monthly peak electricity end-use part 2 |
| ElectricComponentsOfPeakDemandMonthly | Monthly electric peak demand components |
| PeakEnergyEndUseNaturalGasMonthly | Monthly peak natural gas |
| PeakEnergyEndUseDieselMonthly | Monthly peak diesel |
| PeakEnergyEndUseFuelOilMonthly | Monthly peak fuel oil |
| PeakEnergyEndUseCoalMonthly | Monthly peak coal |
| PeakEnergyEndUsePropaneMonthly | Monthly peak propane |
| PeakEnergyEndUseGasolineMonthly | Monthly peak gasoline |
| PeakEnergyEndUseOtherFuelsMonthly | Monthly peak other fuels |
| SetpointsNotMetWithTemperaturesMonthly | Monthly setpoints not met with temperatures |
| ComfortReportSimple55Monthly | Monthly simple 55 comfort |
| UnglazedTranspiredSolarCollectorSummaryMonthly | Monthly transpired solar collector |
| OccupantComfortDataSummaryMonthly | Monthly occupant comfort data |
| ChillerReportMonthly | Monthly chiller report |
| TowerReportMonthly | Monthly tower report |
| BoilerReportMonthly | Monthly boiler report |
| DXReportMonthly | Monthly DX report |
| WindowReportMonthly | Monthly window report |
| WindowEnergyReportMonthly | Monthly window energy |
| WindowZoneSummaryMonthly | Monthly window-zone summary |
| WindowEnergyZoneSummaryMonthly | Monthly window-energy-zone summary |
| AverageOutdoorConditionsMonthly | Monthly average outdoor conditions |
| OutdoorConditionsMaximumDryBulbMonthly | Monthly max dry bulb |
| OutdoorConditionsMinimumDryBulbMonthly | Monthly min dry bulb |
| OutdoorConditionsMaximumWetBulbMonthly | Monthly max wet bulb |
| OutdoorConditionsMaximumDewPointMonthly | Monthly max dew point |
| OutdoorGroundConditionsMonthly | Monthly outdoor ground conditions |
| WindowACReportMonthly | Monthly window AC |
| WaterHeaterReportMonthly | Monthly water heater |
| GeneratorReportMonthly | Monthly generator |
| DaylightingReportMonthly | Monthly daylighting |
| CoilReportMonthly | Monthly coil |
| PlantLoopDemandReportMonthly | Monthly plant loop demand |
| FanReportMonthly | Monthly fan |
| PumpReportMonthly | Monthly pump |
| CondLoopDemandReportMonthly | Monthly condenser loop demand |
| ZoneTemperatureOscillationReportMonthly | Monthly zone temperature oscillation |
| AirLoopSystemEnergyAndWaterUseMonthly | Monthly air loop energy/water |
| AirLoopSystemComponentLoadsMonthly | Monthly air loop component loads |
| AirLoopSystemComponentEnergyUseMonthly | Monthly air loop component energy use |
| MechanicalVentilationLoadsMonthly | Monthly mechanical ventilation loads |


### Daylight / system output
| Attribute | Ý nghĩa / nhóm output |
| --- | --- |
| SSDaylightingMapOP | Daylighting map output |
| SSDaylightingMapOPGridPoints | Daylighting map grid points |
| SSDaylightReferencePointsOP | Daylight reference points |
| SSSurfaceNodeTemperatures | Surface node temperatures |
| SSSystemTemperatures | System temperatures |
| SSSystemMassFlowRates | System mass flow rates |
| SSSystemVolumeFlowRateStandard | System standard volume flow rate |
| SSSystemVolumeFlowRateCurrent | System current volume flow rate |
| SSSystemHumidityRatios | System humidity ratios |


## 5. EnergyPlus output objects có thể chèn/sửa bằng script
| IDF object | Chức năng |
| --- | --- |
| Output:SQLite | Bật SQL database. Trong DesignBuilder có thể bật bằng SSSQLiteOP hoặc chèn object IDF. |
| Output:Variable | Yêu cầu time-series output theo key, variable name, frequency: Timestep/Hourly/Daily/Monthly/RunPeriod. |
| Output:Meter | Yêu cầu meter output như Electricity:Facility, Gas:Facility, Cooling:DistrictCooling. |
| Output:Meter:Cumulative | Yêu cầu cumulative meter. |
| Output:Table:SummaryReports | Bật summary tabular reports. |
| OutputControl:Table:Style | Chọn style/format cho tabular reports, ví dụ HTML/CSV nếu hỗ trợ. |
| Output:VariableDictionary | Sinh eplusout.rdd/eplusout.mdd để biết output variables/meters có sẵn cho model hiện tại. |
| Output:Surfaces:List | Sinh surface list reports, line details, vertices. |
| Output:Surfaces:Drawing | Sinh drawing outputs cho surfaces. |
| Output:Constructions | Report construction details. |
| Output:Diagnostics | Bật diagnostics, hữu ích khi debug IDF/HVAC/EMS. |
| Output:EnergyManagementSystem | Sinh EDD, actuator/internal variable availability, debug trace EMS. |
| EnergyManagementSystem:OutputVariable | Tạo custom output variable từ EMS global/Erl variable; sau đó request bằng Output:Variable. |


## 6. EMS runtime data blocks
| EMS object/block | Chức năng |
| --- | --- |
| EnergyManagementSystem:Sensor | Đọc output variable hoặc meter của EnergyPlus vào Erl variable. Ví dụ Zone Mean Air Temperature, Schedule Value, System Node Temperature. |
| EnergyManagementSystem:Actuator | Ghi đè control variable của một component cụ thể. Danh sách actuators phụ thuộc model và tra trong eplusout.edd. |
| EnergyManagementSystem:InternalVariable | Đọc dữ liệu nội bộ/static của model như zone volume, sizing data, design data. |
| EnergyManagementSystem:GlobalVariable | Khai báo biến global để chia sẻ giữa programs/subroutines hoặc để output. |
| EnergyManagementSystem:TrendVariable | Lưu lịch sử biến theo số timestep để dùng trend functions như @TrendAverage. |
| EnergyManagementSystem:Program | Khối Erl code chính: SET, IF/ELSEIF/ELSE/ENDIF, RUN, RETURN. |
| EnergyManagementSystem:Subroutine | Khối Erl code dùng lại. |
| EnergyManagementSystem:ProgramCallingManager | Gắn program vào calling point runtime: BeginNewEnvironment, AfterPredictorBeforeHVACManagers, InsideHVACSystemIterationLoop, EndOfZoneTimestep..., EndOfSystemTimestep... |
| EnergyManagementSystem:OutputVariable | Expose Erl variable thành EnergyPlus output variable. |
| Output:EnergyManagementSystem | Điều khiển mức báo cáo EDD: availability dictionary và debug trace. |


## 7. EMS calling points thường gặp
| Calling point | Ứng dụng |
| --- | --- |
| BeginNewEnvironment | Khởi tạo biến cho mỗi design day/run period. |
| AfterNewEnvironmentWarmUpIsComplete | Sau warmup; reset counters/KPI không muốn tính warmup. |
| BeginZoneTimestepBeforeInitHeatBalance | Đầu zone timestep, trước heat balance init; hợp để set schedules/initial control. |
| BeginZoneTimestepAfterInitHeatBalance | Sau heat balance init. |
| BeginTimestepBeforePredictor | Trước predictor; thường dùng cho control setpoints. |
| AfterPredictorBeforeHVACManagers | Sau predictor, trước HVAC managers; phổ biến cho HVAC setpoint/control override. |
| AfterPredictorAfterHVACManagers | Sau HVAC managers. |
| InsideHVACSystemIterationLoop | Trong vòng lặp HVAC system; dùng cho actuator cần update trong iteration. |
| EndOfZoneTimestepBeforeZoneReporting | Cuối zone timestep trước zone reporting; tốt cho custom output zone-time-step. |
| EndOfZoneTimestepAfterZoneReporting | Cuối zone timestep sau zone reporting. |
| EndOfSystemTimestepBeforeHVACReporting | Cuối system timestep trước HVAC reporting; dùng custom HVAC/system output. |
| EndOfSystemTimestepAfterHVACReporting | Cuối system timestep sau HVAC reporting. |
| EndOfZoneSizing | Sau zone sizing phase; dùng sizing-related EMS logic. |
| EndOfSystemSizing | Sau system sizing phase; dùng system sizing-related EMS logic. |


## 8. Code snippets tham chiếu



### Python - bật SQLite và output reports trước IDF generation
```python
# DesignBuilder Python-Script
# Hook: before_energy_idf_generation
# Mục tiêu: bảo đảm EnergyPlus sinh eplusout.sql và một số reports.

def before_energy_idf_generation():
    site = api_environment.Site
    for building in site.Buildings:
        building.SetAttribute("SSSQLiteOP", "1")   # bật SQL output
        building.SetAttribute("SSRDDOP", "1")      # bật RDD dictionary nếu cần discovery
        building.SetAttribute("EnergyMeters", "1") # bật summary meter report nếu attribute hợp lệ
```



### Python - custom script design variable áp setpoint
```python
# Hook: on_design_variable_changed(id, value)
# Ý tưởng: map id/name biến tới attribute zone.

def on_design_variable_changed(id, value):
    if active_building is None:
        return
    for block in active_building.BuildingBlocks:
        for zone in block.Zones:
            if id == 10000:  # ví dụ Heating SP
                zone.SetAttribute("HeatingDesignSetPointTemperature", str(value))
            elif id == 10001:  # ví dụ Cooling SP
                zone.SetAttribute("ActiveCoolingDesignSetPointTemperature", str(value))
```



### Python - sửa IDF trước EnergyPlus simulation
```python
# Hook: before_energy_simulation
# Dùng khi IDF đã được DesignBuilder sinh ra.
# Pseudocode eppy; kiểm tra IDD path/version trước khi dùng.

def before_energy_simulation():
    from eppy.modeleditor import IDF
    IDF.setiddname(api_environment.EnergyPlusInputIddPath)
    idf = IDF(api_environment.EnergyPlusInputIdfPath)

    # Thêm Output:Variable nếu chưa có
    idf.newidfobject(
        "OUTPUT:VARIABLE",
        Key_Value="*",
        Variable_Name="Zone Mean Air Temperature",
        Reporting_Frequency="Hourly"
    )
    idf.newidfobject("OUTPUT:SQLITE", Option_Type="SimpleAndTabular")
    idf.save()
```



### Python - đọc SQL sau simulation và ghi KPI
```python
# Hook: after_energy_simulation
from db_eplusout_reader import Variable, get_results
from db_eplusout_reader.constants import RP

def after_energy_simulation():
    variables = [
        Variable(RP, "", "DistrictCooling:Facility", "J"),
        Variable(RP, "", "DistrictHeating:Facility", "J"),
        Variable(RP, "", "InteriorLights:Electricity", "J"),
        Variable(RP, "", "InteriorEquipment:Electricity", "J"),
    ]
    sql_path = api_environment.EnergyPlusFolder + r"eplusout.sql"
    results = get_results(sql_path, variables=variables, alike=True)
    kwh = [arr[0] / 3600000.0 for arr in results.arrays]
    with open(api_environment.EnergyPlusFolder + r"script_kpi_summary.csv", "w") as f:
        f.write("cooling_kwh,heating_kwh,lighting_kwh,equipment_kwh,total_kwh\n")
        f.write(",".join([str(x) for x in kwh]) + "," + str(sum(kwh)) + "\n")
```



### C# - khung sửa IDF bằng EpNet trước simulation
```csharp
// Hook: BeforeEnergySimulation
// Ý tưởng dựa trên official db-scripts examples.
using DB.Extensibility.Contracts;

public class MyIdfPatchScript : ScriptBase, IScript
{
    public override void BeforeEnergySimulation()
    {
        string idfPath = ApiEnvironment.EnergyPlusInputIdfPath;
        string iddPath = ApiEnvironment.EnergyPlusInputIddPath;
        // EpNet/IdfReader pseudocode:
        // var reader = new IdfReader(idfPath, iddPath);
        // reader.Load("Output:Variable,*,Zone Mean Air Temperature,Hourly;");
        // reader.Save();
    }
}
```



### EMS - sensor/actuator/output skeleton
```idf
EnergyManagementSystem:Sensor,
  ZnTemp,                         !- Name
  ZONE_1,                         !- Output:Variable or Output:Meter Index Key Name
  Zone Mean Air Temperature;      !- Output:Variable or Output:Meter Name

EnergyManagementSystem:Actuator,
  WinOpenCtrl,                    !- Name
  ZONE_1_WINDOW_1,                !- Component Name
  AirFlow Network Window/Door Opening, !- Component Type (example; verify in EDD)
  Venting Opening Factor;         !- Control Type (example; verify in EDD)

EnergyManagementSystem:GlobalVariable,
  MyOverheatFlag;

EnergyManagementSystem:Program,
  NaturalVentControl,
  IF ZnTemp > 28,
    SET WinOpenCtrl = 1.0,
    SET MyOverheatFlag = 1,
  ELSE,
    SET WinOpenCtrl = 0.0,
    SET MyOverheatFlag = 0,
  ENDIF;

EnergyManagementSystem:ProgramCallingManager,
  NaturalVentControlManager,
  BeginTimestepBeforePredictor,
  NaturalVentControl;

EnergyManagementSystem:OutputVariable,
  EMS Overheat Flag,
  MyOverheatFlag,
  Averaged,
  ZoneTimeStep;

Output:Variable,
  *,
  EMS Overheat Flag,
  Hourly;
```



## 9. Quy trình discovery bắt buộc cho từng model

### 9.1 Discovery DesignBuilder attributes
1. Bật `Tools > Program options > Interface > Interface Style > Show attribute names in tooltips`.
2. Hover vào field trong Model Data để lấy attribute key.
3. Xác nhận object level: Site, Building, Block, Zone, Surface hay Opening.
4. Kiểm tra inheritance: nếu muốn ghi đè tại zone, dùng hard attribute ở zone; nếu muốn áp toàn building, set ở building hoặc site.
5. Chạy một simulation nhỏ và kiểm tra generated IDF để xác nhận attribute đã đi vào IDF.

### 9.2 Discovery EnergyPlus outputs
1. Bật `SSRDDOP` hoặc chèn `Output:VariableDictionary, IDF, Name;`.
2. Chạy một run ngắn.
3. Đọc `eplusout.rdd` và `eplusout.mdd` để biết Output:Variable / Output:Meter khả dụng.
4. Thêm `Output:Variable` / `Output:Meter` chính xác vào IDF patch hoặc DesignBuilder custom output.
5. Bật `SSSQLiteOP` hoặc `Output:SQLite` để SQL hóa kết quả.

### 9.3 Discovery EMS actuators/internal variables
1. Tạo EMS program tối thiểu và chèn `Output:EnergyManagementSystem, Verbose, Verbose, ErrorsOnly;`.
2. Chạy mô phỏng ngắn để tạo `eplusout.edd`.
3. Từ `.edd`, lấy chính xác `Component Name`, `Component Type`, `Control Type` cho `EnergyManagementSystem:Actuator`.
4. Chỉ actuator có trong `.edd` mới có thể điều khiển; không thể tự tạo actuator mới nếu EnergyPlus engine không expose.

### 9.4 Kiểm tra sau mỗi patch
- Đọc `eplusout.err`: Fatal/Severe phải được xử lý trước khi tin kết quả.
- Kiểm tra `eplusout.sql` có `ReportDataDictionary`/`ReportData` cho output đã request.
- So sánh với baseline không script để phát hiện sai logic hoặc sai đơn vị.
- Ghi manifest cho mỗi case: script version, DB version, E+ version, weather, variables, IDF patch, outputs.



## 10. Nguồn tham chiếu
| Nguồn | URL | Nội dung sử dụng |
| --- | --- | --- |
| DesignBuilder - Scripting | https://designbuilder.co.uk/scripting | Ba toolset: EMS Runtime Scripting, Python, C#; ứng dụng cho runtime control, pre/post processing, custom outputs. |
| DesignBuilder Extensibility Tools and API User Guide v2025.1 | https://designbuilder.co.uk/downloads/help/DesignBuilder_Extensibility_User_Guide_v2025.1.pdf | Hook points, API root, object attributes, Python 3.4/IronPython, tables, model hierarchy, attribute appendix. |
| DesignBuilder API Reference v2025.1 - Class List | https://designbuilder.co.uk/helpv2025.1/api_ref/annotated.html | Classes: Site, Building, Zone, Surface, Opening, HvacNetwork, Table, Record, Environment, DataObject. |
| DesignBuilder API Reference - Environment | https://designbuilder.co.uk/helpv2025.1/api_ref/class_d_b_1_1_api_1_1_environment.html | API root, paths, navigation, operation groups, current indices, Site. |
| DesignBuilder API Reference - Site | https://designbuilder.co.uk/helpv2025.1/api_ref/class_d_b_1_1_api_1_1_site.html | Model hierarchy, inherited attributes, table operations, import/export XML/DXF, CreateBuilding, RebuildModel. |
| DesignBuilder API Reference - Building | https://designbuilder.co.uk/helpv2025.1/api_ref/class_d_b_1_1_api_1_1_building.html | Building operations, zone lookup, HVAC component methods, geometry updates, IDF names. |
| DesignBuilder API Reference - Zone | https://designbuilder.co.uk/helpv2025.1/api_ref/class_d_b_1_1_api_1_1_zone.html | Zone attributes, tables, child zones, daylight sensor location, geometry-related helpers. |
| DesignBuilder API Reference - Table | https://designbuilder.co.uk/helpv2025.1/api_ref/class_d_b_1_1_api_1_1_table.html | Table records/fields, SaveToFile, AddRecord, RemoveRecord. |
| DesignBuilder API Reference - Record | https://designbuilder.co.uk/helpv2025.1/api_ref/class_d_b_1_1_api_1_1_record.html | Record indexers, fields, IncrementDataByValueAtIndex. |
| DesignBuilder Python Scripting | https://designbuilder.co.uk/helpv7.0/Content/PythonScripting.htm | Python scripting access to API, attributes, data tables, results, before/after E+ hooks. |
| DesignBuilder Python Scripting Libraries | https://designbuilder.co.uk/helpv7.0/Content/PythonScriptingLibraries.htm | db_eplusout_reader and eppy libraries. |
| DesignBuilder Python Scripting Example 1 | https://designbuilder.co.uk/helpv7.0/Content/PythonScriptingExample1.htm | Enable SQLite output using SSSQLiteOP before IDF generation; read eplusout.sql after simulation. |
| DesignBuilder Custom Script Variable Example | https://designbuilder.co.uk/helpv7.0/Content/CustomScriptVariableExample.htm | on_design_variable_changed changes heating/cooling setpoints on active_building. |
| DesignBuilderSoftware/db-scripts | https://github.com/DesignBuilderSoftware/db-scripts | Official scripts/plugins repository; C#/EMS examples and IDF manipulation. |
| DesignBuilderSoftware/db-eplusout-reader | https://github.com/DesignBuilderSoftware/db-eplusout-reader | Read .sql/.eso, filter variables, export CSV, frequencies TS/H/D/M/A/RP. |
| EnergyPlus EMS Application Guide | https://energyplus.readthedocs.io/en/stable/ems-application-guide/ems-application-guide.html | EMS supervisory control, Erl syntax, sensors, actuators, calling points, EDD debugging. |
| EnergyPlus Input Output Reference - Input for Output | https://bigladdersoftware.com/epx/docs/9-2/input-output-reference/input-for-output.html | Output:VariableDictionary, Output:Variable, Output:Meter, Output:SQLite, output discovery. |
| EnergyPlus Output Details - eplusout.sql | https://bigladdersoftware.com/epx/docs/8-3/output-details-and-examples/eplusout.sql.html | SQL output database tables and standard output relationships. |