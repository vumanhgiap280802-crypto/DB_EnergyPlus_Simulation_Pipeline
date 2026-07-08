"""Probe DesignBuilder table/template write methods.

This script is intentionally separate from before_energy_idf_generation.py.
It is safe by default: outside DesignBuilder it writes only dry-run reports,
and inside DesignBuilder it only checks whether candidate methods exist.

Only use --allow-write on a copied .dsb model. The write probe is limited to
writing an existing record cell back to the same value, then reading it again.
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
HOOK_NAME = "discover_designbuilder_write_methods"

TARGET_TABLES = [
    "LightingTemplates",
    "ActivityTemplates",
    "Schedules",
    "Profiles",
]

REQUIRED_METHOD_NAMES = [
    "LoadFromFile",
    "ImportFromFile",
    "SaveToFile",
    "SetCell",
    "SetValue",
    "AddRow",
    "InsertRow",
    "Copy",
    "Clone",
    "Duplicate",
    "Commit",
    "Apply",
]

OWNER_METHOD_NAMES = [
    "AddTable",
    "AddTableFromFile",
    "CopyTable",
    "CopyTableToComponents",
    "CopyTableToTemplates",
]

TABLE_METHOD_NAMES = [
    "AddRecord",
    "RemoveRecordByIndex",
    "RemoveRecordByHandle",
    "AddField",
    "GetUniqueId",
]

RECORD_METHOD_NAMES = [
    "GetKeyFromIndex",
    "IncrementDataByValueAtIndex",
]

REPORT_FIELDS = [
    "timestamp",
    "hook",
    "case_id",
    "object_level",
    "table_name",
    "probe_scope",
    "method_name",
    "method_exists",
    "probe_status",
    "mutation_allowed",
    "message",
]


def now_text():
    return datetime.datetime.now().isoformat().split(".")[0]


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def truthy(value):
    return clean(value).lower() in ("1", "true", "yes", "y")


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


def write_csv(path, rows):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report_row(case_id, object_level, table_name, scope, method_name, exists, status, mutation_allowed, message):
    return {
        "timestamp": now_text(),
        "hook": HOOK_NAME,
        "case_id": clean(case_id),
        "object_level": clean(object_level),
        "table_name": clean(table_name),
        "probe_scope": clean(scope),
        "method_name": clean(method_name),
        "method_exists": clean(exists),
        "probe_status": clean(status),
        "mutation_allowed": clean(mutation_allowed),
        "message": clean(message),
    }


def load_active_context(workspace_root):
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    generated_path = os.path.join(workspace_root, "07_runs", batch_id, run_id, "generated")
    plan_path = os.path.join(generated_path, "db_apply_plan.json")
    plan = read_json(plan_path) if os.path.isfile(plan_path) else {}
    case_id = clean(plan.get("ids", {}).get("case_id")) or clean(active_run.get("active_case_id"))
    return active_run, generated_path, plan, case_id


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


def get_site(api_env):
    if api_env is None:
        return None
    return getattr(api_env, "Site", None)


def get_buildings(api_env, active_bldg):
    if active_bldg is not None:
        return [active_bldg]
    site = get_site(api_env)
    if site is None:
        return []
    return to_list(getattr(site, "Buildings", None))


def get_probe_objects(api_env, active_bldg):
    objects = []
    site = get_site(api_env)
    if site is not None:
        objects.append(("Site", site))
    for index, building in enumerate(get_buildings(api_env, active_bldg)):
        objects.append(("Building_{0}".format(index + 1), building))
    return objects


def unique_names(names):
    result = []
    seen = set()
    for name in names:
        if name in seen:
            continue
        seen.add(name)
        result.append(name)
    return result


def candidate_methods(scope):
    if scope == "owner":
        return unique_names(REQUIRED_METHOD_NAMES + OWNER_METHOD_NAMES)
    if scope == "table":
        return unique_names(REQUIRED_METHOD_NAMES + TABLE_METHOD_NAMES)
    if scope == "record":
        return unique_names(REQUIRED_METHOD_NAMES + RECORD_METHOD_NAMES)
    return list(REQUIRED_METHOD_NAMES)


def method_exists(target, method_name):
    if target is None:
        return False, "Object is not available."
    try:
        member = getattr(target, method_name)
    except Exception:
        return False, "Method is not present."
    if callable(member):
        return True, "Method is callable."
    return False, "Member exists but is not callable."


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


def add_method_rows(rows, case_id, object_level, table_name, scope, target):
    for method_name in candidate_methods(scope):
        exists, message = method_exists(target, method_name)
        rows.append(
            report_row(
                case_id,
                object_level,
                table_name,
                scope,
                method_name,
                "yes" if exists else "no",
                "METHOD_FOUND" if exists else "METHOD_MISSING",
                "no",
                message,
            )
        )


def first_record(table):
    for attr_name in ("Records", "records", "Rows", "rows"):
        try:
            records = to_list(getattr(table, attr_name, None))
            if records:
                return records[0], "First record read from {0}.".format(attr_name)
        except Exception:
            pass

    for method_name in ("GetRecordByIndex", "GetRecord"):
        method = getattr(table, method_name, None)
        if method is None:
            continue
        for index in (0, 1):
            try:
                record = method(index)
                if record is not None:
                    return record, "First record read using {0}({1}).".format(method_name, index)
            except Exception:
                pass

    try:
        record = table[0]
        if record is not None:
            return record, "First record read using table[0]."
    except Exception:
        pass

    return None, "No readable table record was found."


def read_record_cell(record):
    for key in ("Name", 1, 0):
        try:
            value = record[key]
            return key, value, "Read record cell {0}.".format(key)
        except Exception:
            pass
    return None, "", "No readable record cell was found."


def same_value_write_probe(record):
    key, value, read_message = read_record_cell(record)
    if key is None:
        return False, read_message

    try:
        record[key] = value
    except Exception as exc:
        return False, "Same-value record write failed at {0}: {1}".format(key, exc)

    try:
        after_value = record[key]
    except Exception as exc:
        return False, "Same-value write completed, but read-back failed: {0}".format(exc)

    if clean(after_value) == clean(value):
        return True, "Same-value write/read-back succeeded for record cell {0}.".format(key)
    return False, "Read-back value changed unexpectedly at record cell {0}.".format(key)


def add_record_probe_rows(rows, case_id, object_level, table_name, table, allow_write):
    record, record_message = first_record(table)
    if record is None:
        rows.append(
            report_row(
                case_id,
                object_level,
                table_name,
                "record",
                "RecordIndexerSameValue",
                "no",
                "SKIPPED",
                "no",
                record_message,
            )
        )
        return

    add_method_rows(rows, case_id, object_level, table_name, "record", record)

    if not allow_write:
        rows.append(
            report_row(
                case_id,
                object_level,
                table_name,
                "record_write_test",
                "RecordIndexerSameValue",
                "yes",
                "WRITE_GUARDED",
                "no",
                "Write test skipped. Use --allow-write only on a copied .dsb model.",
            )
        )
        return

    ok, message = same_value_write_probe(record)
    rows.append(
        report_row(
            case_id,
            object_level,
            table_name,
            "record_write_test",
            "RecordIndexerSameValue",
            "yes",
            "WRITE_PASS" if ok else "WRITE_FAIL",
            "yes",
            message,
        )
    )


def add_dry_run_rows(rows, case_id):
    for table_name in TARGET_TABLES:
        rows.append(
            report_row(
                case_id,
                "Site/Building",
                table_name,
                "owner_table",
                "GetTable",
                "",
                "DRY_RUN",
                "no",
                "DesignBuilder API is not available.",
            )
        )
        for scope in ("owner", "table", "record"):
            for method_name in candidate_methods(scope):
                rows.append(
                    report_row(
                        case_id,
                        "Site/Building",
                        table_name,
                        scope,
                        method_name,
                        "",
                        "DRY_RUN",
                        "no",
                        "DesignBuilder API is not available.",
                    )
                )


def probe_object_tables(rows, case_id, object_level, obj, allow_write):
    add_method_rows(rows, case_id, object_level, "", "owner", obj)

    for table_name in TARGET_TABLES:
        table, message = get_table(obj, table_name)
        table_ok = table is not None
        rows.append(
            report_row(
                case_id,
                object_level,
                table_name,
                "owner_table",
                "GetTable",
                "yes" if table_ok else "no",
                "TABLE_READ_OK" if table_ok else "TABLE_READ_FAIL",
                "no",
                message,
            )
        )
        if not table_ok:
            continue

        add_method_rows(rows, case_id, object_level, table_name, "table", table)
        add_record_probe_rows(rows, case_id, object_level, table_name, table, allow_write)


def summarize(rows, dry_run):
    counts = {}
    for row in rows:
        status = clean(row.get("probe_status"))
        counts[status] = counts.get(status, 0) + 1

    if counts.get("FAIL", 0):
        overall = "FAIL"
    elif dry_run:
        overall = "DRY_RUN"
    elif counts.get("WRITE_FAIL", 0):
        overall = "WARN"
    elif counts.get("METHOD_FOUND", 0) or counts.get("TABLE_READ_OK", 0):
        overall = "PASS"
    else:
        overall = "WARN"
    return overall, counts


def run_write_method_probe(workspace_root=None, dry_run=None, allow_write=False):
    workspace_root = find_workspace_root(workspace_root)
    active_run, generated_path, plan, case_id = load_active_context(workspace_root)
    api_env, active_bldg = get_designbuilder_api()
    if dry_run is None:
        dry_run = api_env is None and active_bldg is None

    rows = []
    if dry_run:
        add_dry_run_rows(rows, case_id)
    else:
        objects = get_probe_objects(api_env, active_bldg)
        if not objects:
            rows.append(
                report_row(
                    case_id,
                    "Site/Building",
                    "",
                    "api",
                    "detect_objects",
                    "no",
                    "NO_OBJECTS",
                    "no",
                    "No Site or Building objects are available.",
                )
            )
        for object_level, obj in objects:
            probe_object_tables(rows, case_id, object_level, obj, allow_write)

    suffix = "_dry_run" if dry_run else ""
    report_path = os.path.join(generated_path, "db_write_method_probe_report{0}.csv".format(suffix))
    status_path = os.path.join(generated_path, "db_write_method_probe_status{0}.json".format(suffix))
    write_csv(report_path, rows)

    overall, counts = summarize(rows, dry_run)
    write_json(
        status_path,
        {
            "generated_at": now_text(),
            "hook": HOOK_NAME,
            "overall_status": overall,
            "status_counts": counts,
            "workspace_root": workspace_root,
            "active_run": active_run,
            "ids": plan.get("ids", {}),
            "target_tables": TARGET_TABLES,
            "report_path": safe_rel(report_path, workspace_root),
            "allow_write": bool(allow_write),
            "notes": [
                "This probe discovers candidate DesignBuilder methods for template and schedule table writes.",
                "Dry-run mode does not access the DesignBuilder API.",
                "Rows marked WRITE_GUARDED mean no model mutation was attempted.",
                "Use --allow-write only on a copied .dsb model; the write probe writes an existing record cell back to the same value.",
                "Do not update before_energy_idf_generation.py to write lighting/schedule templates until this probe confirms the method path in DesignBuilder.",
            ],
        },
    )
    return status_path


def before_energy_idf_generation():
    try:
        allow_write = truthy(os.environ.get("DB_ALLOW_WRITE_METHOD_PROBE"))
        run_write_method_probe(allow_write=allow_write)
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
        write_json(
            os.path.join(generated_path, "db_write_method_probe_status.json"),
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
    parser = argparse.ArgumentParser(description="Probe DesignBuilder template/schedule write methods.")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-write", action="store_true")
    args = parser.parse_args()

    status_path = run_write_method_probe(args.workspace, dry_run=args.dry_run, allow_write=args.allow_write)
    status = read_json(status_path)
    print("status={0}".format(status.get("overall_status")))
    print("status_file={0}".format(status_path))
    for key in sorted(status.get("status_counts", {})):
        print("{0}={1}".format(key.lower(), status["status_counts"][key]))
    return 0 if status.get("overall_status") in ("PASS", "WARN", "DRY_RUN") else 1


if __name__ == "__main__":
    sys.exit(main())
