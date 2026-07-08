"""Run preflight checks before building or running a DesignBuilder case."""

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


REPORT_FIELDS = [
    "status",
    "check_group",
    "check_name",
    "source_file",
    "message",
    "details",
]

REQUIRED_NORMALIZED_FILES = [
    "active_run.csv",
    "idf_zone_inventory.csv",
    "zone_mapping.csv",
    "loads_setpoints.csv",
    "schedule_profile.csv",
    "output_mapping.csv",
    "result_kpi_mapping.csv",
]

REQUIRED_MODEL_MAPPING_FILES = [
    "zone_mapping.csv",
    "load_object_mapping.csv",
    "schedule_mapping.csv",
    "output_object_mapping.csv",
    "kpi_mapping_model.csv",
    "mapping_build_report.csv",
    "mapping_logic_validation_report.csv",
]

REQUIRED_BASELINE_INVENTORY_FILES = [
    "idf_zone_inventory.csv",
    "idf_surface_inventory.csv",
    "idf_opening_inventory.csv",
    "idf_construction_inventory.csv",
    "idf_material_inventory.csv",
    "idf_load_inventory.csv",
    "idf_schedule_inventory.csv",
    "idf_output_inventory.csv",
]

REQUIRED_BASELINE_OUTPUT_FILES = [
    "eplusout.sql",
    "eplusout.err",
    "eplusout.end",
    "eplusout.rdd",
    "eplusout.mdd",
    "eplustbl.csv",
]


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        return [], []
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def result(status: str, group: str, name: str, source: str, message: str, details: str = "") -> dict[str, str]:
    return {
        "status": status,
        "check_group": group,
        "check_name": name,
        "source_file": source,
        "message": message,
        "details": details,
    }


def status_for_registry(kind: str, value: str) -> tuple[str, str]:
    value = value.strip().lower()
    if value == "ready":
        return "PASS", f"{kind} is ready."
    if value == "template":
        return "FAIL", f"{kind} points to a template entry."
    if value == "":
        return "FAIL", f"{kind} has no status."
    return "WARN", f"{kind} status is `{value}`; usable for bootstrap, review before production run."


