"""Load the active case context for engine and hook scripts."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from path_manager import (
    build_path_context,
    default_workspace_root,
    find_row,
    read_csv_rows,
    read_json,
    rel,
    workspace_path,
    write_context,
)


def clean(value: str | None) -> str:
    return (value or "").strip()


def optional_workspace_path(workspace: Path, relative_path: str, field_name: str) -> Path | None:
    if not clean(relative_path):
        return None
    return workspace_path(workspace, relative_path, field_name)


def file_status(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False, "is_file": False, "is_dir": False}
    return {
        "path": str(path),
        "exists": path.exists(),
        "is_file": path.is_file(),
        "is_dir": path.is_dir(),
    }


def find_case_matrix_row(case_rows: list[dict[str, str]], case_id: str) -> tuple[dict[str, str], str, list[str]]:
    warnings: list[str] = []
    for row in case_rows:
        if row.get("case_id") == case_id:
            return row, "exact_case_id", warnings

    ready_rows = [row for row in case_rows if row.get("status") == "ready"]
    if len(ready_rows) == 1:
        warnings.append(
            "case_matrix.csv has no exact case_id match; using the only ready row as sample fallback."
        )
        return ready_rows[0], "single_ready_case_fallback", warnings

    warnings.append("case_matrix.csv has no exact case_id match and no single ready fallback row.")
    return {}, "not_found", warnings


def build_case_context(workspace: Path) -> dict[str, Any]:
    workspace = workspace.resolve()
    path_context = build_path_context(workspace)
    write_context(path_context, workspace)

    case_row = path_context["case"]
    batch_row = path_context["batch"]
    warnings: list[str] = []

    model_id = clean(case_row.get("model_id"))
    dataset_id = clean(case_row.get("dataset_id"))
    mapping_set_id = clean(case_row.get("mapping_set_id"))

    model_row = find_row(
        read_csv_rows(workspace / "03_registries" / "model_registry.csv"),
        "model_id",
        model_id,
        "model_registry.csv",
    )
    dataset_row = find_row(
        read_csv_rows(workspace / "03_registries" / "dataset_registry.csv"),
        "dataset_id",
        dataset_id,
        "dataset_registry.csv",
    )
    mapping_row = find_row(
        read_csv_rows(workspace / "03_registries" / "mapping_set_registry.csv"),
        "mapping_set_id",
        mapping_set_id,
        "mapping_set_registry.csv",
    )

    for field_name, left, right in [
        ("model_id", batch_row.get("model_id"), model_id),
        ("dataset_id", batch_row.get("dataset_id"), dataset_id),
        ("mapping_set_id", batch_row.get("mapping_set_id"), mapping_set_id),
        ("dataset_registry.model_id", dataset_row.get("model_id"), model_id),
    ]:
        if clean(left) != clean(right):
            warnings.append(f"{field_name} differs across registry rows: {left} != {right}")

    model_path = workspace_path(workspace, model_row.get("model_path", ""), "model_path")
    base_path = workspace_path(workspace, model_row.get("base_path", ""), "base_path")
    original_idf_path = base_path / clean(model_row.get("original_idf"))
    baseline_idf_path = base_path / clean(model_row.get("baseline_idf"))

    dataset_path = workspace_path(workspace, dataset_row.get("dataset_path", ""), "dataset_path")
    dataset_manifest_path = dataset_path / "dataset_manifest.json"
    dataset_manifest = read_json(dataset_manifest_path) if dataset_manifest_path.is_file() else {}
    if dataset_manifest and clean(dataset_manifest.get("case_id")) != clean(case_row.get("case_id")):
        warnings.append("dataset_manifest.json case_id differs from case_registry.csv case_id.")

    case_matrix_path = dataset_path / "cases" / "case_matrix.csv"
    case_matrix_rows = read_csv_rows(case_matrix_path) if case_matrix_path.is_file() else []
    dataset_case_row, case_match_method, case_warnings = find_case_matrix_row(
        case_matrix_rows,
        clean(case_row.get("case_id")),
    )
    warnings.extend(case_warnings)

    mapping_path = workspace_path(workspace, mapping_row.get("mapping_path", ""), "mapping_path")
    parameter_mapping_path = mapping_path / clean(mapping_row.get("parameter_mapping"))
    output_mapping_path = mapping_path / clean(mapping_row.get("output_mapping"))
    result_kpi_mapping_path = mapping_path / clean(mapping_row.get("result_kpi_mapping"))

    paths = {
        **path_context["paths"],
        "model_path": str(model_path),
        "model_path_relative": rel(model_path, workspace),
        "base_path": str(base_path),
        "base_path_relative": rel(base_path, workspace),
        "original_idf_path": str(original_idf_path),
        "original_idf_path_relative": rel(original_idf_path, workspace),
        "baseline_idf_path": str(baseline_idf_path),
        "baseline_idf_path_relative": rel(baseline_idf_path, workspace),
        "inventory_original_path": str(model_path / "inventory" / "original"),
        "inventory_original_path_relative": rel(model_path / "inventory" / "original", workspace),
        "inventory_baseline_path": str(model_path / "inventory" / "baseline"),
        "inventory_baseline_path_relative": rel(model_path / "inventory" / "baseline", workspace),
        "mappings_model_path": str(model_path / "mappings_model"),
        "mappings_model_path_relative": rel(model_path / "mappings_model", workspace),
        "baseline_results_path": str(model_path / "baseline_results" / "designbuilder_baseline_eplusout"),
        "baseline_results_path_relative": rel(
            model_path / "baseline_results" / "designbuilder_baseline_eplusout",
            workspace,
        ),
        "dataset_path": str(dataset_path),
        "dataset_path_relative": rel(dataset_path, workspace),
        "dataset_manifest_path": str(dataset_manifest_path),
        "dataset_manifest_path_relative": rel(dataset_manifest_path, workspace),
        "dataset_source_file_path": str(
            optional_workspace_path(workspace, dataset_row.get("source_file", ""), "source_file") or ""
        ),
        "dataset_source_file_path_relative": dataset_row.get("source_file", ""),
        "normalized_path": str(dataset_path / "normalized"),
        "normalized_path_relative": rel(dataset_path / "normalized", workspace),
        "dataset_cases_path": str(dataset_path / "cases"),
        "dataset_cases_path_relative": rel(dataset_path / "cases", workspace),
        "dataset_validation_path": str(dataset_path / "validation"),
        "dataset_validation_path_relative": rel(dataset_path / "validation", workspace),
        "case_matrix_path": str(case_matrix_path),
        "case_matrix_path_relative": rel(case_matrix_path, workspace),
        "mapping_set_path": str(mapping_path),
        "mapping_set_path_relative": rel(mapping_path, workspace),
        "parameter_mapping_path": str(parameter_mapping_path),
        "parameter_mapping_path_relative": rel(parameter_mapping_path, workspace),
        "output_mapping_path": str(output_mapping_path),
        "output_mapping_path_relative": rel(output_mapping_path, workspace),
        "result_kpi_mapping_path": str(result_kpi_mapping_path),
        "result_kpi_mapping_path_relative": rel(result_kpi_mapping_path, workspace),
    }

    files = {
        "original_idf": file_status(original_idf_path),
        "baseline_idf": file_status(baseline_idf_path),
        "dataset_manifest": file_status(dataset_manifest_path),
        "dataset_source_file": file_status(
            optional_workspace_path(workspace, dataset_row.get("source_file", ""), "source_file")
        ),
        "case_matrix": file_status(case_matrix_path),
        "parameter_mapping": file_status(parameter_mapping_path),
        "output_mapping": file_status(output_mapping_path),
        "result_kpi_mapping": file_status(result_kpi_mapping_path),
        "mappings_model": file_status(model_path / "mappings_model"),
        "baseline_results": file_status(model_path / "baseline_results" / "designbuilder_baseline_eplusout"),
    }

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "active_run": path_context["active_run"],
        "ids": {
            "batch_id": clean(batch_row.get("batch_id")),
            "case_id": clean(case_row.get("case_id")),
            "run_id": path_context["active_run"]["active_run_id"],
            "model_id": model_id,
            "dataset_id": dataset_id,
            "mapping_set_id": mapping_set_id,
        },
        "registry": {
            "batch": batch_row,
            "case": case_row,
            "model": model_row,
            "dataset": dataset_row,
            "mapping_set": mapping_row,
        },
        "dataset_manifest": dataset_manifest,
        "dataset_case": {
            "match_method": case_match_method,
            "row": dataset_case_row,
        },
        "paths": paths,
        "files": files,
        "warnings": warnings,
    }


def write_case_context(context: dict[str, Any]) -> Path:
    out_path = Path(context["paths"]["generated_path"]) / "case_context.json"
    out_path.write_text(json.dumps(context, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Load the active case context for engine scripts.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    context = build_case_context(workspace)
    out_path = write_case_context(context)

    print(f"workspace={workspace}")
    print(f"batch_id={context['ids']['batch_id']}")
    print(f"case_id={context['ids']['case_id']}")
    print(f"run_id={context['ids']['run_id']}")
    print(f"model_id={context['ids']['model_id']}")
    print(f"dataset_id={context['ids']['dataset_id']}")
    print(f"mapping_set_id={context['ids']['mapping_set_id']}")
    print(f"case_matrix_match={context['dataset_case']['match_method']}")
    print(f"warnings={len(context['warnings'])}")
    print(f"case_context={rel(out_path, workspace)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
