"""Temporary DesignBuilder discovery hook for zone attributes and schedule tables.

Paste/run this script in DesignBuilder before treating before_energy_idf_generation.py
as a full apply hook. It does not change model data. It only reads candidate
attributes/tables and writes discovery reports into the active run folder.
"""

from __future__ import print_function

import argparse
import csv
import datetime
import json
import os
import sys
import traceback


DEFAULT_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace"
HOOK_NAME = "discover_designbuilder_attributes"

ATTRIBUTE_FIELDS = [
    "timestamp",
    "hook",
    "case_id",
    "idf_zone_name",
    "source_field",
    "load_type",
    "candidate_attribute",
    "object_level",
    "status",
    "current_value",
    "target_value",
    "unit",
    "message",
]

TABLE_FIELDS = [
    "timestamp",
    "hook",
    "case_id",
    "schedule_id",
    "source_field",
    "target_schedule_name",
    "candidate_table_name",
    "object_level",
    "status",
    "saved_table_path",
    "message",
]

LINK_FIELDS = [
    "timestamp",
    "hook",
    "case_id",
    "source_kind",
    "source_name",
    "source_table",
    "source_id",
    "source_row_name",
    "link_group",
    "link_field",
    "link_value",
    "target_table",
    "target_match_status",
    "target_id",
    "target_name",
    "object_level",
    "status",
    "message",
]

STATUS_FIELDS = [
    "timestamp",
    "hook",
    "overall_status",
    "attribute_report",
    "schedule_table_report",
    "status_counts",
    "notes",
]

CANDIDATE_ATTRIBUTES = {
    "people_per_m2": ["OccupancyValue"],
    "lighting_w_m2": [
        "LightingPowerDensity",
        "LightingPowerPerArea",
        "LightingPower",
        "LightingValue",
        "LightingPowerValue",
        "LightingLevel",
        "LightingGain",
        "LightingWattsPerArea",
        "LightingWPerM2",
        "LPD",
        "LightPowerDensity",
        "LightPowerPerArea",
        "LightValue",
        "LightsValue",
        "LightsPowerDensity",
        "LightsPowerPerArea",
        "GeneralLightingValue",
        "GeneralLightingPowerDensity",
        "AreaLightingPowerDensity",
    ],
    "equipment_w_m2": [
        "EquipmentPowerDensity",
        "EquipmentPowerPerArea",
        "EquipmentPower",
        "EquipmentValue",
        "EquipmentGain",
    ],
    "infiltration_ach": [
        "InfiltrationAirChangesPerHour",
        "InfiltrationACH",
        "InfiltrationRate",
        "InfiltrationValue",
        "AirChangesPerHour",
    ],
    "heating_setpoint_c": ["HeatingDesignSetPointTemperature"],
    "cooling_setpoint_c": ["ActiveCoolingDesignSetPointTemperature"],
}

GENERIC_SCHEDULE_TABLE_NAMES = [
    "Schedules",
    "Schedule",
    "ActivitySchedules",
    "CompactSchedules",
    "OperationSchedules",
    "Profiles",
]

EXTRA_DESIGNBUILDER_TABLE_NAMES = [
    "Activities",
    "Activity",
    "ActivityTemplates",
    "Activity Templates",
    "ActivityData",
    "Lighting",
    "LightingTemplates",
    "Lighting Templates",
    "LightingData",
    "ElectricLighting",
    "Equipment",
    "EquipmentTemplates",
    "Equipment Templates",
    "EquipmentData",
    "Gains",
    "InternalGains",
    "Internal Gains",
    "Infiltration",
    "Ventilation",
    "NaturalVentilation",
    "HVAC",
    "HVACTemplates",
    "HVAC Templates",
    "Systems",
    "SystemTemplates",
]