def check_registry_status(context: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    registry = context["registry"]
    for kind in ["batch", "case", "model", "dataset", "mapping_set"]:
        row = registry[kind]
        status, message = status_for_registry(kind, row.get("status", ""))
        if kind in {"batch", "case"} and status == "WARN":
            status = "FAIL"
            message = f"{kind} must be ready before running."
        rows.append(
            result(
                status,
                "registry_status",
                kind,
                f"03_registries/{kind.replace('_set', '_set')}_registry.csv",
                message,
                json.dumps(row, ensure_ascii=False),
            )
        )
    return rows


def check_case_context(context: dict[str, Any], workspace: Path) -> list[dict[str, str]]:
    rows = [
        result(
            "PASS",
            "case_context",
            "active_case_loaded",
            "active_run.json",
            "Active batch/case/run context loaded.",
            json.dumps(context["ids"], ensure_ascii=False),
        )
    ]
    match_method = context["dataset_case"]["match_method"]
    if match_method == "exact_case_id":
        rows.append(
            result("PASS", "case_context", "case_matrix_match", context["paths"]["case_matrix_path_relative"], "Case matrix row matches active case_id.")
        )
    elif match_method == "single_ready_case_fallback":
        rows.append(
            result(
                "WARN",
                "case_context",
                "case_matrix_match",
                context["paths"]["case_matrix_path_relative"],
                "Case matrix does not use the active case_id; using the only ready row as fallback.",
                json.dumps(context["dataset_case"]["row"], ensure_ascii=False),
            )
        )
    else:
        rows.append(
            result(
                "FAIL",
                "case_context",
                "case_matrix_match",
                context["paths"]["case_matrix_path_relative"],
                "No usable case row found in case_matrix.csv.",
            )
        )

    for warning in context.get("warnings", []):
        rows.append(result("WARN", "case_context", "context_warning", rel(Path(context["paths"]["generated_path"]) / "case_context.json", workspace), warning))
    return rows


def check_path_exists(path: Path, workspace: Path, group: str, name: str, expect: str) -> dict[str, str]:
    if expect == "file":
        ok = path.is_file()
        message = "Required file exists." if ok else "Required file is missing."
    else:
        ok = path.is_dir()
        message = "Required folder exists." if ok else "Required folder is missing."
    return result("PASS" if ok else "FAIL", group, name, rel(path, workspace), message)


def check_required_paths(context: dict[str, Any], workspace: Path) -> list[dict[str, str]]:
    paths = context["paths"]
    rows: list[dict[str, str]] = []

    for name in ["generated_path", "results_path", "logs_path", "validation_path"]:
        rows.append(check_path_exists(Path(paths[name]), workspace, "run_paths", name, "dir"))

    file_checks = {
        "original_idf": paths["original_idf_path"],
        "baseline_idf": paths["baseline_idf_path"],
        "dataset_manifest": paths["dataset_manifest_path"],
        "dataset_source_file": paths["dataset_source_file_path"],
        "case_matrix": paths["case_matrix_path"],
        "parameter_mapping": paths["parameter_mapping_path"],
        "output_mapping": paths["output_mapping_path"],
        "result_kpi_mapping": paths["result_kpi_mapping_path"],
    }
    for name, path_text in file_checks.items():
        rows.append(check_path_exists(Path(path_text), workspace, "required_files", name, "file"))

    for name in ["mappings_model_path", "baseline_results_path", "normalized_path"]:
        rows.append(check_path_exists(Path(paths[name]), workspace, "required_folders", name, "dir"))

    return rows


def check_csv_file(path: Path, workspace: Path, group: str, name: str, require_rows: bool = True) -> dict[str, str]:
    header, rows = read_csv_rows(path)
    if not path.is_file():
        return result("FAIL", group, name, rel(path, workspace), "Required CSV is missing.")
    if not header:
        return result("FAIL", group, name, rel(path, workspace), "CSV has no header.")
    if require_rows and not rows:
        return result("WARN", group, name, rel(path, workspace), "CSV has header but no data rows.")
    return result("PASS", group, name, rel(path, workspace), "CSV is readable.", f"rows={len(rows)}")


def check_data_files(context: dict[str, Any], workspace: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    normalized_path = Path(context["paths"]["normalized_path"])
    mappings_model_path = Path(context["paths"]["mappings_model_path"])
    inventory_baseline_path = Path(context["paths"]["inventory_baseline_path"])
    baseline_results_path = Path(context["paths"]["baseline_results_path"])

    for filename in REQUIRED_NORMALIZED_FILES:
        rows.append(check_csv_file(normalized_path / filename, workspace, "normalized_data", filename))

    for filename in REQUIRED_MODEL_MAPPING_FILES:
        rows.append(check_csv_file(mappings_model_path / filename, workspace, "model_mapping", filename))

    for filename in REQUIRED_BASELINE_INVENTORY_FILES:
        rows.append(check_csv_file(inventory_baseline_path / filename, workspace, "baseline_inventory", filename))

    for filename in REQUIRED_BASELINE_OUTPUT_FILES:
        output_check = check_path_exists(baseline_results_path / filename, workspace, "baseline_outputs", filename, "file")
        if output_check["status"] == "FAIL":
            output_check["status"] = "WARN"
            output_check["message"] = "Baseline output is missing; the first DesignBuilder/EnergyPlus run must generate it."
        rows.append(output_check)

    return rows


def check_schema_validation(workspace: Path) -> list[dict[str, str]]:
    report_path = workspace / "02_schema" / "schema_validation_report.csv"
    _, rows = read_csv_rows(report_path)
    if not rows:
        return [result("FAIL", "validation_reports", "schema_validation_report", rel(report_path, workspace), "Schema validation report is missing or empty.")]

    counts: dict[str, int] = {}
    for row in rows:
        counts[row.get("status", "")] = counts.get(row.get("status", ""), 0) + 1
    if counts.get("FAIL", 0):
        status = "FAIL"
        message = "Schema validation has FAIL rows."
    elif counts.get("UNBUILDABLE", 0):
        status = "PASS"
        message = "Schema validation has no FAIL rows; optional unbuildable schemas are tracked separately."
    else:
        status = "PASS"
        message = "Schema validation has no FAIL rows."
    return [
        result(
            status,
            "validation_reports",
            "schema_validation_report",
            rel(report_path, workspace),
            message,
            json.dumps(counts, ensure_ascii=False),
        )
    ]


def check_mapping_validation(context: dict[str, Any], workspace: Path) -> list[dict[str, str]]:
    report_path = Path(context["paths"]["mappings_model_path"]) / "mapping_logic_validation_report.csv"
    _, rows = read_csv_rows(report_path)
    if not rows:
        return [result("FAIL", "validation_reports", "mapping_logic_validation_report", rel(report_path, workspace), "Mapping validation report is missing or empty.")]

    counts: dict[str, int] = {}
    for row in rows:
        counts[row.get("status", "")] = counts.get(row.get("status", ""), 0) + 1
    if counts.get("FAIL", 0):
        status = "FAIL"
        message = "Mapping logic validation has FAIL rows."
    elif counts.get("WARN", 0):
        status = "WARN"
        message = "Mapping logic validation has WARN rows but no FAIL rows."
    else:
        status = "PASS"
        message = "Mapping logic validation has no FAIL rows."
    return [
        result(
            status,
            "validation_reports",
            "mapping_logic_validation_report",
            rel(report_path, workspace),
            message,
            json.dumps(counts, ensure_ascii=False),
        )
    ]


def write_report(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_status(path: Path, rows: list[dict[str, str]], context: dict[str, Any]) -> None:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    overall_status = "FAIL" if counts.get("FAIL", 0) else "WARN" if counts.get("WARN", 0) else "PASS"
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "overall_status": overall_status,
        "status_counts": counts,
        "active_run": context["active_run"],
        "ids": context["ids"],
        "report_path": str(path.with_name("preflight_report.csv")),
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_preflight(workspace: Path) -> tuple[list[dict[str, str]], dict[str, Any]]:
    context = build_case_context(workspace)
    write_case_context(context)

    rows: list[dict[str, str]] = []
    rows.extend(check_case_context(context, workspace))
    rows.extend(check_registry_status(context))
    rows.extend(check_required_paths(context, workspace))
    rows.extend(check_data_files(context, workspace))
    rows.extend(check_schema_validation(workspace))
    rows.extend(check_mapping_validation(context, workspace))
    return rows, context


def main() -> int:
    parser = argparse.ArgumentParser(description="Run preflight checks for the active workspace case.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    rows, context = run_preflight(workspace)
    validation_path = Path(context["paths"]["validation_path"])
    report_path = validation_path / "preflight_report.csv"
    status_path = validation_path / "preflight_status.json"
    write_report(report_path, rows)
    write_status(status_path, rows, context)

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1

    print(f"workspace={workspace}")
    print(f"case_id={context['ids']['case_id']}")
    print(f"run_id={context['ids']['run_id']}")
    print(f"report={rel(report_path, workspace)}")
    print(f"status={rel(status_path, workspace)}")
    for status, count in sorted(counts.items()):
        print(f"{status.lower()}={count}")
    return 1 if counts.get("FAIL", 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
