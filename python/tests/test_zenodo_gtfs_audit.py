"""Offline checks for Zenodo identity, permissions and GTFS service calendars."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest
from data_platform_connectors.object_storage.local import LocalBlobStore

from data_platform_lab.ingestion.zenodo_gtfs_audit import audit, inspect_service

TARGET = date(2019, 9, 18)


def _archive() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("agency.txt", "agency_id\na\n")
        archive.writestr("stops.txt", "stop_id\ns\n")
        archive.writestr("routes.txt", "route_id\nr\n")
        archive.writestr("stop_times.txt", "trip_id,stop_id\nt2,s\n")
        archive.writestr(
            "calendar.txt",
            "service_id,start_date,end_date,wednesday\nregular,20190901,20190930,1\n",
        )
        archive.writestr(
            "calendar_dates.txt",
            "service_id,date,exception_type\nregular,20190918,2\nspecial,20190918,1\n",
        )
        archive.writestr(
            "trips.txt", "trip_id,route_id,service_id\nt1,r,regular\nt2,r,special\n"
        )
    return buffer.getvalue()


def test_exact_service_date_exceptions() -> None:
    result = inspect_service(_archive(), TARGET)
    assert result["active_service_ids"] == 1
    assert result["active_trip_templates"] == 1
    assert result["active_route_ids"] == 1
    assert inspect_service(_archive(), date(2021, 9, 15))["status"] == "no_active_templates"


def test_metadata_gate_and_verified_storage(tmp_path: Path) -> None:
    raw = _archive()
    md5 = hashlib.md5(raw, usedforsecurity=False).hexdigest()
    calls: list[str] = []

    def fetch(url: str, limit: int) -> bytes:
        calls.append(url)
        assert limit > 0
        if "/api/" not in url:
            return raw
        return json.dumps(
            {
                "id": 123,
                "metadata": {"license": {"id": "cc0-1.0"}, "access_right": "open"},
                "files": [{"key": "test.zip", "checksum": f"md5:{md5}", "size": len(raw)}],
            }
        ).encode()

    store = LocalBlobStore(tmp_path)
    metadata = audit("123", "test.zip", md5, TARGET, fetch=fetch)
    assert metadata["status"] == "metadata_only"
    assert len(calls) == 1
    with pytest.raises(ValueError, match="explicit licence approval"):
        audit("123", "test.zip", md5, TARGET, store=store, fetch=fetch)
    with pytest.raises(ValueError, match="explicitly approved"):
        audit(
            "123", "test.zip", md5, TARGET, store=store, approved_license="cc-by-4.0", fetch=fetch
        )
    result = audit(
        "123", "test.zip", md5, TARGET, store=store, approved_license="cc0-1.0", fetch=fetch
    )
    assert result["sha256"] == hashlib.sha256(raw).hexdigest()
    assert store.get_bytes(result["storage_key"]) == raw
    assert result["calendar_check"]["active_trip_templates"] == 1
    with pytest.raises(ValueError, match="publisher file identity"):
        audit("123", "test.zip", "0" * 32, TARGET, fetch=fetch)
