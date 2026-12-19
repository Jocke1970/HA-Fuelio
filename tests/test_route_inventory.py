"""Regression tests for the standalone Fuelio route inventory."""
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import types
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fuelio"
pkg = types.ModuleType("fuelio_route_tests")
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg


def load(name):
    spec = importlib.util.spec_from_file_location("fuelio_route_tests." + name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


load("route_data")
inventory = load("route_inventory")


def payload():
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("test.csv", "1000000,59,18,0,10,0,0\n1002000,59,18,0,10,0,0\n")
    return stream.getvalue()


class InventoryTests(unittest.TestCase):
    def test_missing_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(inventory.inventory_routes(Path(folder) / "vehicle.zip")["status"], "directory_missing")

    def test_valid_invalid_and_no_gps(self):
        with tempfile.TemporaryDirectory() as folder:
            routes = Path(folder) / "routes"
            routes.mkdir()
            (routes / "route-1797573073528.data").write_bytes(payload())
            (routes / "route-1797573073529.data").write_bytes(b"not zip")
            (routes / "route-1797573073528.gpx").write_text("nope")
            result = inventory.inventory_routes(Path(folder) / "vehicle.zip")
            self.assertEqual(result["total_data_files"], 2)
            self.assertEqual(result["invalid_files"], 1)
            self.assertEqual(len(result["profiles"]), 1)
            self.assertEqual(result["profiles"][0]["sampled_seconds"], 2)
            self.assertNotIn("latitude", str(result))
            self.assertNotIn("59,18", str(result))

    def test_month_boundary_candidates(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        with tempfile.TemporaryDirectory() as folder:
            routes = Path(folder) / "routes"
            routes.mkdir()
            tz = ZoneInfo("Europe/Stockholm")
            for local_time in ("2026-11-30T23:59:30", "2026-12-01T10:00:00",
                               "2027-01-01T00:00:30", "2027-01-03T10:00:00"):
                stamp = int(datetime.fromisoformat(local_time).replace(tzinfo=tz).timestamp() * 1000)
                (routes / f"route-{stamp}.data").write_bytes(payload())
            result = inventory.inventory_routes(Path(folder) / "vehicle.zip", month="2026-12",
                                                timezone="Europe/Stockholm")
            self.assertEqual(result["total_data_files"], 3)
            self.assertEqual(len(result["profiles"]), 3)

    def test_exact_selected_route_ids_only(self):
        with tempfile.TemporaryDirectory() as folder:
            routes = Path(folder) / "routes"
            routes.mkdir()
            (routes / "route-1797527066365.data").write_bytes(payload())
            (routes / "route-1797487423652.data").write_bytes(payload())
            (routes / "route-1797527066366.data").write_bytes(b"corrupt")
            selected = inventory.selected_route_profiles(
                Path(folder) / "vehicle-2-sync.csv.zip", ["1797527066365"]
            )
            self.assertEqual(list(selected), ["1797527066365"])
            self.assertEqual(selected["1797527066365"]["sampled_seconds"], 2)
            self.assertNotIn("1797487423652", str(selected))
            self.assertEqual(inventory.selected_route_profiles(
                Path(folder) / "vehicle-1-sync.csv.zip", ["1797527066366"]
            ), {})
            self.assertEqual(inventory.selected_route_profiles(
                Path(folder) / "vehicle-2-sync.csv.zip", ["../route-1797527066365"]
            ), {})
            with self.assertRaises(ValueError):
                inventory.selected_route_profiles(Path(folder) / "vehicle.zip", ["1797527066365"] * 31)

    def test_limit_and_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            routes = Path(folder) / "routes"
            routes.mkdir()
            for index in range(3):
                (routes / f"route-179757307352{index}.data").write_bytes(payload())
            result = inventory.inventory_routes(Path(folder) / "vehicle.zip", limit=2)
            self.assertTrue(result["truncated"])
            self.assertEqual(len(result["profiles"]), 2)
            with self.assertRaises(ValueError):
                inventory.inventory_routes(Path(folder) / "vehicle.zip", limit=101)


if __name__ == "__main__":
    unittest.main()
