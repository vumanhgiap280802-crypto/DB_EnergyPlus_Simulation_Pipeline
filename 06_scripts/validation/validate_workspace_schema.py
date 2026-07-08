"""Validate current workspace files against generated schemas.

This bootstrap validator uses only the Python standard library. It checks the
schema files in 02_schema against current registry CSVs, mapping CSVs, IDF
inventory CSVs, Excel sheet headers, JSON manifests, and EnergyPlus baseline
output files.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from typing import Any


REPORT_FIELDS = [
    "group",
    "schema_name",
    "schema_file",
    "source_file",
    "check_type",
    "status",
    "message",
    "row_count",
    "missing_fields",
    "extra_fields",
    "type_error_count",
]


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def rel(path: Path, workspace: Path) -> str:
    try:
        return str(path.relative_to(workspace)).replace("\\", "/")
    except ValueError:
        return str(path)


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def schema_types(property_schema: dict[str, Any]) -> set[str]:
    value = property_schema.get("type", "string")
    if isinstance(value, list):
        return set(value)
    return {str(value)}


def value_matches_type(value: Any, allowed_types: set[str]) -> bool:
    if value in ("", None):
        return "null" in allowed_types or "string" in allowed_types

    if isinstance(value, list):
        return "array" in allowed_types
    if isinstance(value, dict):
        return "object" in allowed_types
    if isinstance(value, bool):
        return "boolean" in allowed_types or "string" in allowed_types

    text = str(value).strip()
    if "string" in allowed_types:
        return True
    if "integer" in allowed_types:
        if re.fullmatch(r"[+-]?\d+", text):
            return True
    if "number" in allowed_types:
        try:
            float(text)
            return True
        except ValueError:
            pass
    if "boolean" in allowed_types:
        return text.lower() in {"true", "false", "yes", "no", "1", "0"}
    return False


def count_type_errors(rows: list[dict[str, Any]], schema: dict[str, Any]) -> int:
    properties = schema.get("properties", {})
    errors = 0
    for row in rows:
        for field, field_schema in properties.items():
            if not value_matches_type(row.get(field, ""), schema_types(field_schema)):
                errors += 1
    return errors


def report_row(
    group: str,
    schema_name: str,
    schema_file: str,
    source_file: str,
    check_type: str,
    status: str,
    message: str,
    row_count: int | str = "",
    missing_fields: list[str] | None = None,
    extra_fields: list[str] | None = None,
    type_error_count: int | str = 0,
) -> dict[str, str]:
    return {
        "group": group,
        "schema_name": schema_name,
        "schema_file": schema_file,
        "source_file": source_file,
        "check_type": check_type,
        "status": status,
        "message": message,
        "row_count": str(row_count),
        "missing_fields": "|".join(missing_fields or []),
        "extra_fields": "|".join(extra_fields or []),
        "type_error_count": str(type_error_count),
    }


def validate_csv_source(
    schema: dict[str, Any],
    source: Path,
    group: str,
    schema_name: str,
    schema_file: str,
    workspace: Path,
) -> dict[str, str]:
    if not source.is_file():
        return report_row(group, schema_name, schema_file, rel(source, workspace), "csv", "FAIL", "Source CSV is missing.")

    header, rows = read_csv_rows(source)
    required = list(schema.get("required", []))
    properties = list(schema.get("properties", {}).keys())
    missing = [field for field in required if field not in header]
    extra = [field for field in header if field not in properties]
    type_errors = count_type_errors(rows, schema)
    status = "PASS"
    message = "CSV header and value types match schema."
    if missing or extra:
        status = "FAIL"
        message = "CSV header does not match schema."
    elif type_errors:
        status = "FAIL"
        message = "CSV values do not match inferred schema types."

    return report_row(
        group,
        schema_name,
        schema_file,
        rel(source, workspace),
        "csv",
        status,
        message,
        len(rows),
        missing,
        extra,
        type_errors,
    )


def validate_json_source(
    schema: dict[str, Any],
    source: Path,
    group: str,
    schema_name: str,
    schema_file: str,
    workspace: Path,
) -> dict[str, str]:
    if not source.is_file():
        return report_row(group, schema_name, schema_file, rel(source, workspace), "json", "FAIL", "Source JSON is missing.")

    data = json.loads(source.read_text(encoding="utf-8"))
    required = list(schema.get("required", []))
    properties = schema.get("properties", {})
    missing = [field for field in required if field not in data]
    type_errors = count_type_errors([data], schema)
    status = "PASS" if not missing and not type_errors else "FAIL"
    message = "JSON object matches schema." if status == "PASS" else "JSON object does not match schema."
    return report_row(
        group,
        schema_name,
        schema_file,
        rel(source, workspace),
        "json",
        status,
        message,
        1,
        missing,
        [],
        type_errors,
    )


def resolve_xlsx_target(target: str) -> str:
    target = target.lstrip("/")
    if target.startswith("xl/"):
        return target
    return str(PurePosixPath("xl") / target)


def cell_text(cell: ET.Element, shared_strings: list[str], ns: dict[str, str]) -> str:
    cell_type = cell.attrib.get("t")
    value_node = cell.find("main:v", ns)
    value = "" if value_node is None else value_node.text or ""
    if cell_type == "s" and value:
        return shared_strings[int(value)].strip()
    inline = cell.find("main:is/main:t", ns)
    if inline is not None and inline.text:
        return inline.text.strip()
    return value.strip()


def excel_sheet_data(path: Path, sheet_name: str, header_row: int) -> tuple[list[str], list[dict[str, str]]]:
    ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("main:si", ns):
                shared_strings.append("".join(t.text or "" for t in item.findall(".//main:t", ns)))

        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relmap = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}

        for sheet in workbook.findall("main:sheets/main:sheet", ns):
            if sheet.attrib["name"] != sheet_name:
                continue
            rel_id = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            sheet_root = ET.fromstring(archive.read(resolve_xlsx_target(relmap[rel_id])))
            header: list[str] = []
            rows: list[dict[str, str]] = []
            for row in sheet_root.findall(".//main:sheetData/main:row", ns):
                index = int(row.attrib.get("r", "0"))
                values = [cell_text(cell, shared_strings, ns) for cell in row.findall("main:c", ns)]
                if index == header_row:
                    header = values
                elif index > header_row and header:
                    padded = values + [""] * max(0, len(header) - len(values))
                    rows.append({header[i]: padded[i] if i < len(padded) else "" for i in range(len(header))})
            return header, rows

    raise ValueError(f"Sheet not found: {sheet_name}")


def validate_excel_source(
    schema: dict[str, Any],
    source: Path,
    group: str,
    schema_name: str,
    schema_file: str,
    workspace: Path,
) -> dict[str, str]:
    if not source.is_file():
        return report_row(group, schema_name, schema_file, rel(source, workspace), "excel", "FAIL", "Excel source is missing.")

    sheet_name = str(schema.get("x_excel_sheet_name", ""))
    header_row = int(schema.get("x_header_row", 4))
    try:
        header, rows = excel_sheet_data(source, sheet_name, header_row)
    except Exception as exc:
        return report_row(group, schema_name, schema_file, rel(source, workspace), "excel", "FAIL", str(exc))

    required = list(schema.get("required", []))
    properties = list(schema.get("properties", {}).keys())
    missing = [field for field in required if field not in header]
    extra = [field for field in header if field not in properties]
    type_errors = count_type_errors(rows, schema)
    status = "PASS"
    message = f"Excel sheet `{sheet_name}` header and value types match schema."
    if missing or extra:
        status = "FAIL"
        message = f"Excel sheet `{sheet_name}` header does not match schema."
    elif type_errors:
        status = "FAIL"
        message = f"Excel sheet `{sheet_name}` values do not match inferred schema types."

    return report_row(
        group,
        schema_name,
        schema_file,
        rel(source, workspace),
        "excel",
        status,
        message,
        len(rows),
        missing,
        extra,
        type_errors,
    )


def validate_file_source(
    source: Path,
    group: str,
    schema_name: str,
    schema_file: str,
    workspace: Path,
) -> dict[str, str]:
    if not source.is_file():
        return report_row(group, schema_name, schema_file, rel(source, workspace), "file", "FAIL", "Source file is missing.")
    if source.stat().st_size <= 0:
        return report_row(group, schema_name, schema_file, rel(source, workspace), "file", "FAIL", "Source file is empty.")
    return report_row(group, schema_name, schema_file, rel(source, workspace), "file", "PASS", "Source file exists and is non-empty.")


def validate_sqlite_catalog(
    schema: dict[str, Any],
    source: Path,
    group: str,
    schema_name: str,
    schema_file: str,
    workspace: Path,
) -> dict[str, str]:
    if not source.is_file():
        return report_row(group, schema_name, schema_file, rel(source, workspace), "sqlite", "FAIL", "SQLite source is missing.")

    expected = {(item["type"], item["name"]) for item in schema.get("database_objects", [])}
    with sqlite3.connect(source) as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT type, name FROM sqlite_master "
            "WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%'"
        )
        actual = set(cursor.fetchall())

    missing = sorted(f"{kind}:{name}" for kind, name in expected - actual)
    extra = sorted(f"{kind}:{name}" for kind, name in actual - expected)
    status = "PASS" if not missing and not extra else "FAIL"
    message = "SQLite table/view catalog matches schema." if status == "PASS" else "SQLite table/view catalog does not match schema."
    return report_row(
        group,
        schema_name,
        schema_file,
        rel(source, workspace),
        "sqlite",
        status,
        message,
        len(actual),
        missing,
        extra,
        0,
    )


def load_summary(schema_root: Path) -> dict[str, tuple[str, str]]:
    summary_path = schema_root / "schema_build_summary.csv"
    if not summary_path.is_file():
        return {}
    with summary_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return {row["schema_file"]: (row["group"], row["schema_name"]) for row in reader}


def validate_schema_file(schema_path: Path, workspace: Path, summary: dict[str, tuple[str, str]]) -> list[dict[str, str]]:
    schema_root = workspace / "02_schema"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema_file = rel(schema_path, workspace)
    group, schema_name = summary.get(schema_file, (schema_path.parent.name, schema.get("title", schema_path.stem)))
    role = schema.get("x_workspace_role", "")
    sources = [workspace / source for source in schema.get("x_source_files", [])]

    if not sources:
        return [
            report_row(group, schema_name, schema_file, "", "schema", "WARN", "Schema has no source file reference.")
        ]

    rows: list[dict[str, str]] = []
    for source in sources:
        suffix = source.suffix.lower()
        if role == "excel_sheet_row":
            rows.append(validate_excel_source(schema, source, group, schema_name, schema_file, workspace))
        elif role == "energyplus_sqlite_schema_catalog":
            rows.append(validate_sqlite_catalog(schema, source, group, schema_name, schema_file, workspace))
        elif suffix == ".csv" and role != "energyplus_output_schema":
            rows.append(validate_csv_source(schema, source, group, schema_name, schema_file, workspace))
        elif suffix == ".json":
            rows.append(validate_json_source(schema, source, group, schema_name, schema_file, workspace))
        else:
            rows.append(validate_file_source(source, group, schema_name, schema_file, workspace))
    return rows


def read_unbuildable(schema_root: Path) -> list[dict[str, str]]:
    path = schema_root / "unbuildable_schema_report.csv"
    if not path.is_file():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for row in reader:
            rows.append(
                report_row(
                    "unbuildable",
                    row.get("schema_name", ""),
                    rel(path, schema_root.parent),
                    row.get("recommended_location", ""),
                    "unbuildable",
                    "UNBUILDABLE",
                    row.get("reason", ""),
                    "",
                    [],
                    [],
                    0,
                )
            )
        return rows


def write_report(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate workspace files against schemas in 02_schema.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument(
        "--out",
        type=Path,
        help="Output report path. Defaults to 02_schema/schema_validation_report.csv.",
    )
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    schema_root = workspace / "02_schema"
    if not schema_root.is_dir():
        raise FileNotFoundError(f"Missing schema directory: {schema_root}")

    summary = load_summary(schema_root)
    rows: list[dict[str, str]] = []
    for schema_path in sorted(schema_root.rglob("*.schema.json")):
        rows.extend(validate_schema_file(schema_path, workspace, summary))
    rows.extend(read_unbuildable(schema_root))

    out_path = args.out.resolve() if args.out else schema_root / "schema_validation_report.csv"
    write_report(out_path, rows)

    status_counts: dict[str, int] = {}
    for row in rows:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    print(f"workspace={workspace}")
    print(f"schema_files={len(list(schema_root.rglob('*.schema.json')))}")
    print(f"report={out_path}")
    for status, count in sorted(status_counts.items()):
        print(f"{status.lower()}={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
