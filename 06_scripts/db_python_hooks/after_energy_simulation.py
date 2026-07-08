from __future__ import print_function

import argparse
import csv
import datetime
import json
import os
import re
import shutil
import sys
import traceback


DEFAULT_WORKSPACE_ROOT = r"C:\Users\ASUS\Desktop\Design Builder\Script\DB_Generic_Simulation_Workspace"
DEFAULT_ENERGYPLUS_DIR = r"C:\Users\ASUS\AppData\Local\DesignBuilder\EnergyPlus"
HOOK_NAME = "after_energy_simulation"

RAW_OUTPUT_FILES = [
    "eplusout.sql",
    "eplustbl.csv",
    "eplusout.err",
    "eplusout.end",
]

SQL_FRESHNESS_TOLERANCE_SECONDS = 30

LOG_FIELDS = [
    "timestamp",
    "hook",
    "category",
    "target",
    "action",
    "status",
    "message",
]

KPI_FIELDS = [
    "case_id",
    "run_id",
    "kpi_name",
    "value",
    "unit",
    "source_file",
    "source_type",
    "key_value",
    "variable_or_meter",
    "frequency",
    "aggregation",
    "status",
    "message",
]

VALIDATION_FIELDS = [
    "case_id",
    "run_id",
    "check_name",
    "target",
    "status",
    "value",
    "message",
]

ERR_FIELDS = [
    "case_id",
    "run_id",
    "line_number",
    "severity",
    "message",
]

TABULAR_FIELDS = [
    "case_id",
    "run_id",
    "report_name",
    "report_for",
    "table_name",
    "row_name",
    "column_name",
    "units",
    "value",
]

DICTIONARY_FIELDS = [
    "case_id",
    "run_id",
    "report_data_dictionary_index",
    "is_meter",
    "type",
    "index_group",
    "timestep_type",
    "key_value",
    "name",
    "reporting_frequency",
    "schedule_name",
    "units",
]


def now_text():
    return datetime.datetime.now().isoformat().split(".")[0]


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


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


def read_csv_rows(path):
    with open(path, "r") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, fieldnames):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def log_row(category, target, action, status, message=""):
    return {
        "timestamp": now_text(),
        "hook": HOOK_NAME,
        "category": category,
        "target": target,
        "action": action,
        "status": status,
        "message": message,
    }


def validation_row(case_id, run_id, check_name, target, status, value="", message=""):
    return {
        "case_id": case_id,
        "run_id": run_id,
        "check_name": check_name,
        "target": target,
        "status": status,
        "value": value,
        "message": message,
    }


def load_run_context(workspace_root):
    active_run = read_json(os.path.join(workspace_root, "active_run.json"))
    batch_id = clean(active_run.get("active_batch_id"))
    run_id = clean(active_run.get("active_run_id"))
    run_path = os.path.join(workspace_root, "07_runs", batch_id, run_id)
    generated_path = os.path.join(run_path, "generated")
    results_path = os.path.join(run_path, "results")
    plan = read_json(os.path.join(generated_path, "db_apply_plan.json"))
    kpis_path = os.path.join(generated_path, "db_apply_tables", "kpis_to_collect.csv")
    kpis = read_csv_rows(kpis_path)
    return active_run, plan, run_path, generated_path, results_path, kpis


def get_designbuilder_api():
    return globals().get("api_environment"), globals().get("active_building")


def get_api_energyplus_dir(api_env):
    if api_env is None:
        return ""
    try:
        folder = clean(getattr(api_env, "EnergyPlusFolder", ""))
        if folder:
            return os.path.abspath(folder)
    except Exception:
        pass
    return ""


def resolve_energyplus_dir(explicit_source_dir=None):
    if explicit_source_dir:
        return os.path.abspath(explicit_source_dir)
    env_dir = os.environ.get("DB_ENERGYPLUS_OUTPUT_DIR")
    if env_dir:
        return os.path.abspath(env_dir)
    api_env, _active_bldg = get_designbuilder_api()
    api_dir = get_api_energyplus_dir(api_env)
    if api_dir:
        return api_dir
    return DEFAULT_ENERGYPLUS_DIR


