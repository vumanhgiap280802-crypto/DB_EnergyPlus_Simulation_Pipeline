"""Rebuild workspace schemas from the files that currently exist.

This bootstrap builder keeps the schema layer reproducible. It reads current
registry CSVs, data library CSVs, dataset manifests, Excel sheets, IDF
inventory, model mappings, and EnergyPlus baseline outputs, then rewrites the
generated schema files and build reports in 02_schema.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any


HEADER_ROW = 4
SUMMARY_FIELDS = ["group", "schema_name", "schema_file", "source", "status", "notes"]
UNBUILDABLE_FIELDS = ["schema_name", "reason", "needed_data", "recommended_location"]

ENERGYPLUS_OUTPUTS = {
    "eplusout.audit": "eplusout_audit_record",
    "eplusout.bnd": "eplusout_bnd_record",
    "eplusout.dxf": "eplusout_dxf_entity_record",
    "eplusout.edd": "eplusout_edd_dictionary_record",
    "eplusout.eio": "eplusout_eio_record",
    "eplusout.end": "eplusout_end_status",
    "eplusout.err": "eplusout_err_message",
    "eplusout.eso": "eplusout_eso_output_record",
    "eplusout.mdd": "eplusout_mdd_meter_dictionary_record",
    "eplusout.mtd": "eplusout_mtd_meter_link_record",
    "eplusout.mtr": "eplusout_mtr_output_record",
    "eplusout.rdd": "eplusout_rdd_variable_dictionary_record",
    "eplusout.shd": "eplusout_shd_record",
    "eplustbl.csv": "eplustbl_csv_normalized_record",
    "epluszsz.csv": "epluszsz_normalized_record",
    "RunEPDLL.err": "runepdll_err_message",
}


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def rel(path: Path, workspace: Path) -> str:
    try:
        return str(path.relative_to(workspace)).replace("\\", "/")
    except ValueError:
        return str(path)


def safe_name(value: str) -> str:
    text = re.sub(r"[^A-Za-z0-9]+", "_", value.strip()).strip("_").lower()
    return text or "schema"


def read_csv_table(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def scalar_type(values: list[Any]) -> list[str]:
    non_empty = [value for value in values if value not in ("", None)]
    types = {"null"} if len(non_empty) != len(values) else set()
    if not non_empty:
        return ["string", "null"]

    if all(isinstance(value, bool) for value in non_empty):
        types.add("boolean")
        return sorted(types)

    text_values = [str(value).strip() for value in non_empty]
    if all(re.fullmatch(r"[+-]?\d+", value) for value in text_values):
        types.add("integer")
        return sorted(types)

    try:
        for value in text_values:
            float(value)
        types.add("number")
        return sorted(types)
    except ValueError:
        types.add("string")
        return sorted(types)


def json_type(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int) and not isinstance(value, bool):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return "string"


def row_schema(
    title: str,
    role: str,
    source_files: list[str],
    header: list[str],
    rows: list[dict[str, Any]],
    generated_at: str,
    description: str,
    extra: dict[str, Any] | None = None,
    infer_types: bool = True,
) -> dict[str, Any]:
    fields = [field for field in header if field]
    properties = {}
    for field in fields:
        values = [row.get(field, "") for row in rows]
        properties[field] = {
            "type": scalar_type(values) if infer_types else ["string", "null"],
            "description": f"Column `{field}` from source data.",
        }

    schema: dict[str, Any] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "type": "object",
        "description": description,
        "x_workspace_role": role,
        "x_generated_at": generated_at,
        "x_source_files": source_files,
        "properties": properties,
        "required": fields,
        "additionalProperties": False,
    }
    if extra:
        schema.update(extra)
    return schema


def json_object_schema(
    title: str,
    role: str,
    source_files: list[str],
    objects: list[dict[str, Any]],
    generated_at: str,
    description: str,
) -> dict[str, Any]:
    fields = sorted({field for item in objects for field in item.keys()})
    properties = {}
    for field in fields:
        seen_types = {json_type(item.get(field)) for item in objects if field in item}
        if len(seen_types) == 1:
            property_type: str | list[str] = next(iter(seen_types))
        else:
            property_type = sorted(seen_types)
        properties[field] = {
            "type": property_type,
            "description": f"Field `{field}` from source JSON.",
        }

    required = [field for field in fields if all(field in item for item in objects)]
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "type": "object",
        "description": description,
        "x_workspace_role": role,
        "x_generated_at": generated_at,
        "x_source_files": source_files,
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def file_schema(
    title: str,
    role: str,
    source_files: list[str],
    generated_at: str,
    description: str,
) -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "type": "object",
        "description": description,
        "x_workspace_role": role,
        "x_generated_at": generated_at,
        "x_source_files": source_files,
        "properties": {},
        "required": [],
        "additionalProperties": True,
    }


def write_schema(
    schema_root: Path,
    workspace: Path,
    schema_file: Path,
    schema: dict[str, Any],
    summary_rows: list[dict[str, str]],
    group: str,
    schema_name: str,
    sources: list[str],
    notes: str = "",
) -> None:
    full_path = schema_root / schema_file
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary_rows.append(
        {
            "group": group,
            "schema_name": schema_name,
            "schema_file": rel(full_path, workspace),
            "source": ";".join(sources),
            "status": "built",
            "notes": notes,
        }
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


def read_workbook_sheets(path: Path) -> dict[str, tuple[list[str], list[dict[str, str]]]]:
    ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    tables: dict[str, tuple[list[str], list[dict[str, str]]]] = {}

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
            sheet_name = sheet.attrib["name"]
            rel_id = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            sheet_root = ET.fromstring(archive.read(resolve_xlsx_target(relmap[rel_id])))
            header: list[str] = []
            rows: list[dict[str, str]] = []
            for row in sheet_root.findall(".//main:sheetData/main:row", ns):
                row_index = int(row.attrib.get("r", "0"))
                values = [cell_text(cell, shared_strings, ns) for cell in row.findall("main:c", ns)]
                if row_index == HEADER_ROW:
                    header = [value.strip() for value in values]
                    continue
                if row_index <= HEADER_ROW or not header:
                    continue
                padded = values + [""] * max(0, len(header) - len(values))
                row_data = {
                    header[index]: padded[index].strip() if index < len(padded) else ""
                    for index in range(len(header))
                    if header[index]
                }
                if any(value != "" for value in row_data.values()):
                    rows.append(row_data)
            if header:
                tables[sheet_name] = (header, rows)

    return tables


def sqlite_catalog(sql_path: Path) -> tuple[list[dict[str, Any]], int, int]:
    database_objects: list[dict[str, Any]] = []
    with sqlite3.connect(sql_path) as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT type, name FROM sqlite_master "
            "WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' "
            "ORDER BY type, name"
        )
        catalog = cursor.fetchall()
        for object_type, name in catalog:
            cursor.execute(f'PRAGMA table_info("{name}")')
            columns = []
            for cid, column_name, sqlite_type, not_null, default_value, primary_key in cursor.fetchall():
                columns.append(
                    {
                        "cid": cid,
                        "name": column_name,
                        "sqlite_type": sqlite_type,
                        "not_null": bool(not_null),
                        "default_value": default_value,
                        "primary_key_position": primary_key,
                    }
                )
            database_objects.append({"type": object_type, "name": name, "columns": columns})

    table_count = sum(1 for item in database_objects if item["type"] == "table")
    view_count = sum(1 for item in database_objects if item["type"] == "view")
    return database_objects, table_count, view_count


def schema_for_sqlite(sql_path: Path, workspace: Path, generated_at: str) -> tuple[dict[str, Any], int, int]:
    database_objects, table_count, view_count = sqlite_catalog(sql_path)
    return (
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "eplusout_sqlite_database_schema_catalog",
            "type": "object",
            "description": "Schema catalog for tables and views in eplusout.sql.",
            "x_workspace_role": "energyplus_sqlite_schema_catalog",
            "x_generated_at": generated_at,
            "x_source_files": [rel(sql_path, workspace)],
            "database_objects": database_objects,
            "table_count": table_count,
            "view_count": view_count,
        },
        table_count,
        view_count,
    )


def remove_old_schema_files(schema_root: Path) -> int:
    removed = 0
    for path in schema_root.rglob("*.schema.json"):
        path.unlink()
        removed += 1
    return removed


def add_csv_schema(
    path: Path,
    workspace: Path,
    schema_root: Path,
    schema_file: Path,
    group: str,
    role: str,
    generated_at: str,
    summary_rows: list[dict[str, str]],
    notes: str = "",
) -> None:
    header, rows = read_csv_table(path)
    schema_name = schema_file.stem.replace(".schema", "")
    source = rel(path, workspace)
    schema = row_schema(
        schema_name,
        role,
        [source],
        header,
        rows,
        generated_at,
        f"Row schema for {source}.",
    )
    write_schema(schema_root, workspace, schema_file, schema, summary_rows, group, schema_name, [source], notes)


def add_grouped_csv_schema(
    paths: list[Path],
    workspace: Path,
    schema_root: Path,
    schema_file: Path,
    group: str,
    role: str,
    generated_at: str,
    summary_rows: list[dict[str, str]],
    notes: str = "",
) -> None:
    if not paths:
        return

    header, rows = read_csv_table(paths[0])
    sources = [rel(path, workspace) for path in paths]
    schema_name = schema_file.stem.replace(".schema", "")
    schema = row_schema(
        schema_name,
        role,
        sources,
        header,
        rows,
        generated_at,
        f"Shared row schema for {schema_name}.",
    )
    write_schema(schema_root, workspace, schema_file, schema, summary_rows, group, schema_name, sources, notes)


def build_schemas(workspace: Path, dry_run: bool) -> dict[str, int]:
    schema_root = workspace / "02_schema"
    generated_at = datetime.now().isoformat(timespec="seconds")
    summary_rows: list[dict[str, str]] = []
    unbuildable_rows: list[dict[str, str]] = []
    sqlite_table_count = 0
    sqlite_view_count = 0

    if not dry_run:
        schema_root.mkdir(parents=True, exist_ok=True)
        remove_old_schema_files(schema_root)

    def add_unbuildable(name: str, reason: str, needed_data: str, recommended_location: str) -> None:
        unbuildable_rows.append(
            {
                "schema_name": name,
                "reason": reason,
                "needed_data": needed_data,
                "recommended_location": recommended_location,
            }
        )

    def maybe_write_schema(
        schema_file: Path,
        schema: dict[str, Any],
        group: str,
        schema_name: str,
        sources: list[str],
        notes: str = "",
    ) -> None:
        if not dry_run:
            write_schema(schema_root, workspace, schema_file, schema, summary_rows, group, schema_name, sources, notes)
        else:
            summary_rows.append(
                {
                    "group": group,
                    "schema_name": schema_name,
                    "schema_file": rel(schema_root / schema_file, workspace),
                    "source": ";".join(sources),
                    "status": "built",
                    "notes": notes,
                }
            )

    for csv_path in sorted((workspace / "03_registries").glob("*.csv")):
        if dry_run:
            header, rows = read_csv_table(csv_path)
            schema_name = csv_path.stem
            source = rel(csv_path, workspace)
            schema = row_schema(schema_name, "registry_csv_row", [source], header, rows, generated_at, "")
            maybe_write_schema(Path("registry") / f"{schema_name}.schema.json", schema, "registry", schema_name, [source])
        else:
            add_csv_schema(
                csv_path,
                workspace,
                schema_root,
                Path("registry") / f"{csv_path.stem}.schema.json",
                "registry",
                "registry_csv_row",
                generated_at,
                summary_rows,
            )

    for csv_path in sorted((workspace / "04_data_library" / "common").glob("*.csv")):
        if dry_run:
            header, rows = read_csv_table(csv_path)
            schema_name = csv_path.stem
            source = rel(csv_path, workspace)
            schema = row_schema(schema_name, "data_library_common_csv_row", [source], header, rows, generated_at, "")
            maybe_write_schema(
                Path("data_library") / "common" / f"{schema_name}.schema.json",
                schema,
                "data_library_common",
                schema_name,
                [source],
            )
        else:
            add_csv_schema(
                csv_path,
                workspace,
                schema_root,
                Path("data_library") / "common" / f"{csv_path.stem}.schema.json",
                "data_library_common",
                "data_library_common_csv_row",
                generated_at,
                summary_rows,
            )

    mapping_root = workspace / "04_data_library" / "mappings_global"
    mapping_files: dict[str, list[Path]] = {}
    for csv_path in sorted(mapping_root.glob("*/*.csv")):
        mapping_files.setdefault(csv_path.name, []).append(csv_path)
    for filename, paths in sorted(mapping_files.items()):
        if dry_run:
            header, rows = read_csv_table(paths[0])
            schema_name = Path(filename).stem
            sources = [rel(path, workspace) for path in paths]
            schema = row_schema(schema_name, "global_mapping_csv_row", sources, header, rows, generated_at, "")
            maybe_write_schema(
                Path("data_library") / "mapping" / f"{schema_name}.schema.json",
                schema,
                "mapping",
                schema_name,
                sources,
            )
        else:
            add_grouped_csv_schema(
                paths,
                workspace,
                schema_root,
                Path("data_library") / "mapping" / f"{Path(filename).stem}.schema.json",
                "mapping",
                "global_mapping_csv_row",
                generated_at,
                summary_rows,
            )

    manifest_paths = sorted((workspace / "04_data_library" / "datasets").glob("*/dataset_manifest.json"))
    if manifest_paths:
        manifests = [json.loads(path.read_text(encoding="utf-8")) for path in manifest_paths]
        sources = [rel(path, workspace) for path in manifest_paths]
        schema = json_object_schema(
            "dataset_manifest",
            "dataset_manifest_json",
            sources,
            manifests,
            generated_at,
            "JSON object schema for dataset_manifest.json.",
        )
        maybe_write_schema(
            Path("data_library") / "dataset_manifest.schema.json",
            schema,
            "dataset_manifest",
            "dataset_manifest",
            sources,
            "Allows additional properties in the source file only after schema is rebuilt.",
        )

    dataset_root = workspace / "04_data_library" / "datasets"
    for dataset_dir in sorted(path for path in dataset_root.iterdir() if path.is_dir()):
        dataset_group = "dataset_template" if dataset_dir.name.endswith("TEMPLATE") else "dataset"
        for folder_name in ["normalized", "cases", "validation"]:
            for csv_path in sorted((dataset_dir / folder_name).glob("*.csv")):
                schema_name = f"{dataset_dir.name}_{folder_name}_{csv_path.stem}"
                schema_file = (
                    Path("data_library")
                    / "datasets"
                    / safe_name(dataset_dir.name)
                    / folder_name
                    / f"{safe_name(csv_path.stem)}.schema.json"
                )
                if dry_run:
                    header, rows = read_csv_table(csv_path)
                    source = rel(csv_path, workspace)
                    schema = row_schema(schema_name, "dataset_csv_row", [source], header, rows, generated_at, "")
                    maybe_write_schema(schema_file, schema, dataset_group, schema_name, [source])
                else:
                    add_csv_schema(
                        csv_path,
                        workspace,
                        schema_root,
                        schema_file,
                        dataset_group,
                        "dataset_csv_row",
                        generated_at,
                        summary_rows,
                    )

    inventory_root = workspace / "05_models"
    for csv_path in sorted(inventory_root.glob("*/inventory/**/*.csv")):
        model_name = csv_path.relative_to(inventory_root).parts[0]
        subpath = csv_path.relative_to(inventory_root / model_name / "inventory")
        schema_name = f"{model_name}_inventory_{safe_name(str(subpath.with_suffix('')))}"
        schema_file = Path("idf_inventory") / safe_name(model_name) / subpath.with_suffix(".schema.json")
        if dry_run:
            header, rows = read_csv_table(csv_path)
            source = rel(csv_path, workspace)
            schema = row_schema(schema_name, "idf_inventory_csv_row", [source], header, rows, generated_at, "")
            maybe_write_schema(
                schema_file,
                schema,
                "idf_inventory",
                schema_name,
                [source],
                "Schema is column-based and does not hard-code model object counts.",
            )
        else:
            add_csv_schema(
                csv_path,
                workspace,
                schema_root,
                schema_file,
                "idf_inventory",
                "idf_inventory_csv_row",
                generated_at,
                summary_rows,
                "Schema is column-based and does not hard-code model object counts.",
            )

    for csv_path in sorted(inventory_root.glob("*/mappings_model/*.csv")):
        model_name = csv_path.relative_to(inventory_root).parts[0]
        schema_name = f"{model_name}_mapping_{csv_path.stem}"
        schema_file = Path("model_mapping") / safe_name(model_name) / f"{csv_path.stem}.schema.json"
        if dry_run:
            header, rows = read_csv_table(csv_path)
            source = rel(csv_path, workspace)
            schema = row_schema(schema_name, "model_mapping_csv_row", [source], header, rows, generated_at, "")
            maybe_write_schema(
                schema_file,
                schema,
                "model_mapping",
                schema_name,
                [source],
                "Model mapping schema is based on columns, not the current number of zones.",
            )
        else:
            add_csv_schema(
                csv_path,
                workspace,
                schema_root,
                schema_file,
                "model_mapping",
                "model_mapping_csv_row",
                generated_at,
                summary_rows,
                "Model mapping schema is based on columns, not the current number of zones.",
            )

    excel_paths = sorted((workspace / "01_sources" / "excel").glob("*.xlsx"))
    multi_excel = len(excel_paths) > 1
    for excel_path in excel_paths:
        for sheet_name, (header, rows) in sorted(read_workbook_sheets(excel_path).items()):
            source = rel(excel_path, workspace)
            file_stem = f"{safe_name(excel_path.stem)}__" if multi_excel else ""
            schema_name = f"excel_{file_stem}{safe_name(sheet_name)}"
            schema_file = Path("excel") / f"{file_stem}{safe_name(sheet_name)}.schema.json"
            schema = row_schema(
                schema_name,
                "excel_sheet_row",
                [source],
                header,
                rows,
                generated_at,
                f"Row schema for sheet `{sheet_name}` in `{excel_path.name}`. Header row is row {HEADER_ROW}.",
                {
                    "x_excel_sheet_name": sheet_name,
                    "x_header_row": HEADER_ROW,
                    "x_data_row_count": len(rows),
                },
                infer_types=False,
            )
            maybe_write_schema(
                schema_file,
                schema,
                "excel",
                schema_name,
                [source],
                f"Header row {HEADER_ROW}; data rows counted: {len(rows)}",
            )

    output_root = workspace / "05_models" / "model_Apartment_C" / "baseline_results" / "designbuilder_baseline_eplusout"
    if output_root.is_dir():
        for filename, schema_name in ENERGYPLUS_OUTPUTS.items():
            source_path = output_root / filename
            if source_path.is_file() and source_path.stat().st_size > 0:
                source = rel(source_path, workspace)
                schema = file_schema(
                    schema_name,
                    "energyplus_output_schema",
                    [source],
                    generated_at,
                    f"File-level schema for EnergyPlus output `{filename}`.",
                )
                maybe_write_schema(
                    Path("energyplus") / f"{safe_name(schema_name)}.schema.json",
                    schema,
                    "energyplus",
                    schema_name,
                    [source],
                    "File exists and is non-empty; detailed parsing can be added later if needed.",
                )
            elif source_path.is_file():
                add_unbuildable(
                    f"{safe_name(schema_name)}",
                    f"{rel(source_path, workspace)} is empty.",
                    f"Regenerate non-empty {filename} from EnergyPlus/DesignBuilder.",
                    rel(source_path, workspace),
                )

        sql_path = output_root / "eplusout.sql"
        if sql_path.is_file() and sql_path.stat().st_size > 0:
            sqlite_schema, sqlite_table_count, sqlite_view_count = schema_for_sqlite(sql_path, workspace, generated_at)
            maybe_write_schema(
                Path("energyplus") / "eplusout_sqlite_database.schema.json",
                sqlite_schema,
                "energyplus_sqlite",
                "eplusout_sqlite_database",
                [rel(sql_path, workspace)],
                f"Contains {sqlite_table_count} tables and {sqlite_view_count} views.",
            )
    else:
        add_unbuildable(
            "energyplus_output_schema",
            "No DesignBuilder/EnergyPlus baseline output folder exists for model_Apartment_C.",
            "Copy baseline eplusout files into the model baseline_results folder.",
            rel(output_root, workspace),
        )

    if not (output_root / "eplusout.csv").is_file():
        add_unbuildable(
            "eplusout_csv_timeseries_schema",
            "File eplusout.csv is not present in the current DesignBuilder/EnergyPlus output copy.",
            "Run simulation with CSV time-series output enabled, then copy eplusout.csv into baseline_results/designbuilder_baseline_eplusout.",
            "05_models/model_Apartment_C/baseline_results/designbuilder_baseline_eplusout/eplusout.csv",
        )

    runs_root = workspace / "07_runs"
    real_run_dirs = [
        path
        for path in runs_root.glob("*")
        if path.is_dir() and "TEMPLATE" not in path.name.upper() and not path.name.startswith(".")
    ]
    if not real_run_dirs:
        add_unbuildable(
            "real_batch_run_folder_schema",
            "07_runs only contains template folders; no real batch/run output generated by workspace engine yet.",
            "Create a real batch id and run at least one case through the workspace.",
            "07_runs/<batch_id>/<run_id>/",
        )

    weather_root = workspace / "01_sources" / "weather_reference"
    weather_files = [path for path in weather_root.glob("*") if path.is_file()] if weather_root.is_dir() else []
    if not weather_files:
        add_unbuildable(
            "weather_reference_schema",
            "01_sources/weather_reference does not contain a weather source file in the current workspace.",
            "Add EPW/DDY or weather metadata source file if weather schema is needed.",
            "01_sources/weather_reference/",
        )

    add_unbuildable(
        "detailed_dxf_geometry_semantic_schema",
        "A generic DXF file schema can be built, but detailed CAD geometry semantics require a dedicated DXF parser and geometry rules.",
        "Define which DXF entities and geometry fields must be validated.",
        "02_schema/energyplus/ or a future geometry schema folder",
    )

    schema_count = len(summary_rows)
    sqlite_catalog_count = 1 if sqlite_table_count or sqlite_view_count else 0
    manifest = {
        "generated_at": generated_at,
        "workspace_root": workspace.name,
        "schema_root": "02_schema",
        "schema_file_count": schema_count,
        "sqlite_table_count_inside_eplusout_sql": sqlite_table_count,
        "sqlite_view_count_inside_eplusout_sql": sqlite_view_count,
        "expanded_schema_definition_count_counting_sqlite_tables_and_views": (
            schema_count - sqlite_catalog_count + sqlite_table_count + sqlite_view_count
        ),
        "unbuildable_schema_count": len(unbuildable_rows),
        "schema_groups": sorted({row["group"] for row in summary_rows}),
        "notes": [
            "Schemas describe structure, columns, and normalized record shapes only.",
            "Schemas intentionally do not hard-code current zone names, surface names, or object counts.",
            "Model-specific counts and names remain in 05_models/<model_id>/inventory and mappings_model.",
        ],
    }

    if not dry_run:
        write_csv(schema_root / "schema_build_summary.csv", summary_rows, SUMMARY_FIELDS)
        write_csv(schema_root / "unbuildable_schema_report.csv", unbuildable_rows, UNBUILDABLE_FIELDS)
        (schema_root / "schema_build_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        write_schema_readme(schema_root / "README.md", manifest)

    return {
        "schema_files": schema_count,
        "sqlite_tables": sqlite_table_count,
        "sqlite_views": sqlite_view_count,
        "expanded_schema_definitions": manifest["expanded_schema_definition_count_counting_sqlite_tables_and_views"],
        "unbuildable": len(unbuildable_rows),
    }


def write_schema_readme(path: Path, manifest: dict[str, Any]) -> None:
    text = f"""# 02_schema

