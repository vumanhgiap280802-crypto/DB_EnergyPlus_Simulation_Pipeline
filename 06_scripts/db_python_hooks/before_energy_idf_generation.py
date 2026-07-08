from __future__ import print_function

import argparse
import csv
import datetime
import json
import os
import sys
import traceback


DEFAULT_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace"
HOOK_NAME = "before_energy_idf_generation"

LOG_FIELDS = [
    "timestamp",
    "hook",
    "category",
    "target",
    "action",
    "status",
    "value",
    "unit",
    "message",
]

KNOWN_SETPOINT_ATTRIBUTES = {
    "heating_setpoint_c": "HeatingDesignSetPointTemperature",
    "cooling_setpoint_c": "ActiveCoolingDesignSetPointTemperature",
}

KNOWN_LOAD_ATTRIBUTES = {
    "people_per_m2": "OccupancyValue",
    "equipment_w_m2": "EquipmentValue",
    "infiltration_ach": "InfiltrationValue",
    "fresh_air_l_s_person": "MinFreshAir",
}

DEFERRED_STATUS = "DEFERRED_TO_BEFORE_ENERGY_SIMULATION"
APPLIED_TO_DB_TABLE_STATUS = "APPLIED_TO_DESIGNBUILDER_TABLE"

PROFILE_SCHEDULE_FIELDS = [
    "occupancy_fraction",
    "lighting_fraction",
    "equipment_fraction",
    "cooling_available_fraction",
    "dhw_fraction",
]

ALWAYS_OFF_SCHEDULE_NAME = "DBWS_Always_Off"
DIRECT_ZONE_SCHEDULE_SOURCE_FIELDS = {"cooling_available_fraction"}
FRESH_AIR_SCHEDULE_ATTRIBUTE = "MechanicalVentilationSchedule"
COOLING_AVAILABILITY_SCHEDULE_ATTRIBUTE = "ChillerSchedule"
HEATING_AVAILABILITY_SCHEDULE_ATTRIBUTE = "BoilerSchedule"

SCHEDULE_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SCHEDULE_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

LIGHTING_POWER_ATTRIBUTE = "FluorescentLightingValue"
LIGHTING_NORMALISED_POWER_ATTRIBUTE = "FluorescentLightingWattsPerM2Per100Lux"
LIGHTING_TARGET_ILLUMINANCE_ATTRIBUTE = "TargetIlluminance1"


def now_text():
    return datetime.datetime.now().isoformat().split(".")[0]


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def truthy(value):
    return clean(value).lower() in ("1", "true", "yes", "y")


def safe_rel(path, root):
    try:
        return os.path.relpath(path, root).replace("\\", "/")
    except Exception:
        return path


def candidate_workspace_roots():
    roots = []
    env_root = os.environ.get("DB_WORKSPACE_ROOT")
    if env_root:
        roots.append(env_root)

    if "__file__" in globals():
        hook_dir = os.path.dirname(os.path.abspath(__file__))
        roots.append(os.path.abspath(os.path.join(hook_dir, "..", "..")))

    cwd = os.getcwd()
    roots.append(cwd)
    roots.append(os.path.join(cwd, "DB_Generic_Simulation_Workspace"))
    roots.append(DEFAULT_WORKSPACE_ROOT)
    return roots


def find_workspace_root(explicit_root=None):
    roots = [explicit_root] if explicit_root else []
    roots.extend(candidate_workspace_roots())
    seen = set()
    for root in roots:
        if not root:
            continue
        root = os.path.abspath(root)
        if root in seen:
            continue
        seen.add(root)
        if os.path.isfile(os.path.join(root, "active_run.json")):
            return root
    raise RuntimeError("Cannot find workspace root. Set DB_WORKSPACE_ROOT or update DEFAULT_WORKSPACE_ROOT.")


def read_json(path):
    with open(path, "r") as handle:
        text = handle.read()
    if text.startswith("\xef\xbb\xbf") or text.startswith("\ufeff"):
        text = text[1:] if text.startswith("\ufeff") else text[3:]
    return json.loads(text)


def write_json(path, payload):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=True)
        handle.write("\n")


def read_csv_rows(path):
    with open(path, "r") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames:
            reader.fieldnames = [clean(name).lstrip("\ufeff").lstrip("\xef\xbb\xbf") for name in reader.fieldnames]
        return list(reader)


def read_optional_csv_rows(path):
    if not path or not os.path.isfile(path):
        return []
    return read_csv_rows(path)


def write_csv(path, rows):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def log_row(category, target, action, status, value="", unit="", message=""):
    return {
        "timestamp": now_text(),
        "hook": HOOK_NAME,
        "category": clean(category),
        "target": clean(target),
        "action": clean(action),
        "status": clean(status),
        "value": clean(value),
        "unit": clean(unit),
        "message": clean(message),
    }


def load_apply_package(workspace_root):
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    generated_path = os.path.join(workspace_root, "07_runs", batch_id, run_id, "generated")
    plan_path = os.path.join(generated_path, "db_apply_plan.json")
    plan = read_json(plan_path)
    if clean(plan.get("plan_status")) not in ("PASS", "WARN"):
        raise RuntimeError("db_apply_plan.json must be PASS or WARN before this hook runs.")

    zone_loads = read_csv_rows(os.path.join(workspace_root, plan["outputs"]["zone_loads"]))
    schedules = read_csv_rows(os.path.join(workspace_root, plan["outputs"]["schedules"]))
    schedule_profile = read_csv_rows(os.path.join(workspace_root, plan["sources"]["schedule_profile"]))
    template_links_rel = plan.get("outputs", {}).get("template_links", "")
    template_links = read_optional_csv_rows(os.path.join(workspace_root, template_links_rel)) if template_links_rel else []
    return active_run, generated_path, plan, zone_loads, schedules, schedule_profile, template_links


def get_designbuilder_api():
    api_env = globals().get("api_environment")
    active_bldg = globals().get("active_building")
    return api_env, active_bldg


def to_list(iterable):
    if iterable is None:
        return []
    try:
        return list(iterable)
    except Exception:
        items = []
        try:
            for item in iterable:
                items.append(item)
        except Exception:
            return []
        return items


def get_buildings(api_env, active_bldg):
    buildings = []
    if active_bldg is not None:
        buildings.append(active_bldg)
    if api_env is not None:
        site = getattr(api_env, "Site", None)
        if site is not None:
            for building in to_list(getattr(site, "Buildings", None)):
                if building is not None and building not in buildings:
                    buildings.append(building)
            for method_name in ("getBuildingIterator", "GetBuildingIterator"):
                method = getattr(site, method_name, None)
                if method is None:
                    continue
                try:
                    for building in to_list(method()):
                        if building is not None and building not in buildings:
                            buildings.append(building)
                except Exception:
                    pass
    return buildings


