"""Inspect a pinned Zenodo GTFS archive; optionally preserve approved source bytes."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from data_platform_connectors.object_storage.local import BlobStore, LocalBlobStore

MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_EXPANDED_BYTES = 256 * 1024 * 1024
MAX_METADATA_BYTES = 2 * 1024 * 1024
OPEN_LICENSES = frozenset({"cc0-1.0", "cc-by-4.0"})
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def download(url: str, limit: int) -> bytes:
    """Read bounded public Zenodo data; no credentials or arbitrary provider URL."""
    with urlopen(url, timeout=30) as response:
        destination = urlsplit(response.geturl())
        if destination.scheme != "https" or destination.hostname != "zenodo.org":
            raise ValueError("Unexpected Zenodo response host")
        raw: bytes = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Zenodo response exceeds byte budget")
    return raw


def _rows(
    archive: zipfile.ZipFile, name: str, required: tuple[str, ...]
) -> Iterator[dict[str, str]]:
    """Read a root-level GTFS CSV without extracting filesystem paths."""
    with (
        archive.open(name) as stream,
        io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as reader,
    ):
        rows = csv.DictReader(reader)
        if rows.fieldnames is None or not set(required).issubset(rows.fieldnames):
            raise ValueError(f"{name}: required GTFS columns missing")
        for row in rows:
            if any(row.get(field) is None for field in required):
                raise ValueError(f"{name}: incomplete record")
            yield row


def inspect_service(raw: bytes, target: date) -> dict[str, int | str]:
    """Count active trip templates after applying exact calendar exceptions.

    This is a feasibility check, not a full GTFS validator or departure count.
    Frequency-based trips are counted once as templates.
    """
    day = target.strftime("%Y%m%d")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        names = {member.filename for member in members}
        if (
            len(members) > 256
            or len(names) != len(members)
            or sum(member.file_size for member in members) > MAX_EXPANDED_BYTES
        ):
            raise ValueError("Archive exceeds inspection limits or has duplicate names")
        required = {"agency.txt", "stops.txt", "routes.txt", "trips.txt", "stop_times.txt"}
        if not required.issubset(names) or not {"calendar.txt", "calendar_dates.txt"} & names:
            raise ValueError("Missing essential root-level GTFS files")
        active: set[str] = set()
        weekday = WEEKDAYS[target.weekday()]
        if "calendar.txt" in names:
            seen: set[str] = set()
            for row in _rows(
                archive, "calendar.txt", ("service_id", "start_date", "end_date", weekday)
            ):
                service = row["service_id"]
                start = datetime.strptime(row["start_date"], "%Y%m%d").date()
                end = datetime.strptime(row["end_date"], "%Y%m%d").date()
                if not service or service in seen or start > end or row[weekday] not in {"0", "1"}:
                    raise ValueError("Invalid calendar record")
                seen.add(service)
                if start <= target <= end and row[weekday] == "1":
                    active.add(service)
        if "calendar_dates.txt" in names:
            exceptions: set[str] = set()
            for row in _rows(
                archive, "calendar_dates.txt", ("service_id", "date", "exception_type")
            ):
                if datetime.strptime(row["date"], "%Y%m%d").date() != target:
                    continue
                service = row["service_id"]
                if not service or service in exceptions:
                    raise ValueError("Duplicate or empty target-date service exception")
                exceptions.add(service)
                match row["exception_type"]:
                    case "1":
                        active.add(service)
                    case "2":
                        active.discard(service)
                    case _:
                        raise ValueError("Invalid calendar exception type")
        trip_ids: set[str] = set()
        routes: set[str] = set()
        for row in _rows(archive, "trips.txt", ("trip_id", "route_id", "service_id")):
            if row["service_id"] in active:
                if not row["trip_id"] or row["trip_id"] in trip_ids or not row["route_id"]:
                    raise ValueError("Invalid active trip")
                trip_ids.add(row["trip_id"])
                routes.add(row["route_id"])
        return {
            "target_service_date": target.isoformat(),
            "gtfs_calendar_date": day,
            "active_service_ids": len(active),
            "active_trip_templates": len(trip_ids),
            "active_route_ids": len(routes),
            "status": "active_templates_found" if trip_ids else "no_active_templates",
        }


def audit(
    record_id: str,
    filename: str,
    md5: str,
    target: date,
    *,
    approved_license: str | None = None,
    store: BlobStore | None = None,
    fetch: Callable[[str, int], bytes] = download,
) -> dict[str, Any]:
    """Return source metadata by default; acquire only after explicit rights review."""
    if not re.fullmatch(r"[0-9]+", record_id) or not re.fullmatch(
        r"[A-Za-z0-9_.-]+\.zip", filename
    ):
        raise ValueError("Invalid record ID or ZIP filename")
    if not re.fullmatch(r"[a-f0-9]{32}", md5):
        raise ValueError("Expected pinned lowercase publisher MD5")
    if (store is None) != (approved_license is None):
        raise ValueError("Acquisition requires both a store and explicit licence approval")
    record_url = f"https://zenodo.org/api/records/{record_id}"
    document = json.loads(fetch(record_url, MAX_METADATA_BYTES))
    if str(document["id"]) != record_id:
        raise ValueError("Unexpected Zenodo record identity")
    metadata = document["metadata"]
    matches = [item for item in document["files"] if item["key"] == filename]
    if len(matches) != 1 or matches[0]["checksum"] != f"md5:{md5}":
        raise ValueError("Publisher file identity does not match the reviewed pin")
    entry = matches[0]
    size = int(entry["size"])
    license_id = metadata.get("license", {}).get("id")
    report: dict[str, Any] = {
        "record_id": record_id,
        "record_url": f"https://zenodo.org/records/{record_id}",
        "filename": filename,
        "publisher_md5": md5,
        "publisher_size_bytes": size,
        "reported_license": license_id,
        "access_right": metadata.get("access_right"),
        "target_service_date": target.isoformat(),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "status": "metadata_only",
    }
    if store is None:
        return report
    if (
        approved_license not in OPEN_LICENSES
        or license_id != approved_license
        or metadata.get("access_right") != "open"
    ):
        raise ValueError("Record is not an explicitly approved open-licence source")
    if not 0 < size <= MAX_ARCHIVE_BYTES:
        raise ValueError("Publisher size exceeds archive byte budget")
    url = f"https://zenodo.org/records/{record_id}/files/{quote(filename)}?download=1"
    raw = fetch(url, MAX_ARCHIVE_BYTES)
    if len(raw) != size or hashlib.md5(raw, usedforsecurity=False).hexdigest() != md5:
        raise ValueError("Downloaded archive does not match publisher size/checksum")
    service = inspect_service(raw, target)
    digest = hashlib.sha256(raw).hexdigest()
    key = f"raw/zenodo/{record_id}/{digest}/{filename}"
    if not store.exists(key):
        store.put_bytes(key, raw)
    if store.get_bytes(key) != raw:
        raise ValueError("Stored archive bytes differ from source")
    report.update(
        {
            "source_url": url,
            "sha256": digest,
            "storage_key": key,
            "status": "acquired_calendar_inspected",
            "calendar_check": service,
            "approved_license": approved_license,
        }
    )
    return report


def main() -> None:
    """Print a metadata or acquisition receipt for a single immutable file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-id", required=True)
    parser.add_argument("--filename", required=True)
    parser.add_argument("--md5", required=True)
    parser.add_argument("--target", type=date.fromisoformat, required=True)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--approved-license", choices=sorted(OPEN_LICENSES))
    args = parser.parse_args()
    result = audit(
        args.record_id,
        args.filename,
        args.md5,
        args.target,
        approved_license=args.approved_license,
        store=LocalBlobStore(args.root) if args.root else None,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
