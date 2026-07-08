"""Create the registry rows and run folder for a new simulation case."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any


CASE_MATRIX_OPTION_FIELDS = [
    "project_id",
    "unit_type",
    "scenario_id",
    "load_variant",
    "schedule_id",
    "weather_id",
]


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def clean(value: str | None) -> str:
    return (value or "").strip()


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing JSON file: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing CSV file: {path}")
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def write_csv_rows(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def find_row(rows: list[dict[str, str]], key: str, value: str, source_name: str) -> dict[str, str]:
    for row in rows:
        if clean(row.get(key)) == value:
            return row
    raise ValueError(f"{value} not found in {source_name}")


def ensure_new_id(rows: list[dict[str, str]], key: str, value: str, source_name: str) -> None:
    for row in rows:
        if clean(row.get(key)) == value:
            raise ValueError(f"{value} already exists in {source_name}")


def workspace_path(workspace: Path, relative_path: str, field_name: str) -> Path:
    if not clean(relative_path):
        raise ValueError(f"{field_name} is empty")
    path = (workspace / relative_path).resolve()
    try:
        path.relative_to(workspace)
    except ValueError as exc:
        raise ValueError(f"{field_name} points outside workspace: {relative_path}") from exc
    return path


def rel(path: Path, workspace: Path) -> str:
    return str(path.relative_to(workspace)).replace("\\", "/")


def load_defaults(workspace: Path, args: argparse.Namespace) -> dict[str, str]:
    active_run = read_json(workspace / "active_run.json")
    batch_id = clean(args.batch_id) or clean(active_run.get("active_batch_id"))
    if not batch_id:
        raise ValueError("batch_id is required because active_run.json has no active_batch_id")

    _fields, batch_rows = read_csv_rows(workspace / "03_registries" / "batch_registry.csv")
    batch_row = find_row(batch_rows, "batch_id", batch_id, "batch_registry.csv")

    return {
        "batch_id": batch_id,
        "model_id": clean(args.model_id) or clean(batch_row.get("model_id")),
        "dataset_id": clean(args.dataset_id) or clean(batch_row.get("dataset_id")),
        "mapping_set_id": clean(args.mapping_set_id) or clean(batch_row.get("mapping_set_id")),
        "batch_path": clean(batch_row.get("batch_path")) or f"07_runs/{batch_id}",
    }


def case_matrix_path(workspace: Path, dataset_id: str) -> Path:
    _fields, dataset_rows = read_csv_rows(workspace / "03_registries" / "dataset_registry.csv")
    dataset_row = find_row(dataset_rows, "dataset_id", dataset_id, "dataset_registry.csv")
    dataset_path = workspace_path(workspace, clean(dataset_row.get("dataset_path")), "dataset_path")
    return dataset_path / "cases" / "case_matrix.csv"


def append_case_registry(
    workspace: Path,
    case_id: str,
    values: dict[str, str],
    run_path_relative: str,
    status: str,
    note: str,
    dry_run: bool,
) -> None:
    path = workspace / "03_registries" / "case_registry.csv"
    fieldnames, rows = read_csv_rows(path)
    ensure_new_id(rows, "case_id", case_id, "case_registry.csv")
    rows.append(
        {
            "case_id": case_id,
            "batch_id": values["batch_id"],
            "model_id": values["model_id"],
            "dataset_id": values["dataset_id"],
            "mapping_set_id": values["mapping_set_id"],
            "run_path": run_path_relative,
            "status": status,
            "notes": note,
        }
    )
    if not dry_run:
        write_csv_rows(path, fieldnames, rows)


def append_case_matrix(
    workspace: Path,
    case_id: str,
    values: dict[str, str],
    args: argparse.Namespace,
    status: str,
    note: str,
    dry_run: bool,
) -> None:
    path = case_matrix_path(workspace, values["dataset_id"])
    fieldnames, rows = read_csv_rows(path)
    existing_row = None
    for row in rows:
        if clean(row.get("case_id")) == case_id:
            existing_row = row
            break

    if existing_row is None:
        row = {field: "" for field in fieldnames}
        row.update(
            {
                "case_id": case_id,
                "model_id": values["model_id"],
                "dataset_id": values["dataset_id"],
                "status": status,
                "note": note,
            }
        )
        for field in CASE_MATRIX_OPTION_FIELDS:
            if field in row:
                row[field] = clean(getattr(args, field))
        rows.append(row)
    else:
        if "model_id" in existing_row:
            existing_row["model_id"] = values["model_id"]
        if "dataset_id" in existing_row:
            existing_row["dataset_id"] = values["dataset_id"]
        if "status" in existing_row and not clean(existing_row.get("status")):
            existing_row["status"] = status
        if "note" in existing_row and not clean(existing_row.get("note")):
            existing_row["note"] = note

    if not dry_run:
        write_csv_rows(path, fieldnames, rows)


def create_run_folder(
    workspace: Path,
    case_id: str,
    run_id: str,
    values: dict[str, str],
    status: str,
    dry_run: bool,
) -> str:
    run_path_relative = f"{values['batch_path']}/{run_id}"
    run_path = workspace_path(workspace, run_path_relative, "run_path")
    manifest_path = run_path / "run_manifest.json"
    if manifest_path.exists():
        raise FileExistsError(f"run_manifest.json already exists: {manifest_path}")

    generated_path = run_path / "generated"
    results_path = run_path / "results"
    logs_path = run_path / "logs"
    validation_path = run_path / "validation"
    manifest = {
        "run_id": run_id,
        "case_id": case_id,
        "batch_id": values["batch_id"],
        "model_id": values["model_id"],
        "dataset_id": values["dataset_id"],
        "mapping_set_id": values["mapping_set_id"],
        "run_path": rel(run_path, workspace),
        "generated_path": rel(generated_path, workspace),
        "results_path": rel(results_path, workspace),
        "logs_path": rel(logs_path, workspace),
        "validation_path": rel(validation_path, workspace),
        "status": status,
        "created_at": date.today().isoformat(),
        "notes": [
            "DesignBuilder apply plans, patched IDF evidence, and pre-simulation validation should be placed in generated/.",
            "EnergyPlus or DesignBuilder simulation outputs should be placed in results/.",
            "Run logs should be placed in logs/.",
            "Run-level checks should be placed in validation/.",
        ],
    }

    if not dry_run:
        for folder in [generated_path, results_path, logs_path, validation_path]:
            folder.mkdir(parents=True, exist_ok=True)
        write_json(manifest_path, manifest)
    return rel(run_path, workspace)


def update_batch_manifest(workspace: Path, case_id: str, values: dict[str, str], dry_run: bool) -> None:
    batch_path = workspace_path(workspace, values["batch_path"], "batch_path")
    manifest_path = batch_path / "batch_manifest.json"
    if not manifest_path.is_file():
        return
    manifest = read_json(manifest_path)
    case_ids = manifest.get("case_ids", [])
    if case_id not in case_ids:
        case_ids.append(case_id)
    manifest["case_ids"] = case_ids
    if not dry_run:
        write_json(manifest_path, manifest)


def maybe_activate(workspace: Path, case_id: str, run_id: str, values: dict[str, str], dry_run: bool) -> None:
    active_path = workspace / "active_run.json"
    active_run = read_json(active_path)
    active_run["active_batch_id"] = values["batch_id"]
    active_run["active_case_id"] = case_id
    active_run["active_run_id"] = run_id
    if not dry_run:
        write_json(active_path, active_run)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create registry rows and run folders for a new case.")
    parser.add_argument("case_id", help="New case id, for example SAMPLE_1BR_S1.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument("--batch-id")
    parser.add_argument("--model-id")
    parser.add_argument("--dataset-id")
    parser.add_argument("--mapping-set-id")
    parser.add_argument("--run-id", help="Defaults to run_<case_id>.")
    parser.add_argument("--status", default="ready")
    parser.add_argument("--note", default="Case created by init_case_run.py.")
    parser.add_argument("--project-id", default="")
    parser.add_argument("--unit-type", default="")
    parser.add_argument("--scenario-id", default="")
    parser.add_argument("--load-variant", default="")
    parser.add_argument("--schedule-id", default="")
    parser.add_argument("--weather-id", default="")
    parser.add_argument("--activate", action="store_true", help="Also point active_run.json to the new case.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print planned changes without writing files.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    case_id = clean(args.case_id)
    run_id = clean(args.run_id) or f"run_{case_id}"
    status = clean(args.status) or "ready"
    note = clean(args.note)
    values = load_defaults(workspace, args)

    if not case_id:
        raise ValueError("case_id is required")
    if not all(values[name] for name in ["batch_id", "model_id", "dataset_id", "mapping_set_id"]):
        raise ValueError("batch/model/dataset/mapping_set ids are required")

    run_path_relative = create_run_folder(workspace, case_id, run_id, values, status, args.dry_run)
    append_case_registry(workspace, case_id, values, run_path_relative, status, note, args.dry_run)
    append_case_matrix(workspace, case_id, values, args, status, note, args.dry_run)
    update_batch_manifest(workspace, case_id, values, args.dry_run)
    if args.activate:
        maybe_activate(workspace, case_id, run_id, values, args.dry_run)

    print(f"workspace={workspace}")
    print(f"case_id={case_id}")
    print(f"run_id={run_id}")
    print(f"batch_id={values['batch_id']}")
    print(f"model_id={values['model_id']}")
    print(f"dataset_id={values['dataset_id']}")
    print(f"mapping_set_id={values['mapping_set_id']}")
    print(f"run_path={run_path_relative}")
    print(f"activated={args.activate and not args.dry_run}")
    print(f"dry_run={args.dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