ZONE_LINK_ATTRIBUTE_CANDIDATES = [
    {
        "link_group": "activity_template",
        "target_tables": ["ActivityTemplates"],
        "attributes": [
            "ActivityTemplate",
            "ActivityTemplateId",
            "ActivityTemplateID",
            "ActivityTemplateName",
            "ActivityTemplateReference",
            "Activity",
            "ActivityId",
            "ActivityID",
            "ActivityName",
            "ActivityData",
            "ActivityDataId",
            "ActivityDataID",
        ],
    },
    {
        "link_group": "lighting_template",
        "target_tables": ["LightingTemplates"],
        "attributes": [
            "LightingTemplate",
            "LightingTemplateId",
            "LightingTemplateID",
            "LightingTemplateName",
            "LightingTemplateReference",
            "Lighting",
            "LightingId",
            "LightingID",
            "LightingData",
            "LightingDataId",
            "LightingDataID",
        ],
    },
    {
        "link_group": "schedule_or_profile",
        "target_tables": ["Schedules", "Profiles"],
        "attributes": [
            "OccupancySchedule",
            "OccupancyScheduleId",
            "OccupancyScheduleID",
            "EquipmentSchedule",
            "EquipmentScheduleId",
            "EquipmentScheduleID",
            "FluorescentLightingSchedule",
            "FluorescentLightingScheduleId",
            "FluorescentLightingScheduleID",
            "LightingSchedule",
            "LightingScheduleId",
            "LightingScheduleID",
            "NaturalVentilationSchedule",
            "MechanicalVentilationSchedule",
            "CloSchedule",
        ],
    },
]

TEMPLATE_TABLES_TO_INDEX = ["ActivityTemplates", "LightingTemplates", "Schedules", "Profiles"]


def now_text():
    return datetime.datetime.now().isoformat().split(".")[0]


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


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
        return list(reader)


def write_csv(path, fieldnames, rows):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def get_designbuilder_api():
    return globals().get("api_environment"), globals().get("active_building")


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
    if active_bldg is not None:
        return [active_bldg]
    if api_env is None:
        return []
    site = getattr(api_env, "Site", None)
    if site is None:
        return []
    return to_list(getattr(site, "Buildings", None))


def get_site(api_env):
    if api_env is None:
        return None
    return getattr(api_env, "Site", None)


def find_zone_by_idf_name(buildings, idf_zone_name):
    idf_zone_name = clean(idf_zone_name)
    if not idf_zone_name:
        return None

    for building in buildings:
        getter = getattr(building, "GetZoneFromIdfName", None)
        if getter is not None:
            try:
                zone = getter(idf_zone_name)
                if zone is not None:
                    return zone
            except Exception:
                pass

    for building in buildings:
        for block in to_list(getattr(building, "BuildingBlocks", None)):
            for zone in to_list(getattr(block, "Zones", None)):
                for field_name in ("IdfName", "IDFName", "Name"):
                    if clean(getattr(zone, field_name, "")) == idf_zone_name:
                        return zone
                getter = getattr(zone, "GetAttribute", None)
                if getter is not None:
                    try:
                        if clean(getter("IDFName")) == idf_zone_name:
                            return zone
                    except Exception:
                        pass
    return None


def object_label(obj):
    if obj is None:
        return "missing"
    try:
        name = clean(getattr(obj, "Name", ""))
        if name:
            return name
    except Exception:
        pass
    return obj.__class__.__name__


def read_attribute(target, attribute_name):
    if target is None:
        return "MISSING_OBJECT", "", "Target object is missing."
    getter = getattr(target, "GetAttribute", None)
    if getter is None:
        return "NO_GET_ATTRIBUTE", "", "Target object has no GetAttribute method."
    try:
        value = getter(attribute_name)
        return "READ_OK", clean(value), "Attribute read succeeded."
    except Exception as exc:
        return "READ_FAIL", "", str(exc)


