"""Parse Fuelio route-*.data (ZIP with CSV) without returning GPS positions.

Experimental parser: no integration/API wiring until a separate validated beta.
"""
from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from zipfile import ZipFile, BadZipFile

MAX_DATA_BYTES = 2_000_000
MAX_CSV_BYTES = 8_000_000
MAX_ROWS = 100_000
MAX_INTERVAL_SECONDS = 15.0
MAX_VALID_SPEED_KMH = 200.0
BANDS = ("stopped", "1_49", "50_69", "70_99", "100_plus")


def _band(kmh: float) -> str:
    if kmh < 1:
        return "stopped"
    if kmh < 50:
        return "1_49"
    if kmh < 70:
        return "50_69"
    if kmh < 100:
        return "70_99"
    return "100_plus"


def summarize_route_data(payload: bytes) -> dict:
    """Summarize recorded speed (CSV column 5, m/s) with elapsed-time weights.

    Time in column 1 is Unix milliseconds. Other columns are deliberately
    ignored to avoid leaking lat/lon into Home Assistant states.
    """
    if not isinstance(payload, bytes) or len(payload) > MAX_DATA_BYTES:
        raise ValueError("Invalid or oversized DATA file")
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            entries = [item for item in archive.infolist() if not item.is_dir()]
            if len(entries) != 1 or not entries[0].filename.endswith(".csv"):
                raise ValueError("DATA must contain exactly one CSV")
            if entries[0].file_size > MAX_CSV_BYTES:
                raise ValueError("Oversized DATA CSV")
            raw = archive.read(entries[0])
    except (BadZipFile, RuntimeError) as exc:
        raise ValueError("Invalid DATA archive") from exc
    if len(raw) > MAX_CSV_BYTES:
        raise ValueError("Oversized DATA CSV")

    durations = defaultdict(float)
    points = 0
    accepted = skipped = 0
    weighted_speed = max_speed = 0.0
    previous = None
    first_timestamp_ms = last_timestamp_ms = None
    for row in csv.reader(io.StringIO(raw.decode("utf-8-sig"))):
        points += 1
        if points > MAX_ROWS:
            raise ValueError("Too many DATA records")
        if len(row) < 5:
            raise ValueError("DATA record has too few columns")
        try:
            timestamp_ms = int(row[0])
            kmh = float(row[4]) * 3.6
        except (ValueError, OverflowError) as exc:
            raise ValueError("Invalid DATA timestamp/speed") from exc
        if first_timestamp_ms is None:
            first_timestamp_ms = timestamp_ms
        last_timestamp_ms = timestamp_ms
        if previous is not None:
            seconds = (timestamp_ms - previous[0]) / 1000
            speed = previous[1]
            if 0 < seconds <= MAX_INTERVAL_SECONDS and 0 <= speed <= MAX_VALID_SPEED_KMH and math.isfinite(speed):
                durations[_band(speed)] += seconds
                weighted_speed += speed * seconds
                max_speed = max(max_speed, speed)
                accepted += 1
            else:
                skipped += 1
        previous = (timestamp_ms, kmh)

    total = sum(durations.values())
    return {
        "point_count": points,
        "first_timestamp_ms": first_timestamp_ms,
        "last_timestamp_ms": last_timestamp_ms,
        "accepted_intervals": accepted,
        "skipped_intervals": skipped,
        "sampled_seconds": round(total, 3),
        "average_kmh": round(weighted_speed / total, 2) if total else None,
        "top_kmh": round(max_speed, 2) if total else None,
        "seconds_by_band": {key: round(durations[key], 3) for key in BANDS},
        "percent_by_band": {key: round(100 * durations[key] / total, 2) if total else None for key in BANDS},
    }
