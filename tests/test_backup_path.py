"""Synthetic ZIP-path validation tests: never use a real Fuelio backup."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "fuelio_backup_path_under_test",
    ROOT / "custom_components" / "fuelio" / "backup_path.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
resolve_backup_path = module.resolve_backup_path


class FuelioBackupPathTests(unittest.TestCase):
    def test_relative_and_absolute_paths_resolve_to_same_file(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            zip_path = root / "fuelio" / "vehicle-2-sync.csv.zip"
            zip_path.parent.mkdir()
            zip_path.touch()
            self.assertEqual(resolve_backup_path(root, "fuelio/vehicle-2-sync.csv.zip"), zip_path)
            self.assertEqual(resolve_backup_path(root, str(zip_path)), zip_path)

    def test_traversal_and_outside_absolute_path_rejected(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "config"
            root.mkdir()
            with self.assertRaises(PermissionError):
                resolve_backup_path(root, "../other/vehicle-2-sync.csv.zip")
            with self.assertRaises(PermissionError):
                resolve_backup_path(root, str(Path(folder) / "outside.zip"))

    def test_symlink_escape_is_rejected(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "config"
            outside = Path(folder) / "outside"
            root.mkdir()
            outside.mkdir()
            (root / "shortcut").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(PermissionError):
                resolve_backup_path(root, "shortcut/vehicle-2-sync.csv.zip")

    def test_empty_path_is_rejected(self):
        with TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                resolve_backup_path(folder, "  ")


if __name__ == "__main__":
    unittest.main()