def copy_outputs(source_dir, results_path, logs, validation, case_id, run_id, dry_run):
    copied = {}
    if not os.path.isdir(results_path):
        os.makedirs(results_path)

    for name in RAW_OUTPUT_FILES:
        source_path = os.path.join(source_dir, name)
        target_path = os.path.join(results_path, name)
        if not os.path.isfile(source_path):
            validation.append(validation_row(case_id, run_id, "source_file_exists", name, "FAIL", "", "Missing EnergyPlus output file."))
            logs.append(log_row("copy_output", name, "copy_to_results", "FAIL", "Missing source file {0}.".format(source_path)))
            continue
        validation.append(validation_row(case_id, run_id, "source_file_exists", name, "PASS", safe_rel(source_path, source_dir), "Source file exists."))
        copied[name] = target_path
        if dry_run:
            logs.append(log_row("copy_output", name, "copy_to_results", "DRY_RUN", "Would copy to {0}.".format(target_path)))
        else:
            shutil.copyfile(source_path, target_path)
            logs.append(log_row("copy_output", name, "copy_to_results", "COPIED", "Copied to {0}.".format(target_path)))
    return copied


def source_output_mtimes(source_dir):
    result = {}
    for name in RAW_OUTPUT_FILES + ["in.idf"]:
        path = os.path.join(source_dir, name)
        if os.path.isfile(path):
            result[name] = os.path.getmtime(path)
    return result


def mtime_text(value):
    if value is None:
        return ""
    return datetime.datetime.fromtimestamp(value).isoformat().split(".")[0]


def validate_sql_freshness(mtimes, validation, logs, case_id, run_id):
    sql_mtime = mtimes.get("eplusout.sql")
    if sql_mtime is None:
        message = "eplusout.sql is missing, so SQL KPIs cannot be trusted."
        validation.append(validation_row(case_id, run_id, "sqlite_freshness", "eplusout.sql", "FAIL", "", message))
        logs.append(log_row("validate", "eplusout.sql", "check_freshness", "FAIL", message))
        return False, message

    reference_names = ["eplusout.end", "eplustbl.csv", "eplusout.err"]
    reference_mtimes = [mtimes.get(name) for name in reference_names if mtimes.get(name) is not None]
    if not reference_mtimes:
        message = "Cannot compare eplusout.sql age because current end/csv/err files are missing."
        validation.append(validation_row(case_id, run_id, "sqlite_freshness", "eplusout.sql", "FAIL", mtime_text(sql_mtime), message))
        logs.append(log_row("validate", "eplusout.sql", "check_freshness", "FAIL", message))
        return False, message

    newest_reference = max(reference_mtimes)
    if sql_mtime + SQL_FRESHNESS_TOLERANCE_SECONDS < newest_reference:
        message = "eplusout.sql is older than current simulation outputs. sql={0}; latest_output={1}.".format(
            mtime_text(sql_mtime),
            mtime_text(newest_reference),
        )
        validation.append(validation_row(case_id, run_id, "sqlite_freshness", "eplusout.sql", "FAIL", mtime_text(sql_mtime), message))
        logs.append(log_row("validate", "eplusout.sql", "check_freshness", "FAIL", message))
        return False, message

    message = "eplusout.sql timestamp matches the current simulation output window."
    validation.append(validation_row(case_id, run_id, "sqlite_freshness", "eplusout.sql", "PASS", mtime_text(sql_mtime), message))
    logs.append(log_row("validate", "eplusout.sql", "check_freshness", "PASS", message))
    return True, message