def call_set_attribute(target, attribute_name, value):
    if target is None:
        return False, "target object is missing"
    setter = getattr(target, "SetAttribute", None)
    if setter is None:
        setter = getattr(target, "setAttribute", None)
    if setter is None:
        return False, "target object has no SetAttribute"
    try:
        result = setter(attribute_name, str(value))
        if result is False:
            return False, "set {0} returned False".format(attribute_name)
        return True, "set {0}={1}".format(attribute_name, value)
    except Exception as exc:
        return False, str(exc)


def call_get_attribute(target, attribute_name):
    if target is None:
        return False, "", "target object is missing"
    getter = getattr(target, "GetAttribute", None)
    if getter is None:
        getter = getattr(target, "getAttribute", None)
    if getter is None:
        return False, "", "target object has no GetAttribute"
    try:
        value = getter(attribute_name)
        return True, clean(value), "read {0}={1}".format(attribute_name, clean(value))
    except Exception as exc:
        return False, "", str(exc)


def values_match(expected, actual):
    expected = clean(expected)
    actual = clean(actual)
    if expected == actual:
        return True
    try:
        return abs(float(expected) - float(actual)) <= 0.000001
    except Exception:
        return expected.lower() == actual.lower()


def verify_attribute(target, category, target_name, attribute_name, expected_value, unit, logs, fail_on_mismatch=True):
    ok, actual_value, message = call_get_attribute(target, attribute_name)
    action = "VerifyAttribute:{0}".format(attribute_name)
    if not ok:
        logs.append(
            log_row(
                category,
                target_name,
                action,
                "VERIFY_UNAVAILABLE",
                expected_value,
                unit,
                message,
            )
        )
        return False

    if not clean(actual_value):
        status = "VERIFY_FAIL" if fail_on_mismatch else "WARN"
        message = "Expected {0}, but DesignBuilder returned an empty value.".format(clean(expected_value))
    elif values_match(expected_value, actual_value):
        status = "VERIFIED"
        message = "Expected {0}; read back {1}.".format(clean(expected_value), actual_value)
    else:
        status = "VERIFY_FAIL" if fail_on_mismatch else "WARN"
        message = "Expected {0}; read back {1}.".format(clean(expected_value), actual_value)

    logs.append(log_row(category, target_name, action, status, expected_value, unit, message))
    return status == "VERIFIED"


def read_float_attribute(target, attribute_name):
    ok, value, message = call_get_attribute(target, attribute_name)
    if not ok or not clean(value):
        return None, message
    try:
        return float(clean(value)), message
    except Exception:
        return None, "read {0}={1}, but it is not numeric".format(attribute_name, clean(value))


def values_match_any(expected_values, actual_value):
    for expected_value in expected_values:
        if clean(expected_value) and values_match(expected_value, actual_value):
            return True
    return False


def verify_schedule_reference(target, category, target_name, attribute_name, expected_id, expected_name, unit, logs):
    ok, actual_value, message = call_get_attribute(target, attribute_name)
    action = "VerifyAttribute:{0}".format(attribute_name)
    expected_values = [clean(expected_id), clean(expected_name)]
    expected_text = "/".join([value for value in expected_values if value])
    if not ok:
        logs.append(log_row(category, target_name, action, "VERIFY_UNAVAILABLE", expected_text, unit, message))
        return False

    if not clean(actual_value):
        status = "WARN"
        message = "Expected schedule {0}, but DesignBuilder returned an empty value.".format(expected_text)
    elif values_match_any(expected_values, actual_value):
        status = "VERIFIED"
        message = "Expected schedule {0}; read back {1}.".format(expected_text, actual_value)
    else:
        status = "WARN"
        message = "Expected schedule {0}; read back {1}.".format(expected_text, actual_value)

    logs.append(log_row(category, target_name, action, status, expected_text, unit, message))
    return status == "VERIFIED"


def set_zone_schedule_link(zone, target_name, attribute_name, schedule_id, schedule_name, unit, logs):
    candidates = []
    for candidate in (schedule_id, schedule_name):
        candidate = clean(candidate)
        if candidate and candidate not in candidates:
            candidates.append(candidate)

    if not candidates:
        logs.append(log_row("zone_schedule_link", target_name, "SetAttribute:{0}".format(attribute_name), "WARN", "", unit, "No schedule id or name is available."))
        return False

    for candidate in candidates:
        ok, message = call_set_attribute(zone, attribute_name, candidate)
        logs.append(
            log_row(
                "zone_schedule_link",
                target_name,
                "SetAttribute:{0}".format(attribute_name),
                "APPLIED" if ok else "WARN",
                candidate,
                unit,
                message,
            )
        )
        if ok and verify_schedule_reference(zone, "zone_schedule_link", target_name, attribute_name, schedule_id, schedule_name, unit, logs):
            return True
    return False


def get_site(api_env):
    if api_env is None:
        return None
    return getattr(api_env, "Site", None)


def get_table(owner, table_name):
    if owner is None:
        return None, "DesignBuilder table owner is missing."
    getter = getattr(owner, "GetTable", None)
    if getter is None:
        return None, "DesignBuilder object has no GetTable method."
    try:
        table = getter(table_name)
        if table is None:
            return None, "GetTable returned empty for {0}.".format(table_name)
        return table, "Table {0} loaded.".format(table_name)
    except Exception as exc:
        return None, str(exc)


def table_records(table):
    for attr_name in ("Records", "records", "Rows", "rows"):
        try:
            records = to_list(getattr(table, attr_name, None))
            if records:
                return records
        except Exception:
            pass

    getter = getattr(table, "GetRecordByIndex", None) or getattr(table, "GetRecord", None)
    if getter is None:
        return []

    count = None
    for attr_name in ("RecordCount", "Count", "count"):
        try:
            count = int(getattr(table, attr_name))
            break
        except Exception:
            pass

    records = []
    if count is None:
        return records

    for index in range(count):
        try:
            record = getter(index)
            if record is not None:
                records.append(record)
        except Exception:
            pass
    return records


def record_get(record, key):
    try:
        return clean(record[key])
    except Exception:
        return ""


def record_set(record, key, value):
    try:
        record[key] = clean(value)
        return True, ""
    except Exception as exc:
        return False, str(exc)


def find_record_by_name(table, name):
    target = clean(name).lower()
    for record in table_records(table):
        if record_get(record, "Name").lower() == target:
            return record
    return None


def next_table_id(table):
    getter = getattr(table, "GetUniqueId", None)
    if getter is not None:
        try:
            return clean(getter())
        except Exception:
            pass

    largest = 0
    for record in table_records(table):
        try:
            largest = max(largest, int(float(record_get(record, "Id"))))
        except Exception:
            pass
    return str(largest + 1)


def add_or_get_record(table, name):
    record = find_record_by_name(table, name)
    if record is not None:
        return record, "update"

    add_record = getattr(table, "AddRecord", None)
    if add_record is None:
        return None, "AddRecord is not available."
    try:
        record = add_record()
    except Exception as exc:
        return None, str(exc)
    if record is None:
        return None, "AddRecord returned empty."
    return record, "create"


