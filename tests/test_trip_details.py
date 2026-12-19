"""Synthetic tests for on-demand Fuelio trip details. No real backup data."""
from __future__ import annotations

import csv
from datetime import date
import importlib.util
from io import StringIO
from pathlib import Path
import sys
import types
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fuelio"
package = types.ModuleType("fuelio_trip_test_pkg")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package


def import_file(name):
    key = f"{package.__name__}.{name}"
    spec = importlib.util.spec_from_file_location(key, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


parser = import_file("parser")
trips = import_file("trip_details")


def fixture():
    out = StringIO()
    writer = csv.writer(out)

    def section(name, fields, *values):
        writer.writerow([f"## {name}"])
        writer.writerow(fields)
        writer.writerows(values)

    section("Vehicle", ["Name", "DistUnit", "FuelUnit", "VIN"],
            ["PRIVATE VEHICLE", "0", "0", "PRIVATE VIN"])
    section("Log", ["Date"], ["2026-12-01"])
    section("Costs", ["Date"], ["2026-12-01"])
    section("TripLog", [
        "StartDate", "EndDate", "TripDist", "TripDuration", "TripCost",
        "TripAvgSpeed", "TripTopSpeed", "StartName", "EndName",
        "StartLat", "StartLong", "TripNote", "guid"
    ], [
        "2026-12-13 09:00", "2026-12-13 09:25", "18000", "1500", "23.5",
        "12", "25", "SECRET HOME", "SECRET OFFICE", "55.1", "12.2",
        "PRIVATE NOTE", "secret-guid",
    ], [
        "2026-12-12 08:00", "2026-12-12 08:12", "5000", "720", "10",
        "25", "60", "PRIVATE START", "PRIVATE END", "55.5", "13.2",
        "NOTE 2", "secret-guid-2",
    ], [
        "2026-11-29 08:00", "2026-11-29 08:05", "1000", "300", "3",
        "12", "40", "PRIVACY", "PRIVACY", "55.2", "13.4",
        "PRIVATE", "secret-guid-3",
    ])
    return out.getvalue()


class TripDetailsTests(unittest.TestCase):
    def test_route_id_is_private_and_opt_in(self):
        # Insert a real Fuelio-style TripLogFile field in the source header
        # and a distinct numeric route key in each trip row.
        rows = list(csv.reader(StringIO(fixture())))
        section_idx = next(i for i, row in enumerate(rows) if row == ["## TripLog"])
        header = rows[section_idx + 1]
        header.append("TripLogFile")
        for idx, route_id in enumerate(("1797527066365", "1797487423652", "1797345831808")):
            rows[section_idx + 2 + idx].append(route_id)
        buffer = StringIO()
        csv.writer(buffer).writerows(rows)
        prepared = buffer.getvalue()
        default = trips.project_trip_month(prepared, "2026-12", today=date(2026, 12, 14))
        self.assertNotIn("_route_id", default[0])
        included = trips.project_trip_month(prepared, "2026-12", today=date(2026, 12, 14),
                                            include_route_ids=True)
        self.assertEqual(included[0]["_route_id"], "1797527066365")
        # Raw route identifiers must not leak into public default projection.
        self.assertNotIn("1797527066365", str(trips.trip_page(default, "2026-12")))

    def test_selected_month_order_conversion_and_privacy(self):
        rows = trips.project_trip_month(fixture(), "2026-12", today=date(2026, 12, 14))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["distance_km"], 18.0)
        self.assertEqual(rows[0]["duration_minutes"], 25)
        self.assertEqual(rows[0]["estimated_cost"], 23.5)
        self.assertEqual(rows[0]["average_kmh"], 43.2)
        # 18 km / 25 min = 43.2 km/h; raw TripAvgSpeed is 12 m/s.
        self.assertAlmostEqual(rows[0]["distance_km"] / (rows[0]["duration_minutes"] / 60), rows[0]["average_kmh"], places=1)
        self.assertEqual(rows[0]["top_kmh"], 90.0)
        self.assertTrue(rows[0]["end"].startswith("2026-12-13"))
        response = trips.trip_page(rows, "2026-12")
        self.assertEqual(response["total"], 2)
        self.assertEqual(response["groups"]["weeks"]["2026-W50"]["count"], 2)
        self.assertEqual(response["groups"]["weeks"]["2026-W50"]["distance_km"], 23.0)
        self.assertEqual(response["groups"]["weeks"]["2026-W50"]["duration_minutes"], 37.0)
        self.assertEqual(response["groups"]["days"]["2026-12-13"]["count"], 1)
        self.assertFalse(response["has_more"])
        for secret in ("SECRET", "PRIVATE", "secret-guid", "55.1", "12.2", "VIN", "StartName", "TripNote"):
            self.assertNotIn(secret, str(response))

    def test_opt_in_places_and_label_sanitization(self):
        # Location labels are sensitive and absent by default.
        default = trips.project_trip_month(fixture(), "2026-12", today=date(2026, 12, 14))
        self.assertNotIn("start_place", default[0])
        included = trips.project_trip_month(
            fixture(), "2026-12", today=date(2026, 12, 14), include_locations=True
        )
        self.assertEqual(included[0]["start_place"], "SECRET HOME")
        self.assertEqual(included[0]["end_place"], "SECRET OFFICE")
        self.assertNotIn("StartLat", str(included))
        self.assertNotIn("55.1", str(included))
        self.assertEqual(trips._place("  Main\n  Street\t12  "), "Main Street 12")
        self.assertEqual(len(trips._place("X" * 1000)), trips.MAX_PLACE_CHARS)
        self.assertIsNone(trips._place("   "))

    def test_invalid_month_pages_and_future_trips(self):
        for invalid in ("2026-00", "2026-13", "../secret", "2026-12?x=y", "x" * 1000):
            with self.assertRaises(ValueError):
                trips.project_trip_month(fixture(), invalid)
        rows = trips.project_trip_month(fixture(), "2026-12", today=date(2026, 12, 12))
        self.assertEqual(len(rows), 1)
        with self.assertRaises(ValueError):
            trips.trip_page(rows, "2026-12", 0)

    def test_page_is_bounded_and_zip_is_not_extracted(self):
        text = fixture()
        with TemporaryDirectory() as folder:
            filename = Path(folder) / "vehicle-2-sync.csv.zip"
            with ZipFile(filename, "w") as archive:
                archive.writestr("sync.csv", text)
            rows = trips.read_trip_month(str(filename), "2026-12", today=date(2026, 12, 14))
            self.assertEqual(len(rows), 2)
            self.assertEqual(set(Path(folder).iterdir()), {filename})
            self.assertEqual(trips.trip_page(tuple(rows * 20), "2026-12", 1)["page_size"], 30)
            self.assertEqual(len(trips.trip_page(tuple(rows * 20), "2026-12", 2)["items"]), 10)
            # Group totals must cover the entire month, not only the 30-item page.
            page2 = trips.trip_page(tuple(rows * 20), "2026-12", 2)
            self.assertEqual(page2["groups"]["weeks"]["2026-W50"]["count"], 40)
            self.assertEqual(page2["groups"]["weeks"]["2026-W50"]["distance_km"], 460.0)
            self.assertEqual(page2["groups"]["days"]["2026-12-13"]["count"], 20)


if __name__ == "__main__":
    unittest.main()
