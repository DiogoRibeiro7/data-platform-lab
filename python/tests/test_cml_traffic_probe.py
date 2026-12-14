"""Offline tests for the municipal traffic source receipt."""

from __future__ import annotations

import hashlib
from typing import cast

import pytest

from data_platform_lab.ingestion.cml_traffic_probe import (
    METADATA,
    TRAFFIC,
    Resource,
    inspect_resource,
    preview_csv,
    probe,
)

CSV = b"station;timestamp;direction;vehicles\n1;2021/09/15/08/00;N;123\n"


def _fetch(resource: Resource) -> bytes:
    return CSV if resource == TRAFFIC else b"%PDF-1.7\nsynthetic"


def test_preview_preserves_header_and_shape() -> None:
    result = preview_csv(CSV)
    assert result.delimiter == ";"
    assert result.columns == ("station", "timestamp", "direction", "vehicles")
    assert result.sample_record_widths == (4,)


def test_probe_records_original_hash_and_both_resources() -> None:
    report = probe(_fetch)
    assert report["status"] == "retrieved"
    receipts = cast(list[dict[str, object]], report["resources"])
    traffic, metadata = receipts
    assert traffic["sha256"] == hashlib.sha256(CSV).hexdigest()
    assert traffic["bytes"] == len(CSV)
    assert metadata["source_url"] == METADATA.url


@pytest.mark.parametrize("payload", [b"<html>not a CSV</html>", b"one\n1\n", b"a;b\n1\n"])
def test_unrecognized_payload_cannot_pass(payload: bytes) -> None:
    result = inspect_resource(TRAFFIC, lambda resource: payload)
    assert result["status"] == "unrecognized_payload"
    assert result["sha256"] == hashlib.sha256(payload).hexdigest()


def test_download_failure_is_not_missing_traffic() -> None:
    def unavailable(resource: Resource) -> bytes:
        raise OSError("Temporary network failure")

    report = probe(unavailable)
    assert report["status"] == "blocked"
    receipts = cast(list[dict[str, object]], report["resources"])
    assert all(row["status"] == "download_failed" for row in receipts)
    assert all("sha256" not in row for row in receipts)


def test_reject_oversized_response() -> None:
    resource = Resource("fixture", "fixture.csv", 3)
    result = inspect_resource(resource, lambda requested: b"abcd")
    assert result["status"] == "download_failed"