def load_apply_package(workspace_root):
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    generated_path = os.path.join(workspace_root, "07_runs", batch_id, run_id, "generated")
    plan = read_json(os.path.join(generated_path, "db_apply_plan.json"))
    zone_loads = read_csv_rows(os.path.join(workspace_root, plan["outputs"]["zone_loads"]))
    schedules = read_csv_rows(os.path.join(workspace_root, plan["outputs"]["schedules"]))
    return active_run, generated_path, plan, zone_loads, schedules


def unique_attribute_targets(zone_loads, schedules):
    rows = []
    seen = set()

    for row in zone_loads:
        source_field = clean(row.get("source_value_field"))
        key = (clean(row.get("idf_zone_name")), source_field, clean(row.get("load_type")))
        if source_field in CANDIDATE_ATTRIBUTES and key not in seen:
            seen.add(key)
            rows.append(
                {
                    "idf_zone_name": key[0],
                    "source_field": source_field,
                    "load_type": key[2],
                    "target_value": clean(row.get("target_value")),
                    "unit": clean(row.get("unit")),
                }
            )

    for row in schedules:
        source_field = clean(row.get("source_field"))
        key = (clean(row.get("idf_zone_name")), source_field, "setpoint")
        if source_field in CANDIDATE_ATTRIBUTES and key not in seen:
            seen.add(key)
            rows.append(
                {
                    "idf_zone_name": key[0],
                    "source_field": source_field,
                    "load_type": "setpoint",
                    "target_value": clean(row.get("target_value")),
                    "unit": clean(row.get("unit")),
                }
            )
    return rows


def discover_attributes(case_id, zone_loads, schedules, buildings, dry_run):
    rows = []
    for target in unique_attribute_targets(zone_loads, schedules):
        idf_zone_name = clean(target.get("idf_zone_name"))
        source_field = clean(target.get("source_field"))
        zone = None if dry_run else find_zone_by_idf_name(buildings, idf_zone_name)
        for attribute_name in CANDIDATE_ATTRIBUTES.get(source_field, []):
            if dry_run:
                status, current_value, message = "DRY_RUN", "", "DesignBuilder API is not available."
            else:
                status, current_value, message = read_attribute(zone, attribute_name)
            rows.append(
                {
                    "timestamp": now_text(),
                    "hook": HOOK_NAME,
                    "case_id": case_id,
                    "idf_zone_name": idf_zone_name,
                    "source_field": source_field,
                    "load_type": clean(target.get("load_type")),
                    "candidate_attribute": attribute_name,
                    "object_level": "Zone:{0}".format(object_label(zone)) if zone is not None else "Zone",
                    "status": status,
                    "current_value": current_value,
                    "target_value": clean(target.get("target_value")),
                    "unit": clean(target.get("unit")),
                    "message": message,
                }
            )
    return rows


def candidate_schedule_tables(schedules):
    names = []
    seen = set()
    for row in schedules:
        for value in (row.get("target_schedule_name"), row.get("schedule_id")):
            name = clean(value)
            if name and name not in seen:
                seen.add(name)
                names.append(name)
    for name in GENERIC_SCHEDULE_TABLE_NAMES:
        if name not in seen:
            seen.add(name)
            names.append(name)
    for name in EXTRA_DESIGNBUILDER_TABLE_NAMES:
        if name not in seen:
            seen.add(name)
            names.append(name)
    return names


def get_table(target, table_name):
    if target is None:
        return None, "Target object is missing."
    getter = getattr(target, "GetTable", None)
    if getter is None:
        return None, "Target object has no GetTable method."
    try:
        table = getter(table_name)
        if table is None:
            return None, "GetTable returned empty."
        return table, "Table read succeeded."
    except Exception as exc:
        return None, str(exc)


def save_table_if_possible(table, save_path):
    saver = getattr(table, "SaveToFile", None)
    if saver is None:
        return "", "Table has no SaveToFile method."
    try:
        parent = os.path.dirname(save_path)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        saver(save_path)
        return save_path, "Table saved for format review."
    except Exception as exc:
        return "", str(exc)


