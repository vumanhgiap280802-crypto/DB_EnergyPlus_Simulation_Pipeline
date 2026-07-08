from __future__ import print_function

import argparse
import csv
import hashlib
import json
import os

DEFAULT_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace"
REPORT_FIELDS = ["status", "check_group", "check_name", "source_file", "message", "details"]


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def read_json(path):
    with open(path, "r") as handle:
        text = handle.read()
    if text.startswith("\ufeff"):
        text = text[1:]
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
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def resolve_workspace_root(explicit_root=None):
    for root in [explicit_root, os.environ.get("DB_WORKSPACE_ROOT"), DEFAULT_WORKSPACE_ROOT]:
        if root and os.path.isfile(os.path.join(root, "active_run.json")):
            return os.path.abspath(root)
    raise RuntimeError("Cannot find Script workspace root.")


def row(status, group, name, source, message, details=""):
    return {"status": status, "check_group": group, "check_name": name, "source_file": source, "message": message, "details": details}


def find_csv_row(path, key, value):
    for item in read_csv_rows(path):
        if clean(item.get(key)) == value:
            return item
    return None


def run_preflight(workspace_root=None):
    workspace_root = resolve_workspace_root(workspace_root)
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    case_id = clean(active_run.get("active_case_id"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    generated_dir = os.path.join(workspace_root, "07_runs", batch_id, run_id, "generated")
    validation_dir = os.path.join(workspace_root, "07_runs", batch_id, run_id, "validation")
    rows = []

    manifest_path = os.path.join(generated_dir, "idf_handoff_manifest.json")
    idf_path = os.path.join(generated_dir, "geometry_input.idf")
    bridge_path = os.path.join(workspace_root, "03_registries", "geometry_case_bridge.csv")
    case_registry_path = os.path.join(workspace_root, "03_registries", "case_registry.csv")
    dataset_registry_path = os.path.join(workspace_root, "03_registries", "dataset_registry.csv")

    rows.append(row("PASS" if os.path.isfile(manifest_path) else "FAIL", "handoff_files", "manifest_exists", manifest_path, "Copied handoff manifest exists." if os.path.isfile(manifest_path) else "Copied handoff manifest is missing."))
    rows.append(row("PASS" if os.path.isfile(idf_path) else "FAIL", "handoff_files", "idf_exists", idf_path, "Copied geometry IDF exists." if os.path.isfile(idf_path) else "Copied geometry IDF is missing."))

    manifest = read_json(manifest_path) if os.path.isfile(manifest_path) else {}
    bridge = find_csv_row(bridge_path, "case_id", case_id) if os.path.isfile(bridge_path) else None
    case_row = find_csv_row(case_registry_path, "case_id", case_id) if os.path.isfile(case_registry_path) else None
    dataset_row = find_csv_row(dataset_registry_path, "case_id", case_id) if os.path.isfile(dataset_registry_path) else None

    rows.append(row("PASS" if bridge else "FAIL", "registry", "bridge_case_match", bridge_path, "Bridge row matches active case_id." if bridge else "No bridge row for active case_id."))
    rows.append(row("PASS" if case_row else "FAIL", "registry", "case_registry_match", case_registry_path, "Case registry row matches active case_id." if case_row else "No case registry row for active case_id."))
    rows.append(row("PASS" if dataset_row else "FAIL", "registry", "dataset_registry_match", dataset_registry_path, "Dataset registry row matches active case_id." if dataset_row else "No dataset registry row for active case_id."))

    if manifest:
        rows.append(row("PASS" if clean(manifest.get("case_id")) == case_id else "FAIL", "manifest", "case_id", manifest_path, "Manifest case_id matches active case_id."))
        if bridge:
            rows.append(row("PASS" if clean(manifest.get("geometry_project_id")) == clean(bridge.get("geometry_project_id")) else "FAIL", "manifest", "geometry_project_id", manifest_path, "Manifest geometry_project_id matches bridge."))
            rows.append(row("PASS" if clean(manifest.get("model_id")) == clean(bridge.get("model_id")) else "FAIL", "manifest", "model_id", manifest_path, "Manifest model_id matches bridge."))
        rows.append(row("PASS" if int(manifest.get("adiabatic_wall_count") or 0) > 0 else "FAIL", "manifest", "adiabatic_wall_count", manifest_path, "Manifest has adiabatic wall targets."))
        if os.path.isfile(idf_path):
            rows.append(row("PASS" if sha256_file(idf_path) == clean(manifest.get("idf_sha256")) else "FAIL", "manifest", "idf_sha256", idf_path, "Copied IDF checksum matches manifest."))

    fail_count = sum(1 for item in rows if item["status"] == "FAIL")
    warn_count = sum(1 for item in rows if item["status"] == "WARN")
    overall = "FAIL" if fail_count else ("WARN" if warn_count else "PASS")
    report_path = os.path.join(validation_dir, "idf_handoff_preflight_report.csv")
    status_path = os.path.join(generated_dir, "idf_handoff_preflight_status.json")
    write_csv(report_path, rows)
    write_json(status_path, {"overall_status": overall, "case_id": case_id, "report_path": report_path, "fail_count": fail_count, "warn_count": warn_count})
    if fail_count:
        raise SystemExit(1)
    return status_path


def main():
    parser = argparse.ArgumentParser(description="Validate copied IDF handoff for the active DesignBuilder run.")
    parser.add_argument("--workspace", default=None)
    args = parser.parse_args()
    print(run_preflight(args.workspace))


if __name__ == "__main__":
    main()
