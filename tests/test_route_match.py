"""Conservative DATA-to-TripLog time correlation tests."""
import importlib.util
from pathlib import Path
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/fuelio/route_match.py"
spec = importlib.util.spec_from_file_location("fuelio_route_match_test", SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
correlate = module.correlate_trip_profiles


def millis(local_str):
    return round(datetime.fromisoformat(local_str).replace(
        tzinfo=ZoneInfo("Europe/Stockholm")).timestamp() * 1000)


def profile(start, end):
    start_ms = millis(start)
    return {
        "route_id": str(start_ms - 1000),
        "first_timestamp_ms": start_ms,
        "last_timestamp_ms": millis(end),
        "sampled_seconds": 30,
        "average_kmh": 43, "top_kmh": 70,
        "percent_by_band": {"1_49": 60},
        "seconds_by_band": {"1_49": 18}, "skipped_intervals": 0,
    }


class RouteMatchTests(unittest.TestCase):
    def test_strong_unique_matching_without_leaking_route_id(self):
        trip = {"start": "2026-12-17T18:04", "end": "2026-12-17T18:22"}
        p = profile("2026-12-17T18:04:23", "2026-12-17T18:22:05")
        result = correlate([trip], [p], "Europe/Stockholm")
        self.assertEqual(result[0]["status"], "time_correlated")
        self.assertEqual(result[0]["average_kmh"], 43)
        self.assertNotIn("route_id", result[0])

    def test_wrong_end_refused(self):
        trip = {"start": "2026-12-17T18:04", "end": "2026-12-17T18:52"}
        p = profile("2026-12-17T18:04:23", "2026-12-17T18:22:05")
        self.assertEqual(correlate([trip], [p], "Europe/Stockholm")[0]["status"], "unmatched")

    def test_ambiguity_refused(self):
        trip = {"start": "2026-12-17T18:04", "end": "2026-12-17T18:22"}
        p = profile("2026-12-17T18:04:23", "2026-12-17T18:22:05")
        self.assertEqual(correlate([trip], [p, p], "Europe/Stockholm")[0]["status"], "unmatched")
        self.assertEqual([x["status"] for x in correlate([trip, trip], [p], "Europe/Stockholm")],
                         ["unmatched", "unmatched"])

    def test_daylight_saving_time(self):
        trip = {"start": "2026-07-17T18:04", "end": "2026-07-17T18:22"}
        p = profile("2026-07-17T18:04:23", "2026-07-17T18:22:05")
        self.assertEqual(correlate([trip], [p], "Europe/Stockholm")[0]["status"], "time_correlated")

    def test_missing_start_and_no_profiles(self):
        self.assertEqual(correlate([{"end": "2026-12-17T18:22"}], [], "Europe/Stockholm"),
                         [{"status": "unmatched"}])


if __name__ == "__main__":
    unittest.main()
