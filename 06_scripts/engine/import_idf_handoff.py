from __future__ import print_function

import argparse
import csv
import datetime
import hashlib
import json
import os
import shutil

DEFAULT_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace"
DEFAULT_DB_IDF_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Xu ly data\DB_IDF_Workspace"


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def now_text():
    return datetime.datetime.now().isoformat().split(".")[0]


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
        reader = csv.DictReader(handle)
        return list(reader)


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
    candidates = [explicit_root, os.environ.get("DB_WORKSPACE_ROOT"), DEFAULT_WORKSPACE_ROOT]
    for root in candidates:
        if root and os.path.isfile(os.path.join(root, "active_run.json")):
            return os.path.abspath(root)
    raise RuntimeError("Cannot find Script workspace root.")


def resolve_path(base_root, path_text):
    if os.path.isabs(path_text):
        return path_text
    return os.path.abspath(os.path.join(base_root, path_text))


def find_bridge_row(workspace_root, case_id):
    bridge_path = os.path.join(workspace_root, "03_registries", "geometry_case_bridge.csv")
    for row in read_csv_rows(bridge_path):
        if clean(row.get("case_id")) == case_id:
            return row, bridge_path
    raise RuntimeError("No geometry bridge row found for case_id={0}".format(case_id))


def run_import(workspace_root=None, db_idf_workspace_root=None):
    workspace_root = resolve_workspace_root(workspace_root)
    db_idf_workspace_root = os.path.abspath(db_idf_workspace_root or DEFAULT_DB_IDF_WORKSPACE_ROOT)
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    case_id = clean(active_run.get("active_case_id"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    if not case_id or not batch_id or not run_id:
        raise RuntimeError("active_run.json must define active_batch_id, active_case_id and active_run_id.")

    generated_dir = os.path.join(workspace_root, "07_runs", batch_id, run_id, "generated")
    if not os.path.isdir(generated_dir):
        os.makedirs(generated_dir)

    bridge, bridge_path = find_bridge_row(workspace_root, case_id)
    geometry_root = resolve_path(db_idf_workspace_root, clean(bridge.get("geometry_output_root")))
    manifest_src = os.path.join(geometry_root, "reports", "idf_handoff_manifest.json")
    manifest = read_json(manifest_src)

    checks = []
    def check(name, ok, message):
        checks.append({"name": name, "status": "PASS" if ok else "FAIL", "message": message})
        if not ok:
            raise RuntimeError(message)

    check("case_id", clean(manifest.get("case_id")) == case_id, "Manifest case_id must match active_run case_id.")
    check("geometry_project_id", clean(manifest.get("geometry_project_id")) == clean(bridge.get("geometry_project_id")), "Manifest geometry_project_id must match bridge.")
    check("model_id", clean(manifest.get("model_id")) == clean(bridge.get("model_id")), "Manifest model_id must match bridge.")

    idf_src = resolve_path(db_idf_workspace_root, clean(manifest.get("idf_output_path")))
    check("idf_exists", os.path.isfile(idf_src), "Source IDF must exist: {0}".format(idf_src))
    check("idf_sha256", sha256_file(idf_src) == clean(manifest.get("idf_sha256")), "Source IDF checksum must match manifest.")

    manifest_dst = os.path.join(generated_dir, "idf_handoff_manifest.json")
    idf_dst = os.path.join(generated_dir, "geometry_input.idf")
    shutil.copy2(manifest_src, manifest_dst)
    shutil.copy2(idf_src, idf_dst)

    status = {
        "created_at": now_text(),
        "overall_status": "PASS",
        "case_id": case_id,
        "batch_id": batch_id,
        "run_id": run_id,
        "bridge_path": bridge_path,
        "source_manifest": manifest_src,
        "copied_manifest": manifest_dst,
        "source_idf": idf_src,
        "copied_idf": idf_dst,
        "copied_idf_sha256": sha256_file(idf_dst),
        "checks": checks,
    }
    status_path = os.path.join(generated_dir, "idf_handoff_import_status.json")
    write_json(status_path, status)
    return status_path


def main():
    parser = argparse.ArgumentParser(description="Copy latest DB_IDF handoff into the active Script workspace run folder.")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--db-idf-workspace", default=None)
    args = parser.parse_args()
    print(run_import(args.workspace, args.db_idf_workspace))


if __name__ == "__main__":
    main()
