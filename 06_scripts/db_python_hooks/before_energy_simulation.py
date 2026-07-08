from __future__ import print_function

import argparse
import csv
import datetime
import json
import os
import re
import shutil
import sys
import traceback


DEFAULT_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace"
HOOK_NAME = "before_energy_simulation"

LOG_FIELDS = [
    "timestamp",
    "hook",
    "category",
    "target",
    "action",
    "status",
    "message",
]

PROFILE_SCHEDULE_FIELDS = [
    "occupancy_fraction",
    "lighting_fraction",
    "equipment_fraction",
    "cooling_available_fraction",
    "dhw_fraction",
]

ALWAYS_OFF_SCHEDULE_NAME = "DBWS_Always_Off"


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


def log_row(category, target, action, status, message=""):
    return {
        "timestamp": now_text(),
        "hook": HOOK_NAME,
        "category": clean(category),
        "target": clean(target),
        "action": clean(action),
        "status": clean(status),
        "message": clean(message),
    }


def load_apply_package(workspace_root):
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    generated_path = os.path.join(workspace_root, "07_runs", batch_id, run_id, "generated")
    plan = read_json(os.path.join(generated_path, "db_apply_plan.json"))
    if clean(plan.get("plan_status")) not in ("PASS", "WARN"):
        raise RuntimeError("db_apply_plan.json must be PASS or WARN before this hook runs.")

    outputs = plan.get("outputs", {})
    sources = plan.get("sources", {})
    output_requests = read_csv_rows(os.path.join(workspace_root, outputs["output_requests"]))
    zone_loads = read_optional_csv_rows(os.path.join(workspace_root, outputs.get("zone_loads", "")))
    schedules = read_optional_csv_rows(os.path.join(workspace_root, outputs.get("schedules", "")))
    template_links = read_optional_csv_rows(os.path.join(workspace_root, outputs.get("template_links", "")))
    schedule_profile = read_optional_csv_rows(os.path.join(workspace_root, sources.get("schedule_profile", "")))
    return active_run, generated_path, plan, output_requests, zone_loads, schedules, schedule_profile, template_links


def numeric_is_zero(value):
    value = clean(value)
    if not value:
        return False
    try:
        return abs(float(value)) < 0.0000001
    except Exception:
        return False


def format_number(value):
    value = clean(value)
    if not value:
        return "0"
    try:
        return ("{0:.8f}".format(float(value))).rstrip("0").rstrip(".")
    except Exception:
        return value


def get_designbuilder_api():
    return globals().get("api_environment"), globals().get("active_building")


def get_api_idf_path(api_env):
    if api_env is None:
        return ""
    for attr_name in ("EnergyPlusInputIdfPath", "EnergyPlusInputIDFPath", "EnergyPlusInputIdfFile"):
        try:
            value = clean(getattr(api_env, attr_name, ""))
            if value:
                return value
        except Exception:
            pass
    try:
        folder = clean(getattr(api_env, "EnergyPlusFolder", ""))
        if folder:
            for name in ("in.idf", "IN.IDF"):
                path = os.path.join(folder, name)
                if os.path.isfile(path):
                    return path
    except Exception:
        pass
    return ""


def baseline_idf_path(workspace_root, plan):
    model_id = clean(plan.get("ids", {}).get("model_id"))
    path = os.path.join(workspace_root, "05_models", model_id, "base", "baseline_export_from_DB.idf")
    return path if os.path.isfile(path) else ""


def resolve_idf_path(workspace_root, plan, explicit_idf_path=None):
    if explicit_idf_path:
        return os.path.abspath(explicit_idf_path)
    env_idf = os.environ.get("DB_ENERGYPLUS_INPUT_IDF")
    if env_idf:
        return os.path.abspath(env_idf)
    api_env, _active_bldg = get_designbuilder_api()
    api_idf = get_api_idf_path(api_env)
    if api_idf:
        return os.path.abspath(api_idf)
    return baseline_idf_path(workspace_root, plan)


def read_text_lines(path):
    with open(path, "r") as handle:
        return handle.read().splitlines()


def write_text_lines(path, lines):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        handle.write("\n".join(lines))
        handle.write("\n")


def split_comment(line):
    index = line.find("!")
    if index < 0:
        return line, ""
    return line[:index], line[index:]