def validate_current_idf_sqlite(source_dir, validation, logs, case_id, run_id):
    idf_path = os.path.join(source_dir, "in.idf")
    if not os.path.isfile(idf_path):
        message = "Current in.idf is missing, so Output:SQLite cannot be checked."
        validation.append(validation_row(case_id, run_id, "idf_output_sqlite", "in.idf", "FAIL", "", message))
        logs.append(log_row("validate", "in.idf", "check_output_sqlite", "FAIL", message))
        return 0

    count = 0
    with open(idf_path, "r") as handle:
        for line in handle:
            if "Output:SQLite" in line:
                count += 1

    if count == 1:
        message = "Current in.idf contains exactly one Output:SQLite object."
        validation.append(validation_row(case_id, run_id, "idf_output_sqlite", "in.idf", "PASS", count, message))
        logs.append(log_row("validate", "in.idf", "check_output_sqlite", "PASS", message))
    elif count == 0:
        message = "Current in.idf has no Output:SQLite. Check that before_energy_simulation is attached to the Before Energy Simulation stage."
        validation.append(validation_row(case_id, run_id, "idf_output_sqlite", "in.idf", "FAIL", count, message))
        logs.append(log_row("validate", "in.idf", "check_output_sqlite", "FAIL", message))
    else:
        message = "Current in.idf has more than one Output:SQLite object."
        validation.append(validation_row(case_id, run_id, "idf_output_sqlite", "in.idf", "FAIL", count, message))
        logs.append(log_row("validate", "in.idf", "check_output_sqlite", "FAIL", message))
    return count


def read_text(path):
    with open(path, "r") as handle:
        return handle.read()


def parse_final_counts(text):
    result = {"warnings": None, "severe": None}
    match = re.search(r"Completed Successfully--\s*(\d+)\s+Warning;\s*(\d+)\s+Severe Errors", text, re.IGNORECASE)
    if match:
        result["warnings"] = int(match.group(1))
        result["severe"] = int(match.group(2))
    return result


def normalize_err(err_path, output_path, case_id, run_id):
    rows = []
    counts = {"Warning": 0, "Severe": 0, "Fatal": 0}
    pattern = re.compile(r"\*\*\s*(Warning|Severe|Fatal)\s*\*\*\s*(.*)", re.IGNORECASE)
    with open(err_path, "r") as handle:
        for line_number, line in enumerate(handle, 1):
            match = pattern.search(line)
            if not match:
                continue
            severity = match.group(1).title()
            message = clean(match.group(2))
            counts[severity] = counts.get(severity, 0) + 1
            rows.append(
                {
                    "case_id": case_id,
                    "run_id": run_id,
                    "line_number": line_number,
                    "severity": severity,
                    "message": message,
                }
            )
    write_csv(output_path, rows, ERR_FIELDS)
    return counts


def normalize_frequency(value):
    key = clean(value).lower().replace(" ", "")
    if key == "runperiod":
        return "Run Period"
    if key == "hourly":
        return "Hourly"
    if key == "daily":
        return "Daily"
    if key == "monthly":
        return "Monthly"
    if key == "annual":
        return "Annual"
    return clean(value)


def parse_float(value):
    text = clean(value).replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except Exception:
        return None


def apply_conversion(value, conversion):
    if value is None:
        return None
    conversion = clean(conversion)
    if not conversion or conversion.lower() in ("none", "count"):
        return value
    if conversion.startswith("/"):
        divisor = parse_float(conversion[1:])
        if divisor:
            return value / divisor
    return value


def aggregate_values(values, aggregation):
    if not values:
        return None
    aggregation = clean(aggregation).lower()
    if aggregation == "max":
        return max(values)
    if aggregation == "min":
        return min(values)
    if aggregation in ("average", "avg", "mean"):
        return sum(values) / float(len(values))
    return sum(values)


def format_value(value):
    if value is None:
        return ""
    return ("{0:.8f}".format(float(value))).rstrip("0").rstrip(".")


def clean_unit(value):
    text = clean(value)
    return text.replace("m" + chr(194) + chr(178), "m2").replace("m" + chr(178), "m2")


