# DesignBuilder Discovery Analysis

Generated from the current DesignBuilder discovery reports for `SAMPLE_1BR_S0`.

## Attribute Findings

Confirmed zone attributes with usable values:

| Data field | Confirmed DesignBuilder attribute | Current DB value pattern | Use in hook |
| --- | --- | --- | --- |
| `people_per_m2` | `OccupancyValue` | `0.111000000` | Safe to apply. |
| `equipment_w_m2` | `EquipmentValue` | `11.77` | Safe to apply. |
| `infiltration_ach` | `InfiltrationValue` | `.7` | Safe to apply. |
| `heating_setpoint_c` | `HeatingDesignSetPointTemperature` | `22` | Safe to apply when target value is not blank. |
| `cooling_setpoint_c` | `ActiveCoolingDesignSetPointTemperature` | `24` | Safe to apply when target value is not blank. |

Lighting is not confirmed yet. All tested lighting candidates returned `UNKNOWN`, so they should not be used for `SetAttribute` in the apply hook.

## Schedule/Profile Findings

Confirmed readable site tables:

| Table | Dump file | Meaning |
| --- | --- | --- |
| `Schedules` | `db_schedule_table_dumps/Site__Schedules.txt` | Main schedule records. Header includes `Id`, `Name`, monthly day columns, `CompactData`, `ScheduleType`, `ScheduleDataType`, `ScheduleEndUse`, design day fields, lock/system flags. |
| `Profiles` | `db_schedule_table_dumps/Site__Profiles.txt` | Daily profile records. Header includes `Id`, `Name`, `CategoryId`, `IntervalsPerHour`, `DefinitionType`, `SingleValue`, `OnDaytime`, `Data`, source/lock flags. |

The current sample schedules such as `res_weekday_sample_occupancy` do not already exist in DesignBuilder. To create them safely, the hook needs a confirmed table-write method and exact record format for `Schedules` and/or `Profiles`.

## Current Decision

- Update the apply hook for confirmed attributes only: people, equipment, infiltration, heating setpoint, cooling setpoint.
- Keep lighting and schedule profile creation out of the apply hook until the next discovery run confirms the relevant table/template path.
- Extend discovery to dump additional candidate tables related to Activity, Lighting, Gains, Equipment, Infiltration, HVAC, Schedules, and Profiles.