def line_fields(line):
    code, _comment = split_comment(line)
    parts = re.split(r"([,;])", code)
    fields = []
    token_index = 0
    for index in range(0, len(parts), 2):
        delimiter_index = index + 1
        if delimiter_index >= len(parts):
            continue
        delimiter = parts[delimiter_index]
        if delimiter not in (",", ";"):
            continue
        fields.append(
            {
                "value": clean(parts[index]),
                "token_index": token_index,
                "delimiter": delimiter,
            }
        )
        token_index += 1
    return fields


def parse_idf_objects(lines):
    objects = []
    current = None
    for line_index, line in enumerate(lines):
        code, _comment = split_comment(line)
        if current is None:
            fields = line_fields(line)
            if not fields:
                continue
            first = clean(fields[0]["value"])
            if not first:
                continue
            current = {"start": line_index, "end": line_index, "fields": []}

        if current is not None:
            for field in line_fields(line):
                current["fields"].append(
                    {
                        "value": field["value"],
                        "line_index": line_index,
                        "token_index": field["token_index"],
                    }
                )
            current["end"] = line_index
            if ";" in code:
                if current["fields"]:
                    current["type"] = clean(current["fields"][0]["value"])
                    current["name"] = clean(current["fields"][1]["value"]) if len(current["fields"]) > 1 else ""
                    objects.append(current)
                current = None
    return objects


def replace_line_token(line, token_index, new_value):
    code, comment = split_comment(line)
    parts = re.split(r"([,;])", code)
    current_token = 0
    for index in range(0, len(parts), 2):
        delimiter_index = index + 1
        if delimiter_index >= len(parts) or parts[delimiter_index] not in (",", ";"):
            continue
        if current_token == token_index:
            token = parts[index]
            match = re.match(r"^(\s*)(.*?)(\s*)$", token)
            if match:
                parts[index] = "{0}{1}{2}".format(match.group(1), new_value, match.group(3))
            else:
                parts[index] = new_value
            return "".join(parts) + comment
        current_token += 1
    return line


def replace_object_field(lines, obj, field_index, new_value):
    if len(obj.get("fields", [])) <= field_index:
        return False
    field = obj["fields"][field_index]
    line_index = field["line_index"]
    lines[line_index] = replace_line_token(lines[line_index], field["token_index"], clean(new_value))
    field["value"] = clean(new_value)
    return True


def object_type_key(value):
    return clean(value).lower()


def find_objects_by_type(objects, object_type):
    target_type = object_type_key(object_type)
    return [obj for obj in objects if object_type_key(obj.get("type")) == target_type]


def action_status(dry_run):
    return "DRY_RUN" if dry_run else "PATCHED"


def output_exists(objects, request):
    object_type = object_type_key(request.get("object_type"))
    variable_or_option = clean(request.get("variable_or_option"))
    key_value = clean(request.get("key_value"))
    frequency = clean(request.get("frequency")).lower()

    for obj in objects:
        if object_type_key(obj.get("type")) != object_type:
            continue
        fields = obj.get("fields", [])
        values = [clean(field.get("value")) for field in fields]

        if object_type == "output:sqlite":
            if len(values) > 1 and values[1].lower() == variable_or_option.lower():
                return True
        elif object_type == "output:variabledictionary":
            if len(values) > 1 and values[1].lower() == variable_or_option.lower():
                return True
        elif object_type == "output:meter":
            if len(values) > 2 and values[1].lower() == variable_or_option.lower() and values[2].lower() == frequency:
                return True
        elif object_type == "output:variable":
            if (
                len(values) > 3
                and values[1].lower() == key_value.lower()
                and values[2].lower() == variable_or_option.lower()
                and values[3].lower() == frequency
            ):
                return True
    return False


def build_output_object(request):
    object_type = clean(request.get("object_type"))
    variable_or_option = clean(request.get("variable_or_option"))
    key_value = clean(request.get("key_value"))
    frequency = clean(request.get("frequency"))

    if object_type == "Output:SQLite":
        return ["Output:SQLite,", "   {0};".format(variable_or_option)]
    if object_type == "Output:VariableDictionary":
        return ["Output:VariableDictionary,", "   {0};".format(variable_or_option)]
    if object_type == "Output:Meter":
        return ["Output:Meter,", "   {0},                                  !- Key Name".format(variable_or_option), "   {0};                                  !- Reporting Frequency".format(frequency)]
    if object_type == "Output:Variable":
        return [
            "Output:Variable,",
            "   {0},                                  !- Key Value".format(key_value or "*"),
            "   {0},                                  !- Variable Name".format(variable_or_option),
            "   {0};                                  !- Reporting Frequency".format(frequency),
        ]
    return []