def designbuilder_table_dump_path(generated_path, table_name):
    dump_dir = os.path.join(generated_path, "db_schedule_table_dumps")
    exact_name = "Site__{0}.txt".format(table_name).replace("\\", "_").replace("/", "_").replace(":", "_")
    exact_path = os.path.join(dump_dir, exact_name)
    if os.path.isfile(exact_path):
        return exact_path
    if not os.path.isdir(dump_dir):
        return ""
    suffix = "__{0}.txt".format(table_name)
    for name in os.listdir(dump_dir):
        if name.endswith(suffix):
            return os.path.join(dump_dir, name)
    return ""


def split_designbuilder_table_line(line):
    parts = line.rstrip("\r\n").split("#")
    if parts and not clean(parts[0]):
        parts = parts[1:]
    return [clean(part) for part in parts]


def read_designbuilder_table(path, selected_fields=None, max_rows=None):
    headers = []
    rows = []
    if not path or not os.path.isfile(path):
        return headers, rows

    selected = None
    if selected_fields:
        selected = set(selected_fields)

    with open(path, "r") as handle:
        for line in handle:
            fields = split_designbuilder_table_line(line)
            if fields and fields[0] == "Id" and "Name" in fields:
                headers = fields
                break

        if not headers:
            return headers, rows

        for line in handle:
            values = split_designbuilder_table_line(line)
            if not values or len(values) < 2:
                continue

            row = {}
            for index, header in enumerate(headers):
                if selected is not None and header not in selected:
                    continue
                row[header] = values[index] if index < len(values) else ""
            rows.append(row)
            if max_rows is not None and len(rows) >= max_rows:
                break

    return headers, rows


def load_designbuilder_table_indexes(generated_path):
    indexes = {}
    for table_name in TEMPLATE_TABLES_TO_INDEX:
        path = designbuilder_table_dump_path(generated_path, table_name)
        headers, rows = read_designbuilder_table(path, selected_fields=["Id", "Name"])
        by_id = {}
        by_name = {}
        for row in rows:
            row_id = clean(row.get("Id"))
            row_name = clean(row.get("Name"))
            if row_id:
                by_id[row_id] = row_name
            if row_name:
                by_name[row_name] = row_id
        indexes[table_name] = {
            "path": path,
            "headers": headers,
            "by_id": by_id,
            "by_name": by_name,
        }
    return indexes


def is_unknown_value(value):
    value = clean(value)
    return value in ("", "UNKNOWN", "None", "NONE", "null", "NULL")


def match_table_reference(value, table_indexes, target_tables):
    value = clean(value).lstrip("#")
    if is_unknown_value(value):
        return "", "NO_VALUE", "", ""

    for table_name in target_tables:
        index = table_indexes.get(table_name, {})
        by_id = index.get("by_id", {})
        by_name = index.get("by_name", {})
        if value in by_id:
            return table_name, "MATCH_BY_ID", value, by_id.get(value, "")
        if value in by_name:
            return table_name, "MATCH_BY_NAME", by_name.get(value, ""), value
    return target_tables[0] if target_tables else "", "NO_MATCH", "", ""


def object_reference_values(value):
    if value is None:
        return "", ""
    if isinstance(value, (str, int, float, bool)):
        return clean(value), ""

    ref_id = ""
    ref_name = ""
    for field_name in ("Id", "ID", "id"):
        try:
            ref_id = clean(getattr(value, field_name, ""))
            if ref_id:
                break
        except Exception:
            pass
    for field_name in ("Name", "name"):
        try:
            ref_name = clean(getattr(value, field_name, ""))
            if ref_name:
                break
        except Exception:
            pass
    if not ref_id and not ref_name:
        ref_name = clean(value)
    return ref_id, ref_name


