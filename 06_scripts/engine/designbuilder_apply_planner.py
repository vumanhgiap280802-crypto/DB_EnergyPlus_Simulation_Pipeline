"""Build the DesignBuilder apply package for the active case."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

from case_loader import build_case_context, default_workspace_root, rel, write_case_context


LOAD_FIELDS = [
    "case_id",
    "model_id",
    "dataset_id",
    "idf_zone_name",
    "zone_group",
    "load_type",
    "apply_to_zone",
    "target_object_type",
    "target_object_name",
    "target_schedule_name",
    "source_value_field",
    "target_value_field",
    "target_value",
    "unit",
    "designbuilder_stage",
    "designbuilder_action",
    "match_status",
    "note",
]

SCHEDULE_FIELDS = [
    "case_id",
    "model_id",
    "dataset_id",
    "mapping_type",
    "schedule_id",
    "idf_zone_name",
    "zone_group",
    "source_field",
    "target_schedule_name",
    "target_value",
    "unit",
    "schedule_exists",
    "profile_row_count",
    "designbuilder_stage",
    "designbuilder_action",
    "note",
]

OUTPUT_FIELDS = [
    "case_id",
    "model_id",
    "dataset_id",
    "object_type",
    "key_value",
    "variable_or_option",
    "frequency",
    "required",
    "script_action",
    "exists_in_idf_inventory",
    "available_in_output_dictionary",
    "match_status",
    "designbuilder_stage",
    "designbuilder_action",
    "note",
]

KPI_FIELDS = [
    "case_id",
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
    "designbuilder_stage",
    "note",
]

SUMMARY_FIELDS = [
    "plan_file",
    "row_count",
    "designbuilder_stage",
    "status",
    "notes",
]

TEMPLATE_LINK_FIELDS = [
    "case_id",
    "model_id",
    "dataset_id",
    "row_type",
    "idf_zone_name",
    "zone_group",
    "source_field",
    "target_schedule_name",
    "target_value",
    "unit",
    "template_link_field",
    "template_id",
    "template_name",
    "schedule_link_field",
    "schedule_id",
    "schedule_name",
    "target_table",
    "target_match_status",
    "designbuilder_stage",
    "designbuilder_action",
    "status",
    "note",
]

SCHEDULE_SOURCE_TO_ZONE_LINK_FIELD = {
    "occupancy_fraction": "OccupancySchedule",
    "lighting_fraction": "FluorescentLightingSchedule",
    "equipment_fraction": "EquipmentSchedule",
    "dhw_fraction": "DHWSchedule",
}


def clean(value: str | None) -> str:
    return (value or "").strip()


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required CSV is missing: {path}")
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        reader = csv.DictReader(handle)
        return list(reader)


def read_optional_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    return read_csv_rows(path)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def profile_counts(schedule_profile_rows: list[dict[str, str]]) -> dict[tuple[str, str], int]:
    counts: dict[tuple[str, str], int] = {}
    for row in schedule_profile_rows:
        schedule_id = clean(row.get("schedule_id"))
        for field, value in row.items():
            if field in {"schedule_id", "day_type", "hour", "note"}:
                continue
            if clean(value):
                key = (schedule_id, field)
                counts[key] = counts.get(key, 0) + 1
    return counts


def load_action(row: dict[str, str]) -> str:
    if clean(row.get("match_status")).lower() != "matched":
        return "needs_review"
    if clean(row.get("load_type")).lower() == "lights" and clean(row.get("apply_to_zone")).lower() == "yes":
        return "template_aware_lighting"
    if clean(row.get("apply_to_zone")).lower() == "yes":
        return "set_existing_load_object"
    if clean(row.get("apply_to_zone")).lower() == "no":
        return "skip_or_set_zero"
    return "needs_review"


def schedule_action(row: dict[str, str]) -> str:
    mapping_type = clean(row.get("mapping_type")).lower()
    action = clean(row.get("action"))
    if mapping_type == "profile_schedule":
        return "template_aware_schedule_profile"
    if mapping_type == "setpoint_schedule":
        return "set_existing_setpoint_schedule"
    return action or "needs_review"


def output_action(row: dict[str, str]) -> str:
    action = clean(row.get("script_action"))
    if action:
        return action
    if clean(row.get("match_status")).lower() == "matched":
        return "ensure"
    return "needs_review"


def build_load_plan(context: dict[str, Any], load_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    ids = context["ids"]
    rows: list[dict[str, str]] = []
    for row in load_rows:
        rows.append(
            {
                "case_id": ids["case_id"],
                "model_id": ids["model_id"],
                "dataset_id": ids["dataset_id"],
                "idf_zone_name": clean(row.get("idf_zone_name")),
                "zone_group": clean(row.get("zone_group")),
                "load_type": clean(row.get("load_type")),
                "apply_to_zone": clean(row.get("apply_to_zone")),
                "target_object_type": clean(row.get("target_object_type")),
                "target_object_name": clean(row.get("target_object_name")),
                "target_schedule_name": clean(row.get("target_schedule_name")),
                "source_value_field": clean(row.get("source_value_field")),
                "target_value_field": clean(row.get("target_value_field")),
                "target_value": clean(row.get("target_value")),
                "unit": clean(row.get("unit")),
                "designbuilder_stage": "before_energy_idf_generation",
                "designbuilder_action": load_action(row),
                "match_status": clean(row.get("match_status")),
                "note": clean(row.get("note")),
            }
        )
    return rows


def build_schedule_plan(
    context: dict[str, Any],
    schedule_rows: list[dict[str, str]],
    schedule_profile_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    ids = context["ids"]
    counts = profile_counts(schedule_profile_rows)
    rows: list[dict[str, str]] = []
    for row in schedule_rows:
        schedule_id = clean(row.get("schedule_id"))
        source_field = clean(row.get("source_field"))
        rows.append(
            {
                "case_id": ids["case_id"],
                "model_id": ids["model_id"],
                "dataset_id": ids["dataset_id"],
                "mapping_type": clean(row.get("mapping_type")),
                "schedule_id": schedule_id,
                "idf_zone_name": clean(row.get("idf_zone_name")),
                "zone_group": clean(row.get("zone_group")),
                "source_field": source_field,
                "target_schedule_name": clean(row.get("target_schedule_name")),
                "target_value": clean(row.get("target_value")),
                "unit": clean(row.get("unit")),
                "schedule_exists": clean(row.get("schedule_exists")),
                "profile_row_count": str(counts.get((schedule_id, source_field), 0)),
                "designbuilder_stage": "before_energy_idf_generation",
                "designbuilder_action": schedule_action(row),
                "note": clean(row.get("note")),
            }
        )
    return rows


def discovery_lookup(discovery_rows: list[dict[str, str]]) -> dict[tuple[str, str, str], dict[str, str]]:
    lookup: dict[tuple[str, str, str], dict[str, str]] = {}
    for row in discovery_rows:
        if not clean(row.get("target_match_status")).startswith("MATCH"):
            continue
        key = (
            clean(row.get("source_name")),
            clean(row.get("link_group")),
            clean(row.get("link_field")),
        )
        lookup[key] = row
    return lookup


def planned_schedule_lookup(discovery_rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    lookup: dict[str, dict[str, str]] = {}
    for row in discovery_rows:
        if clean(row.get("source_kind")) == "planned_schedule_name":
            lookup[clean(row.get("source_name"))] = row
    return lookup


def unique_zone_contexts(zone_load_plan: list[dict[str, str]]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in zone_load_plan:
        idf_zone_name = clean(row.get("idf_zone_name"))
        if not idf_zone_name or idf_zone_name in seen:
            continue
        seen.add(idf_zone_name)
        rows.append(
            {
                "idf_zone_name": idf_zone_name,
                "zone_group": clean(row.get("zone_group")),
            }
        )
    return rows


def template_link_status(required_rows: list[dict[str, str] | None]) -> str:
    return "READY_WITH_DISCOVERY" if all(required_rows) else "NEEDS_DISCOVERY"


def build_template_link_plan(
    context: dict[str, Any],
    zone_load_plan: list[dict[str, str]],
    schedule_plan: list[dict[str, str]],
    discovery_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    ids = context["ids"]
    discovered = discovery_lookup(discovery_rows)
    planned_schedules = planned_schedule_lookup(discovery_rows)
    rows: list[dict[str, str]] = []

    for row in zone_load_plan:
        if clean(row.get("load_type")).lower() != "lights" or clean(row.get("apply_to_zone")).lower() != "yes":
            continue

        idf_zone_name = clean(row.get("idf_zone_name"))
        template_row = discovered.get((idf_zone_name, "lighting_template", "LightingTemplateId"))
        schedule_row = discovered.get((idf_zone_name, "schedule_or_profile", "FluorescentLightingSchedule"))
        status = template_link_status([template_row, schedule_row])
        rows.append(
            {
                "case_id": ids["case_id"],
                "model_id": ids["model_id"],
                "dataset_id": ids["dataset_id"],
                "row_type": "lighting_template",
                "idf_zone_name": idf_zone_name,
                "zone_group": clean(row.get("zone_group")),
                "source_field": clean(row.get("source_value_field")),
                "target_schedule_name": clean(row.get("target_schedule_name")),
                "target_value": clean(row.get("target_value")),
                "unit": clean(row.get("unit")),
                "template_link_field": "LightingTemplateId",
                "template_id": clean(template_row.get("target_id")) if template_row else "",
                "template_name": clean(template_row.get("target_name")) if template_row else "",
                "schedule_link_field": "FluorescentLightingSchedule",
                "schedule_id": clean(schedule_row.get("target_id")) if schedule_row else "",
                "schedule_name": clean(schedule_row.get("target_name")) if schedule_row else "",
                "target_table": "LightingTemplates",
                "target_match_status": status,
                "designbuilder_stage": "before_energy_idf_generation",
                "designbuilder_action": "prepare_zone_specific_lighting_template",
                "status": status,
                "note": "Lighting must be handled through a zone-specific LightingTemplate; do not SetAttribute lighting directly on the zone.",
            }
        )

    zones = unique_zone_contexts(zone_load_plan)
    for schedule in schedule_plan:
        if clean(schedule.get("mapping_type")).lower() != "profile_schedule":
            continue

        target_schedule_name = clean(schedule.get("target_schedule_name"))
        planned = planned_schedules.get(target_schedule_name)
        planned_match = clean(planned.get("target_match_status")) if planned else "NOT_CHECKED"
        link_field = SCHEDULE_SOURCE_TO_ZONE_LINK_FIELD.get(clean(schedule.get("source_field")), "")
        status = "EXISTS_IN_DB" if planned_match.startswith("MATCH") else "NEEDS_DB_TABLE_WRITE"

        for zone in zones:
            current_schedule = discovered.get((zone["idf_zone_name"], "schedule_or_profile", link_field)) if link_field else None
            rows.append(
                {
                    "case_id": ids["case_id"],
                    "model_id": ids["model_id"],
                    "dataset_id": ids["dataset_id"],
                    "row_type": "schedule_profile",
                    "idf_zone_name": zone["idf_zone_name"],
                    "zone_group": zone["zone_group"],
                    "source_field": clean(schedule.get("source_field")),
                    "target_schedule_name": target_schedule_name,
                    "target_value": "",
                    "unit": clean(schedule.get("unit")),
                    "template_link_field": "",
                    "template_id": "",
                    "template_name": "",
                    "schedule_link_field": link_field,
                    "schedule_id": clean(current_schedule.get("target_id")) if current_schedule else "",
                    "schedule_name": clean(current_schedule.get("target_name")) if current_schedule else "",
                    "target_table": "Schedules/Profiles",
                    "target_match_status": planned_match,
                    "designbuilder_stage": "before_energy_idf_generation",
                    "designbuilder_action": "create_schedule_profile_then_assign_link",
                    "status": status,
                    "note": "Schedule profile must be created in DesignBuilder Schedules/Profiles before assigning the zone schedule link.",
                }
            )
    return rows


def build_output_plan(context: dict[str, Any], output_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    ids = context["ids"]
    rows: list[dict[str, str]] = []
    for row in output_rows:
        rows.append(
            {
                "case_id": ids["case_id"],
                "model_id": ids["model_id"],
                "dataset_id": ids["dataset_id"],
                "object_type": clean(row.get("object_type")),
                "key_value": clean(row.get("key_value")),
                "variable_or_option": clean(row.get("variable_or_option")),
                "frequency": clean(row.get("frequency")),
                "required": clean(row.get("required")),
                "script_action": clean(row.get("script_action")),
                "exists_in_idf_inventory": clean(row.get("exists_in_idf_inventory")),
                "available_in_output_dictionary": clean(row.get("available_in_output_dictionary")),
                "match_status": clean(row.get("match_status")),
                "designbuilder_stage": "before_energy_simulation",
                "designbuilder_action": output_action(row),
                "note": clean(row.get("note")),
            }
        )
    return rows


def build_kpi_plan(context: dict[str, Any], kpi_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    ids = context["ids"]
    rows: list[dict[str, str]] = []
    for row in kpi_rows:
        rows.append(
            {
                "case_id": ids["case_id"],
                "model_id": ids["model_id"],
                "dataset_id": ids["dataset_id"],
                "kpi_name": clean(row.get("kpi_name")),
                "source_file": clean(row.get("source_file")),
                "source_type": clean(row.get("source_type")),
                "key_value": clean(row.get("key_value")),
                "variable_or_meter": clean(row.get("variable_or_meter")),
                "frequency": clean(row.get("frequency")),
                "aggregation": clean(row.get("aggregation")),
                "unit_in": clean(row.get("unit_in")),
                "unit_out": clean(row.get("unit_out")),
                "conversion": clean(row.get("conversion")),
                "source_available": clean(row.get("source_available")),
                "found_in_sqlite_dictionary": clean(row.get("found_in_sqlite_dictionary")),
                "designbuilder_stage": "after_energy_simulation",
                "note": clean(row.get("note")),
            }
        )
    return rows


def plan_status(preflight_status: dict[str, Any], context: dict[str, Any], output_rows: list[dict[str, str]]) -> tuple[str, list[str]]:
    warnings: list[str] = []
    if not preflight_status:
        warnings.append("preflight_status.json is missing; run preflight_validator.py before applying this plan.")
    if preflight_status.get("overall_status") == "FAIL":
        raise ValueError("Preflight status is FAIL. Run/fix preflight before building the apply plan.")
    if preflight_status.get("overall_status") == "WARN":
        warnings.append("Preflight has WARN rows; apply plan can be built for bootstrap review.")
    warnings.extend(context.get("warnings", []))

    missing_hook_actions = [
        row
        for row in output_rows
        if clean(row.get("match_status")).lower() != "matched"
        and not clean(row.get("script_action"))
    ]
    if missing_hook_actions:
        warnings.append(f"{len(missing_hook_actions)} output request rows need a script_action before hook build.")

    return ("WARN" if warnings else "PASS"), warnings


def build_apply_package(workspace: Path) -> tuple[dict[str, Any], dict[str, int]]:
    workspace = workspace.resolve()
    context = build_case_context(workspace)
    write_case_context(context)

    paths = context["paths"]
    generated_path = Path(paths["generated_path"])
    table_path = generated_path / "db_apply_tables"
    normalized_path = Path(paths["normalized_path"])
    mapping_path = Path(paths["mappings_model_path"])
    validation_path = Path(paths["validation_path"])

    preflight_status = read_json(validation_path / "preflight_status.json")
    load_rows = read_csv_rows(mapping_path / "load_object_mapping.csv")
    schedule_rows = read_csv_rows(mapping_path / "schedule_mapping.csv")
    output_rows = read_csv_rows(mapping_path / "output_object_mapping.csv")
    kpi_rows = read_csv_rows(mapping_path / "kpi_mapping_model.csv")
    loads_setpoints_rows = read_csv_rows(normalized_path / "loads_setpoints.csv")
    schedule_profile_rows = read_csv_rows(normalized_path / "schedule_profile.csv")
    template_link_discovery_path = generated_path / "db_template_link_discovery_report.csv"
    template_link_discovery_rows = read_optional_csv_rows(template_link_discovery_path)

    zone_load_plan = build_load_plan(context, load_rows)
    schedule_plan = build_schedule_plan(context, schedule_rows, schedule_profile_rows)
    template_link_plan = build_template_link_plan(context, zone_load_plan, schedule_plan, template_link_discovery_rows)
    output_plan = build_output_plan(context, output_rows)
    kpi_plan = build_kpi_plan(context, kpi_rows)
    status, warnings = plan_status(preflight_status, context, output_rows)

    if template_link_plan and not template_link_discovery_rows:
        warnings.append("Template-aware lighting/schedule plan needs db_template_link_discovery_report.csv from DesignBuilder discovery.")
    if any(row["status"] == "NEEDS_DISCOVERY" for row in template_link_plan):
        warnings.append("Some template-aware rows still need DesignBuilder link discovery.")
    if warnings:
        status = "WARN"

    output_files = {
        "zone_loads": table_path / "zone_loads_to_apply.csv",
        "schedules": table_path / "schedules_to_apply.csv",
        "template_links": table_path / "template_links_to_apply.csv",
        "output_requests": table_path / "output_requests_to_apply.csv",
        "kpis": table_path / "kpis_to_collect.csv",
        "summary": table_path / "apply_plan_summary.csv",
        "manifest": generated_path / "db_apply_plan.json",
    }

    write_csv(output_files["zone_loads"], LOAD_FIELDS, zone_load_plan)
    write_csv(output_files["schedules"], SCHEDULE_FIELDS, schedule_plan)
    write_csv(output_files["template_links"], TEMPLATE_LINK_FIELDS, template_link_plan)
    write_csv(output_files["output_requests"], OUTPUT_FIELDS, output_plan)
    write_csv(output_files["kpis"], KPI_FIELDS, kpi_plan)

    summary_rows = [
        {
            "plan_file": rel(output_files["zone_loads"], workspace),
            "row_count": str(len(zone_load_plan)),
            "designbuilder_stage": "before_energy_idf_generation",
            "status": "PASS" if zone_load_plan else "WARN",
            "notes": "Loads, people, lights, equipment, infiltration, and fresh air values to apply.",
        },
        {
            "plan_file": rel(output_files["schedules"], workspace),
            "row_count": str(len(schedule_plan)),
            "designbuilder_stage": "before_energy_idf_generation",
            "status": "PASS" if schedule_plan else "WARN",
            "notes": "Schedule profiles and setpoint values to apply; profile schedules are resolved through template links.",
        },
        {
            "plan_file": rel(output_files["template_links"], workspace),
            "row_count": str(len(template_link_plan)),
            "designbuilder_stage": "before_energy_idf_generation",
            "status": "PASS" if template_link_plan else "WARN",
            "notes": "Template-aware lighting and schedule links discovered from DesignBuilder.",
        },
        {
            "plan_file": rel(output_files["output_requests"], workspace),
            "row_count": str(len(output_plan)),
            "designbuilder_stage": "before_energy_simulation",
            "status": "PASS" if output_plan else "WARN",
            "notes": "EnergyPlus output objects to ensure in the generated IDF.",
        },
        {
            "plan_file": rel(output_files["kpis"], workspace),
            "row_count": str(len(kpi_plan)),
            "designbuilder_stage": "after_energy_simulation",
            "status": "PASS" if kpi_plan else "WARN",
            "notes": "KPIs to collect after simulation.",
        },
    ]
    write_csv(output_files["summary"], SUMMARY_FIELDS, summary_rows)

    counts = {
        "zone_loads": len(zone_load_plan),
        "schedules": len(schedule_plan),
        "template_links": len(template_link_plan),
        "output_requests": len(output_plan),
        "kpis": len(kpi_plan),
        "loads_setpoints_source_rows": len(loads_setpoints_rows),
        "schedule_profile_source_rows": len(schedule_profile_rows),
        "warnings": len(warnings),
    }
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "plan_status": status,
        "active_run": context["active_run"],
        "ids": context["ids"],
        "sources": {
            "case_context": rel(generated_path / "case_context.json", workspace),
            "preflight_status": rel(validation_path / "preflight_status.json", workspace),
            "load_object_mapping": rel(mapping_path / "load_object_mapping.csv", workspace),
            "schedule_mapping": rel(mapping_path / "schedule_mapping.csv", workspace),
            "output_object_mapping": rel(mapping_path / "output_object_mapping.csv", workspace),
            "kpi_mapping_model": rel(mapping_path / "kpi_mapping_model.csv", workspace),
            "loads_setpoints": rel(normalized_path / "loads_setpoints.csv", workspace),
            "schedule_profile": rel(normalized_path / "schedule_profile.csv", workspace),
            "template_link_discovery": rel(template_link_discovery_path, workspace),
        },
        "outputs": {name: rel(path, workspace) for name, path in output_files.items()},
        "counts": counts,
        "warnings": warnings,
        "stages": {
            "before_energy_idf_generation": [
                rel(output_files["zone_loads"], workspace),
                rel(output_files["schedules"], workspace),
                rel(output_files["template_links"], workspace),
            ],
            "before_energy_simulation": [
                rel(output_files["output_requests"], workspace),
            ],
            "after_energy_simulation": [
                rel(output_files["kpis"], workspace),
            ],
        },
    }
    output_files["manifest"].write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest, counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Build DesignBuilder apply plan for the active case.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    manifest, counts = build_apply_package(workspace)

    print(f"workspace={workspace}")
    print(f"case_id={manifest['ids']['case_id']}")
    print(f"run_id={manifest['ids']['run_id']}")
    print(f"plan_status={manifest['plan_status']}")
    print(f"manifest={manifest['outputs']['manifest']}")
    for name, count in counts.items():
        print(f"{name}={count}")
    return 0 if manifest["plan_status"] in {"PASS", "WARN"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