def object_name(obj):
    fields = obj.get("fields", [])
    return clean(fields[1].get("value")) if len(fields) > 1 else ""


def field_value(obj, field_index):
    fields = obj.get("fields", [])
    return clean(fields[field_index].get("value")) if len(fields) > field_index else ""


def object_lines(lines, obj):
    return list(lines[obj["start"] : obj["end"] + 1])


def material_object_types():
    return [
        "Material",
        "Material:NoMass",
        "Material:AirGap",
        "Material:InfraredTransparent",
        "Material:RoofVegetation",
        "WindowMaterial:SimpleGlazingSystem",
        "WindowMaterial:Glazing",
        "WindowMaterial:Gas",
        "WindowMaterial:GasMixture",
        "WindowMaterial:Shade",
        "WindowMaterial:Blind",
        "WindowMaterial:Screen",
    ]


def load_idf_handoff_manifest(generated_path):
    manifest_path = os.path.join(generated_path, "idf_handoff_manifest.json")
    if not os.path.isfile(manifest_path):
        return {}
    return read_json(manifest_path)


def find_object_by_type_and_name(objects, object_types, name):
    object_types = [object_type_key(item) for item in object_types]
    target_name = clean(name).lower()
    if not target_name:
        return None
    for obj in objects:
        if object_type_key(obj.get("type")) in object_types and object_name(obj).lower() == target_name:
            return obj
    return None


