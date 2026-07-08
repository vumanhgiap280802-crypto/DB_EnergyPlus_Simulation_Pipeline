"""Build model-specific mapping CSV files from normalized data and IDF inventory.

The generated files live in 05_models/<model_id>/mappings_model. They connect
dataset rows to actual IDF objects for one model without hard-coding zone names
or object counts inside the script.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path


LOAD_TARGETS = [
    {
        "load_type": "people",
        "apply_column": "apply_people",
        "target_object_type": "People",
        "value_field": "people_per_m2",
        "target_value_field": "People per Zone Floor Area",
        "unit": "people/m2",
    },
    {
        "load_type": "lights",
        "apply_column": "apply_lights",
        "target_object_type": "Lights",
        "value_field": "lighting_w_m2",
        "target_value_field": "Watts per Zone Floor Area",
        "unit": "W/m2",
    },
    {
        "load_type": "equipment",
        "apply_column": "apply_equipment",
        "target_object_type": "OtherEquipment",
        "value_field": "equipment_w_m2",
        "target_value_field": "Watts per Zone Floor Area",
        "unit": "W/m2",
    },
    {
        "load_type": "infiltration",
        "apply_column": "apply_infiltration",
        "target_object_type": "ZoneInfiltration:DesignFlowRate",
        "value_field": "infiltration_ach",
        "target_value_field": "Air Changes per Hour",
        "unit": "ACH",
    },
    {
        "load_type": "fresh_air",
        "apply_column": "apply_people",
        "target_object_type": "DesignSpecification:OutdoorAir",
        "value_field": "fresh_air_l_s_person",
        "target_value_field": "Outdoor Air Flow per Person",
        "unit": "L/s-person",
    },
]

PROFILE_SCHEDULE_USES = [
    ("occupancy", "occupancy_fraction"),
    ("lighting", "lighting_fraction"),
    ("equipment", "equipment_fraction"),
    ("cooling_availability", "cooling_available_fraction"),
    ("dhw", "dhw_fraction"),
]


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def truthy(value: str) -> bool:
    return value.strip().lower() in {"yes", "true", "1", "y"}


def clean(value: str | None) -> str:
    return (value or "").strip()


def norm(value: str | None) -> str:
    return clean(value).lower()


def norm_object_type(value: str | None) -> str:
    return norm(value).replace(" ", "")


def source_exists(path: Path) -> str:
    return "yes" if path.is_file() and path.stat().st_size > 0 else "no"


def load_zone_aliases(normalized_dir: Path) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for row in read_csv(normalized_dir / "zone_name_aliases.csv"):
        source = clean(
            row.get("source_idf_zone_name")
            or row.get("source_zone_name")
            or row.get("from_idf_zone_name")
        )
        target = clean(
            row.get("target_idf_zone_name")
            or row.get("canonical_idf_zone_name")
            or row.get("to_idf_zone_name")
        )
        if source and target and source != target:
            aliases[source] = target
    return aliases


def apply_zone_aliases(rows: list[dict[str, str]], aliases: dict[str, str]) -> list[dict[str, str]]:
    if not aliases:
        return rows

    ordered_aliases = sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True)
    aliased_rows: list[dict[str, str]] = []
    for row in rows:
        aliased_row: dict[str, str] = {}
        for key, value in row.items():
            text = clean(value)
            for source, target in ordered_aliases:
                text = text.replace(source, target)
            aliased_row[key] = text
        aliased_rows.append(aliased_row)
    return aliased_rows


def find_registry_row(workspace: Path, registry_name: str, key_column: str, key_value: str) -> dict[str, str]:
    rows = read_csv(workspace / "03_registries" / registry_name)
    for row in rows:
        if row.get(key_column) == key_value:
            return row
    raise ValueError(f"{key_value} not found in {registry_name}")


def resolve_paths(workspace: Path, model_id: str, dataset_id: str) -> tuple[Path, Path, Path, Path]:
    model_row = find_registry_row(workspace, "model_registry.csv", "model_id", model_id)
    dataset_row = find_registry_row(workspace, "dataset_registry.csv", "dataset_id", dataset_id)
    model_dir = workspace / model_row["model_path"]
    dataset_dir = workspace / dataset_row["dataset_path"]
    normalized_dir = dataset_dir / "normalized"
    inventory_dir = model_dir / "inventory" / "baseline"
    mappings_dir = model_dir / "mappings_model"
    return normalized_dir, inventory_dir, mappings_dir, model_dir


def map_by_key(rows: list[dict[str, str]], key: str) -> dict[str, dict[str, str]]:
    return {clean(row.get(key)): row for row in rows if clean(row.get(key))}


def find_load_object(
    load_inventory: list[dict[str, str]],
    target_object_type: str,
    zone_name: str,
) -> dict[str, str] | None:
    target = norm_object_type(target_object_type)
    zone = norm(zone_name)
    for row in load_inventory:
        object_type = norm_object_type(row.get("object_type"))
        row_zone = norm(row.get("zone_name"))
        object_name = norm(row.get("object_name"))
        if object_type == target and (row_zone == zone or zone in object_name):
            return row
    return None


def output_frequency_matches(left: str, right: str) -> bool:
    left_norm = norm(left)
    right_norm = norm(right)
    return not left_norm or not right_norm or left_norm == right_norm


def output_exists(
    output_inventory: list[dict[str, str]],
    object_type: str,
    key_value: str,
    variable_or_option: str,
    frequency: str,
) -> bool:
    requested_type = norm_object_type(object_type)
    requested_key = norm(key_value)
    requested_name = norm(variable_or_option)
    for row in output_inventory:
        row_type = norm_object_type(row.get("object_type"))
        row_key = norm(row.get("key_name"))
        row_name = norm(row.get("variable_or_meter_name"))
        row_frequency = row.get("reporting_frequency", "")
        if row_type != requested_type:
            continue
        if requested_key and requested_key != "*" and row_key != requested_key:
            continue
        if requested_name and requested_name not in row_name:
            continue
        if output_frequency_matches(frequency, row_frequency):
            return True
    return False


def load_dictionary_names(path: Path) -> set[str]:
    names: set[str] = set()
    if not path.is_file():
        return names
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        text = line.strip()
        if not text or text.startswith("!") or text.startswith("Program Version"):
            continue
        names.add(text.lower())
    return names


def build_zone_mapping(
    model_id: str,
    dataset_id: str,
    zone_rows: list[dict[str, str]],
    idf_zones: set[str],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for row in zone_rows:
        idf_zone = clean(row.get("idf_zone_name"))
        rows.append(
            {
                "model_id": model_id,
                "dataset_id": dataset_id,
                "unit_type": clean(row.get("unit_type")),
                "zone_group": clean(row.get("zone_group")),
                "zone_function": clean(row.get("zone_function")),
                "idf_zone_name": idf_zone,
                "idf_zone_exists": "yes" if idf_zone in idf_zones else "no",
                "floor_area_m2": clean(row.get("floor_area_m2")),
                "volume_m3": clean(row.get("volume_m3")),
                "apply_people": clean(row.get("apply_people")),
                "apply_lights": clean(row.get("apply_lights")),
                "apply_equipment": clean(row.get("apply_equipment")),
                "apply_infiltration": clean(row.get("apply_infiltration")),
                "apply_setpoint": clean(row.get("apply_setpoint")),
                "note": clean(row.get("note")),
            }
        )
    return rows


def build_load_object_mapping(
    model_id: str,
    dataset_id: str,
    zone_rows: list[dict[str, str]],
    load_rows: list[dict[str, str]],
    load_inventory: list[dict[str, str]],
) -> list[dict[str, str]]:
    zones = map_by_key(zone_rows, "idf_zone_name")
    rows: list[dict[str, str]] = []
    for load_row in load_rows:
        idf_zone = clean(load_row.get("idf_zone_name"))
        zone_row = zones.get(idf_zone, {})
        for target in LOAD_TARGETS:
            should_apply = truthy(zone_row.get(target["apply_column"], "yes"))
            object_row = find_load_object(load_inventory, target["target_object_type"], idf_zone)
            rows.append(
                {
                    "model_id": model_id,
                    "dataset_id": dataset_id,
                    "load_variant": clean(load_row.get("load_variant")),
                    "zone_group": clean(load_row.get("zone_group")),
                    "idf_zone_name": idf_zone,
                    "load_type": target["load_type"],
                    "apply_to_zone": "yes" if should_apply else "no",
                    "target_object_type": target["target_object_type"],
                    "target_object_name": clean(object_row.get("object_name")) if object_row else "",
                    "target_schedule_name": clean(object_row.get("schedule_name")) if object_row else "",
                    "source_value_field": target["value_field"],
                    "target_value_field": target["target_value_field"],
                    "target_value": clean(load_row.get(target["value_field"])),
                    "unit": target["unit"],
                    "match_status": "matched" if object_row else "missing_object",
                    "note": clean(load_row.get("note")),
                }
            )
    return rows


def build_schedule_mapping(
    model_id: str,
    dataset_id: str,
    schedule_profile_rows: list[dict[str, str]],
    idf_zone_inventory_rows: list[dict[str, str]],
    load_rows: list[dict[str, str]],
    schedule_inventory: list[dict[str, str]],
) -> list[dict[str, str]]:
    schedule_names = {clean(row.get("schedule_name")) for row in schedule_inventory}
    profile_ids = sorted({clean(row.get("schedule_id")) for row in schedule_profile_rows if clean(row.get("schedule_id"))})
    rows: list[dict[str, str]] = []
    for schedule_id in profile_ids:
        for schedule_use, source_field in PROFILE_SCHEDULE_USES:
            target_name = f"{schedule_id}_{schedule_use}"
            rows.append(
                {
                    "model_id": model_id,
                    "dataset_id": dataset_id,
                    "mapping_type": "profile_schedule",
                    "schedule_id": schedule_id,
                    "zone_group": "",
                    "idf_zone_name": "",
                    "source_field": source_field,
                    "target_schedule_name": target_name,
                    "target_object_type": "Schedule:Compact",
                    "target_value": "",
                    "unit": "fraction",
                    "schedule_exists": "yes" if target_name in schedule_names else "no",
                    "action": "create_or_replace",
                    "note": "Generated from schedule_profile.csv.",
                }
            )

    idf_zone_info = map_by_key(idf_zone_inventory_rows, "idf_zone_name")
    for load_row in load_rows:
        idf_zone = clean(load_row.get("idf_zone_name"))
        zone_info = idf_zone_info.get(idf_zone, {})
        for field, schedule_field, unit in [
            ("heating_setpoint_c", "heating_setpoint_schedule", "C"),
            ("cooling_setpoint_c", "cooling_setpoint_schedule", "C"),
        ]:
            target_value = clean(load_row.get(field))
            if not target_value:
                continue
            target_schedule = clean(zone_info.get(schedule_field))
            rows.append(
                {
                    "model_id": model_id,
                    "dataset_id": dataset_id,
                    "mapping_type": "setpoint_schedule",
                    "schedule_id": clean(load_row.get("schedule_id")),
                    "zone_group": clean(load_row.get("zone_group")),
                    "idf_zone_name": idf_zone,
                    "source_field": field,
                    "target_schedule_name": target_schedule,
                    "target_object_type": "Schedule:Compact",
                    "target_value": target_value,
                    "unit": unit,
                    "schedule_exists": "yes" if target_schedule in schedule_names else "no",
                    "action": "patch_existing_schedule" if target_schedule else "needs_schedule_name",
                    "note": "",
                }
            )
    return rows


def build_output_object_mapping(
    model_id: str,
    dataset_id: str,
    output_rows: list[dict[str, str]],
    output_inventory: list[dict[str, str]],
    output_dir: Path,
) -> list[dict[str, str]]:
    rdd_names = load_dictionary_names(output_dir / "eplusout.rdd")
    mdd_names = load_dictionary_names(output_dir / "eplusout.mdd")
    rows: list[dict[str, str]] = []
    for row in output_rows:
        object_type = clean(row.get("object_type"))
        variable = clean(row.get("variable_or_option"))
        frequency = clean(row.get("frequency"))
        exists_in_idf = output_exists(output_inventory, object_type, clean(row.get("key_value")), variable, frequency)
        dictionary_available = ""
        if norm_object_type(object_type) == norm_object_type("Output:Variable"):
            dictionary_available = "yes" if any(variable.lower() in item for item in rdd_names) else "no"
        elif norm_object_type(object_type) == norm_object_type("Output:Meter"):
            dictionary_available = "yes" if any(variable.lower() in item for item in mdd_names) else "no"
        elif norm_object_type(object_type) == norm_object_type("Output:SQLite"):
            dictionary_available = source_exists(output_dir / "eplusout.sql")

        rows.append(
            {
                "model_id": model_id,
                "dataset_id": dataset_id,
                "object_type": object_type,
                "key_value": clean(row.get("key_value")),
                "variable_or_option": variable,
                "frequency": frequency,
                "required": clean(row.get("required")),
                "idf_current_status": clean(row.get("idf_current_status")),
                "script_action": clean(row.get("script_action")),
                "exists_in_idf_inventory": "yes" if exists_in_idf else "no",
                "available_in_output_dictionary": dictionary_available,
                "match_status": "matched" if exists_in_idf else "needs_action",
                "note": clean(row.get("note")),
            }
        )
    return rows


def sqlite_has_variable(sql_path: Path, variable: str) -> str:
    if not sql_path.is_file() or not variable:
        return "no"
    with sqlite3.connect(sql_path) as connection:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "SELECT 1 FROM ReportDataDictionary WHERE lower(Name)=lower(?) LIMIT 1",
                (variable,),
            )
            if cursor.fetchone():
                return "yes"
        except sqlite3.DatabaseError:
            return "unknown"
        try:
            cursor.execute(
                "SELECT 1 FROM ReportMeterDataDictionary WHERE lower(VariableName)=lower(?) LIMIT 1",
                (variable,),
            )
            if cursor.fetchone():
                return "yes"
        except sqlite3.DatabaseError:
            return "unknown"
    return "no"


def build_kpi_mapping(
    model_id: str,
    dataset_id: str,
    kpi_rows: list[dict[str, str]],
    output_dir: Path,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    sql_path = output_dir / "eplusout.sql"
    for row in kpi_rows:
        source_file = clean(row.get("source_file"))
        variable = clean(row.get("variable_or_meter"))
        source_available = "yes"
        if source_file.startswith("eplusout."):
            source_available = source_exists(output_dir / source_file)
        elif source_file == "calculated":
            source_available = "calculated"

        rows.append(
            {
                "model_id": model_id,
                "dataset_id": dataset_id,
                "kpi_name": clean(row.get("kpi_name")),
                "source_file": source_file,
                "source_type": clean(row.get("source_type")),
                "key_value": clean(row.get("key_value")),
                "variable_or_meter": variable,
                "frequency": clean(row.get("frequency")),
                "aggregation": clean(row.get("aggregation")),
                "unit_in": clean(row.get("unit_in")),
                "unit_out": clean(row.get("unit_out")),
                "conversion": clean(row.get("conversion")),
                "source_available": source_available,
                "found_in_sqlite_dictionary": sqlite_has_variable(sql_path, variable)
                if source_file == "eplusout.sql"
                else "",
                "note": clean(row.get("note")),
            }
        )
    return rows


def build_report(mapping_files: dict[str, list[dict[str, str]]], model_id: str, dataset_id: str) -> list[dict[str, str]]:
    built_at = datetime.now().isoformat(timespec="seconds")
    rows: list[dict[str, str]] = []
    for filename, mapping_rows in mapping_files.items():
        status = "ready" if mapping_rows else "empty"
        warnings = sum(
            1
            for row in mapping_rows
            if row.get("match_status") in {"missing_object", "needs_action"} or row.get("idf_zone_exists") == "no"
        )
        rows.append(
            {
                "model_id": model_id,
                "dataset_id": dataset_id,
                "mapping_file": filename,
                "row_count": str(len(mapping_rows)),
                "warning_count": str(warnings),
                "status": status,
                "built_at": built_at,
            }
        )
    return rows


def build_model_mapping(workspace: Path, model_id: str, dataset_id: str, dry_run: bool) -> dict[str, list[dict[str, str]]]:
    normalized_dir, inventory_dir, mappings_dir, model_dir = resolve_paths(workspace, model_id, dataset_id)
    output_dir = model_dir / "baseline_results" / "designbuilder_baseline_eplusout"

    zone_rows = read_csv(normalized_dir / "zone_mapping.csv")
    load_rows = [
        row
        for row in read_csv(normalized_dir / "loads_setpoints.csv")
        if clean(row.get("idf_zone_name"))
    ]
    schedule_profile_rows = read_csv(normalized_dir / "schedule_profile.csv")
    output_rows = read_csv(normalized_dir / "output_mapping.csv")
    kpi_rows = read_csv(normalized_dir / "result_kpi_mapping.csv")
    idf_zone_inventory_rows = read_csv(normalized_dir / "idf_zone_inventory.csv")
    zone_aliases = load_zone_aliases(normalized_dir)

    zone_rows = apply_zone_aliases(zone_rows, zone_aliases)
    load_rows = apply_zone_aliases(load_rows, zone_aliases)
    idf_zone_inventory_rows = apply_zone_aliases(idf_zone_inventory_rows, zone_aliases)

    idf_zones = {clean(row.get("idf_zone_name")) for row in read_csv(inventory_dir / "idf_zone_inventory.csv")}
    load_inventory = read_csv(inventory_dir / "idf_load_inventory.csv")
    hvac_inventory = read_csv(inventory_dir / "idf_hvac_inventory.csv")
    schedule_inventory = read_csv(inventory_dir / "idf_schedule_inventory.csv")
    output_inventory = read_csv(inventory_dir / "idf_output_inventory.csv")

    mapping_files = {
        "zone_mapping.csv": build_zone_mapping(model_id, dataset_id, zone_rows, idf_zones),
        "load_object_mapping.csv": build_load_object_mapping(
            model_id,
            dataset_id,
            zone_rows,
            load_rows,
            load_inventory + hvac_inventory,
        ),
        "schedule_mapping.csv": build_schedule_mapping(
            model_id,
            dataset_id,
            schedule_profile_rows,
            idf_zone_inventory_rows,
            load_rows,
            schedule_inventory,
        ),
        "output_object_mapping.csv": build_output_object_mapping(
            model_id,
            dataset_id,
            output_rows,
            output_inventory,
            output_dir,
        ),
        "kpi_mapping_model.csv": build_kpi_mapping(model_id, dataset_id, kpi_rows, output_dir),
    }
    mapping_files["mapping_build_report.csv"] = build_report(mapping_files, model_id, dataset_id)

    if not dry_run:
        write_csv(
            mappings_dir / "zone_mapping.csv",
            mapping_files["zone_mapping.csv"],
            [
                "model_id",
                "dataset_id",
                "unit_type",
                "zone_group",
                "zone_function",
                "idf_zone_name",
                "idf_zone_exists",
                "floor_area_m2",
                "volume_m3",
                "apply_people",
                "apply_lights",
                "apply_equipment",
                "apply_infiltration",
                "apply_setpoint",
                "note",
            ],
        )
        write_csv(
            mappings_dir / "load_object_mapping.csv",
            mapping_files["load_object_mapping.csv"],
            [
                "model_id",
                "dataset_id",
                "load_variant",
                "zone_group",
                "idf_zone_name",
                "load_type",
                "apply_to_zone",
                "target_object_type",
                "target_object_name",
                "target_schedule_name",
                "source_value_field",
                "target_value_field",
                "target_value",
                "unit",
                "match_status",
                "note",
            ],
        )
        write_csv(
            mappings_dir / "schedule_mapping.csv",
            mapping_files["schedule_mapping.csv"],
            [
                "model_id",
                "dataset_id",
                "mapping_type",
                "schedule_id",
                "zone_group",
                "idf_zone_name",
                "source_field",
                "target_schedule_name",
                "target_object_type",
                "target_value",
                "unit",
                "schedule_exists",
                "action",
                "note",
            ],
        )
        write_csv(
            mappings_dir / "output_object_mapping.csv",
            mapping_files["output_object_mapping.csv"],
            [
                "model_id",
                "dataset_id",
                "object_type",
                "key_value",
                "variable_or_option",
                "frequency",
                "required",
                "idf_current_status",
                "script_action",
                "exists_in_idf_inventory",
                "available_in_output_dictionary",
                "match_status",
                "note",
            ],
        )
        write_csv(
            mappings_dir / "kpi_mapping_model.csv",
            mapping_files["kpi_mapping_model.csv"],
            [
                "model_id",
                "dataset_id",
                "kpi_name",
                "source_file",
                "source_type",
                "key_value",
                "variable_or_meter",
                "frequency",
                "aggregation",
                "unit_in",
                "unit_out",
                "conversion",
                "source_available",
                "found_in_sqlite_dictionary",
                "note",
            ],
        )
        write_csv(
            mappings_dir / "mapping_build_report.csv",
            mapping_files["mapping_build_report.csv"],
            ["model_id", "dataset_id", "mapping_file", "row_count", "warning_count", "status", "built_at"],
        )

    return mapping_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Build model-specific mapping CSV files.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument("--model-id", default="model_Apartment_C")
    parser.add_argument("--dataset-id", default="dataset_apartment_c_sample")
    parser.add_argument("--dry-run", action="store_true", help="Build mappings in memory without writing files.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    mapping_files = build_model_mapping(workspace, args.model_id, args.dataset_id, args.dry_run)

    print(f"workspace={workspace}")
    print(f"model_id={args.model_id}")
    print(f"dataset_id={args.dataset_id}")
    print(f"dry_run={args.dry_run}")
    for filename, rows in mapping_files.items():
        print(f"{filename}={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