def set_record_values(record, values):
    failures = []
    for key, value in values:
        ok, message = record_set(record, key, value)
        if not ok:
            failures.append("{0}: {1}".format(key, message))
    return failures


def profile_values(schedule_profile, schedule_id, source_field):
    values_by_hour = {}
    for row in schedule_profile:
        if clean(row.get("schedule_id")) != clean(schedule_id):
            continue
        if clean(row.get("day_type")).lower() not in ("weekday", "all", "alldays", "all_days"):
            continue
        try:
            hour = int(float(clean(row.get("hour"))))
        except Exception:
            continue
        if 0 <= hour <= 23:
            values_by_hour[hour] = clean(row.get(source_field))
    if len(values_by_hour) != 24:
        return []
    return [values_by_hour[hour] for hour in range(24)]


def profile_values_by_day(schedule_profile, schedule_id, source_field):
    values = {}
    for row in schedule_profile:
        if clean(row.get("schedule_id")) != clean(schedule_id):
            continue
        day_type = clean(row.get("day_type")).lower()
        if day_type in ("all", "alldays", "all_days"):
            day_type = "all"
        try:
            hour = int(float(clean(row.get("hour"))))
        except Exception:
            continue
        if 0 <= hour <= 23:
            values.setdefault(day_type, {})[hour] = clean(row.get(source_field))

    if "all" in values and len(values["all"]) == 24:
        all_values = [values["all"][hour] for hour in range(24)]
        return {
            "weekday": all_values,
            "weekend": all_values,
            "holiday": all_values,
        }

    result = {}
    for day_type in ("weekday", "weekend", "holiday"):
        hourly = values.get(day_type, {})
        if len(hourly) == 24:
            result[day_type] = [hourly[hour] for hour in range(24)]
    if "weekday" in result:
        result.setdefault("weekend", result["weekday"])
        result.setdefault("holiday", result.get("weekend", result["weekday"]))
    return result if all(day in result for day in ("weekday", "weekend", "holiday")) else {}


def format_number(value):
    value = clean(value)
    if not value:
        return "0"
    try:
        return ("{0:.8f}".format(float(value))).rstrip("0").rstrip(".")
    except Exception:
        return value


def numeric_is_zero(value):
    value = clean(value)
    if not value:
        return False
    try:
        return abs(float(value)) < 0.0000001
    except Exception:
        return False


def format_percent(value):
    try:
        return format_number(float(clean(value)) * 100.0)
    except Exception:
        return clean(value)


def db_profile_data(values):
    return ",".join(format_percent(value) for value in values)


def db_schedule_compact_data(schedule_name, values):
    parts = [
        "Schedule:Compact,",
        clean(schedule_name) + ",",
        "Fraction,",
        "Through: 12/31,",
        "For: AllDays,",
    ]
    for index, value in enumerate(values):
        hour = index + 1
        delimiter = ";" if hour == 24 else ","
        parts.append("Until: {0:02d}:00, {1}{2}".format(hour, format_number(value), delimiter))
    return "|^".join(parts) + "|^"


def schedule_compact_until_lines(values, final_delimiter=","):
    parts = []
    for index, value in enumerate(values):
        hour = index + 1
        delimiter = final_delimiter if hour == 24 else ","
        parts.append("Until: {0:02d}:00, {1}{2}".format(hour, format_number(value), delimiter))
    return parts


def db_schedule_compact_data_by_day(schedule_name, values_by_day):
    parts = [
        "Schedule:Compact,",
        clean(schedule_name) + ",",
        "Fraction,",
        "Through: 12/31,",
        "For: Weekdays SummerDesignDay,",
    ]
    parts.extend(schedule_compact_until_lines(values_by_day["weekday"], ","))
    parts.append("For: Weekends,")
    parts.extend(schedule_compact_until_lines(values_by_day["weekend"], ","))
    parts.append("For: Holidays,")
    parts.extend(schedule_compact_until_lines(values_by_day["holiday"], ","))
    parts.append("For: WinterDesignDay AllOtherDays,")
    parts.append("Until: 24:00, 0;")
    return "|^".join(parts) + "|^"


def schedule_day_fields():
    fields = []
    for month in SCHEDULE_MONTHS:
        for day in SCHEDULE_DAYS:
            fields.append(month + day)
    return fields


def write_fraction_schedule_record(profiles_table, schedules_table, target_schedule_name, values, source_text, unit, logs, compact_data=None):
    profile_name = "DBWS_{0}_profile".format(target_schedule_name)
    profile_record, profile_mode = add_or_get_record(profiles_table, profile_name)
    if profile_record is None:
        logs.append(log_row("profile_db_table", profile_name, "AddRecord", "NEEDS_DB_TABLE_WRITE", "", "", profile_mode))
        return ""

    profile_id = record_get(profile_record, "Id") or next_table_id(profiles_table)
    profile_failures = set_record_values(
        profile_record,
        [
            ("Id", profile_id),
            ("Name", profile_name),
            ("CategoryId", "1"),
            ("IntervalsPerHour", "1"),
            ("DefinitionType", "3-Custom"),
            ("SingleValue", format_percent(max(float(clean(value) or 0) for value in values))),
            ("OnDaytime", "0,8,18"),
            ("Data", db_profile_data(values)),
            ("Source", "DBWS"),
            ("Locked", "0"),
            ("Scratch", "0"),
        ],
    )
    if profile_failures:
        logs.append(
            log_row(
                "profile_db_table",
                profile_name,
                "write_profile_record",
                "NEEDS_DB_TABLE_WRITE",
                "",
                unit,
                "; ".join(profile_failures[:5]),
            )
        )
        return ""

    logs.append(
        log_row(
            "profile_db_table",
            profile_name,
            "{0}_profile_record".format(profile_mode),
            APPLIED_TO_DB_TABLE_STATUS,
            profile_id,
            "",
            "Profile data written to DesignBuilder Profiles table.",
        )
    )

    schedule_record, schedule_mode = add_or_get_record(schedules_table, target_schedule_name)
    if schedule_record is None:
        logs.append(log_row("schedule_db_table", target_schedule_name, "AddRecord", "NEEDS_DB_TABLE_WRITE", "", "", schedule_mode))
        return ""

    schedule_id_value = record_get(schedule_record, "Id") or next_table_id(schedules_table)
    schedule_values = [
        ("Id", schedule_id_value),
        ("Name", target_schedule_name),
        ("CategoryId", "1"),
        ("CompactData", compact_data or db_schedule_compact_data(target_schedule_name, values)),
        ("ScheduleType", "2-Compact Schedule"),
        ("Source", "DBWS"),
        ("RegionId", "315"),
        ("Description", "Generated by DBWS from {0}".format(source_text)),
        ("ScheduleDataType", "1-Fraction"),
        ("ScheduleEndUse", "1"),
        ("HeatingDesignDay", profile_id),
        ("CoolingDesignDay", profile_id),
        ("DesignDayDefinitionMethod", "1"),
        ("Locked", "0"),
        ("Scratch", "0"),
        ("IsSystem", "0"),
        ("ParamSelected", "0"),
        ("TypicalHoursPerDay", "-"),
    ]
    for field_name in schedule_day_fields():
        schedule_values.append((field_name, profile_id))

    schedule_failures = set_record_values(schedule_record, schedule_values)
    if schedule_failures:
        logs.append(
            log_row(
                "schedule_db_table",
                target_schedule_name,
                "write_schedule_record",
                "NEEDS_DB_TABLE_WRITE",
                "",
                unit,
                "; ".join(schedule_failures[:5]),
            )
        )
        return ""

    logs.append(
        log_row(
            "schedule_db_table",
            target_schedule_name,
            "{0}_schedule_record".format(schedule_mode),
            APPLIED_TO_DB_TABLE_STATUS,
            schedule_id_value,
            "",
            "Schedule written to DesignBuilder Schedules table and linked to profile {0}.".format(profile_name),
        )
    )
    return schedule_id_value


