"""Focused tests for the standalone Fuelio route DATA parser."""
import importlib.util
import io
from pathlib import Path
import unittest
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fuelio/route_data.py"
spec = importlib.util.spec_from_file_location("fuelio_route_data", SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
summarize_route_data = module.summarize_route_data


def data(rows):
    out = io.BytesIO()
    with ZipFile(out, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("route-123.csv", "\n".join(rows))
    return out.getvalue()


class RouteDataTests(unittest.TestCase):
    def test_time_weighted_bands_and_no_coordinates(self):
        result = summarize_route_data(data([
            "1000000,59,18,0,0,80,5",
            "1002000,59,18,10,10,80,5",
            "1005000,59,18,30,20,80,5",
            "1007000,59,18,50,30,80,5",
        ]))
        self.assertEqual(result["sampled_seconds"], 7)
        self.assertEqual(result["seconds_by_band"]["stopped"], 2)
        self.assertEqual(result["seconds_by_band"]["1_49"], 3)
        self.assertEqual(result["seconds_by_band"]["70_99"], 2)
        self.assertNotIn("latitude", result)
        self.assertNotIn("longitude", result)

    def test_rejects_gps_spike_and_gap(self):
        result = summarize_route_data(data([
            "1000000,59,18,0,150,80,5",
            "1002000,59,18,0,3,80,5",
            "1025000,59,18,0,1,80,5",
            "1027000,59,18,0,1,80,5",
        ]))
        self.assertEqual(result["skipped_intervals"], 2)
        self.assertEqual(result["accepted_intervals"], 1)
        self.assertEqual(result["sampled_seconds"], 2)

    def test_invalid_archive_or_rows(self):
        with self.assertRaises(ValueError):
            summarize_route_data(b"not a zip")
        with self.assertRaises(ValueError):
            summarize_route_data(data(["oops"]))


if __name__ == "__main__":
    unittest.main()
