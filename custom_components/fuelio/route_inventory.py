"""Bounded read-only inventory of rclone-imported Fuelio DATA speed profiles.

Numeric route filenames are opaque identifiers; no unverified TripLog matching.
GPS coordinates never leave the parser.
"""
from __future__ import annotations

from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re

from .route_data import summarize_route_data, MAX_DATA_BYTES

ROUTE_DATA_NAME = re.compile(r"route-([0-9]{10,16})\.data\Z", re.IGNORECASE)
MAX_FILES_PER_SCAN = 10_000
MAX_PROFILES_PER_RESPONSE = 100


def route_directory_for_zip(zip_path: str | Path) -> Path:
    return Path(zip_path).parent / "routes"


def inventory_routes(zip_path: str | Path, *, limit: int = MAX_PROFILES_PER_RESPONSE, month: str | None = None, timezone: str = "UTC") -> dict:
    """Summarize direct child DATA files, with no arbitrary path traversal."""
    if not isinstance(limit, int) or not 1 <= limit <= MAX_PROFILES_PER_RESPONSE:
        raise ValueError("Invalid route inventory limit")
    if month is not None and not re.fullmatch(r"20[0-9]{2}-(0[1-9]|1[0-2])", month):
        raise ValueError("Invalid route month")
    zone = ZoneInfo(timezone) if month is not None else None
    # Include boundary-day candidates: the route may start before midnight
    # and end within the requested month (or vice versa).
    year, m = map(int, month.split('-')) if month is not None else (None, None)
    lower = datetime(year, m, 1, tzinfo=zone) - timedelta(days=1) if month is not None else None
    upper = (datetime(year + (m == 12), m % 12 + 1, 1, tzinfo=zone)
             + timedelta(days=1)) if month is not None else None
    directory = route_directory_for_zip(zip_path)
    if not directory.is_dir():
        return {"status": "directory_missing", "total_data_files": 0,
                "profiles": [], "invalid_files": 0, "truncated": False}
    files = []
    scanned = 0
    for path in directory.iterdir():
        scanned += 1
        if scanned > MAX_FILES_PER_SCAN:
            raise ValueError("Too many files in routes directory")
        found = ROUTE_DATA_NAME.fullmatch(path.name)
        if found and not path.is_symlink() and path.is_file():
            if month is not None:
                # Route identifier encodes Unix milliseconds; filter before
                # reading bytes to keep per-month requests bounded.
                route_time = datetime.fromtimestamp(int(found.group(1)) / 1000, zone)
                if not lower <= route_time < upper:
                    continue
            files.append(path)
    files.sort(key=lambda path: path.name, reverse=True)
    profiles = []
    invalid = 0
    for path in files[:limit]:
        try:
            if path.stat().st_size > MAX_DATA_BYTES:
                raise ValueError("Oversized route DATA")
            summary = summarize_route_data(path.read_bytes())
            profiles.append({"route_id": path.stem[6:], **summary})
        except (OSError, ValueError, UnicodeError, OverflowError):
            invalid += 1
    return {
        "status": "ok", "total_data_files": len(files), "profiles": profiles,
        "invalid_files": invalid, "truncated": len(files) > limit,
    }


def selected_route_profiles(zip_path: str | Path, route_ids: list[str] | tuple[str, ...]) -> dict[str, dict]:
    """Read only explicitly joined Fuelio TripLogFile IDs.

    The caller must take IDs from the selected vehicle's ZIP, never a request
    parameter. Only exact direct-child file names are allowed. No GPS data.
    """
    if len(route_ids) > 30:
        raise ValueError("Too many requested route profiles")
    directory = route_directory_for_zip(zip_path)
    if not directory.is_dir():
        return {}
    result: dict[str, dict] = {}
    for route_id in set(route_ids):
        if not isinstance(route_id, str) or not re.fullmatch(r"[0-9]{10,16}", route_id):
            continue
        path = directory / f"route-{route_id}.data"
        try:
            if path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size > MAX_DATA_BYTES:
                continue
            result[route_id] = summarize_route_data(path.read_bytes())
        except (OSError, ValueError, UnicodeError, OverflowError):
            # Missing/invalid files must never break ordinary trip details.
            continue
    return result