def split_column_and_unit(value):
    text = clean(value)
    match = re.match(r"^(.*?)\s*\[([^\]]+)\]\s*$", text)
    if match:
        return clean(match.group(1)), clean_unit(match.group(2))
    return text, ""


def normalize_eplustbl_csv(csv_path, output_path, case_id, run_id):
    rows = []
    report_name = ""
    report_for = ""
    table_name = ""
    headers = []

    with open(csv_path, "r") as handle:
        reader = csv.reader(handle)
        for cells in reader:
            cells = [clean(cell) for cell in cells]
            if not any(cells):
                continue
            if cells[0] == "REPORT:":
                report_name = clean(cells[1]) if len(cells) > 1 else ""
                table_name = ""
                headers = []
                continue
            if cells[0] == "FOR:":
                report_for = clean(cells[1]) if len(cells) > 1 else ""
                continue

            non_empty = [cell for cell in cells if cell]
            if len(non_empty) == 1 and cells[0] and not cells[0].startswith("-"):
                table_name = cells[0]
                headers = []
                continue

            if len(cells) > 2 and not cells[0] and not cells[1] and any(cells[2:]):
                headers = cells
                continue

            if not table_name or not headers or len(cells) < 3 or not cells[1]:
                continue

            row_name = cells[1]
            limit = min(len(headers), len(cells))
            for index in range(2, limit):
                value = clean(cells[index])
                header = clean(headers[index])
                if not value and not header:
                    continue
                column_name, units = split_column_and_unit(header)
                rows.append(
                    {
                        "case_id": case_id,
                        "run_id": run_id,
                        "report_name": report_name,
                        "report_for": report_for,
                        "table_name": table_name,
                        "row_name": row_name,
                        "column_name": column_name,
                        "units": units,
                        "value": value,
                    }
                )

    write_csv(output_path, rows, TABULAR_FIELDS)
    return len(rows)


def sql_has_table(connection, table_or_view):
    row = connection.execute(
        "select name from sqlite_master where name=? and type in (?, ?)",
        (table_or_view, "table", "view"),
    ).fetchone()
    return row is not None


def export_sql_dictionary(connection, output_path, case_id, run_id):
    rows = []
    query = (
        "select ReportDataDictionaryIndex, IsMeter, Type, IndexGroup, TimestepType, "
        "KeyValue, Name, ReportingFrequency, ScheduleName, Units "
        "from ReportDataDictionary "
        "order by ReportDataDictionaryIndex"
    )
    for row in connection.execute(query):
        rows.append(
            {
                "case_id": case_id,
                "run_id": run_id,
                "report_data_dictionary_index": row[0],
                "is_meter": row[1],
                "type": clean(row[2]),
                "index_group": clean(row[3]),
                "timestep_type": clean(row[4]),
                "key_value": clean(row[5]),
                "name": clean(row[6]),
                "reporting_frequency": clean(row[7]),
                "schedule_name": clean(row[8]),
                "units": clean(row[9]),
            }
        )
    write_csv(output_path, rows, DICTIONARY_FIELDS)
    return len(rows)


def export_tabular(connection, output_path, case_id, run_id):
    rows = []
    if not sql_has_table(connection, "TabularDataWithStrings"):
        write_csv(output_path, rows, TABULAR_FIELDS)
        return 0

    query = (
        "select ReportName, ReportForString, TableName, RowName, ColumnName, Units, Value "
        "from TabularDataWithStrings "
        "order by TabularDataIndex"
    )
    for row in connection.execute(query):
        rows.append(
            {
                "case_id": case_id,
                "run_id": run_id,
                "report_name": clean(row[0]),
                "report_for": clean(row[1]),
                "table_name": clean(row[2]),
                "row_name": clean(row[3]),
                "column_name": clean(row[4]),
                "units": clean(row[5]),
                "value": clean(row[6]),
            }
        )
    write_csv(output_path, rows, TABULAR_FIELDS)
    return len(rows)


