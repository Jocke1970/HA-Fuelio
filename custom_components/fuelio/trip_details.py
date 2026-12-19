"""Bounded, opt-in and privacy-preserving trip detail projection.

Only whitelisted fields leave the backend. No GPS, route names, notes, VIN,
registration or raw CSV rows are stored in the in-memory cache or sent to HA.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
import re
from zipfile import ZipFile, BadZipFile

from .parser import (
    MAX_ZIP_BYTES, MAX_CSV_BYTES, _section_rows, _datetime, _nonnegative,
)

MONTH_PATTERN = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])\Z")
MAX_PAGE_SIZE = 30
MAX_PLACE_CHARS = 140
ROUTE_ID_PATTERN = re.compile(r"[0-9]{10,16}\\Z")


def _place(raw: str) -> str | None:
    """Normalize Fuelio location label; never expose coordinate fields."""
    if not isinstance(raw, str):
        return None
    clean = " ".join("".join(c if c.isprintable() else " " for c in raw).split())
    return clean[:MAX_PLACE_CHARS] or None


def _round(value: Decimal | None, places: int = 2) -> float | None:
    return round(float(value), places) if value is not None else None


def project_trip_month(text: str, month: str, *, today: date | None = None, include_locations: bool = False, include_route_ids: bool = False) -> tuple[dict, ...]:
    """Project just one month from an already bounded Fuelio CSV."""
    if not MONTH_PATTERN.fullmatch(month):
        raise ValueError("Invalid YYYY-MM month")
    today = today or date.today()
    sections = _section_rows(text)
    if len(sections.get("Vehicle", [])) != 1 or "TripLog" not in sections:
        raise ValueError("Invalid Fuelio trip export")
    vehicle = sections["Vehicle"][0]
    if vehicle.get("DistUnit") != "0" or vehicle.get("FuelUnit") != "0":
        raise ValueError("Only metric Fuelio exports are supported")
    rows = []
    for trip in sections["TripLog"]:
        end = _datetime(trip["EndDate"])
        if end.date() > today or end.strftime("%Y-%m") != month:
            continue
        start_raw = trip.get("StartDate", "").strip()
        dist = _nonnegative(trip.get("TripDist", ""), default=Decimal(0))
        duration = _nonnegative(trip.get("TripDuration", ""), default=Decimal(0))
        cost = _nonnegative(trip.get("TripCost", ""), default=Decimal(0))
        avg = _nonnegative(trip.get("TripAvgSpeed", ""))
        top = _nonnegative(trip.get("TripTopSpeed", ""))
        start = _datetime(start_raw) if start_raw else None
        # A fixed projection prevents unintentional disclosure of coordinates,
        # addresses, route names and user-entered sensitive free-form text.
        item = {
            "start": start.isoformat(timespec="minutes") if start else None,
            "end": end.isoformat(timespec="minutes"),
            "distance_km": _round(dist / 1000, 3),
            "duration_minutes": _round(duration / 60, 1),
            # Fuelio stores TripAvgSpeed / TripTopSpeed in m/s even in
            # metric exports. Convert at the API boundary, not in the ZIP.
            "average_kmh": _round(avg * Decimal("3.6") if avg is not None else None, 1),
            "top_kmh": _round(top * Decimal("3.6") if top is not None else None, 1),
            "estimated_cost": _round(cost),
        }
        # Opaque private join key; only retained inside the coordinator when
        # speed data was explicitly requested. Never sent to a client.
        if include_route_ids:
            raw_route_id = trip.get("TripLogFile", "").strip()
            item["_route_id"] = raw_route_id if ROUTE_ID_PATTERN.fullmatch(raw_route_id) else None
        # These labels may contain home/work addresses; optional, bounded,
        # and excluded from API output unless explicitly requested.
        if include_locations:
            item["start_place"] = _place(trip.get("StartName", ""))
            item["end_place"] = _place(trip.get("EndName", ""))
        rows.append(item)
    # Stable latest-first order; same timestamps keep Fuelio's original order.
    return tuple(sorted(rows, key=lambda row: row["end"], reverse=True))


def read_trip_month(path: str, month: str, *, today: date | None = None, include_locations: bool = False, include_route_ids: bool = False) -> tuple[dict, ...]:
    """Read one bounded ZIP in memory without extracting anything to disk."""
    if not MONTH_PATTERN.fullmatch(month):
        raise ValueError("Invalid YYYY-MM month")
    archive = Path(path)
    if archive.suffix.lower() != ".zip" or archive.stat().st_size > MAX_ZIP_BYTES:
        raise ValueError("Invalid Fuelio ZIP")
    try:
        with ZipFile(archive) as source:
            members = [item for item in source.infolist()
                       if not item.is_dir() and item.filename.lower().endswith(".csv")]
            if len(members) != 1 or members[0].file_size > MAX_CSV_BYTES or members[0].flag_bits & 0x1:
                raise ValueError("Expected one unencrypted CSV in ZIP")
            with source.open(members[0]) as stream:
                raw = stream.read(MAX_CSV_BYTES + 1)
            if len(raw) > MAX_CSV_BYTES:
                raise ValueError("Fuelio CSV too large")
    except (BadZipFile, EOFError) as exc:
        raise ValueError("Invalid Fuelio ZIP") from exc
    return project_trip_month(raw.decode("utf-8-sig"), month, today=today, include_locations=include_locations, include_route_ids=include_route_ids)


def trip_page(rows: tuple[dict, ...], month: str, page: int = 1) -> dict:
    """Paginate a cached month; never store the entire history in HA states."""
    if not MONTH_PATTERN.fullmatch(month) or not isinstance(page, int) or not 1 <= page <= 10000:
        raise ValueError("Invalid trip-page arguments")
    begin = (page - 1) * MAX_PAGE_SIZE
    # Totals are calculated over the COMPLETE month, not the current page.
    # This keeps day/week separators correct across pagination boundaries.
    days: dict[str, dict] = {}
    weeks: dict[str, dict] = {}
    for row in rows:
        day = date.fromisoformat(row["end"][:10])
        day_key = day.isoformat()
        iso_year, iso_week, _ = day.isocalendar()
        week_key = f"{iso_year}-W{iso_week:02d}"
        for groups, key in ((days, day_key), (weeks, week_key)):
            if key not in groups:
                groups[key] = {"count": 0, "distance_km": 0.0, "duration_minutes": 0.0}
            total = groups[key]
            total["count"] += 1
            total["distance_km"] += float(row.get("distance_km") or 0)
            total["duration_minutes"] += float(row.get("duration_minutes") or 0)
    for groups in (days, weeks):
        for total in groups.values():
            total["distance_km"] = round(total["distance_km"], 3)
            total["duration_minutes"] = round(total["duration_minutes"], 1)
    return {
        "month": month,
        "page": page,
        "page_size": MAX_PAGE_SIZE,
        "total": len(rows),
        "has_more": begin + MAX_PAGE_SIZE < len(rows),
        "items": list(rows[begin:begin + MAX_PAGE_SIZE]),
        "groups": {"days": days, "weeks": weeks},
    }