def apply_designbuilder_schedule_tables(api_env, schedules, schedule_profile, logs, dry_run):
    schedule_ids = {}
    profile_rows = [row for row in schedules if clean(row.get("mapping_type")) == "profile_schedule"]
    if not profile_rows:
        return schedule_ids

    if dry_run:
        for row in profile_rows:
            target_schedule_name = clean(row.get("target_schedule_name"))
            if target_schedule_name:
                schedule_ids[target_schedule_name] = ""
            logs.append(
                log_row(
                    "schedule_db_table",
                    target_schedule_name,
                    "create_or_update_schedule_profile_table",
                    "DRY_RUN",
                    "",
                    clean(row.get("unit")),
                    "DesignBuilder API is not available.",
                )
            )
        schedule_ids[ALWAYS_OFF_SCHEDULE_NAME] = ""
        logs.append(
            log_row(
                "schedule_db_table",
                ALWAYS_OFF_SCHEDULE_NAME,
                "create_or_update_schedule_profile_table",
                "DRY_RUN",
                "",
                "fraction",
                "DesignBuilder API is not available.",
            )
        )
        return schedule_ids

    site = get_site(api_env)
    profiles_table, profile_message = get_table(site, "Profiles")
    schedules_table, schedule_message = get_table(site, "Schedules")
    if profiles_table is None or schedules_table is None:
        logs.append(
            log_row(
                "schedule_db_table",
                "Profiles/Schedules",
                "load_designbuilder_tables",
                "NEEDS_DB_TABLE_WRITE",
                "",
                "",
                "{0} {1}".format(profile_message, schedule_message),
            )
        )
        return schedule_ids

    for row in profile_rows:
        schedule_id = clean(row.get("schedule_id"))
        source_field = clean(row.get("source_field"))
        target_schedule_name = clean(row.get("target_schedule_name"))
        values_by_day = profile_values_by_day(schedule_profile, schedule_id, source_field)
        values = values_by_day.get("weekday", [])
        if source_field not in PROFILE_SCHEDULE_FIELDS or not values_by_day or not values:
            logs.append(
                log_row(
                    "schedule_db_table",
                    target_schedule_name,
                    "create_or_update_schedule_profile_table",
                    "WARN",
                    "",
                    clean(row.get("unit")),
                    "Expected 24 hourly values for weekday/weekend/holiday in {0}/{1}.".format(schedule_id, source_field),
                )
            )
            continue

        schedule_id_value = write_fraction_schedule_record(
            profiles_table,
            schedules_table,
            target_schedule_name,
            values,
            "{0}.{1}".format(schedule_id, source_field),
            clean(row.get("unit")),
            logs,
            compact_data=db_schedule_compact_data_by_day(target_schedule_name, values_by_day),
        )
        if schedule_id_value:
            schedule_ids[target_schedule_name] = schedule_id_value

    off_schedule_id = write_fraction_schedule_record(
        profiles_table,
        schedules_table,
        ALWAYS_OFF_SCHEDULE_NAME,
        ["0"] * 24,
        "always_off",
        "fraction",
        logs,
    )
    if off_schedule_id:
        schedule_ids[ALWAYS_OFF_SCHEDULE_NAME] = off_schedule_id
    return schedule_ids


def call_no_arg_method(target, method_names):
    for method_name in method_names:
        method = getattr(target, method_name, None)
        if method is None:
            continue
        try:
            return True, method(), method_name
        except Exception:
            pass
    return False, None, ""


def ensure_building_idf_names(buildings, logs, dry_run):
    if dry_run:
        return
    for index, building in enumerate(buildings):
        ok, _result, method_name = call_no_arg_method(
            building,
            ("CreateObjectIdfNames", "CreateObjectIDFNames", "createObjectIdfNames", "createObjectIDFNames"),
        )
        if ok:
            logs.append(
                log_row(
                    "designbuilder_api",
                    "building_{0}".format(index + 1),
                    method_name,
                    "APPLIED",
                    "",
                    "",
                    "Ensured DesignBuilder IDF names exist before zone lookup.",
                )
            )
        else:
            logs.append(
                log_row(
                    "designbuilder_api",
                    "building_{0}".format(index + 1),
                    "CreateObjectIdfNames",
                    "WARN",
                    "",
                    "",
                    "No IDF-name creation method was available on this building object.",
                )
            )


def object_text(target):
    try:
        return clean(str(target))
    except Exception:
        return ""


def candidate_zone_names(zone):
    names = []
    for field_name in ("IdfName", "IDFName", "Name", "Title"):
        try:
            value = clean(getattr(zone, field_name, ""))
            if value:
                names.append(value)
        except Exception:
            pass

    for method_name in ("getIDFName", "GetIDFName", "GetIdfName", "GetIDFZoneName", "getName", "GetName"):
        method = getattr(zone, method_name, None)
        if method is None:
            continue
        try:
            value = clean(method())
            if value:
                names.append(value)
        except Exception:
            pass

    getter = getattr(zone, "GetAttribute", None) or getattr(zone, "getAttribute", None)
    if getter is not None:
        for attribute_name in ("IDFName", "IdfName", "IDFZoneName", "Name", "Title"):
            try:
                value = clean(getter(attribute_name))
                if value:
                    names.append(value)
            except Exception:
                pass

    text = object_text(zone)
    if text:
        names.append(text)

    result = []
    seen = set()
    for name in names:
        key = name.lower()
        if key not in seen:
            result.append(name)
            seen.add(key)
    return result


def iter_zones_from_building(building):
    for attr_name in ("Zones", "zones"):
        for zone in to_list(getattr(building, attr_name, None)):
            if zone is not None:
                yield zone

    for method_name in ("getZoneIterator", "GetZoneIterator", "GetZones"):
        method = getattr(building, method_name, None)
        if method is None:
            continue
        try:
            for zone in to_list(method()):
                if zone is not None:
                    yield zone
        except Exception:
            pass

    for attr_name in ("BuildingBlocks", "buildingBlocks", "Blocks", "blocks"):
        for block in to_list(getattr(building, attr_name, None)):
            for zone in to_list(getattr(block, "Zones", None)):
                if zone is not None:
                    yield zone