def read_member_reference(target, member_name):
    if target is None:
        return "MISSING_OBJECT", "", "", "Target object is missing."
    if not hasattr(target, member_name):
        return "NO_MEMBER", "", "", "Target object has no {0} member.".format(member_name)
    try:
        value = getattr(target, member_name)
        ref_id, ref_name = object_reference_values(value)
        return "READ_OK", ref_id, ref_name, "Member read succeeded."
    except Exception as exc:
        return "READ_FAIL", "", "", str(exc)


def unique_zone_names(zone_loads, schedules):
    names = []
    seen = set()
    for source_rows in (zone_loads, schedules):
        for row in source_rows:
            idf_zone_name = clean(row.get("idf_zone_name"))
            if idf_zone_name and idf_zone_name not in seen:
                seen.add(idf_zone_name)
                names.append(idf_zone_name)
    return names


def discover_zone_link_attributes(case_id, zone_loads, schedules, buildings, table_indexes, dry_run):
    rows = []
    for idf_zone_name in unique_zone_names(zone_loads, schedules):
        zone = None if dry_run else find_zone_by_idf_name(buildings, idf_zone_name)
        object_level = "Zone:{0}".format(object_label(zone)) if zone is not None else "Zone"
        for group in ZONE_LINK_ATTRIBUTE_CANDIDATES:
            for attribute_name in group["attributes"]:
                if dry_run:
                    status, value, message = "DRY_RUN", "", "DesignBuilder API is not available."
                else:
                    status, value, message = read_attribute(zone, attribute_name)

                target_table, match_status, target_id, target_name = match_table_reference(
                    value, table_indexes, group["target_tables"]
                )
                rows.append(
                    {
                        "timestamp": now_text(),
                        "hook": HOOK_NAME,
                        "case_id": case_id,
                        "source_kind": "zone_attribute",
                        "source_name": idf_zone_name,
                        "source_table": "",
                        "source_id": "",
                        "source_row_name": "",
                        "link_group": group["link_group"],
                        "link_field": attribute_name,
                        "link_value": value,
                        "target_table": target_table,
                        "target_match_status": match_status,
                        "target_id": target_id,
                        "target_name": target_name,
                        "object_level": object_level,
                        "status": status,
                        "message": message,
                    }
                )

                if dry_run:
                    member_status, ref_id, ref_name, member_message = (
                        "DRY_RUN",
                        "",
                        "",
                        "DesignBuilder API is not available.",
                    )
                else:
                    member_status, ref_id, ref_name, member_message = read_member_reference(zone, attribute_name)

                member_value = ref_id or ref_name
                target_table, match_status, target_id, target_name = match_table_reference(
                    member_value, table_indexes, group["target_tables"]
                )
                rows.append(
                    {
                        "timestamp": now_text(),
                        "hook": HOOK_NAME,
                        "case_id": case_id,
                        "source_kind": "zone_member",
                        "source_name": idf_zone_name,
                        "source_table": "",
                        "source_id": ref_id,
                        "source_row_name": ref_name,
                        "link_group": group["link_group"],
                        "link_field": attribute_name,
                        "link_value": member_value,
                        "target_table": target_table,
                        "target_match_status": match_status,
                        "target_id": target_id,
                        "target_name": target_name,
                        "object_level": object_level,
                        "status": member_status,
                        "message": member_message,
                    }
                )
    return rows