def source_type_is_meter(source_type):
    return clean(source_type).lower() == "meter"


def source_type_is_variable(source_type):
    return clean(source_type).lower() == "variable"


def query_sql_values(connection, source_type, key_value, variable_or_meter, frequency):
    is_meter = 1 if source_type_is_meter(source_type) else 0
    frequency = normalize_frequency(frequency)
    variable_or_meter = clean(variable_or_meter)
    key_value = clean(key_value)

    query = (
        "select rd.Value, d.KeyValue, d.ReportingFrequency "
        "from ReportData rd "
        "join ReportDataDictionary d on d.ReportDataDictionaryIndex = rd.ReportDataDictionaryIndex "
        "where d.IsMeter = ? and lower(d.Name) = lower(?)"
    )
    result = []
    for row in connection.execute(query, (is_meter, variable_or_meter)):
        value, row_key_value, row_frequency = row
        if value is None:
            continue
        if normalize_frequency(row_frequency).lower().replace(" ", "") != frequency.lower().replace(" ", ""):
            continue
        if key_value and key_value != "*" and clean(row_key_value).lower() != key_value.lower():
            continue
        result.append(float(value))
    return result


def floor_area_from_sql(connection):
    try:
        value = connection.execute("select sum(FloorArea) from Zones where IsPartOfTotalArea=1").fetchone()[0]
        if value:
            return float(value)
    except Exception:
        pass
    try:
        query = (
            "select Value from TabularDataWithStrings "
            "where ReportName=? and TableName=? and RowName=? and ColumnName=?"
        )
        row = connection.execute(
            query,
            ("AnnualBuildingUtilityPerformanceSummary", "Building Area", "Total Building Area", "Area"),
        ).fetchone()
        if row:
            return float(clean(row[0]))
    except Exception:
        pass
    return None


def kpi_row(case_id, run_id, mapping, value, status, message):
    return {
        "case_id": case_id,
        "run_id": run_id,
        "kpi_name": clean(mapping.get("kpi_name")),
        "value": format_value(value) if value is not None else "",
        "unit": clean_unit(mapping.get("unit_out")),
        "source_file": clean(mapping.get("source_file")),
        "source_type": clean(mapping.get("source_type")),
        "key_value": clean(mapping.get("key_value")),
        "variable_or_meter": clean(mapping.get("variable_or_meter")),
        "frequency": clean(mapping.get("frequency")),
        "aggregation": clean(mapping.get("aggregation")),
        "status": status,
        "message": message,
    }


def calculate_sql_kpi(connection, mapping):
    values = query_sql_values(
        connection,
        mapping.get("source_type"),
        mapping.get("key_value"),
        mapping.get("variable_or_meter"),
        mapping.get("frequency"),
    )
    if not values:
        return None, "FAIL", "No SQL values found for requested output."
    value = aggregate_values(values, mapping.get("aggregation"))
    value = apply_conversion(value, mapping.get("conversion"))
    return value, "PASS", "Calculated from {0} SQL rows.".format(len(values))


def calculate_error_kpi(mapping, err_counts):
    wanted = clean(mapping.get("variable_or_meter")).title()
    value = err_counts.get(wanted, 0)
    return float(value), "PASS", "Counted {0} messages in eplusout.err.".format(wanted)