def available_zone_name_sample(buildings, limit=12):
    names = []
    for building in buildings:
        for zone in iter_zones_from_building(building):
            for name in candidate_zone_names(zone):
                if name and name not in names:
                    names.append(name)
                    break
            if len(names) >= limit:
                return names
    return names


def log_zone_lookup_failure_once(logs, buildings):
    for row in logs:
        if row.get("category") == "designbuilder_api" and row.get("action") == "zone_lookup_inventory":
            return
    sample = available_zone_name_sample(buildings)
    logs.append(
        log_row(
            "designbuilder_api",
            "zone_lookup",
            "zone_lookup_inventory",
            "WARN",
            str(len(sample)),
            "",
            "Sample API zone names: {0}".format("; ".join(sample)) if sample else "No zones could be enumerated from the DesignBuilder API.",
        )
    )


def find_zone_by_idf_name(buildings, idf_zone_name):
    idf_zone_name = clean(idf_zone_name)
    if not idf_zone_name:
        return None

    for building in buildings:
        for method_name in ("GetZoneFromIdfName", "GetZoneFromIDFName", "getZoneFromIDFName", "getZoneFromIdfName"):
            getter = getattr(building, method_name, None)
            if getter is None:
                continue
            try:
                zone = getter(idf_zone_name)
                if zone is not None:
                    return zone
            except Exception:
                pass

    for building in buildings:
        for zone in iter_zones_from_building(building):
            for zone_name in candidate_zone_names(zone):
                if clean(zone_name).lower() == idf_zone_name.lower():
                    return zone
    return None


def enable_known_building_outputs(buildings, logs):
    for building in buildings:
        for attribute_name, value in (("SSSQLiteOP", "1"), ("SSRDDOP", "1")):
            ok, message = call_set_attribute(building, attribute_name, value)
            logs.append(
                log_row(
                    "building_output",
                    attribute_name,
                    "SetAttribute",
                    "APPLIED" if ok else "WARN",
                    value,
                    "",
                    message,
                )
            )
            if ok:
                verify_attribute(building, "building_output", attribute_name, attribute_name, value, "", logs)


def matching_template_links(template_links, row_type="", idf_zone_name="", source_field=""):
    matches = []
    for row in template_links:
        if row_type and clean(row.get("row_type")) != row_type:
            continue
        if idf_zone_name and clean(row.get("idf_zone_name")) != idf_zone_name:
            continue
        if source_field and clean(row.get("source_field")) != source_field:
            continue
        matches.append(row)
    return matches


def template_link_context(row):
    template_text = ""
    if clean(row.get("template_id")) or clean(row.get("template_name")):
        template_text = " template {0} ({1});".format(clean(row.get("template_id")), clean(row.get("template_name")))
    schedule_text = ""
    if clean(row.get("schedule_link_field")):
        schedule_text = " {0}={1} ({2});".format(
            clean(row.get("schedule_link_field")),
            clean(row.get("schedule_id")),
            clean(row.get("schedule_name")),
        )
    target_text = ""
    if clean(row.get("target_schedule_name")):
        target_text = " target schedule {0};".format(clean(row.get("target_schedule_name")))
    return "{0}{1}{2}".format(template_text, schedule_text, target_text)


def normalised_lighting_power(lighting_w_m2, target_illuminance):
    try:
        target_illuminance = float(target_illuminance)
        if target_illuminance <= 0:
            return ""
        return format_number(float(clean(lighting_w_m2)) * 100.0 / target_illuminance)
    except Exception:
        return ""


def apply_template_aware_lighting(row, template_links, buildings, logs, dry_run):
    target = clean(row.get("idf_zone_name"))
    object_name = clean(row.get("target_object_name")) or target
    source_field = clean(row.get("source_value_field"))
    value = clean(row.get("target_value"))
    unit = clean(row.get("unit"))
    links = matching_template_links(template_links, "lighting_template", target, source_field)
    context = template_link_context(links[0]) if links else ""

    if dry_run:
        logs.append(
            log_row(
                "lighting_power",
                object_name,
                "SetAttribute:{0}".format(LIGHTING_POWER_ATTRIBUTE),
                "DRY_RUN",
                value,
                unit,
                "DesignBuilder API is not available.",
            )
        )
        return False

    zone = find_zone_by_idf_name(buildings, target)
    if zone is None:
        logs.append(log_row("lighting_power", object_name, "find_zone", "WARN", value, unit, "Cannot find DesignBuilder zone by IDF name."))
        log_zone_lookup_failure_once(logs, buildings)
        logs.append(
            log_row(
                "lighting_idf_patch",
                object_name,
                "defer_lighting_w_m2_to_before_energy_simulation",
                DEFERRED_STATUS,
                value,
                unit,
                "Lighting power could not be applied to DesignBuilder zone.{0}".format(context),
            )
        )
        return False

    ok, message = call_set_attribute(zone, LIGHTING_POWER_ATTRIBUTE, value)
    logs.append(
        log_row(
            "lighting_power",
            object_name,
            "SetAttribute:{0}".format(LIGHTING_POWER_ATTRIBUTE),
            "APPLIED" if ok else "WARN",
            value,
            unit,
            message,
        )
    )
    verified_power = False
    if ok:
        verified_power = verify_attribute(
            zone,
            "lighting_power",
            object_name,
            LIGHTING_POWER_ATTRIBUTE,
            value,
            unit,
            logs,
            fail_on_mismatch=False,
        )

    target_illuminance, illum_message = read_float_attribute(zone, LIGHTING_TARGET_ILLUMINANCE_ATTRIBUTE)
    normalised_value = normalised_lighting_power(value, target_illuminance)
    verified_normalised = False
    if normalised_value:
        ok, message = call_set_attribute(zone, LIGHTING_NORMALISED_POWER_ATTRIBUTE, normalised_value)
        logs.append(
            log_row(
                "lighting_power_normalised",
                object_name,
                "SetAttribute:{0}".format(LIGHTING_NORMALISED_POWER_ATTRIBUTE),
                "APPLIED" if ok else "WARN",
                normalised_value,
                "W/m2-100lux",
                message,
            )
        )
        if ok:
            verified_normalised = verify_attribute(
                zone,
                "lighting_power_normalised",
                object_name,
                LIGHTING_NORMALISED_POWER_ATTRIBUTE,
                normalised_value,
                "W/m2-100lux",
                logs,
                fail_on_mismatch=False,
            )
    else:
        logs.append(
            log_row(
                "lighting_power_normalised",
                object_name,
                "read:{0}".format(LIGHTING_TARGET_ILLUMINANCE_ATTRIBUTE),
                "WARN",
                value,
                unit,
                "Cannot calculate normalised lighting power. {0}".format(illum_message),
            )
        )

    if verified_power or verified_normalised:
        return True

    logs.append(
        log_row(
            "lighting_idf_patch",
            object_name,
            "defer_lighting_w_m2_to_before_energy_simulation",
            DEFERRED_STATUS,
            value,
            unit,
            "Lighting power was not verified in DesignBuilder. Keep IDF patch fallback in before_energy_simulation.py.{0}".format(context),
        )
    )
    return False


