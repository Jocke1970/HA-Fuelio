#!/usr/bin/env python3
"""Safely refresh one HA-Fuelio ZIP from a Fuelio Google Drive rclone folder.

The vehicle number in "vehicle-N-sync.csv.zip" is NOT an identity.
Select by the Vehicle.guid inside the CSV; never publish private fields.
Does not alter Fuelio or any Home Assistant integration settings.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile, BadZipFile

FILENAME = re.compile(r"vehicle-[0-9]+-sync\.csv\.zip", re.IGNORECASE)
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_CSV = 64 * 1024 * 1024


def read_identity(path: Path) -> dict:
    """Parse only bounded ZIP data, return non-identifying ranking metadata."""
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("archive exceeds size limit")
    try:
        with ZipFile(path) as archive:
            members = [m for m in archive.infolist() if not m.is_dir()]
            if len(members) != 1 or not members[0].filename.lower().endswith(".csv"):
                raise ValueError("expected one CSV in Fuelio ZIP")
            if members[0].file_size > MAX_CSV:
                raise ValueError("CSV exceeds size limit")
            raw = archive.read(members[0])
            if len(raw) > MAX_CSV:
                raise ValueError("CSV exceeds size limit")
    except BadZipFile as exc:
        raise ValueError("invalid ZIP") from exc
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    sections = {}
    section = None
    header = None
    for row in rows:
        if len(row) == 1 and row[0].startswith("## "):
            section = row[0][3:]
            sections[section] = []
            header = None
        elif header is None:
            header = row
        elif section and len(row) == len(header):
            sections[section].append(dict(zip(header, row)))
    if len(sections.get("Vehicle", [])) != 1:
        raise ValueError("expected exactly one Vehicle row")
    if not all(name in sections for name in ("Log", "Costs", "TripLog")):
        raise ValueError("missing required Fuelio sections")
    guid = sections["Vehicle"][0].get("guid", "").strip()
    if not guid:
        raise ValueError("vehicle has no stable guid; refusing to guess")
    trip_dates = [row.get("EndDate", "") for row in sections["TripLog"]]
    return {
        "guid": guid,
        "trips": len(sections["TripLog"]),
        "fillups": len(sections["Log"]),
        "expenses": len(sections["Costs"]),
        "latest_trip": max(trip_dates, default=""),
    }


def run_rclone(rclone: str, *args: str) -> str:
    completed = subprocess.run(
        [rclone, *args], check=True, capture_output=True, text=True, timeout=180
    )
    return completed.stdout


def select_candidate(candidates: list[dict], identity: dict) -> dict:
    """Prefer complete newest history; never silently switch the vehicle."""
    matching = [c for c in candidates if c["meta"]["guid"] == identity["guid"]]
    if not matching:
        raise ValueError("no ZIP with the configured vehicle identity")
    # Prefer the largest trip history, then latest trip, remaining rows and
    # remote modified time. Old filename numbers have no special priority.
    return max(matching, key=lambda c: (
        c["meta"]["trips"], c["meta"]["latest_trip"],
        c["meta"]["fillups"], c["meta"]["expenses"], c["modified"], c["name"]
    ))


def sync(remote: str, target: Path, *, reference: Path | None = None,
         rclone: str = "rclone", dry_run: bool = False) -> str:
    anchor = reference or target
    if not anchor.is_file():
        raise ValueError("reference ZIP missing; use --reference for first install")
    identity = read_identity(anchor)
    entries = json.loads(run_rclone(rclone, "lsjson", "--files-only", remote))
    names = sorted(
        row["Name"] for row in entries
        if not row.get("IsDir") and FILENAME.fullmatch(row.get("Name", ""))
    )
    if not names:
        raise ValueError("no vehicle-N-sync.csv.zip files found in rclone folder")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".fuelio-sync-", dir=target.parent) as tmp:
        tmpdir = Path(tmp)
        by_name = {row["Name"]: row for row in entries}
        candidates = []
        for name in names:
            local = tmpdir / name
            try:
                run_rclone(rclone, "copyto", remote.rstrip("/") + "/" + name, str(local))
                meta = read_identity(local)
                candidates.append({
                    "name": name, "path": local, "meta": meta,
                    "modified": by_name[name].get("ModTime", ""),
                })
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                # A partially synced file must never replace a good local ZIP.
                print(f"Skipped invalid candidate {name}: {type(exc).__name__}")
        selected = select_candidate(candidates, identity)
        meta = selected["meta"]
        if meta["trips"] < identity["trips"]:
            raise ValueError("remote trip history is smaller; refusing to overwrite")
        if reference is None and selected["path"].read_bytes() == target.read_bytes():
            return "Unchanged: local Fuelio ZIP already current"
        if dry_run:
            return f"DRY RUN: would import {selected['name']} ({meta['trips']} trips)"
        # os.replace is atomic on the same filesystem; preserve the stable
        # destination name configured in HA, regardless of Fuelio's filename.
        staged = tmpdir / "approved.zip"
        os.replace(selected["path"], staged)
        os.replace(staged, target)
        try:
            modified = datetime.fromisoformat(selected["modified"].replace("Z", "+00:00"))
            os.utime(target, (modified.timestamp(), modified.timestamp()))
        except (ValueError, OverflowError, OSError):
            pass
        return f"Updated: {selected['name']} -> {target} ({meta['trips']} trips)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", required=True, help="rclone remote Fuelio sync folder")
    parser.add_argument("--target", required=True, type=Path, help="current HA ZIP path")
    parser.add_argument("--reference", type=Path, help="existing known-good vehicle ZIP when target is absent")
    parser.add_argument("--rclone", default="rclone")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        print(sync(args.remote, args.target, reference=args.reference,
                   rclone=args.rclone, dry_run=args.dry_run))
    except (OSError, ValueError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        parser.exit(1, f"Fuelio sync aborted: {exc}\n")


if __name__ == "__main__":
    main()