`02_schema` la noi luu schema dung de kiem tra cau truc du lieu truoc khi chay workspace.

Schema trong thu muc nay duoc rebuild tu du lieu hien co trong workspace: registry, data library, Excel nguon, inventory IDF, mapping theo model va bo output DesignBuilder / EnergyPlus baseline.

## Ket qua build hien tai

- `{manifest["schema_file_count"]}` file schema truc tiep.
- `{manifest["sqlite_table_count_inside_eplusout_sql"]}` table ben trong `eplusout.sql`.
- `{manifest["sqlite_view_count_inside_eplusout_sql"]}` view ben trong `eplusout.sql`.
- `{manifest["expanded_schema_definition_count_counting_sqlite_tables_and_views"]}` dinh nghia schema neu tinh rieng tung SQLite table/view.
- `{manifest["unbuildable_schema_count"]}` schema chua the build duoc, xem `unbuildable_schema_report.csv`.

## Nhom schema

| Nhom | Chuc nang |
| --- | --- |
| `registry/` | Schema cho cac file CSV trong `03_registries`. |
| `data_library/` | Schema cho common dictionary, mapping global, dataset manifest, normalized dataset, case va validation CSV. |
| `excel/` | Schema cho tung sheet trong file Excel nguon. |
| `idf_inventory/` | Schema cho inventory trich tu IDF. |
| `model_mapping/` | Schema cho mapping rieng cua tung model trong `05_models/<model_id>/mappings_model`. |
| `energyplus/` | Schema cho output DesignBuilder / EnergyPlus baseline, gom SQL catalog va cac file eplusout can thiet. |