def apply_zone_loads(zone_loads, template_links, buildings, logs, dry_run):
    for row in zone_loads:
        target = clean(row.get("idf_zone_name"))
        action = clean(row.get("designbuilder_action"))
        source_field = clean(row.get("source_value_field"))
        value = clean(row.get("target_value"))
        unit = clean(row.get("unit"))
        load_type = clean(row.get("load_type"))

        if action == "skip_or_set_zero" or not truthy(row.get("apply_to_zone")):
            if not numeric_is_zero(value) or source_field not in KNOWN_LOAD_ATTRIBUTES:
                logs.append(log_row("zone_load", target, action, "SKIPPED", value, unit, "Marked as no-apply zone load."))
                continue

        if action == "template_aware_lighting" or load_type == "lights" or source_field == "lighting_w_m2":
            apply_template_aware_lighting(row, template_links, buildings, logs, dry_run)
            continue

        attribute_name = KNOWN_LOAD_ATTRIBUTES.get(source_field)
        if not attribute_name:
            logs.append(
                log_row(
                    "zone_load",
                    target,
                    action,
                    "NEEDS_DB_ATTRIBUTE_MAPPING",
                    value,
                    unit,
                    "No verified DesignBuilder attribute for {0}/{1}.".format(load_type, source_field),
                )
            )
            continue

        if dry_run:
            logs.append(
                log_row(
                    "zone_load",
                    target,
                    "SetAttribute:{0}".format(attribute_name),
                    "DRY_RUN",
                    value,
                    unit,
                    "DesignBuilder API is not available.",
                )
            )
            continue

        zone = find_zone_by_idf_name(buildings, target)
        if zone is None:
            logs.append(log_row("zone_load", target, action, "FAIL", value, unit, "Cannot find DesignBuilder zone by IDF name."))
            log_zone_lookup_failure_once(logs, buildings)
            continue

        ok, message = call_set_attribute(zone, attribute_name, value)
        logs.append(
            log_row(
                "zone_load",
                target,
                "SetAttribute:{0}".format(attribute_name),
                "APPLIED" if ok else "FAIL",
                value,
                unit,
                message,
            )
        )
        if ok:
            verify_attribute(zone, "zone_load", target, attribute_name, value, unit, logs)


def apply_template_aware_schedule(row, template_links, buildings, schedule_ids, logs, dry_run):
    source_field = clean(row.get("source_field"))
    target_schedule = clean(row.get("target_schedule_name"))
    unit = clean(row.get("unit"))
    links = matching_template_links(template_links, "schedule_profile", "", source_field)
    schedule_id = clean(schedule_ids.get(target_schedule))

    if not links:
        logs.append(
            log_row(
                "schedule_idf_patch",
                target_schedule,
                "defer_schedule_profile_to_before_energy_simulation",
                DEFERRED_STATUS,
                "",
                unit,
                "Schedule/profile data is outside this hook scope. Create Schedule:Compact/ScheduleTypeLimits and patch generated IDF object links in before_energy_simulation.py.",
            )
        )
        return

    for link in links:
        target = "{0}:{1}".format(clean(link.get("idf_zone_name")), target_schedule)
        link_field = clean(link.get("schedule_link_field"))
        if not link_field:
            logs.append(
                log_row(
                    "schedule_idf_patch",
                    target,
                    "defer_schedule_profile_to_before_energy_simulation",
                    DEFERRED_STATUS,
                    "",
                    unit,
                    "No DesignBuilder schedule link field is known for this schedule. Keep IDF patch fallback.{0}".format(template_link_context(link)),
                )
            )
            continue

        if target_schedule not in schedule_ids and not dry_run:
            logs.append(
                log_row(
                    "zone_schedule_link",
                    target,
                    "SetAttribute:{0}".format(link_field),
                    "NEEDS_DB_TABLE_WRITE",
                    "",
                    unit,
                    "Schedule {0} was not written to DesignBuilder Schedules table.".format(target_schedule),
                )
            )
            continue

        if dry_run:
            logs.append(
                log_row(
                    "zone_schedule_link",
                    target,
                    "SetAttribute:{0}".format(link_field),
                    "DRY_RUN",
                    schedule_id or target_schedule,
                    unit,
                    "DesignBuilder API is not available.",
                )
            )
            continue

        zone = find_zone_by_idf_name(buildings, clean(link.get("idf_zone_name")))
        if zone is None:
            logs.append(log_row("zone_schedule_link", target, "find_zone", "WARN", "", unit, "Cannot find DesignBuilder zone by IDF name."))
            log_zone_lookup_failure_once(logs, buildings)
            logs.append(
                log_row(
                    "schedule_idf_patch",
                    target,
                    "defer_schedule_profile_to_before_energy_simulation",
                    DEFERRED_STATUS,
                    "",
                    unit,
                    "Schedule link could not be applied to DesignBuilder zone. Keep IDF patch fallback.{0}".format(template_link_context(link)),
                )
            )
            continue

        if not set_zone_schedule_link(zone, target, link_field, schedule_id, target_schedule, unit, logs):
            logs.append(
                log_row(
                    "schedule_idf_patch",
                    target,
                    "defer_schedule_profile_to_before_energy_simulation",
                    DEFERRED_STATUS,
                    "",
                    unit,
                    "Schedule link was not verified in DesignBuilder. Keep IDF patch fallback.{0}".format(template_link_context(link)),
                )
            )


