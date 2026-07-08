"""Import an Excel dataset into the normalized dataset folder.

The workbook used by this workspace keeps table headers on row 4. This script
reads the dataset registry/manifest, exports each workbook sheet to CSV, copies
a source snapshot, and writes an import report.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path, PurePosixPath


HEADER_ROW = 4
SKIP_SHEETS = {"README"}
CASE_SHEETS = {"case_matrix"}
VALIDATION_SHEETS = {"validation_template"}


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def find_dataset_record(workspace: Path, dataset_id: str) -> dict[str, str]:
    registry_path = workspace / "03_registries" / "dataset_registry.csv"
    for row in read_csv_rows(registry_path):
        if row.get("dataset_id") == dataset_id:
            return row
    raise ValueError(f"Dataset id not found in registry: {dataset_id}")


def resolve_dataset_paths(workspace: Path, dataset_id: str) -> tuple[dict[str, str], Path, Path]:
    record = find_dataset_record(workspace, dataset_id)
    dataset_path = workspace / record["dataset_path"]
    manifest_path = dataset_path / "dataset_manifest.json"
    source_file = record.get("source_file") or ""

    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        source_file = source_file or manifest.get("source_file", "")

    if not source_file:
        raise ValueError(f"Dataset has no source_file: {dataset_id}")

    source_path = workspace / source_file
    return record, dataset_path, source_path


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


def read_workbook_tables(path: Path) -> dict[str, list[dict[str, str]]]:
    ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    tables: dict[str, list[dict[str, str]]] = {}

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
                }
                if any(value != "" for value in row_data.values()):
                    rows.append(row_data)

            if header:
                tables[sheet_name] = rows

    return tables


def output_folder_for_sheet(dataset_path: Path, sheet_name: str) -> Path:
    if sheet_name in CASE_SHEETS:
        return dataset_path / "cases"
    if sheet_name in VALIDATION_SHEETS:
        return dataset_path / "validation"
    return dataset_path / "normalized"


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def import_dataset(workspace: Path, dataset_id: str, dry_run: bool) -> list[dict[str, str]]:
    _, dataset_path, source_path = resolve_dataset_paths(workspace, dataset_id)
    if not source_path.is_file():
        raise FileNotFoundError(f"Excel source does not exist: {source_path}")

    tables = read_workbook_tables(source_path)
    imported_at = datetime.now().isoformat(timespec="seconds")
    report_rows: list[dict[str, str]] = []

    if not dry_run:
        snapshot_dir = dataset_path / "source_snapshot"
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, snapshot_dir / source_path.name)

    for sheet_name, rows in tables.items():
        if sheet_name in SKIP_SHEETS:
            report_rows.append(
                {
                    "sheet_name": sheet_name,
                    "target_folder": "",
                    "target_file": "",
                    "row_count": str(len(rows)),
                    "status": "skipped",
                    "note": "Documentation sheet is not imported.",
                    "imported_at": imported_at,
                }
            )
            continue

        target_folder = output_folder_for_sheet(dataset_path, sheet_name)
        target_file = target_folder / f"{sheet_name}.csv"
        if not dry_run:
            write_csv(target_file, rows)

        report_rows.append(
            {
                "sheet_name": sheet_name,
                "target_folder": str(target_folder.relative_to(workspace)).replace("\\", "/"),
                "target_file": str(target_file.relative_to(workspace)).replace("\\", "/"),
                "row_count": str(len(rows)),
                "status": "dry_run" if dry_run else "imported",
                "note": "",
                "imported_at": imported_at,
            }
        )

    if not dry_run:
        report_path = dataset_path / "validation" / "excel_import_report.csv"
        write_csv(report_path, report_rows)

    return report_rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Import Excel workbook sheets into a normalized dataset folder.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument("--dataset-id", default="dataset_apartment_c_sample")
    parser.add_argument("--dry-run", action="store_true", help="Read workbook and print actions without writing files.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    report_rows = import_dataset(workspace, args.dataset_id, args.dry_run)

    print(f"workspace={workspace}")
    print(f"dataset_id={args.dataset_id}")
    print(f"dry_run={args.dry_run}")
    print(f"sheets_seen={len(report_rows)}")
    print(f"sheets_imported={sum(1 for row in report_rows if row['status'] in {'imported', 'dry_run'})}")
    print(f"sheets_skipped={sum(1 for row in report_rows if row['status'] == 'skipped')}")
    for row in report_rows:
        print(f"{row['status']}: {row['sheet_name']} -> {row['target_file']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
