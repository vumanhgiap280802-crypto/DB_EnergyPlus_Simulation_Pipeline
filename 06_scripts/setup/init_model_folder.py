"""Create a minimal model folder under 05_models.

This is a bootstrap utility. It creates the standard model folder structure and
optionally copies an original IDF and a DesignBuilder baseline IDF into base/.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def default_workspace_root() -> Path:
    return Path(__file__).resolve().parents[2]


def copy_optional_file(source: str | None, destination: Path, force: bool) -> bool:
    if not source:
        return False

    source_path = Path(source).resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Source file does not exist: {source_path}")

    if destination.exists() and not force:
        raise FileExistsError(f"Destination exists, use --force to overwrite: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, destination)
    return True


def file_exists(path: Path) -> bool:
    return path.is_file()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create 05_models/<model_id> folders and optionally copy IDF files."
    )
    parser.add_argument("model_id", help="Model folder name, for example model_Apartment_C.")
    parser.add_argument(
        "--workspace",
        type=Path,
        default=default_workspace_root(),
        help="Workspace root. Defaults to this script's workspace.",
    )
    parser.add_argument(
        "--original-idf",
        help="Optional source IDF to copy to base/original.idf.",
    )
    parser.add_argument(
        "--baseline-idf",
        help="Optional DesignBuilder baseline/export IDF to copy to base/baseline_export_from_DB.idf.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite destination IDF files if they already exist.",
    )
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    model_dir = workspace / "05_models" / args.model_id
    folders = [
        model_dir / "base",
        model_dir / "inventory",
        model_dir / "mappings_model",
        model_dir / "baseline_results",
    ]

    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)

    copied_original = copy_optional_file(
        args.original_idf,
        model_dir / "base" / "original.idf",
        args.force,
    )
    copied_baseline = copy_optional_file(
        args.baseline_idf,
        model_dir / "base" / "baseline_export_from_DB.idf",
        args.force,
    )

    print(f"model_dir={model_dir}")
    print(f"created_folders={len(folders)}")
    print(f"copied_original_idf={copied_original}")
    print(f"copied_baseline_idf={copied_baseline}")
    print(f"original_idf_exists={file_exists(model_dir / 'base' / 'original.idf')}")
    print(
        "baseline_export_from_DB_idf_exists="
        f"{file_exists(model_dir / 'base' / 'baseline_export_from_DB.idf')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