def apply_schedules(schedules, template_links, buildings, schedule_ids, logs, dry_run):
    for row in schedules:
        mapping_type = clean(row.get("mapping_type"))
        target = clean(row.get("idf_zone_name")) or clean(row.get("target_schedule_name"))
        action = clean(row.get("designbuilder_action"))
        source_field = clean(row.get("source_field"))
        value = clean(row.get("target_value"))
        unit = clean(row.get("unit"))

        if mapping_type == "profile_schedule":
            if source_field in DIRECT_ZONE_SCHEDULE_SOURCE_FIELDS:
                logs.append(
                    log_row(
                        "zone_schedule_link",
                        target,
                        "skip_template_aware_schedule",
                        "SKIPPED",
                        clean(row.get("target_schedule_name")),
                        unit,
                        "This schedule is applied through a verified zone attribute later in this hook.",
                    )
                )
                continue
            apply_template_aware_schedule(row, template_links, buildings, schedule_ids, logs, dry_run)
            continue

        if not value:
            logs.append(log_row("setpoint", target, action, "SKIPPED", value, unit, "No target setpoint value for this zone."))
            continue

        attribute_name = KNOWN_SETPOINT_ATTRIBUTES.get(source_field)
        if not attribute_name:
            logs.append(
                log_row(
                    "setpoint",
                    target,
                    action,
                    "NEEDS_DB_ATTRIBUTE_MAPPING",
                    value,
                    unit,
                    "No verified DesignBuilder setpoint attribute for {0}.".format(source_field),
                )
            )
            continue

        if dry_run:
            logs.append(log_row("setpoint", target, action, "DRY_RUN", value, unit, "DesignBuilder API is not available."))
            continue

        zone = find_zone_by_idf_name(buildings, clean(row.get("idf_zone_name")))
        if zone is None:
            logs.append(log_row("setpoint", target, action, "FAIL", value, unit, "Cannot find DesignBuilder zone by IDF name."))
            log_zone_lookup_failure_once(logs, buildings)
            continue

        ok, message = call_set_attribute(zone, attribute_name, value)
        logs.append(
            log_row(
                "setpoint",
                target,
                "SetAttribute:{0}".format(attribute_name),
                "APPLIED" if ok else "FAIL",
                value,
                unit,
                message,
            )
        )
        if ok:
            verify_attribute(zone, "setpoint", target, attribute_name, value, unit, logs)


def schedule_name_by_source(schedules, source_field):
    for row in schedules:
        if clean(row.get("mapping_type")) != "profile_schedule":
            continue
        if clean(row.get("source_field")) == source_field:
            return clean(row.get("target_schedule_name"))
    return ""


def setpoint_zone_names(schedules, source_field):
    zones = set()
    for row in schedules:
        if clean(row.get("mapping_type")) != "setpoint_schedule":
            continue
        if clean(row.get("source_field")) != source_field:
            continue
        if clean(row.get("target_value")):
            zones.add(clean(row.get("idf_zone_name")))
    return zones


def unique_zone_names(zone_loads):
    zones = []
    seen = set()
    for row in zone_loads:
        zone = clean(row.get("idf_zone_name"))
        if zone and zone not in seen:
            zones.append(zone)
            seen.add(zone)
    return zones


def apply_zone_schedule_attribute(buildings, zone_name, schedule_name, schedule_ids, attribute_name, unit, logs, dry_run):
    target = "{0}:{1}".format(clean(zone_name), clean(schedule_name))
    schedule_id = clean(schedule_ids.get(schedule_name))
    if dry_run:
        logs.append(
            log_row(
                "zone_schedule_link",
                target,
                "SetAttribute:{0}".format(attribute_name),
                "DRY_RUN",
                schedule_id or schedule_name,
                unit,
                "DesignBuilder API is not available.",
            )
        )
        return True

    zone = find_zone_by_idf_name(buildings, zone_name)
    if zone is None:
        logs.append(log_row("zone_schedule_link", target, "find_zone", "WARN", "", unit, "Cannot find DesignBuilder zone by IDF name."))
        log_zone_lookup_failure_once(logs, buildings)
        return False
    return set_zone_schedule_link(zone, target, attribute_name, schedule_id, schedule_name, unit, logs)


def defer_schedule_to_simulation(zone_name, schedule_name, unit, message, logs):
    logs.append(
        log_row(
            "schedule_idf_patch",
            "{0}:{1}".format(clean(zone_name), clean(schedule_name)),
            "defer_schedule_profile_to_before_energy_simulation",
            DEFERRED_STATUS,
            "",
            unit,
            message,
        )
    )


def apply_hvac_mode_attribute(buildings, zone_name, attribute_name, value, logs, dry_run):
    if dry_run:
        logs.append(log_row("hvac_mode", zone_name, "SetAttribute:{0}".format(attribute_name), "DRY_RUN", value, "", "DesignBuilder API is not available."))
        return

    zone = find_zone_by_idf_name(buildings, zone_name)
    if zone is None:
        logs.append(log_row("hvac_mode", zone_name, "SetAttribute:{0}".format(attribute_name), "WARN", value, "", "Cannot find DesignBuilder zone by IDF name."))
        log_zone_lookup_failure_once(logs, buildings)
        return

    ok, message = call_set_attribute(zone, attribute_name, value)
    logs.append(log_row("hvac_mode", zone_name, "SetAttribute:{0}".format(attribute_name), "APPLIED" if ok else "WARN", value, "", message))
    if ok:
        verify_attribute(zone, "hvac_mode", zone_name, attribute_name, value, "", logs, fail_on_mismatch=False)


def apply_idf_generation_hvac_and_ventilation_links(zone_loads, schedules, buildings, schedule_ids, logs, dry_run):
    occupancy_schedule = schedule_name_by_source(schedules, "occupancy_fraction")
    cooling_schedule = schedule_name_by_source(schedules, "cooling_available_fraction")
    heating_zones = setpoint_zone_names(schedules, "heating_setpoint_c")
    cooling_zones = setpoint_zone_names(schedules, "cooling_setpoint_c")
    all_zones = unique_zone_names(zone_loads)

    for row in zone_loads:
        if clean(row.get("source_value_field")) != "fresh_air_l_s_person":
            continue
        if not truthy(row.get("apply_to_zone")) or numeric_is_zero(row.get("target_value")):
            continue
        zone_name = clean(row.get("idf_zone_name"))
        if not occupancy_schedule:
            defer_schedule_to_simulation(zone_name, occupancy_schedule, "fraction", "No occupancy schedule is available for mechanical ventilation schedule.", logs)
            continue
        ok = apply_zone_schedule_attribute(
            buildings,
            zone_name,
            occupancy_schedule,
            schedule_ids,
            FRESH_AIR_SCHEDULE_ATTRIBUTE,
            "fraction",
            logs,
            dry_run,
        )
        if not ok:
            defer_schedule_to_simulation(zone_name, occupancy_schedule, "fraction", "Mechanical ventilation schedule link was not verified in DesignBuilder. Keep IDF fallback.", logs)

    for zone_name in all_zones:
        if zone_name in heating_zones:
            apply_hvac_mode_attribute(buildings, zone_name, "HeatingOn", "1", logs, dry_run)
        else:
            heating_ok = apply_zone_schedule_attribute(
                buildings,
                zone_name,
                ALWAYS_OFF_SCHEDULE_NAME,
                schedule_ids,
                HEATING_AVAILABILITY_SCHEDULE_ATTRIBUTE,
                "fraction",
                logs,
                dry_run,
            )
            apply_hvac_mode_attribute(buildings, zone_name, "HeatingOn", "0", logs, dry_run)
            if not heating_ok:
                defer_schedule_to_simulation(zone_name, ALWAYS_OFF_SCHEDULE_NAME, "fraction", "Heating setpoint is blank; always-off heating schedule link was not verified in DesignBuilder. Keep IDF fallback.", logs)

        if zone_name in cooling_zones:
            apply_hvac_mode_attribute(buildings, zone_name, "ActiveCoolingOn", "1", logs, dry_run)
            if not cooling_schedule:
                defer_schedule_to_simulation(zone_name, cooling_schedule, "fraction", "No cooling availability schedule is available.", logs)
                continue
            cooling_ok = apply_zone_schedule_attribute(
                buildings,
                zone_name,
                cooling_schedule,
                schedule_ids,
                COOLING_AVAILABILITY_SCHEDULE_ATTRIBUTE,
                "fraction",
                logs,
                dry_run,
            )
            if not cooling_ok:
                defer_schedule_to_simulation(zone_name, cooling_schedule, "fraction", "Cooling availability schedule link was not verified in DesignBuilder. Keep IDF fallback.", logs)
        else:
            cooling_ok = apply_zone_schedule_attribute(
                buildings,
                zone_name,
                ALWAYS_OFF_SCHEDULE_NAME,
                schedule_ids,
                COOLING_AVAILABILITY_SCHEDULE_ATTRIBUTE,
                "fraction",
                logs,
                dry_run,
            )
            apply_hvac_mode_attribute(buildings, zone_name, "ActiveCoolingOn", "0", logs, dry_run)
            if not cooling_ok:
                defer_schedule_to_simulation(zone_name, ALWAYS_OFF_SCHEDULE_NAME, "fraction", "Cooling setpoint is blank; always-off cooling schedule link was not verified in DesignBuilder. Keep IDF fallback.", logs)