def find_source_idf_path(generated_path, manifest):
    candidates = [
        os.path.join(generated_path, "geometry_input.idf"),
        clean(manifest.get("idf_output_path")),
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    return ""


def append_missing_construction_objects(objects, generated_path, manifest, target_construction, logs, dry_run):
    source_idf_path = find_source_idf_path(generated_path, manifest)
    if not source_idf_path:
        logs.append(log_row("adiabatic_construction", target_construction, "append_missing_construction_objects", "WARN", "Cannot find geometry_input.idf source for construction fallback."))
        return []

    source_lines = read_text_lines(source_idf_path)
    source_objects = parse_idf_objects(source_lines)
    construction_obj = find_object_by_type_and_name(source_objects, ["Construction"], target_construction)
    if construction_obj is None:
        logs.append(log_row("adiabatic_construction", target_construction, "append_missing_construction_objects", "WARN", "Cannot find source Construction object in {0}.".format(source_idf_path)))
        return []

    appended_lines = []
    required_names = []
    seen_required_names = set()
    for index in range(2, len(construction_obj.get("fields", []))):
        material_name = field_value(construction_obj, index)
        key = material_name.lower()
        if material_name and key not in seen_required_names:
            required_names.append(material_name)
            seen_required_names.add(key)
    for material_name in required_names:
        if find_object_by_type_and_name(objects, material_object_types(), material_name) is not None:
            continue
        material_obj = find_object_by_type_and_name(source_objects, material_object_types(), material_name)
        if material_obj is None:
            logs.append(log_row("adiabatic_construction", material_name, "append_missing_material", "WARN", "Required material/layer object was not found in source IDF."))
            continue
        appended_lines.append("")
        appended_lines.extend(object_lines(source_lines, material_obj))
        logs.append(log_row("adiabatic_construction", material_name, "append_missing_material", action_status(dry_run), "Material/layer object will be added from handoff IDF."))

    if find_object_by_type_and_name(objects, ["Construction"], target_construction) is None:
        appended_lines.append("")
        appended_lines.extend(object_lines(source_lines, construction_obj))
        logs.append(log_row("adiabatic_construction", target_construction, "append_missing_construction", action_status(dry_run), "Construction object will be added from handoff IDF."))
    else:
        logs.append(log_row("adiabatic_construction", target_construction, "append_missing_construction", "SKIPPED", "Construction object already exists."))
    return appended_lines


def prepare_adiabatic_handoff_construction(lines, objects, generated_path, logs, dry_run):
    manifest = load_idf_handoff_manifest(generated_path)
    if not manifest:
        return []

    target_constructions = [clean(item) for item in manifest.get("adiabatic_target_constructions", []) if clean(item)]
    expected_count = int(manifest.get("adiabatic_wall_count") or 0)
    if len(target_constructions) != 1:
        logs.append(
            log_row(
                "adiabatic_construction",
                "idf_handoff_manifest",
                "prepare_explicit_adiabatic_construction",
                "WARN",
                "Expected exactly one target construction, got {0}.".format(",".join(target_constructions)),
            )
        )
        return []

    target_construction = target_constructions[0]
    appended_lines = append_missing_construction_objects(objects, generated_path, manifest, target_construction, logs, dry_run)
    status = "PASS" if expected_count else "WARN"
    logs.append(
        log_row(
            "adiabatic_construction",
            "explicit_adiabatic_wall_count",
            "verify_handoff_manifest",
            status,
            "Handoff manifest lists {0} explicit Adiabatic wall surfaces; construction fallback only, no surface boundary rewrite.".format(expected_count),
        )
    )
    return appended_lines


def find_object_by_name(objects, object_type, name):
    target_name = clean(name).lower()
    if not target_name:
        return None
    for obj in find_objects_by_type(objects, object_type):
        if object_name(obj).lower() == target_name:
            return obj
    return None


def find_zone_object(objects, object_type, zone_name, zone_field_index, object_name_hint=""):
    if object_name_hint:
        obj = find_object_by_name(objects, object_type, object_name_hint)
        if obj is not None:
            return obj

    target_zone = clean(zone_name).lower()
    for obj in find_objects_by_type(objects, object_type):
        if field_value(obj, zone_field_index).lower() == target_zone:
            return obj
    return None


def find_zone_objects(objects, object_type, zone_name, zone_field_index):
    target_zone = clean(zone_name).lower()
    matches = []
    for obj in find_objects_by_type(objects, object_type):
        if field_value(obj, zone_field_index).lower() == target_zone:
            matches.append(obj)
    return matches


def log_patch(logs, category, target, action, status, message):
    logs.append(log_row(category, target, action, status, message))


def patch_field(lines, obj, field_index, value, category, target, action, logs, dry_run):
    if obj is None:
        log_patch(logs, category, target, action, "WARN", "Target IDF object was not found.")
        return False
    old_value = field_value(obj, field_index)
    new_value = clean(value)
    if old_value == new_value:
        log_patch(logs, category, target, action, "SKIPPED", "Already set to {0}.".format(new_value))
        return True
    if replace_object_field(lines, obj, field_index, new_value):
        log_patch(
            logs,
            category,
            target,
            action,
            action_status(dry_run),
            "Changed {0} to {1}.".format(old_value, new_value),
        )
        return True
    log_patch(logs, category, target, action, "WARN", "Field index {0} could not be patched.".format(field_index))
    return False


def schedule_name_by_source(schedules, source_field):
    for row in schedules:
        if clean(row.get("mapping_type")) != "profile_schedule":
            continue
        if clean(row.get("source_field")) == source_field:
            return clean(row.get("target_schedule_name"))
    return ""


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


def hourly_until_lines(values, final_delimiter=","):
    lines = []
    for index, value in enumerate(values):
        hour = index + 1
        delimiter = final_delimiter if hour == 24 else ","
        lines.append("   Until: {0:02d}:00, {1}{2}".format(hour, format_number(value), delimiter))
    return lines


def fraction_schedule_compact_lines(schedule_name, values_by_day):
    lines = [
        "! DBWS generated schedule: {0}".format(clean(schedule_name)),
        "Schedule:Compact,",
        "   {0},".format(clean(schedule_name)),
        "   Fraction,",
        "   Through: 12/31,",
        "   For: Weekdays SummerDesignDay,",
    ]
    lines.extend(hourly_until_lines(values_by_day["weekday"], ","))
    lines.append("   For: Weekends,")
    lines.extend(hourly_until_lines(values_by_day["weekend"], ","))
    lines.append("   For: Holidays,")
    lines.extend(hourly_until_lines(values_by_day["holiday"], ","))
    lines.append("   For: WinterDesignDay AllOtherDays,")
    lines.append("   Until: 24:00, 0;")
    return lines


def constant_schedule_compact_lines(schedule_name, schedule_type, value):
    return [
        "! DBWS generated constant schedule: {0}".format(clean(schedule_name)),
        "Schedule:Compact,",
        "   {0},".format(clean(schedule_name)),
        "   {0},".format(clean(schedule_type)),
        "   Through: 12/31,",
        "   For: AllDays,",
        "   Until: 24:00, {0};".format(format_number(value)),
    ]


def replace_or_append_schedule(lines, objects, schedule_name, new_lines, appended_lines, remove_lines, logs, dry_run, category):
    schedule_name = clean(schedule_name)
    existing = find_object_by_name(objects, "Schedule:Compact", schedule_name)
    if existing is not None:
        for line_index in range(existing["start"], existing["end"] + 1):
            remove_lines.add(line_index)
        status_message = "Replaced existing Schedule:Compact."
    else:
        status_message = "Created new Schedule:Compact."

    appended_lines.append("")
    appended_lines.extend(new_lines)
    log_patch(logs, category, schedule_name, "replace_or_create_schedule_compact", action_status(dry_run), status_message)


def patch_profile_schedules(lines, objects, schedules, schedule_profile, appended_lines, remove_lines, logs, dry_run):
    for row in schedules:
        if clean(row.get("mapping_type")) != "profile_schedule":
            continue
        source_field = clean(row.get("source_field"))
        if source_field not in PROFILE_SCHEDULE_FIELDS:
            continue
        schedule_id = clean(row.get("schedule_id"))
        schedule_name = clean(row.get("target_schedule_name"))
        values_by_day = profile_values_by_day(schedule_profile, schedule_id, source_field)
        if not values_by_day:
            log_patch(
                logs,
                "input_schedule",
                schedule_name,
                "build_schedule_compact",
                "WARN",
                "Expected 24 hourly values for weekday/weekend/holiday in {0}/{1}.".format(schedule_id, source_field),
            )
            continue
        replace_or_append_schedule(
            lines,
            objects,
            schedule_name,
            fraction_schedule_compact_lines(schedule_name, values_by_day),
            appended_lines,
            remove_lines,
            logs,
            dry_run,
            "input_schedule",
        )


def patch_zone_loads(lines, objects, zone_loads, schedules, logs, dry_run):
    occupancy_schedule = schedule_name_by_source(schedules, "occupancy_fraction")
    lighting_schedule = schedule_name_by_source(schedules, "lighting_fraction")
    equipment_schedule = schedule_name_by_source(schedules, "equipment_fraction")
    dhw_schedule = schedule_name_by_source(schedules, "dhw_fraction")

    for row in zone_loads:
        object_type = clean(row.get("target_object_type"))
        source_field = clean(row.get("source_value_field"))
        zone_name = clean(row.get("idf_zone_name"))
        object_name_hint = clean(row.get("target_object_name"))
        value = clean(row.get("target_value"))
        target = object_name_hint or zone_name

        if object_type == "People" and source_field == "people_per_m2":
            obj = find_zone_object(objects, "People", zone_name, 2, object_name_hint)
            patch_field(lines, obj, 4, "People/Area", "input_load", target, "set_people_calculation_method", logs, dry_run)
            patch_field(lines, obj, 6, format_number(value), "input_load", target, "set_people_per_m2", logs, dry_run)
            if occupancy_schedule:
                patch_field(lines, obj, 3, occupancy_schedule, "input_schedule_link", target, "set_occupancy_schedule", logs, dry_run)
            continue

        if object_type == "Lights" and source_field == "lighting_w_m2":
            obj = find_zone_object(objects, "Lights", zone_name, 2, object_name_hint)
            patch_field(lines, obj, 4, "Watts/Area", "input_load", target, "set_lighting_calculation_method", logs, dry_run)
            patch_field(lines, obj, 6, format_number(value), "input_load", target, "set_lighting_w_m2", logs, dry_run)
            if lighting_schedule:
                patch_field(lines, obj, 3, lighting_schedule, "input_schedule_link", target, "set_lighting_schedule", logs, dry_run)
            continue

        if object_type == "OtherEquipment" and source_field == "equipment_w_m2":
            obj = find_zone_object(objects, "OtherEquipment", zone_name, 3, object_name_hint)
            patch_field(lines, obj, 5, "Watts/Area", "input_load", target, "set_equipment_calculation_method", logs, dry_run)
            patch_field(lines, obj, 7, format_number(value), "input_load", target, "set_equipment_w_m2", logs, dry_run)
            if equipment_schedule:
                patch_field(lines, obj, 4, equipment_schedule, "input_schedule_link", target, "set_equipment_schedule", logs, dry_run)
            continue

        if object_type == "ZoneInfiltration:DesignFlowRate" and source_field == "infiltration_ach":
            obj = find_zone_object(objects, "ZoneInfiltration:DesignFlowRate", zone_name, 2, object_name_hint)
            patch_field(lines, obj, 4, "AirChanges/Hour", "input_load", target, "set_infiltration_calculation_method", logs, dry_run)
            patch_field(lines, obj, 8, format_number(value), "input_load", target, "set_infiltration_ach", logs, dry_run)
            continue

        if object_type == "DesignSpecification:OutdoorAir" and source_field == "fresh_air_l_s_person":
            obj = find_zone_object(objects, "DesignSpecification:OutdoorAir", zone_name, 1, object_name_hint or zone_name)
            try:
                outdoor_air_m3_s_person = format_number(float(value) / 1000.0)
            except Exception:
                outdoor_air_m3_s_person = value
            patch_field(lines, obj, 3, outdoor_air_m3_s_person, "input_load", target, "set_fresh_air_m3_s_person", logs, dry_run)
            if occupancy_schedule:
                patch_field(lines, obj, 7, occupancy_schedule, "input_schedule_link", target, "set_fresh_air_schedule", logs, dry_run)
            continue

    if dhw_schedule:
        zone_names = sorted(set(clean(row.get("idf_zone_name")) for row in zone_loads if clean(row.get("idf_zone_name"))))
        for zone_name in zone_names:
            for obj in find_zone_objects(objects, "WaterUse:Equipment", zone_name, 8):
                patch_field(lines, obj, 4, dhw_schedule, "input_schedule_link", object_name(obj), "set_dhw_schedule", logs, dry_run)


def patch_setpoint_schedules(lines, objects, schedules, appended_lines, remove_lines, logs, dry_run):
    for row in schedules:
        if clean(row.get("mapping_type")) != "setpoint_schedule":
            continue
        schedule_name = clean(row.get("target_schedule_name"))
        value = clean(row.get("target_value"))
        if not schedule_name or not value:
            continue
        replace_or_append_schedule(
            lines,
            objects,
            schedule_name,
            constant_schedule_compact_lines(schedule_name, "Temperature", value),
            appended_lines,
            remove_lines,
            logs,
            dry_run,
            "input_setpoint",
        )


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


def patch_hvac_availability(lines, objects, zone_loads, schedules, appended_lines, remove_lines, logs, dry_run):
    cooling_schedule = schedule_name_by_source(schedules, "cooling_available_fraction")
    heating_zones = setpoint_zone_names(schedules, "heating_setpoint_c")
    cooling_zones = setpoint_zone_names(schedules, "cooling_setpoint_c")
    zone_names = sorted(set(clean(row.get("idf_zone_name")) for row in zone_loads if clean(row.get("idf_zone_name"))))
    needs_off_schedule = any(zone_name not in heating_zones or zone_name not in cooling_zones for zone_name in zone_names)
    if needs_off_schedule:
        replace_or_append_schedule(
            lines,
            objects,
            ALWAYS_OFF_SCHEDULE_NAME,
            constant_schedule_compact_lines(ALWAYS_OFF_SCHEDULE_NAME, "Any Number", "0"),
            appended_lines,
            remove_lines,
            logs,
            dry_run,
            "input_schedule",
        )

    for zone_name in zone_names:
        target_name = "{0} Ideal Loads Air".format(zone_name)
        obj = find_object_by_name(objects, "ZoneHVAC:IdealLoadsAirSystem", target_name)
        if zone_name not in heating_zones:
            patch_field(lines, obj, 16, ALWAYS_OFF_SCHEDULE_NAME, "input_schedule_link", target_name, "set_heating_availability_off_for_blank_setpoint", logs, dry_run)
        if zone_name in cooling_zones:
            if cooling_schedule:
                patch_field(lines, obj, 17, cooling_schedule, "input_schedule_link", target_name, "set_cooling_availability_schedule", logs, dry_run)
        else:
            patch_field(lines, obj, 17, ALWAYS_OFF_SCHEDULE_NAME, "input_schedule_link", target_name, "set_cooling_availability_off_for_blank_setpoint", logs, dry_run)


def patch_input_data(lines, objects, zone_loads, schedules, schedule_profile, logs, dry_run, remove_lines):
    appended_lines = []
    patch_profile_schedules(lines, objects, schedules, schedule_profile, appended_lines, remove_lines, logs, dry_run)
    patch_setpoint_schedules(lines, objects, schedules, appended_lines, remove_lines, logs, dry_run)
    patch_zone_loads(lines, objects, zone_loads, schedules, logs, dry_run)
    patch_hvac_availability(lines, objects, zone_loads, schedules, appended_lines, remove_lines, logs, dry_run)
    return appended_lines


def patch_output_requests(lines, objects, output_requests, logs, dry_run, remove_lines):
    appended_lines = []
    discovery_run = truthy(os.environ.get("DB_OUTPUT_DISCOVERY_RUN"))

    for request in output_requests:
        object_type = clean(request.get("object_type"))
        variable_or_option = clean(request.get("variable_or_option"))
        action = clean(request.get("script_action")) or clean(request.get("designbuilder_action"))
        target = "{0}:{1}".format(object_type, variable_or_option)

        if object_type == "Output:VariableDictionary" and action == "add_if_discovery_run" and not discovery_run:
            logs.append(log_row("output_request", target, action, "SKIPPED", "Set DB_OUTPUT_DISCOVERY_RUN=1 to add this discovery object."))
            continue

        if object_type == "Output:SQLite":
            sqlite_objects = find_objects_by_type(objects, "Output:SQLite")
            existing_sqlite = sqlite_objects[0] if sqlite_objects else None
            if existing_sqlite is not None:
                for duplicate_sqlite in sqlite_objects[1:]:
                    for line_index in range(duplicate_sqlite["start"], duplicate_sqlite["end"] + 1):
                        remove_lines.add(line_index)
                    logs.append(log_row("output_request", target, "remove_duplicate_output_sqlite", action_status(dry_run), "Removed duplicate Output:SQLite object."))

                current_option = clean(existing_sqlite.get("fields", [{}])[1].get("value")) if len(existing_sqlite.get("fields", [])) > 1 else ""
                if current_option.lower() == variable_or_option.lower():
                    logs.append(log_row("output_request", target, action, "SKIPPED", "Output:SQLite already exists with requested option."))
                    continue
                if replace_object_field(lines, existing_sqlite, 1, variable_or_option):
                    logs.append(log_row("output_request", target, action, action_status(dry_run), "Updated existing Output:SQLite from {0} to {1}.".format(current_option, variable_or_option)))
                else:
                    logs.append(log_row("output_request", target, action, "WARN", "Output:SQLite exists, but option field could not be patched."))
                continue

        if output_exists(objects, request):
            logs.append(log_row("output_request", target, action, "SKIPPED", "Output request already exists."))
            continue

        output_lines = build_output_object(request)
        if not output_lines:
            logs.append(log_row("output_request", target, action, "WARN", "Unsupported output request type."))
            continue
        appended_lines.append("")
        appended_lines.append("! DBWS generated output request: {0}".format(target))
        appended_lines.extend(output_lines)
        logs.append(log_row("output_request", target, action, action_status(dry_run), "Output request will be added if missing."))
    return appended_lines


def summarize(logs, dry_run):
    counts = {}
    for row in logs:
        status = clean(row.get("status"))
        counts[status] = counts.get(status, 0) + 1

    if counts.get("FAIL", 0):
        overall = "FAIL"
    elif counts.get("WARN", 0):
        overall = "WARN"
    elif dry_run:
        overall = "DRY_RUN"
    else:
        overall = "PASS"
    return overall, counts


def write_status(status_path, workspace_root, generated_path, idf_path, patched_idf_path, dry_run, logs, plan, log_path):
    overall, counts = summarize(logs, dry_run)
    write_json(
        status_path,
        {
            "generated_at": now_text(),
            "hook": HOOK_NAME,
            "overall_status": overall,
            "status_counts": counts,
            "workspace_root": workspace_root,
            "active_run": plan.get("active_run", {}),
            "ids": plan.get("ids", {}),
            "idf_path": idf_path,
            "patched_idf_path": safe_rel(patched_idf_path, workspace_root) if patched_idf_path else "",
            "log_path": safe_rel(log_path, workspace_root),
            "notes": [
                "This hook patches generated IDF input data from db_apply_plan when DesignBuilder API assignment is unavailable or unverified.",
                "It creates/replaces planned Schedule:Compact objects, patches mapped loads/setpoints, then applies output requests.",
                "Dry-run mode plans the output patch and writes log/status only; it does not modify the IDF.",
            ],
        },
    )
    return overall


def apply_idf_patch(workspace_root, generated_path, idf_path, lines, remove_lines, appended_lines, dry_run):
    patched_idf_path = os.path.join(generated_path, "patched_input.idf")
    if dry_run:
        return ""

    original_copy_path = os.path.join(generated_path, "source_input_before_energy_simulation.idf")
    input_is_source_copy = os.path.normcase(os.path.abspath(idf_path)) == os.path.normcase(os.path.abspath(original_copy_path))
    if not input_is_source_copy:
        shutil.copyfile(idf_path, original_copy_path)

    final_lines = []
    for line_index, line in enumerate(lines):
        if line_index not in remove_lines:
            final_lines.append(line)
    final_lines.extend(appended_lines)

    if not input_is_source_copy:
        write_text_lines(idf_path, final_lines)
    write_text_lines(patched_idf_path, final_lines)
    return patched_idf_path


def run_before_energy_simulation(workspace_root=None, idf_path=None, dry_run=None, apply=False):
    workspace_root = find_workspace_root(workspace_root)
    active_run, generated_path, plan, output_requests, zone_loads, schedules, schedule_profile, template_links = load_apply_package(workspace_root)
    api_env, _active_bldg = get_designbuilder_api()

    if dry_run is None:
        dry_run = api_env is None and not apply

    idf_path = resolve_idf_path(workspace_root, plan, idf_path)
    if not idf_path or not os.path.isfile(idf_path):
        raise RuntimeError("Cannot find generated IDF path. Run inside DesignBuilder or pass --idf.")

    lines = read_text_lines(idf_path)
    objects = parse_idf_objects(lines)
    logs = [
        log_row(
            "hook",
            safe_rel(generated_path, workspace_root),
            "load_idf_and_apply_plan",
            "PASS",
            "Loaded IDF {0} with {1} parsed objects for case {2}.".format(idf_path, len(objects), clean(active_run.get("active_case_id"))),
        )
    ]

    remove_lines = set()
    adiabatic_append_lines = prepare_adiabatic_handoff_construction(lines, objects, generated_path, logs, dry_run)
    input_append_lines = patch_input_data(lines, objects, zone_loads, schedules, schedule_profile, logs, dry_run, remove_lines)
    output_append_lines = patch_output_requests(lines, objects, output_requests, logs, dry_run, remove_lines)
    patched_idf_path = apply_idf_patch(
        workspace_root,
        generated_path,
        idf_path,
        lines,
        remove_lines,
        adiabatic_append_lines + input_append_lines + output_append_lines,
        dry_run,
    )

    suffix = "_dry_run" if dry_run else ""
    log_path = os.path.join(generated_path, "db_before_energy_simulation_log{0}.csv".format(suffix))
    status_path = os.path.join(generated_path, "db_before_energy_simulation_status{0}.json".format(suffix))
    write_csv(log_path, logs)
    write_status(status_path, workspace_root, generated_path, idf_path, patched_idf_path, dry_run, logs, plan, log_path)
    return status_path


def before_energy_simulation():
    try:
        run_before_energy_simulation()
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
        log_path = os.path.join(generated_path, "db_before_energy_simulation_log.csv")
        status_path = os.path.join(generated_path, "db_before_energy_simulation_status.json")
        error_log = [log_row("hook", "before_energy_simulation", "exception", "FAIL", traceback.format_exc())]
        write_csv(log_path, error_log)
        write_json(
            status_path,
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
    parser = argparse.ArgumentParser(description="Patch generated EnergyPlus output requests before simulation.")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--idf", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    status_path = run_before_energy_simulation(args.workspace, args.idf, dry_run=args.dry_run or None, apply=args.apply)
    status = read_json(status_path)
    print("status={0}".format(status.get("overall_status")))
    print("status_file={0}".format(status_path))
    for key in sorted(status.get("status_counts", {})):
        print("{0}={1}".format(key.lower(), status["status_counts"][key]))
    return 0 if status.get("overall_status") in ("PASS", "WARN", "DRY_RUN") else 1


if __name__ == "__main__":
    sys.exit(main())
