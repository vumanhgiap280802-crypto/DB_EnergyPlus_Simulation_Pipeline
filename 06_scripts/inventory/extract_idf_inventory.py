"""Extract minimal inventory CSV files from an EnergyPlus IDF.

The parser is intentionally small and uses only Python's standard library. It is
for workspace onboarding and mapping checks, not a replacement for EnergyPlus
IDD validation.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


INVENTORY_SPECS = {
    "idf_zone_inventory.csv": ["idf_zone_name"],
    "idf_surface_inventory.csv": [
        "surface_name",
        "surface_type",
        "construction_name",
        "zone_name",
        "outside_boundary_condition",
    ],
    "idf_opening_inventory.csv": [
        "opening_name",
        "opening_type",
        "construction_name",
        "parent_surface_name",
    ],
    "idf_construction_inventory.csv": [
        "construction_name",
        "object_type",
        "layer_count",
    ],
    "idf_material_inventory.csv": [
        "material_name",
        "object_type",
    ],
    "idf_schedule_inventory.csv": [
        "schedule_name",
        "object_type",
    ],
    "idf_load_inventory.csv": [
        "object_type",
        "object_name",
        "zone_name",
        "schedule_name",
    ],
    "idf_hvac_inventory.csv": [
        "object_type",
        "object_name",
        "zone_name",
    ],
    "idf_output_inventory.csv": [
        "object_type",
        "key_name",
        "variable_or_meter_name",
        "reporting_frequency",
    ],
}

SOURCE_INVENTORY_FILES = {
    "original": [
        "idf_zone_inventory.csv",
        "idf_surface_inventory.csv",
        "idf_opening_inventory.csv",
        "idf_construction_inventory.csv",
        "idf_material_inventory.csv",
    ],
    "baseline": list(INVENTORY_SPECS),
    "custom": list(INVENTORY_SPECS),
}

LOAD_OBJECTS = {
    "people",
    "lights",
    "electricequipment",
    "otherequipment",
    "zoneinfiltration:designflowrate",
    "zoneventilation:designflowrate",
    "wateruse:equipment",
}

HVAC_EXACT_OBJECTS = {
    "DesignSpecification:OutdoorAir",
    "DesignSpecification:ZoneAirDistribution",
    "NodeList",
    "Sizing:Zone",
    "ThermostatSetpoint:DualSetpoint",
    "ZoneControl:Thermostat",
}

HVAC_PREFIXES = (
    "AirLoopHVAC",
    "Boiler:",
    "Branch",
    "Chiller:",
    "Coil:",
    "Controller:",
    "Fan:",
    "PlantLoop",
    "Pump:",
    "SetpointManager:",
    "ZoneHVAC:",
)

MODEL_IDF_FILES = {
    "original": "original.idf",
    "baseline": "baseline_export_from_DB.idf",
}


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def field(fields: list[str], index: int) -> str:
    return fields[index].strip() if index < len(fields) else ""


def joined_fields(fields: list[str], start_index: int = 1) -> str:
    return "|".join(value.strip() for value in fields[start_index:] if value.strip())


def is_hvac_object(object_type: str) -> bool:
    return object_type in HVAC_EXACT_OBJECTS or object_type.startswith(HVAC_PREFIXES)


def read_idf_objects(idf_path: Path) -> list[list[str]]:
    text = idf_path.read_text(encoding="utf-8", errors="ignore")
    cleaned_lines = []
    for line in text.splitlines():
        cleaned_lines.append(line.split("!", 1)[0])

    cleaned_text = "\n".join(cleaned_lines)
    objects: list[list[str]] = []
    for block in cleaned_text.split(";"):
        fields = [part.strip() for part in block.replace("\n", " ").split(",")]
        if fields and fields[0]:
            objects.append(fields)
    return objects


def extract_inventory(objects: list[list[str]]) -> dict[str, list[dict[str, str]]]:
    inventory = {name: [] for name in INVENTORY_SPECS}

    for fields in objects:
        object_type = field(fields, 0)

        if object_type == "Zone":
            inventory["idf_zone_inventory.csv"].append({"idf_zone_name": field(fields, 1)})

        elif object_type == "BuildingSurface:Detailed":
            inventory["idf_surface_inventory.csv"].append(
                {
                    "surface_name": field(fields, 1),
                    "surface_type": field(fields, 2),
                    "construction_name": field(fields, 3),
                    "zone_name": field(fields, 4),
                    "outside_boundary_condition": field(fields, 5),
                }
            )

        elif object_type == "FenestrationSurface:Detailed":
            inventory["idf_opening_inventory.csv"].append(
                {
                    "opening_name": field(fields, 1),
                    "opening_type": field(fields, 2),
                    "construction_name": field(fields, 3),
                    "parent_surface_name": field(fields, 4),
                }
            )

        elif object_type.startswith("Construction"):
            inventory["idf_construction_inventory.csv"].append(
                {
                    "construction_name": field(fields, 1),
                    "object_type": object_type,
                    "layer_count": str(max(len(fields) - 2, 0)),
                }
            )

        elif object_type.startswith("Material") or object_type.startswith("WindowMaterial"):
            inventory["idf_material_inventory.csv"].append(
                {
                    "material_name": field(fields, 1),
                    "object_type": object_type,
                }
            )

        elif object_type.startswith("Schedule:"):
            inventory["idf_schedule_inventory.csv"].append(
                {
                    "schedule_name": field(fields, 1),
                    "object_type": object_type,
                }
            )

        elif object_type.lower() in LOAD_OBJECTS:
            zone_index = 2
            schedule_index = 3
            if object_type.lower() == "wateruse:equipment":
                zone_index = 6
                schedule_index = 3
            inventory["idf_load_inventory.csv"].append(
                {
                    "object_type": object_type,
                    "object_name": field(fields, 1),
                    "zone_name": field(fields, zone_index),
                    "schedule_name": field(fields, schedule_index),
                }
            )

        elif is_hvac_object(object_type):
            inventory["idf_hvac_inventory.csv"].append(
                {
                    "object_type": object_type,
                    "object_name": field(fields, 1),
                    "zone_name": field(fields, 2),
                }
            )

        elif object_type == "Output:Variable":
            inventory["idf_output_inventory.csv"].append(
                {
                    "object_type": object_type,
                    "key_name": field(fields, 1),
                    "variable_or_meter_name": field(fields, 2),
                    "reporting_frequency": field(fields, 3),
                }
            )

        elif object_type == "Output:Meter":
            inventory["idf_output_inventory.csv"].append(
                {
                    "object_type": object_type,
                    "key_name": "",
                    "variable_or_meter_name": field(fields, 1),
                    "reporting_frequency": field(fields, 2),
                }
            )

        elif object_type.startswith("Output:"):
            inventory["idf_output_inventory.csv"].append(
                {
                    "object_type": object_type,
                    "key_name": "",
                    "variable_or_meter_name": joined_fields(fields),
                    "reporting_frequency": "",
                }
            )

    return inventory


def write_inventory(out_dir: Path, inventory: dict[str, list[dict[str, str]]], filenames: list[str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale_file in out_dir.glob("idf_*_inventory.csv"):
        if stale_file.name not in filenames:
            stale_file.unlink()

    for filename in filenames:
        fieldnames = INVENTORY_SPECS[filename]
        path = out_dir / filename
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(inventory[filename])


def resolve_model_idfs(workspace: Path, model_id: str, source: str) -> list[tuple[str, Path]]:
    model_base = workspace / "05_models" / model_id / "base"
    requested_sources = MODEL_IDF_FILES if source == "both" else {source: MODEL_IDF_FILES[source]}
    idfs: list[tuple[str, Path]] = []

    for source_name, filename in requested_sources.items():
        idf_path = model_base / filename
        if not idf_path.is_file():
            raise FileNotFoundError(f"Missing {source_name} IDF: {idf_path}")
        idfs.append((source_name, idf_path))

    return idfs


def print_inventory_counts(
    source_name: str,
    idf_path: Path,
    objects: list[list[str]],
    inventory: dict[str, list[dict[str, str]]],
    filenames: list[str],
) -> None:
    print(f"source={source_name}")
    print(f"idf={idf_path}")
    print(f"objects={len(objects)}")
    for filename in filenames:
        print(f"{filename}={len(inventory[filename])}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract IDF inventory CSV files.")
    parser.add_argument("--workspace", type=Path, default=default_workspace_root())
    parser.add_argument("--model-id", help="Model id under 05_models, for example model_Apartment_C.")
    parser.add_argument("--idf", type=Path, help="Specific IDF path. Overrides --model-id default IDF lookup.")
    parser.add_argument("--out-dir", type=Path, help="Output inventory directory.")
    parser.add_argument(
        "--source",
        choices=["original", "baseline", "both"],
        default="both",
        help="Which model base IDF to read when --model-id is used. Defaults to both.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Parse and print counts without writing CSV files.")
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    if args.idf:
        idf_path = args.idf.resolve()
        if not idf_path.is_file():
            raise FileNotFoundError(f"IDF does not exist: {idf_path}")

        objects = read_idf_objects(idf_path)
        inventory = extract_inventory(objects)
        filenames = SOURCE_INVENTORY_FILES["custom"]
        print_inventory_counts("custom", idf_path, objects, inventory, filenames)

        if args.dry_run:
            return 0

        if not args.out_dir:
            raise SystemExit("Provide --out-dir when using --idf.")

        write_inventory(args.out_dir.resolve(), inventory, filenames)
        print(f"out_dir={args.out_dir.resolve()}")
        return 0

    elif args.model_id:
        idfs = resolve_model_idfs(workspace, args.model_id, args.source)
    else:
        raise SystemExit("Provide either --idf or --model-id.")

    base_out_dir = args.out_dir.resolve() if args.out_dir else workspace / "05_models" / args.model_id / "inventory"
    for source_name, idf_path in idfs:
        objects = read_idf_objects(idf_path)
        inventory = extract_inventory(objects)
        filenames = SOURCE_INVENTORY_FILES[source_name]
        print_inventory_counts(source_name, idf_path, objects, inventory, filenames)

        if not args.dry_run:
            source_out_dir = base_out_dir / source_name
            write_inventory(source_out_dir, inventory, filenames)
            print(f"out_dir={source_out_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