def calculate_kpis(connection, mappings, err_counts, case_id, run_id):
    rows = []
    values_by_name = {}
    floor_area = floor_area_from_sql(connection)

    for mapping in mappings:
        source_type = clean(mapping.get("source_type"))
        kpi_name = clean(mapping.get("kpi_name"))
        value = None
        status = "FAIL"
        message = "Unsupported KPI source type."

        if source_type_is_meter(source_type) or source_type_is_variable(source_type):
            value, status, message = calculate_sql_kpi(connection, mapping)
        elif source_type.lower() == "errorlog":
            value, status, message = calculate_error_kpi(mapping, err_counts)
        elif source_type.lower() == "kpi":
            expression = clean(mapping.get("variable_or_meter"))
            if expression == "electricity_facility_kwh / idf_total_floor_area" and floor_area:
                base_value = values_by_name.get("electricity_facility_kwh")
                if base_value is not None:
                    value = base_value / floor_area
                    status = "PASS"
                    message = "Calculated from electricity_facility_kwh divided by SQL floor area {0} m2.".format(format_value(floor_area))
                else:
                    message = "Base KPI electricity_facility_kwh was not available."
            else:
                message = "Unsupported calculated KPI expression."

        if value is not None and status == "PASS":
            values_by_name[kpi_name] = value
        rows.append(kpi_row(case_id, run_id, mapping, value, status, message))
    return rows


def calculate_kpis_without_sql(mappings, err_counts, case_id, run_id, message):
    rows = []
    for mapping in mappings:
        source_type = clean(mapping.get("source_type")).lower()
        if source_type == "errorlog":
            value, status, row_message = calculate_error_kpi(mapping, err_counts)
            rows.append(kpi_row(case_id, run_id, mapping, value, status, row_message))
        else:
            rows.append(kpi_row(case_id, run_id, mapping, None, "FAIL", message))
    return rows


def summarize_status(logs, validation_rows, kpi_rows):
    counts = {}
    for row in logs:
        status = clean(row.get("status"))
        counts[status] = counts.get(status, 0) + 1
    for row in validation_rows:
        status = clean(row.get("status"))
        counts[status] = counts.get(status, 0) + 1
    for row in kpi_rows:
        status = clean(row.get("status"))
        counts[status] = counts.get(status, 0) + 1

    if counts.get("FAIL", 0):
        return "FAIL", counts
    if counts.get("WARN", 0):
        return "WARN", counts
    return "PASS", counts


