"""Conservative time correlation of Fuelio TripLog rows and route DATA.

A timing match is never presented as an authoritative Fuelio foreign-key match.
Ambiguous candidates are not attached. No GPS positions are returned.
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MAX_START_DELTA_SECONDS = 120
MAX_END_DELTA_SECONDS = 180


def _local_epoch(value: str | None, tz: ZoneInfo) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=tz)
        return parsed.timestamp()
    except (ValueError, OverflowError):
        return None


def correlate_trip_profiles(trips: tuple[dict, ...] | list[dict], profiles: list[dict], timezone: str) -> list[dict]:
    """One optional profile per trip if both endpoints match unambiguously."""
    try:
        tz = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
        raise ValueError("Invalid timezone") from exc

    candidates: list[tuple[int, str, dict]] = []
    trip_candidates: dict[int, list[str]] = {}
    route_candidates: dict[str, list[int]] = {}
    for i, trip in enumerate(trips):
        start = _local_epoch(trip.get("start"), tz)
        end = _local_epoch(trip.get("end"), tz)
        if start is None or end is None or end <= start:
            continue
        for profile in profiles:
            route_id = profile.get("route_id")
            if not isinstance(route_id, str) or not route_id.isdecimal():
                continue
            try:
                route_start = int(route_id) / 1000
                measured_start = int(profile["first_timestamp_ms"]) / 1000
                measured_end = int(profile["last_timestamp_ms"]) / 1000
            except (KeyError, ValueError, TypeError, OverflowError):
                continue
            if measured_end <= measured_start:
                continue
            if (abs(start - measured_start) <= MAX_START_DELTA_SECONDS
                and abs(end - measured_end) <= MAX_END_DELTA_SECONDS
                and abs(start - route_start) <= MAX_START_DELTA_SECONDS):
                candidates.append((i, route_id, profile))
                trip_candidates.setdefault(i, []).append(route_id)
                route_candidates.setdefault(route_id, []).append(i)

    matched = {}
    for i, route_id, profile in candidates:
        if len(trip_candidates[i]) != 1 or len(route_candidates[route_id]) != 1:
            continue
        matched[i] = {
            "status": "time_correlated",
            "sampled_seconds": profile.get("sampled_seconds"),
            "average_kmh": profile.get("average_kmh"),
            "top_kmh": profile.get("top_kmh"),
            "percent_by_band": profile.get("percent_by_band"),
            "seconds_by_band": profile.get("seconds_by_band"),
            "skipped_intervals": profile.get("skipped_intervals"),
        }
    return [matched.get(i, {"status": "unmatched"}) for i in range(len(trips))]
