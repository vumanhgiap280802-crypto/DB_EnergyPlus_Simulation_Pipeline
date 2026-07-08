"""Resolve the active workspace run paths for engine and hook scripts."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def rel(path: Path, workspace: Path) -> str:
    return str(path.relative_to(workspace)).replace("\\", "/")


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing JSON file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing CSV file: {path}")
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        return list(csv.DictReader(handle))


def find_row(rows: list[dict[str, str]], key: str, value: str, source_name: str) -> dict[str, str]:
    for row in rows:
        if row.get(key) == value:
            return row
    raise ValueError(f"{value} not found in {source_name}")


def workspace_path(workspace: Path, relative_path: str, field_name: str) -> Path:
    if not relative_path.strip():
        raise ValueError(f"{field_name} is empty")
    path = (workspace / relative_path).resolve()
    try:
        path.relative_to(workspace)
    except ValueError as exc:
        raise ValueError(f"{field_name} points outside workspace: {relative_path}") from exc
    return path


def require_active_fields(active_run: dict[str, Any]) -> tuple[str, str, str]:
    missing = [
        field
        for field in ["active_batch_id", "active_case_id", "active_run_id"]
        if not str(active_run.get(field, "")).strip()
    ]
    if missing:
        raise ValueError(f"active_run.json is missing required fields: {', '.join(missing)}")
    return (
        str(active_run["active_batch_id"]).strip(),
        str(active_run["active_case_id"]).strip(),
        str(active_run["active_run_id"]).strip(),
    )


def ensure_run_directories(run_path: Path) -> dict[str, Path]:
    paths = {
        "generated_path": run_path / "generated",
        "results_path": run_path / "results",
        "logs_path": run_path / "logs",
        "validation_path": run_path / "validation",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def build_path_context(workspace: Path) -> dict[str, Any]:
    workspace = workspace.resolve()
    active_run = read_json(workspace / "active_run.json")
    active_batch_id, active_case_id, active_run_id = require_active_fields(active_run)

    batch_rows = read_csv_rows(workspace / "03_registries" / "batch_registry.csv")
    case_rows = read_csv_rows(workspace / "03_registries" / "case_registry.csv")
    batch_row = find_row(batch_rows, "batch_id", active_batch_id, "batch_registry.csv")
    case_row = find_row(case_rows, "case_id", active_case_id, "case_registry.csv")

    if case_row.get("batch_id") != active_batch_id:
        raise ValueError("active_run batch does not match case_registry batch_id")
    if case_row.get("run_path", "").split("/")[-1] != active_run_id:
        raise ValueError("active_run run_id does not match case_registry run_path")
    if batch_row.get("status") == "template" or case_row.get("status") == "template":
        raise ValueError("active_run points to a template batch or case")

    batch_path = workspace_path(workspace, batch_row.get("batch_path", ""), "batch_path")
    run_path = workspace_path(workspace, case_row.get("run_path", ""), "run_path")
    batch_path.mkdir(parents=True, exist_ok=True)
    run_path.mkdir(parents=True, exist_ok=True)
    standard_paths = ensure_run_directories(run_path)

    paths = {
        "workspace_root": str(workspace),
        "batch_path": str(batch_path),
        "run_path": str(run_path),
        "batch_path_relative": rel(batch_path, workspace),
        "run_path_relative": rel(run_path, workspace),
    }
    for name, path in standard_paths.items():
        paths[name] = str(path)
        paths[f"{name}_relative"] = rel(path, workspace)

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "active_run": {
            "active_batch_id": active_batch_id,
            "active_case_id": active_case_id,
            "active_run_id": active_run_id,
            "mode": active_run.get("mode", ""),
            "fail_fast": bool(active_run.get("fail_fast", False)),
            "workspace_stage": active_run.get("workspace_stage", ""),
        },
        "batch": batch_row,
        "case": case_row,
        "paths": paths,
    }


def write_context(context: dict[str, Any], workspace: Path) -> Path:
    generated_path = Path(context["paths"]["generated_path"])
    out_path = generated_path / "path_context.json"
    out_path.write_text(json.dumps(context, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve active run paths for the workspace engine.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    context = build_path_context(workspace)
    out_path = write_context(context, workspace)

    print(f"workspace={workspace}")
    print(f"batch_id={context['active_run']['active_batch_id']}")
    print(f"case_id={context['active_run']['active_case_id']}")
    print(f"run_id={context['active_run']['active_run_id']}")
    print(f"run_path={context['paths']['run_path_relative']}")
    print(f"generated_path={context['paths']['generated_path_relative']}")
    print(f"results_path={context['paths']['results_path_relative']}")
    print(f"logs_path={context['paths']['logs_path_relative']}")
    print(f"validation_path={context['paths']['validation_path_relative']}")
    print(f"path_context={rel(out_path, workspace)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
