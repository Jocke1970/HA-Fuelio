"""Bounded read-only inventory of rclone-imported Fuelio DATA speed profiles.

Numeric route filenames are opaque identifiers; no unverified TripLog matching.
GPS coordinates never leave the parser.
"""
from __future__ import annotations

from pathlib import Path
import re

from .route_data import summarize_route_data, MAX_DATA_BYTES

ROUTE_DATA_NAME = re.compile(r"route-([0-9]{10,16})\.data\Z", re.IGNORECASE)
MAX_FILES_PER_SCAN = 10_000
MAX_PROFILES_PER_RESPONSE = 100


def route_directory_for_zip(zip_path: str | Path) -> Path:
    return Path(zip_path).parent / "routes"


def inventory_routes(zip_path: str | Path, *, limit: int = MAX_PROFILES_PER_RESPONSE) -> dict:
    """Summarize direct child DATA files, with no arbitrary path traversal."""
    if not isinstance(limit, int) or not 1 <= limit <= MAX_PROFILES_PER_RESPONSE:
        raise ValueError("Invalid route inventory limit")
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
        if ROUTE_DATA_NAME.fullmatch(path.name) and not path.is_symlink() and path.is_file():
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
