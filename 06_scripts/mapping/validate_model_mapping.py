"""Validate model mapping logic against normalized data and IDF inventory."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


LOAD_TARGETS = {
    "people": {
        "target_object_type": "People",
        "source_value_field": "people_per_m2",
        "target_value_field": "People per Zone Floor Area",
        "unit": "people/m2",
    },
    "lights": {
        "target_object_type": "Lights",
        "source_value_field": "lighting_w_m2",
        "target_value_field": "Watts per Zone Floor Area",
        "unit": "W/m2",
    },
    "equipment": {
        "target_object_type": "OtherEquipment",
        "source_value_field": "equipment_w_m2",
        "target_value_field": "Watts per Zone Floor Area",
        "unit": "W/m2",
    },
    "infiltration": {
        "target_object_type": "ZoneInfiltration:DesignFlowRate",
        "source_value_field": "infiltration_ach",
        "target_value_field": "Air Changes per Hour",
        "unit": "ACH",
    },
    "fresh_air": {
        "target_object_type": "DesignSpecification:OutdoorAir",
        "source_value_field": "fresh_air_l_s_person",
        "target_value_field": "Outdoor Air Flow per Person",
        "unit": "L/s-person",
    },
}

PROFILE_SCHEDULE_USES = {
    "occupancy_fraction",
    "lighting_fraction",
    "equipment_fraction",
    "cooling_available_fraction",
    "dhw_fraction",
}

EXPECTED_MAPPING_FILES = {
    "zone_mapping.csv": [
        "model_id",
        "dataset_id",
        "idf_zone_name",
        "idf_zone_exists",
        "apply_people",
        "apply_lights",
        "apply_equipment",
        "apply_infiltration",
        "apply_setpoint",
    ],
    "load_object_mapping.csv": [
        "model_id",
        "dataset_id",
        "idf_zone_name",
        "load_type",
        "apply_to_zone",
        "target_object_type",
        "target_object_name",
        "source_value_field",
        "target_value_field",
        "target_value",
        "unit",
        "match_status",
    ],
    "schedule_mapping.csv": [
        "model_id",
        "dataset_id",
        "mapping_type",
        "schedule_id",
        "idf_zone_name",
        "source_field",
        "target_schedule_name",
        "schedule_exists",
        "action",
    ],
    "output_object_mapping.csv": [
        "model_id",
        "dataset_id",
        "object_type",
        "variable_or_option",
        "required",
        "script_action",
        "exists_in_idf_inventory",
        "available_in_output_dictionary",
        "match_status",
    ],
    "kpi_mapping_model.csv": [
        "model_id",
        "dataset_id",
        "kpi_name",
        "source_file",
        "variable_or_meter",
        "source_available",
    ],
    "mapping_build_report.csv": [
        "model_id",
        "dataset_id",
        "mapping_file",
        "row_count",
        "warning_count",
        "status",
    ],
}

REPORT_FIELDS = [
    "status",
    "check_group",
    "check_name",
    "source_file",
    "row_count",
    "message",
    "details",
]


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def rel(path: Path, workspace: Path) -> str:
    try:
        return str(path.relative_to(workspace)).replace("\\", "/")
    except ValueError:
        return str(path)


def clean(value: str | None) -> str:
    return (value or "").strip()


def norm(value: str | None) -> str:
    return clean(value).lower()


def norm_object_type(value: str | None) -> str:
    return norm(value).replace(" ", "")


def truthy(value: str | None) -> bool:
    return norm(value) in {"yes", "true", "1", "y"}


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        return [], []
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def load_zone_aliases(normalized_dir: Path) -> dict[str, str]:
    aliases: dict[str, str] = {}
    _, rows = read_csv(normalized_dir / "zone_name_aliases.csv")
    for row in rows:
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


def result(
    status: str,
    check_group: str,
    check_name: str,
    source_file: str,
    row_count: int | str,
    message: str,
    details: str = "",
) -> dict[str, str]:
    return {
        "status": status,
        "check_group": check_group,
        "check_name": check_name,
        "source_file": source_file,
        "row_count": str(row_count),
        "message": message,
        "details": details,
    }


def find_registry_row(workspace: Path, registry_name: str, key_column: str, key_value: str) -> dict[str, str]:
    _, rows = read_csv(workspace / "03_registries" / registry_name)
    for row in rows:
        if row.get(key_column) == key_value:
            return row
    raise ValueError(f"{key_value} not found in {registry_name}")


def resolve_paths(workspace: Path, model_id: str, dataset_id: str) -> tuple[Path, Path, Path, Path, Path]:
    model_row = find_registry_row(workspace, "model_registry.csv", "model_id", model_id)
    dataset_row = find_registry_row(workspace, "dataset_registry.csv", "dataset_id", dataset_id)
    model_dir = workspace / model_row["model_path"]
    dataset_dir = workspace / dataset_row["dataset_path"]
    return (
        dataset_dir / "normalized",
        model_dir / "inventory" / "baseline",
        model_dir / "mappings_model",
        model_dir / "baseline_results" / "designbuilder_baseline_eplusout",
        model_dir,
    )


def map_by_key(rows: list[dict[str, str]], key: str) -> dict[str, dict[str, str]]:
    return {clean(row.get(key)): row for row in rows if clean(row.get(key))}


def count_mapping_warnings(rows: list[dict[str, str]]) -> int:
    return sum(
        1
        for row in rows
        if row.get("match_status") in {"missing_object", "needs_action"} or row.get("idf_zone_exists") == "no"
    )


def check_required_files(workspace: Path, mappings_dir: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for filename in EXPECTED_MAPPING_FILES:
        path = mappings_dir / filename
        header, data = read_csv(path)
        if not path.is_file():
            rows.append(result("FAIL", "files", filename, rel(path, workspace), "", "Required mapping file is missing."))
            continue
        missing = [field for field in EXPECTED_MAPPING_FILES[filename] if field not in header]
        if missing:
            rows.append(
                result(
                    "FAIL",
                    "files",
                    filename,
                    rel(path, workspace),
                    len(data),
                    "Mapping file is missing required columns.",
                    "|".join(missing),
                )
            )
        else:
            rows.append(
                result("PASS", "files", filename, rel(path, workspace), len(data), "Mapping file exists with required columns.")
            )
    return rows


def check_model_dataset_values(
    workspace: Path,
    mappings_dir: Path,
    model_id: str,
    dataset_id: str,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for filename in EXPECTED_MAPPING_FILES:
        path = mappings_dir / filename
        _, data = read_csv(path)
        if not data:
            continue
        bad = [
            str(index)
            for index, row in enumerate(data, start=2)
            if clean(row.get("model_id")) != model_id or clean(row.get("dataset_id")) != dataset_id
        ]
        rows.append(
            result(
                "FAIL" if bad else "PASS",
                "identity",
                filename,
                rel(path, workspace),
                len(data),
                "Rows point to the selected model_id and dataset_id." if not bad else "Some rows point to another model/dataset.",
                "|".join(bad[:20]),
            )
        )
    return rows


def check_zone_mapping(
    workspace: Path,
    normalized_dir: Path,
    inventory_dir: Path,
    mappings_dir: Path,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    source_path = mappings_dir / "zone_mapping.csv"
    _, mapping_rows = read_csv(source_path)
    _, source_rows = read_csv(normalized_dir / "zone_mapping.csv")
    _, idf_rows = read_csv(inventory_dir / "idf_zone_inventory.csv")
    source_rows = apply_zone_aliases(source_rows, load_zone_aliases(normalized_dir))

    source_zones = {clean(row.get("idf_zone_name")) for row in source_rows if clean(row.get("idf_zone_name"))}
    mapping_zones = [clean(row.get("idf_zone_name")) for row in mapping_rows if clean(row.get("idf_zone_name"))]
    idf_zones = {clean(row.get("idf_zone_name")) for row in idf_rows if clean(row.get("idf_zone_name"))}

    duplicate_zones = sorted({zone for zone in mapping_zones if mapping_zones.count(zone) > 1})
    missing_from_mapping = sorted(source_zones - set(mapping_zones))
    missing_from_idf = sorted(zone for zone in mapping_zones if zone not in idf_zones)
    flagged_missing = sorted(row.get("idf_zone_name", "") for row in mapping_rows if row.get("idf_zone_exists") != "yes")

    issues = duplicate_zones + missing_from_mapping + missing_from_idf + flagged_missing
    rows.append(
        result(
            "FAIL" if issues else "PASS",
            "zone_mapping",
            "zone_cross_reference",
            rel(source_path, workspace),
            len(mapping_rows),
            "Zones in mapping match normalized source and baseline IDF inventory."
            if not issues
            else "Zone mapping has duplicate or missing IDF zone references.",
            f"duplicates={duplicate_zones}; missing_from_mapping={missing_from_mapping}; missing_from_idf={missing_from_idf}; flagged_missing={flagged_missing}",
        )
    )
    return rows


def check_load_mapping(
    workspace: Path,
    normalized_dir: Path,
    inventory_dir: Path,
    mappings_dir: Path,
) -> list[dict[str, str]]:
    source_path = mappings_dir / "load_object_mapping.csv"
    _, mapping_rows = read_csv(source_path)
    _, raw_load_rows = read_csv(normalized_dir / "loads_setpoints.csv")
    load_rows = [row for row in raw_load_rows if clean(row.get("idf_zone_name"))]
    load_rows = apply_zone_aliases(load_rows, load_zone_aliases(normalized_dir))
    _, zone_rows = read_csv(mappings_dir / "zone_mapping.csv")
    _, idf_load_rows = read_csv(inventory_dir / "idf_load_inventory.csv")
    _, idf_hvac_rows = read_csv(inventory_dir / "idf_hvac_inventory.csv")
    zone_by_name = map_by_key(zone_rows, "idf_zone_name")
    source_by_zone = map_by_key(load_rows, "idf_zone_name")
    idf_objects = {
        (norm_object_type(row.get("object_type")), norm(row.get("object_name")))
        for row in idf_load_rows + idf_hvac_rows
        if clean(row.get("object_name"))
    }

    expected_count = len(load_rows) * len(LOAD_TARGETS)
    issues: list[str] = []
    warnings: list[str] = []
    seen_pairs: set[tuple[str, str]] = set()

    for index, row in enumerate(mapping_rows, start=2):
        zone = clean(row.get("idf_zone_name"))
        load_type = clean(row.get("load_type"))
        target = LOAD_TARGETS.get(load_type)
        pair = (zone, load_type)
        if pair in seen_pairs:
            issues.append(f"row {index}: duplicate zone/load_type {pair}")
        seen_pairs.add(pair)
        if zone not in zone_by_name:
            issues.append(f"row {index}: zone not found in zone_mapping")
        if not target:
            issues.append(f"row {index}: unknown load_type {load_type}")
            continue

        for field, expected in [
            ("target_object_type", target["target_object_type"]),
            ("source_value_field", target["source_value_field"]),
            ("target_value_field", target["target_value_field"]),
            ("unit", target["unit"]),
        ]:
            if clean(row.get(field)) != expected:
                issues.append(f"row {index}: {field} expected {expected}")

        source_row = source_by_zone.get(zone, {})
        if clean(row.get("target_value")) != clean(source_row.get(target["source_value_field"])):
            issues.append(f"row {index}: target_value does not match normalized loads_setpoints")

        object_key = (norm_object_type(row.get("target_object_type")), norm(row.get("target_object_name")))
        object_exists = object_key in idf_objects
        if truthy(row.get("apply_to_zone")) and not object_exists:
            issues.append(f"row {index}: required target object is missing in IDF load inventory")
        elif not object_exists:
            warnings.append(f"row {index}: inactive load has no target object")
        if object_exists and row.get("match_status") != "matched":
            issues.append(f"row {index}: existing object should be marked matched")

    status = "FAIL" if issues else "WARN" if warnings or len(mapping_rows) != expected_count else "PASS"
    message = "Load mapping points to expected IDF load objects." if status == "PASS" else "Load mapping needs review."
    return [
        result(
            status,
            "load_mapping",
            "load_cross_reference",
            rel(source_path, workspace),
            len(mapping_rows),
            message,
            f"expected_rows={expected_count}; issues={issues[:20]}; warnings={warnings[:20]}",
        )
    ]


def check_schedule_mapping(
    workspace: Path,
    normalized_dir: Path,
    inventory_dir: Path,
    mappings_dir: Path,
) -> list[dict[str, str]]:
    source_path = mappings_dir / "schedule_mapping.csv"
    _, schedule_rows = read_csv(source_path)
    _, profile_rows = read_csv(normalized_dir / "schedule_profile.csv")
    _, raw_load_rows = read_csv(normalized_dir / "loads_setpoints.csv")
    load_rows = [row for row in raw_load_rows if clean(row.get("idf_zone_name"))]
    _, zone_source_rows = read_csv(normalized_dir / "idf_zone_inventory.csv")
    aliases = load_zone_aliases(normalized_dir)
    load_rows = apply_zone_aliases(load_rows, aliases)
    zone_source_rows = apply_zone_aliases(zone_source_rows, aliases)
    _, zone_mapping_rows = read_csv(mappings_dir / "zone_mapping.csv")
    _, idf_schedule_rows = read_csv(inventory_dir / "idf_schedule_inventory.csv")

    profile_ids = {clean(row.get("schedule_id")) for row in profile_rows if clean(row.get("schedule_id"))}
    idf_schedules = {clean(row.get("schedule_name")) for row in idf_schedule_rows}
    zone_info = map_by_key(zone_source_rows, "idf_zone_name")
    zone_mapping = map_by_key(zone_mapping_rows, "idf_zone_name")
    expected_profile_count = len(profile_ids) * len(PROFILE_SCHEDULE_USES)
    expected_setpoint_count = 0
    issues: list[str] = []
    warnings: list[str] = []

    for load_row in load_rows:
        zone = clean(load_row.get("idf_zone_name"))
        info = zone_info.get(zone, {})
        for value_field, schedule_field in [
            ("heating_setpoint_c", "heating_setpoint_schedule"),
            ("cooling_setpoint_c", "cooling_setpoint_schedule"),
        ]:
            if clean(load_row.get(value_field)):
                expected_setpoint_count += 1

    for index, row in enumerate(schedule_rows, start=2):
        mapping_type = clean(row.get("mapping_type"))
        target_schedule = clean(row.get("target_schedule_name"))
        if mapping_type == "profile_schedule":
            if clean(row.get("source_field")) not in PROFILE_SCHEDULE_USES:
                issues.append(f"row {index}: unknown profile source_field")
            if clean(row.get("action")) != "create_or_replace":
                issues.append(f"row {index}: profile schedule should use create_or_replace")
        elif mapping_type == "setpoint_schedule":
            zone = clean(row.get("idf_zone_name"))
            zone_row = zone_mapping.get(zone, {})
            if target_schedule not in idf_schedules or row.get("schedule_exists") != "yes":
                issues.append(f"row {index}: setpoint schedule is missing from IDF schedule inventory")
            if truthy(zone_row.get("apply_setpoint")) and not clean(row.get("target_value")):
                issues.append(f"row {index}: active setpoint mapping has no target_value")
        else:
            issues.append(f"row {index}: unknown mapping_type {mapping_type}")

    expected_count = expected_profile_count + expected_setpoint_count
    status = "FAIL" if issues else "WARN" if warnings or len(schedule_rows) != expected_count else "PASS"
    message = "Schedule mapping rules are consistent." if status == "PASS" else "Schedule mapping needs review."
    return [
        result(
            status,
            "schedule_mapping",
            "schedule_logic",
            rel(source_path, workspace),
            len(schedule_rows),
            message,
            f"expected_rows={expected_count}; issues={issues[:20]}; warnings={warnings[:20]}",
        )
    ]


def check_output_mapping(
    workspace: Path,
    normalized_dir: Path,
    mappings_dir: Path,
    output_dir: Path,
) -> list[dict[str, str]]:
    source_path = mappings_dir / "output_object_mapping.csv"
    _, output_rows = read_csv(source_path)
    _, source_rows = read_csv(normalized_dir / "output_mapping.csv")
    issues: list[str] = []
    warnings: list[str] = []
    planned_actions: list[str] = []
    action_can_create = {"add_if_missing", "add_hourly_if_missing", "add_if_discovery_run", "create_or_replace", "ensure"}

    for index, row in enumerate(output_rows, start=2):
        required = truthy(row.get("required"))
        action = clean(row.get("script_action"))
        matched = row.get("match_status") == "matched" or row.get("exists_in_idf_inventory") == "yes"
        dictionary_available = clean(row.get("available_in_output_dictionary"))
        object_type = norm_object_type(row.get("object_type"))

        if object_type == norm_object_type("Output:SQLite") and not (output_dir / "eplusout.sql").is_file():
            warnings.append(f"row {index}: baseline eplusout.sql is missing; first run must generate it")
        if required and not matched and action not in action_can_create:
            issues.append(f"row {index}: required output is missing and action cannot create it")
        elif not matched and action in action_can_create:
            planned_actions.append(f"row {index}: output will be handled by hook action {action}")
        elif not matched:
            warnings.append(f"row {index}: output requires later script action {action}")
        if required and object_type in {norm_object_type("Output:Variable"), norm_object_type("Output:Meter")}:
            if dictionary_available == "no":
                if action in action_can_create:
                    warnings.append(f"row {index}: required output is not in baseline dictionary; hook action {action} will request it")
                else:
                    issues.append(f"row {index}: required output is not available in EnergyPlus dictionary")

    status = "FAIL" if issues else "WARN" if warnings or len(output_rows) != len(source_rows) else "PASS"
    message = "Output mapping is ready." if status == "PASS" else "Output mapping includes pending actions or issues."
    return [
        result(
            status,
            "output_mapping",
            "output_logic",
            rel(source_path, workspace),
            len(output_rows),
            message,
            f"expected_rows={len(source_rows)}; issues={issues[:20]}; warnings={warnings[:20]}; planned_actions={planned_actions[:20]}",
        )
    ]


def check_kpi_mapping(
    workspace: Path,
    normalized_dir: Path,
    mappings_dir: Path,
    output_dir: Path,
) -> list[dict[str, str]]:
    source_path = mappings_dir / "kpi_mapping_model.csv"
    _, kpi_rows = read_csv(source_path)
    _, source_rows = read_csv(normalized_dir / "result_kpi_mapping.csv")
    issues: list[str] = []
    warnings: list[str] = []

    for index, row in enumerate(kpi_rows, start=2):
        source_file = clean(row.get("source_file"))
        source_available = clean(row.get("source_available"))
        if source_file == "calculated":
            if source_available != "calculated":
                issues.append(f"row {index}: calculated KPI should be marked calculated")
        elif source_file.startswith("eplusout.") or source_file.startswith("RunEPDLL."):
            if not (output_dir / source_file).is_file():
                warnings.append(f"row {index}: KPI source file is missing before first simulation")
            if source_available != "yes":
                warnings.append(f"row {index}: KPI source will be checked after simulation")
        if source_file == "eplusout.sql" and clean(row.get("found_in_sqlite_dictionary")) == "no":
            warnings.append(f"row {index}: SQL KPI variable is not found in SQLite dictionary")

    status = "FAIL" if issues else "WARN" if warnings or len(kpi_rows) != len(source_rows) else "PASS"
    message = "KPI mapping sources are available." if status == "PASS" else "KPI mapping needs review."
    return [
        result(
            status,
            "kpi_mapping",
            "kpi_sources",
            rel(source_path, workspace),
            len(kpi_rows),
            message,
            f"expected_rows={len(source_rows)}; issues={issues[:20]}; warnings={warnings[:20]}",
        )
    ]


def check_build_report(workspace: Path, mappings_dir: Path) -> list[dict[str, str]]:
    source_path = mappings_dir / "mapping_build_report.csv"
    _, report_rows = read_csv(source_path)
    report_by_file = map_by_key(report_rows, "mapping_file")
    issues: list[str] = []

    for filename in EXPECTED_MAPPING_FILES:
        if filename == "mapping_build_report.csv":
            continue
        _, data = read_csv(mappings_dir / filename)
        report_row = report_by_file.get(filename)
        if not report_row:
            issues.append(f"{filename}: missing from mapping_build_report")
            continue
        if clean(report_row.get("row_count")) != str(len(data)):
            issues.append(f"{filename}: row_count should be {len(data)}")
        expected_warnings = count_mapping_warnings(data)
        if clean(report_row.get("warning_count")) != str(expected_warnings):
            issues.append(f"{filename}: warning_count should be {expected_warnings}")

    return [
        result(
            "FAIL" if issues else "PASS",
            "build_report",
            "row_and_warning_counts",
            rel(source_path, workspace),
            len(report_rows),
            "mapping_build_report matches actual mapping files." if not issues else "mapping_build_report is stale.",
            "|".join(issues),
        )
    ]


def validate_model_mapping(workspace: Path, model_id: str, dataset_id: str) -> tuple[list[dict[str, str]], Path]:
    normalized_dir, inventory_dir, mappings_dir, output_dir, _ = resolve_paths(workspace, model_id, dataset_id)
    rows: list[dict[str, str]] = []
    rows.extend(check_required_files(workspace, mappings_dir))
    rows.extend(check_model_dataset_values(workspace, mappings_dir, model_id, dataset_id))
    rows.extend(check_zone_mapping(workspace, normalized_dir, inventory_dir, mappings_dir))
    rows.extend(check_load_mapping(workspace, normalized_dir, inventory_dir, mappings_dir))
    rows.extend(check_schedule_mapping(workspace, normalized_dir, inventory_dir, mappings_dir))
    rows.extend(check_output_mapping(workspace, normalized_dir, mappings_dir, output_dir))
    rows.extend(check_kpi_mapping(workspace, normalized_dir, mappings_dir, output_dir))
    rows.extend(check_build_report(workspace, mappings_dir))
    return rows, mappings_dir / "mapping_logic_validation_report.csv"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate model-specific mapping logic.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument("--model-id", default="model_Apartment_C")
    parser.add_argument("--dataset-id", default="dataset_apartment_c_sample")
    parser.add_argument("--out", type=Path, help="Output report path.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    rows, default_out = validate_model_mapping(workspace, args.model_id, args.dataset_id)
    out_path = args.out.resolve() if args.out else default_out
    write_csv(out_path, rows)

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1

    print(f"workspace={workspace}")
    print(f"model_id={args.model_id}")
    print(f"dataset_id={args.dataset_id}")
    print(f"report={out_path}")
    for status, count in sorted(counts.items()):
        print(f"{status.lower()}={count}")
    return 1 if counts.get("FAIL", 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