def status_from_logs(logs, dry_run, workspace_root, log_path, plan):
    counts = {}
    for row in logs:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1

    if counts.get("FAIL", 0) or counts.get("VERIFY_FAIL", 0):
        overall = "FAIL"
    elif dry_run:
        overall = "DRY_RUN"
    elif (
        counts.get("NEEDS_DB_ATTRIBUTE_MAPPING", 0)
        or counts.get("NEEDS_DB_TABLE_MAPPING", 0)
        or counts.get("NEEDS_DB_TEMPLATE_LINK", 0)
        or counts.get("NEEDS_DB_TEMPLATE_WRITE", 0)
        or counts.get("NEEDS_DB_TABLE_WRITE", 0)
        or counts.get("TEMPLATE_AWARE_PENDING", 0)
        or counts.get("VERIFY_UNAVAILABLE", 0)
        or counts.get("WARN", 0)
    ):
        overall = "WARN"
    else:
        overall = "PASS"

    return {
        "generated_at": now_text(),
        "hook": HOOK_NAME,
        "overall_status": overall,
        "status_counts": counts,
        "workspace_root": workspace_root,
        "active_run": plan.get("active_run", {}),
        "ids": plan.get("ids", {}),
        "log_path": safe_rel(log_path, workspace_root),
        "notes": [
            "This hook applies only confirmed DesignBuilder API attributes and output flags.",
            "Profile schedules are written to DesignBuilder Profiles/Schedules tables when the API exposes writable tables.",
            "Schedule links and lighting power are applied to DesignBuilder zones when read-back verification succeeds.",
            "Mechanical ventilation, cooling availability, and always-off HVAC schedule links are attempted before IDF generation.",
            "Rows that cannot be verified here remain available for IDF patch fallback in before_energy_simulation.py.",
            "After SetAttribute succeeds, this hook reads the same attribute back with GetAttribute and compares it with the planned input.",
            "Output requests, IAQ, EMS, detailed EnergyPlus objects, and unverified links are still deferred to before_energy_simulation.py.",
        ],
    }


def run_before_energy_idf_generation(workspace_root=None, dry_run=None):
    workspace_root = find_workspace_root(workspace_root)
    active_run, generated_path, plan, zone_loads, schedules, schedule_profile, template_links = load_apply_package(workspace_root)

    api_env, active_bldg = get_designbuilder_api()
    buildings = get_buildings(api_env, active_bldg)
    if dry_run is None:
        dry_run = api_env is None or not buildings

    logs = [
        log_row(
            "hook",
            safe_rel(generated_path, workspace_root),
            "load_apply_plan",
            "PASS",
            "",
            "",
            "Loaded apply plan for case {0}; plan_status={1}.".format(
                clean(active_run.get("active_case_id")),
                clean(plan.get("plan_status")) or "PASS",
            ),
        )
    ]

    if dry_run:
        logs.append(log_row("designbuilder_api", "api_environment", "detect", "DRY_RUN", "", "", "DesignBuilder API is not available."))
    else:
        logs.append(log_row("designbuilder_api", "api_environment", "detect", "PASS", "", "", "DesignBuilder API is available."))
        ensure_building_idf_names(buildings, logs, dry_run)
        enable_known_building_outputs(buildings, logs)

    schedule_ids = apply_designbuilder_schedule_tables(api_env, schedules, schedule_profile, logs, dry_run)
    apply_zone_loads(zone_loads, template_links, buildings, logs, dry_run)
    apply_schedules(schedules, template_links, buildings, schedule_ids, logs, dry_run)
    apply_idf_generation_hvac_and_ventilation_links(zone_loads, schedules, buildings, schedule_ids, logs, dry_run)

    suffix = "_dry_run" if dry_run else ""
    log_path = os.path.join(generated_path, "db_apply_log{0}.csv".format(suffix))
    status_path = os.path.join(generated_path, "db_apply_status{0}.json".format(suffix))
    write_csv(log_path, logs)
    write_json(status_path, status_from_logs(logs, dry_run, workspace_root, log_path, plan))
    return status_path


def before_energy_idf_generation():
    try:
        run_before_energy_idf_generation()
    except Exception:
        workspace_root = find_workspace_root()
        active_run = read_json(os.path.join(workspace_root, "active_run.json"))
        generated_path = os.path.join(
            workspace_root,
            "07_runs",
            clean(active_run.get("active_batch_id")),
            clean(active_run.get("active_run_id")),
            "generated",
        )
        error_log = [
            log_row("hook", "before_energy_idf_generation", "exception", "FAIL", "", "", traceback.format_exc())
        ]
        write_csv(os.path.join(generated_path, "db_apply_log.csv"), error_log)
        write_json(
            os.path.join(generated_path, "db_apply_status.json"),
            {
                "generated_at": now_text(),
                "hook": HOOK_NAME,
                "overall_status": "FAIL",
                "status_counts": {"FAIL": 1},
                "error": traceback.format_exc(),
            },
        )
        raise


def main():
    parser = argparse.ArgumentParser(description="Dry-run the DesignBuilder before IDF generation hook.")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    status_path = run_before_energy_idf_generation(args.workspace, dry_run=args.dry_run)
    status = read_json(status_path)
    print("status={0}".format(status.get("overall_status")))
    print("status_file={0}".format(status_path))
    for key in sorted(status.get("status_counts", {})):
        print("{0}={1}".format(key.lower(), status["status_counts"][key]))
    return 0 if status.get("overall_status") in ("PASS", "WARN", "DRY_RUN") else 1


if __name__ == "__main__":
    sys.exit(main())
