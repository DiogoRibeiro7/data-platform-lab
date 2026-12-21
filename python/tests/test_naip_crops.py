"""Synthetic tests for offline crop planning and bounded, verified retrieval."""

from __future__ import annotations

import json
import struct
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from data_platform_connectors.object_storage.local import LocalBlobStore

from data_platform_lab.ingestion.naip_crops import (
    DATA_ENDPOINT,
    MAX_BATCH,
    MAX_PIXELS,
    acquire,
    crop_request,
    plan_crops,
    validate_tiff,
)
from data_platform_lab.ingestion.naip_metadata import Site, Window, discover

Row = dict[str, Any]


def _page(years: list[int], suffix: str = "") -> bytes:
    """Supply synthetic adjacent image tiles without contacting the provider."""
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "collection": "naip",
                    "id": f"test-{year}-{i}{suffix}",
                    "bbox": [-77.1, 38.8, -76.9, 39.0],
                    "properties": {"datetime": f"{year}-06-01T12:00:00Z"},
                    "assets": {"image": {}},
                }
                for i, year in enumerate(years)
            ],
            "links": [],
        }
    ).encode()


def _report(store: LocalBlobStore, suffix: str = "") -> Row:
    """Generate an authentic discovery receipt using synthetic provider responses."""

    def fetch(url: str) -> bytes:
        if "/collections/" in url:
            return json.dumps(
                {
                    "id": "naip",
                    "type": "Collection",
                    "license": "test",
                    "extent": {
                        "temporal": {"interval": [["2010-01-01T00:00:00Z", "2025-12-31T23:59:59Z"]]}
                    },
                }
            ).encode()
        years = [2016, 2016, 2018] if "2016-01-01" in url else [2019, 2021]
        return _page(years, suffix)

    return discover(
        [Site("synthetic", 38.9, -77.0)],
        [
            Window(date(2016, 1, 1), date(2018, 12, 31)),
            Window(date(2019, 1, 1), date(2021, 12, 31)),
        ],
        store,
        fetch=fetch,
    )


def _tiff(width: int = 128, height: int = 64, *, geo: bool = True) -> bytes:
    """Build a synthetic TIFF directory, not a decodable image."""
    entries = [(256, 4, 1, width), (257, 4, 1, height)]
    if geo:
        entries.extend([(33550, 12, 3, 0), (33922, 12, 6, 0), (34735, 3, 4, 0)])
    return (
        b"II"
        + struct.pack("<HIH", 42, 8, len(entries))
        + b"".join(struct.pack("<HHII", *entry) for entry in entries)
        + struct.pack("<I", 0)
    )


def test_selection_retains_all_items_in_selected_years(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    report = _report(store)
    rows = plan_crops(report, store)
    assert [row["item_id"] for row in rows] == ["test-2016-0", "test-2016-1", "test-2021-1"]
    assert [row["baseline"] for row in rows] == [True, True, False]
    assert rows[0]["bbox"] == [-77.02, 38.88, -76.98, 38.92]
    request = crop_request(rows[0])
    assert request["url"].startswith(DATA_ENDPOINT + "?")
    assert "max_size=1024" in request["url"]
    assert "collection=naip" in request["url"]
    assert "synthetic" not in request["url"]
    assert request["body"]["geometry"]["type"] == "Polygon"


@pytest.mark.parametrize("suffix", [".tif", ":v2", "+revision", "?x=1&assets=other#part"])
def test_opaque_item_ids_are_preserved_and_encoded(tmp_path: Path, suffix: str) -> None:
    store = LocalBlobStore(tmp_path)
    rows = plan_crops(_report(store, suffix), store)
    assert rows[0]["item_id"] == f"test-2016-0{suffix}"
    request = crop_request(rows[0])
    parsed = urlsplit(request["url"])
    assert request["url"].startswith(DATA_ENDPOINT + "?")
    assert not parsed.fragment
    query = parse_qs(parsed.query)
    assert query["item"] == [rows[0]["item_id"]]
    assert query["assets"] == ["image"]
    assert query["collection"] == ["naip"]
    assert set(query) == {"collection", "item", "assets", "asset_bidx", "max_size"}


@pytest.mark.parametrize("suffix", ["\n", "\x00", "x" * 512])
def test_invalid_catalogue_item_id_rejected(tmp_path: Path, suffix: str) -> None:
    store = LocalBlobStore(tmp_path)
    with pytest.raises(ValueError, match="Invalid NAIP item identifier"):
        plan_crops(_report(store, suffix), store)


@pytest.mark.parametrize("item_id", ["", " ", "\n", None, "x" * 513])
def test_invalid_crop_item_id_rejected(item_id: object) -> None:
    with pytest.raises(ValueError, match="Invalid crop request"):
        crop_request({"item_id": item_id, "bbox": [-77.02, 38.88, -76.98, 38.92]})


def test_saved_receipt_matches_in_memory_plan(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    report = _report(store)
    assert isinstance(report["searches"][0]["search_bbox"], tuple)
    restored = json.loads(json.dumps(report))
    assert isinstance(restored["searches"][0]["search_bbox"], list)
    assert plan_crops(report, store) == plan_crops(restored, store)


def test_invalid_receipt_bbox_rejected(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    report = _report(store)
    report["searches"][0]["search_bbox"] = (-77.02, 38.88, -76.98, float("nan"))
    with pytest.raises(ValueError, match="Invalid item bbox"):
        plan_crops(report, store)


def test_reject_modified_metadata_receipt(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    report = _report(store)
    report["searches"][0]["items"][0]["item_id"] = "changed"
    with pytest.raises(ValueError, match="inconsistent"):
        plan_crops(report, store)


def test_tiff_header_checks() -> None:
    assert validate_tiff(_tiff()) == (128, 64)
    with pytest.raises(ValueError, match="dimension"):
        validate_tiff(_tiff(width=MAX_PIXELS + 1))
    with pytest.raises(ValueError, match="referencing"):
        validate_tiff(_tiff(geo=False))
    with pytest.raises(ValueError, match="TIFF"):
        validate_tiff(b'{"error":"not an image"}')
    with pytest.raises(ValueError, match="Truncated"):
        validate_tiff(_tiff()[:20])


def test_acquire_and_reuse_verified_crop(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    rows = plan_crops(_report(store), store)
    calls: list[Row] = []

    def fetch(request: Row) -> bytes:
        calls.append(request)
        return _tiff()

    first = acquire(rows, store, fetch=fetch)
    second = acquire(rows, store, fetch=fetch)
    assert len(calls) == len(rows)
    assert all(not row["reused"] for row in first)
    assert all(row["reused"] for row in second)
    assert first[0]["key"] == second[0]["key"]
    assert store.get_bytes(first[0]["key"]) == _tiff()
    store.put_bytes(first[0]["key"], b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        acquire(rows, store, fetch=fetch)


def test_oversized_batch_fails_before_network(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    rows = plan_crops(_report(store), store)

    def fetch(request: Row) -> bytes:
        raise AssertionError("Unexpected network request")

    with pytest.raises(ValueError, match="at most"):
        acquire([rows[0]] * (MAX_BATCH + 1), store, fetch=fetch)
    changed = {**rows[0], "bbox": [-80, 35, -70, 45]}
    with pytest.raises(ValueError, match="Invalid crop"):
        acquire([rows[0], changed], store, fetch=fetch)