def run_after_energy_simulation(workspace_root=None, source_dir=None, dry_run=False):
    workspace_root = find_workspace_root(workspace_root)
    active_run, plan, _run_path, _generated_path, results_path, kpi_mappings = load_run_context(workspace_root)
    ids = plan.get("ids", {})
    case_id = clean(ids.get("case_id")) or clean(active_run.get("active_case_id"))
    run_id = clean(ids.get("run_id")) or clean(active_run.get("active_run_id"))
    source_dir = resolve_energyplus_dir(source_dir)

    suffix = "_dry_run" if dry_run else ""
    log_path = os.path.join(results_path, "after_energy_simulation_log{0}.csv".format(suffix))
    status_path = os.path.join(results_path, "simulation_status{0}.json".format(suffix))

    logs = [
        log_row("hook", safe_rel(results_path, workspace_root), "load_run_context", "PASS", "Loaded active run {0}.".format(run_id))
    ]
    validation = []
    if not os.path.isdir(source_dir):
        validation.append(validation_row(case_id, run_id, "source_folder_exists", source_dir, "FAIL", "", "EnergyPlus output folder is missing."))
        write_csv(log_path, logs, LOG_FIELDS)
        write_csv(os.path.join(results_path, "result_validation_report{0}.csv".format(suffix)), validation, VALIDATION_FIELDS)
        write_json(
            status_path,
            {
                "generated_at": now_text(),
                "hook": HOOK_NAME,
                "overall_status": "FAIL",
                "source_dir": source_dir,
                "results_path": safe_rel(results_path, workspace_root),
                "status_counts": {"FAIL": 1, "PASS": 1},
            },
        )
        return status_path

    validation.append(validation_row(case_id, run_id, "source_folder_exists", source_dir, "PASS", source_dir, "EnergyPlus output folder exists."))
    mtimes = source_output_mtimes(source_dir)
    copied = copy_outputs(source_dir, results_path, logs, validation, case_id, run_id, dry_run)

    if dry_run:
        write_csv(log_path, logs, LOG_FIELDS)
        write_csv(os.path.join(results_path, "result_validation_report{0}.csv".format(suffix)), validation, VALIDATION_FIELDS)
        overall, counts = summarize_status(logs, validation, [])
        write_json(
            status_path,
            {
                "generated_at": now_text(),
                "hook": HOOK_NAME,
                "overall_status": overall,
                "status_counts": counts,
                "source_dir": source_dir,
                "results_path": safe_rel(results_path, workspace_root),
                "source_output_mtimes": {name: mtime_text(value) for name, value in mtimes.items()},
                "dry_run": True,
            },
        )
        return status_path

    sql_path = copied.get("eplusout.sql", os.path.join(results_path, "eplusout.sql"))
    csv_path = copied.get("eplustbl.csv", os.path.join(results_path, "eplustbl.csv"))
    err_path = copied.get("eplusout.err", os.path.join(results_path, "eplusout.err"))
    end_path = copied.get("eplusout.end", os.path.join(results_path, "eplusout.end"))
    sql_is_fresh, sql_freshness_message = validate_sql_freshness(mtimes, validation, logs, case_id, run_id)
    output_sqlite_count = validate_current_idf_sqlite(source_dir, validation, logs, case_id, run_id)

    err_counts = {"Warning": 0, "Severe": 0, "Fatal": 0}
    if os.path.isfile(err_path):
        err_counts = normalize_err(err_path, os.path.join(results_path, "eplusout_err_messages.csv"), case_id, run_id)
        logs.append(log_row("normalize", "eplusout.err", "write_err_messages_csv", "PASS", "Normalized EnergyPlus error messages."))

    final_counts = parse_final_counts(read_text(end_path)) if os.path.isfile(end_path) else {"warnings": None, "severe": None}
    if final_counts.get("warnings") is not None:
        err_counts["Warning"] = final_counts["warnings"]
    if final_counts.get("severe") is not None:
        err_counts["Severe"] = final_counts["severe"]

    if err_counts.get("Fatal", 0) > 0:
        validation.append(validation_row(case_id, run_id, "fatal_count", "eplusout.err", "FAIL", err_counts.get("Fatal"), "Fatal errors found."))
    else:
        validation.append(validation_row(case_id, run_id, "fatal_count", "eplusout.err", "PASS", err_counts.get("Fatal"), "No fatal errors."))

    if err_counts.get("Severe", 0) > 0:
        validation.append(validation_row(case_id, run_id, "severe_count", "eplusout.err", "FAIL", err_counts.get("Severe"), "Severe errors found."))
    else:
        validation.append(validation_row(case_id, run_id, "severe_count", "eplusout.err", "PASS", err_counts.get("Severe"), "No severe errors."))

    validation.append(validation_row(case_id, run_id, "warning_count", "eplusout.err", "PASS", err_counts.get("Warning", 0), "Warnings should be reviewed but do not fail this run."))

    kpi_rows = []
    if os.path.isfile(sql_path) and sql_is_fresh:
        import sqlite3

        connection = sqlite3.connect(sql_path)
        try:
            dictionary_count = export_sql_dictionary(connection, os.path.join(results_path, "sql_output_dictionary.csv"), case_id, run_id)
            tabular_count = export_tabular(connection, os.path.join(results_path, "eplustbl_normalized.csv"), case_id, run_id)
            logs.append(log_row("normalize", "eplusout.sql", "write_sql_output_dictionary", "PASS", "Wrote {0} dictionary rows.".format(dictionary_count)))
            logs.append(log_row("normalize", "eplustbl.csv", "write_eplustbl_normalized", "PASS", "Wrote {0} tabular rows from SQL view.".format(tabular_count)))
            kpi_rows = calculate_kpis(connection, kpi_mappings, err_counts, case_id, run_id)
        finally:
            connection.close()
    else:
        stale_message = sql_freshness_message if os.path.isfile(sql_path) else "Cannot calculate SQL KPIs without eplusout.sql."
        validation.append(validation_row(case_id, run_id, "sqlite_usable", "eplusout.sql", "FAIL", "", stale_message))
        write_csv(os.path.join(results_path, "sql_output_dictionary.csv"), [], DICTIONARY_FIELDS)
        if os.path.isfile(csv_path):
            tabular_count = normalize_eplustbl_csv(csv_path, os.path.join(results_path, "eplustbl_normalized.csv"), case_id, run_id)
            logs.append(log_row("normalize", "eplustbl.csv", "write_eplustbl_normalized", "PASS", "Wrote {0} tabular rows from current eplustbl.csv.".format(tabular_count)))
        else:
            write_csv(os.path.join(results_path, "eplustbl_normalized.csv"), [], TABULAR_FIELDS)
        kpi_rows = calculate_kpis_without_sql(kpi_mappings, err_counts, case_id, run_id, stale_message)

    for row in kpi_rows:
        validation.append(validation_row(case_id, run_id, "kpi_calculated", row["kpi_name"], row["status"], row["value"], row["message"]))

    kpi_path = os.path.join(results_path, "kpi_summary.csv")
    validation_path = os.path.join(results_path, "result_validation_report.csv")
    write_csv(kpi_path, kpi_rows, KPI_FIELDS)
    write_csv(validation_path, validation, VALIDATION_FIELDS)
    write_csv(log_path, logs, LOG_FIELDS)

    overall, counts = summarize_status(logs, validation, kpi_rows)
    write_json(
        status_path,
        {
            "generated_at": now_text(),
            "hook": HOOK_NAME,
            "overall_status": overall,
            "status_counts": counts,
            "workspace_root": workspace_root,
            "source_dir": source_dir,
            "results_path": safe_rel(results_path, workspace_root),
            "source_output_mtimes": {name: mtime_text(value) for name, value in mtimes.items()},
            "raw_outputs": {name: safe_rel(path, workspace_root) for name, path in copied.items()},
            "outputs": {
                "kpi_summary": safe_rel(kpi_path, workspace_root),
                "result_validation_report": safe_rel(validation_path, workspace_root),
                "eplusout_err_messages": safe_rel(os.path.join(results_path, "eplusout_err_messages.csv"), workspace_root),
                "eplustbl_normalized": safe_rel(os.path.join(results_path, "eplustbl_normalized.csv"), workspace_root),
                "sql_output_dictionary": safe_rel(os.path.join(results_path, "sql_output_dictionary.csv"), workspace_root),
            },
            "active_run": active_run,
            "ids": ids,
            "error_counts": err_counts,
            "sql_is_fresh": sql_is_fresh,
            "current_idf_output_sqlite_count": output_sqlite_count,
        },
    )
    return status_path


def after_energy_simulation():
    try:
        run_after_energy_simulation()
    except Exception:
        workspace_root = find_workspace_root()
        active_run = read_json(os.path.join(workspace_root, "active_run.json"))
        results_path = os.path.join(
            workspace_root,
            "07_runs",
            clean(active_run.get("active_batch_id")),
            clean(active_run.get("active_run_id")),
            "results",
        )
        log_path = os.path.join(results_path, "after_energy_simulation_log.csv")
        status_path = os.path.join(results_path, "simulation_status.json")
        error_log = [log_row("hook", "after_energy_simulation", "exception", "FAIL", traceback.format_exc())]
        write_csv(log_path, error_log, LOG_FIELDS)
        write_json(
            status_path,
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
    parser = argparse.ArgumentParser(description="Collect EnergyPlus outputs and calculate KPIs for the active run.")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--source-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    status_path = run_after_energy_simulation(args.workspace, args.source_dir, dry_run=args.dry_run)
    status = read_json(status_path)
    print("status={0}".format(status.get("overall_status")))
    print("status_file={0}".format(status_path))
    for key in sorted(status.get("status_counts", {})):
        print("{0}={1}".format(key.lower(), status["status_counts"][key]))
    return 0 if status.get("overall_status") != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())