def discover_template_schema_links(case_id, generated_path, table_indexes):
    rows = []

    for table_name in ("ActivityTemplates", "LightingTemplates"):
        headers = table_indexes.get(table_name, {}).get("headers", [])
        for field_name in headers:
            if not field_name.endswith("Schedule"):
                continue
            target_table = "Schedules"
            target_exists = bool(table_indexes.get(target_table, {}).get("headers"))
            rows.append(
                {
                    "timestamp": now_text(),
                    "hook": HOOK_NAME,
                    "case_id": case_id,
                    "source_kind": "table_schema",
                    "source_name": table_name,
                    "source_table": table_name,
                    "source_id": "",
                    "source_row_name": "",
                    "link_group": "template_to_schedule",
                    "link_field": field_name,
                    "link_value": "",
                    "target_table": target_table,
                    "target_match_status": "LINK_FIELD_FOUND" if target_exists else "TARGET_TABLE_MISSING",
                    "target_id": "",
                    "target_name": "",
                    "object_level": "Site",
                    "status": "READ_OK" if headers else "READ_FAIL",
                    "message": "Template field stores a schedule id/name reference.",
                }
            )

    schedule_headers = table_indexes.get("Schedules", {}).get("headers", [])
    profile_exists = bool(table_indexes.get("Profiles", {}).get("headers"))
    monthly_fields = []
    for month in ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"):
        for day in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"):
            monthly_fields.append("{0}{1}".format(month, day))
    if any(field_name in schedule_headers for field_name in monthly_fields):
        rows.append(
            {
                "timestamp": now_text(),
                "hook": HOOK_NAME,
                "case_id": case_id,
                "source_kind": "table_schema",
                "source_name": "Schedules",
                "source_table": "Schedules",
                "source_id": "",
                "source_row_name": "",
                "link_group": "schedule_to_profile",
                "link_field": "JanMon..DecSun",
                "link_value": "",
                "target_table": "Profiles",
                "target_match_status": "LINK_FIELD_FOUND" if profile_exists else "TARGET_TABLE_MISSING",
                "target_id": "",
                "target_name": "",
                "object_level": "Site",
                "status": "READ_OK",
                "message": "Monthly day columns store profile id/name references.",
            }
        )

    for field_name in ("HeatingDesignDay", "CoolingDesignDay"):
        if field_name in schedule_headers:
            rows.append(
                {
                    "timestamp": now_text(),
                    "hook": HOOK_NAME,
                    "case_id": case_id,
                    "source_kind": "table_schema",
                    "source_name": "Schedules",
                    "source_table": "Schedules",
                    "source_id": "",
                    "source_row_name": "",
                    "link_group": "schedule_to_profile",
                    "link_field": field_name,
                    "link_value": "",
                    "target_table": "Profiles",
                    "target_match_status": "LINK_FIELD_FOUND" if profile_exists else "TARGET_TABLE_MISSING",
                    "target_id": "",
                    "target_name": "",
                    "object_level": "Site",
                    "status": "READ_OK",
                    "message": "Design day field stores a profile id/name reference.",
                }
            )
    return rows


def discover_planned_schedule_name_links(case_id, schedules, table_indexes):
    rows = []
    seen = set()
    for row in schedules:
        target_schedule_name = clean(row.get("target_schedule_name"))
        if not target_schedule_name or target_schedule_name in seen:
            continue
        seen.add(target_schedule_name)
        target_table, match_status, target_id, target_name = match_table_reference(
            target_schedule_name, table_indexes, ["Schedules", "Profiles"]
        )
        rows.append(
            {
                "timestamp": now_text(),
                "hook": HOOK_NAME,
                "case_id": case_id,
                "source_kind": "planned_schedule_name",
                "source_name": target_schedule_name,
                "source_table": "schedules_to_apply.csv",
                "source_id": clean(row.get("schedule_id")),
                "source_row_name": target_schedule_name,
                "link_group": "planned_schedule_to_db_table",
                "link_field": "target_schedule_name",
                "link_value": target_schedule_name,
                "target_table": target_table,
                "target_match_status": match_status,
                "target_id": target_id,
                "target_name": target_name,
                "object_level": "Site",
                "status": "READ_OK",
                "message": "Checks whether the planned workspace schedule already exists in DesignBuilder tables.",
            }
        )
    return rows