## Nguyen tac quan trong

Schema chi kiem tra cau truc, ten cot, kieu du lieu co ban va hinh dang record. Schema khong khoa cung so luong zone, ten zone, so luong surface, ten surface hay so luong output object cua model hien tai.

Thong tin rieng theo model van nam o:

```text
05_models/<model_id>/inventory/
05_models/<model_id>/mappings_model/
```

## File tong hop

| File | Chuc nang |
| --- | --- |
| `schema_build_manifest.json` | Tong hop so luong schema da build, so table/view SQLite va ghi chu build. |
| `schema_build_summary.csv` | Liet ke tung schema da build, nguon du lieu va vi tri file schema. |
| `schema_validation_report.csv` | Bao cao ket qua kiem tra du lieu hien co theo schema. |
| `unbuildable_schema_report.csv` | Liet ke schema chua the build va du lieu can bo sung. |

## Cach rebuild va kiem tra

```powershell
python .\\DB_Generic_Simulation_Workspace\\06_scripts\\schema\\build_workspace_schema.py
python .\\DB_Generic_Simulation_Workspace\\06_scripts\\validation\\validate_workspace_schema.py
Import-Csv .\\DB_Generic_Simulation_Workspace\\02_schema\\schema_validation_report.csv | Group-Object status | Select-Object Name, Count
```
"""
    path.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild workspace schemas from current workspace files.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument("--dry-run", action="store_true", help="Scan current files without writing schema outputs.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    counts = build_schemas(workspace, args.dry_run)

    print(f"workspace={workspace}")
    print(f"dry_run={args.dry_run}")
    for key, value in counts.items():
        print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