def discover_template_links(case_id, generated_path, zone_loads, schedules, buildings, dry_run):
    table_indexes = load_designbuilder_table_indexes(generated_path)
    rows = []
    rows.extend(discover_zone_link_attributes(case_id, zone_loads, schedules, buildings, table_indexes, dry_run))
    rows.extend(discover_template_schema_links(case_id, generated_path, table_indexes))
    rows.extend(discover_planned_schedule_name_links(case_id, schedules, table_indexes))
    return rows


def discover_schedule_tables(case_id, workspace_root, generated_path, schedules, api_env, buildings, dry_run):
    rows = []
    site = get_site(api_env)
    objects = []
    if site is not None:
        objects.append(("Site", site))
    for index, building in enumerate(buildings):
        objects.append(("Building_{0}".format(index + 1), building))

    names = candidate_schedule_tables(schedules)
    schedule_lookup = {}
    schedule_id_rows = {}
    for row in schedules:
        target_schedule_name = clean(row.get("target_schedule_name"))
        schedule_id = clean(row.get("schedule_id"))
        if target_schedule_name:
            schedule_lookup[target_schedule_name] = row
        if schedule_id and schedule_id not in schedule_id_rows:
            schedule_id_rows[schedule_id] = {
                "schedule_id": schedule_id,
                "source_field": "",
                "target_schedule_name": schedule_id,
            }

    table_dump_dir = os.path.join(generated_path, "db_schedule_table_dumps")
    for table_name in names:
        source_row = schedule_lookup.get(table_name, schedule_id_rows.get(table_name, {}))
        if dry_run:
            rows.append(
                {
                    "timestamp": now_text(),
                    "hook": HOOK_NAME,
                    "case_id": case_id,
                    "schedule_id": clean(source_row.get("schedule_id")),
                    "source_field": clean(source_row.get("source_field")),
                    "target_schedule_name": clean(source_row.get("target_schedule_name")) or table_name,
                    "candidate_table_name": table_name,
                    "object_level": "Site/Building",
                    "status": "DRY_RUN",
                    "saved_table_path": "",
                    "message": "DesignBuilder API is not available.",
                }
            )
            continue

        if not objects:
            rows.append(
                {
                    "timestamp": now_text(),
                    "hook": HOOK_NAME,
                    "case_id": case_id,
                    "schedule_id": clean(source_row.get("schedule_id")),
                    "source_field": clean(source_row.get("source_field")),
                    "target_schedule_name": clean(source_row.get("target_schedule_name")) or table_name,
                    "candidate_table_name": table_name,
                    "object_level": "Site/Building",
                    "status": "NO_OBJECTS",
                    "saved_table_path": "",
                    "message": "No Site/Building objects available.",
                }
            )
            continue

        for object_level, obj in objects:
            table, message = get_table(obj, table_name)
            if table is None:
                rows.append(
                    {
                        "timestamp": now_text(),
                        "hook": HOOK_NAME,
                        "case_id": case_id,
                        "schedule_id": clean(source_row.get("schedule_id")),
                        "source_field": clean(source_row.get("source_field")),
                        "target_schedule_name": clean(source_row.get("target_schedule_name")) or table_name,
                        "candidate_table_name": table_name,
                        "object_level": object_level,
                        "status": "READ_FAIL",
                        "saved_table_path": "",
                        "message": message,
                    }
                )
                continue

            dump_name = "{0}__{1}.txt".format(object_level, table_name).replace("\\", "_").replace("/", "_").replace(":", "_")
            dump_path = os.path.join(table_dump_dir, dump_name)
            saved_path, save_message = save_table_if_possible(table, dump_path)
            rows.append(
                {
                    "timestamp": now_text(),
                    "hook": HOOK_NAME,
                    "case_id": case_id,
                    "schedule_id": clean(source_row.get("schedule_id")),
                    "source_field": clean(source_row.get("source_field")),
                    "target_schedule_name": clean(source_row.get("target_schedule_name")) or table_name,
                    "candidate_table_name": table_name,
                    "object_level": object_level,
                    "status": "READ_OK",
                    "saved_table_path": safe_rel(saved_path, workspace_root) if saved_path else "",
                    "message": "{0} {1}".format(message, save_message),
                }
            )
    return rows


def summarize(attribute_rows, table_rows, link_rows, dry_run):
    counts = {}
    for row in attribute_rows + table_rows + link_rows:
        status = clean(row.get("status"))
        counts[status] = counts.get(status, 0) + 1

    if dry_run:
        overall = "DRY_RUN"
    elif counts.get("READ_OK", 0):
        overall = "PASS"
    else:
        overall = "WARN"
    return overall, counts


def run_discovery(workspace_root=None, dry_run=None):
    workspace_root = find_workspace_root(workspace_root)
    active_run, generated_path, plan, zone_loads, schedules = load_apply_package(workspace_root)
    api_env, active_bldg = get_designbuilder_api()
    buildings = get_buildings(api_env, active_bldg)
    if dry_run is None:
        dry_run = api_env is None or not buildings

    case_id = clean(plan.get("ids", {}).get("case_id")) or clean(active_run.get("active_case_id"))
    attribute_rows = discover_attributes(case_id, zone_loads, schedules, buildings, dry_run)
    table_rows = discover_schedule_tables(case_id, workspace_root, generated_path, schedules, api_env, buildings, dry_run)
    link_rows = discover_template_links(case_id, generated_path, zone_loads, schedules, buildings, dry_run)

    suffix = "_dry_run" if dry_run else ""
    attribute_report = os.path.join(generated_path, "db_attribute_discovery_report{0}.csv".format(suffix))
    table_report = os.path.join(generated_path, "db_schedule_table_discovery_report{0}.csv".format(suffix))
    link_report = os.path.join(generated_path, "db_template_link_discovery_report{0}.csv".format(suffix))
    status_path = os.path.join(generated_path, "db_discovery_status{0}.json".format(suffix))
    write_csv(attribute_report, ATTRIBUTE_FIELDS, attribute_rows)
    write_csv(table_report, TABLE_FIELDS, table_rows)
    write_csv(link_report, LINK_FIELDS, link_rows)

    overall, counts = summarize(attribute_rows, table_rows, link_rows, dry_run)
    write_json(
        status_path,
        {
            "generated_at": now_text(),
            "hook": HOOK_NAME,
            "overall_status": overall,
            "status_counts": counts,
            "active_run": plan.get("active_run", {}),
            "ids": plan.get("ids", {}),
            "attribute_report": safe_rel(attribute_report, workspace_root),
            "schedule_table_report": safe_rel(table_report, workspace_root),
            "template_link_report": safe_rel(link_report, workspace_root),
            "notes": [
                "READ_OK means the attribute/table can be read from the current DesignBuilder model.",
                "This discovery script does not set model values.",
                "The template link report probes Zone to template attributes and table-level links between ActivityTemplates, LightingTemplates, Schedules, and Profiles.",
                "Use the reports to update before_energy_idf_generation.py with confirmed mappings.",
            ],
        },
    )
    return status_path


def before_energy_idf_generation():
    try:
        run_discovery()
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
        status_path = os.path.join(generated_path, "db_discovery_status.json")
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
    parser = argparse.ArgumentParser(description="Dry-run DesignBuilder attribute/table discovery.")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    status_path = run_discovery(args.workspace, dry_run=args.dry_run)
    status = read_json(status_path)
    print("status={0}".format(status.get("overall_status")))
    print("status_file={0}".format(status_path))
    for key in sorted(status.get("status_counts", {})):
        print("{0}={1}".format(key.lower(), status["status_counts"][key]))
    return 0 if status.get("overall_status") in ("PASS", "WARN", "DRY_RUN") else 1


if __name__ == "__main__":
    sys.exit(main())
