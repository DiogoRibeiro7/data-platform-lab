"""Synthetic NAIP catalogue tests without external calls or imagery downloads."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from data_platform_connectors.object_storage.local import LocalBlobStore

from data_platform_lab.ingestion.naip_metadata import (
    BASE,
    COLLECTION,
    MAX_SEARCHES,
    Site,
    Window,
    discover,
    load_sites,
    parse_page,
    write_report,
)

SITE = Site("private-test-label", 38.9, -77.0)
WINDOW = Window(date(2020, 1, 1), date(2020, 12, 31))


def collection() -> bytes:
    """Return a synthetic single-interval catalogue document."""
    return json.dumps(
        {
            "id": COLLECTION,
            "type": "Collection",
            "license": "proprietary",
            "extent": {
                "temporal": {"interval": [["2010-01-01T00:00:00Z", "2020-12-31T23:59:59Z"]]}
            },
        }
    ).encode()


def item() -> dict[str, Any]:
    """Return one synthetic overlapping NAIP item."""
    return {
        "id": "test-item",
        "type": "Feature",
        "collection": COLLECTION,
        "bbox": [-77.1, 38.8, -76.9, 39.0],
        "properties": {"datetime": "2020-06-15T12:00:00Z", "gsd": 0.6, "proj:epsg": 26918},
        "assets": {"image": {"href": "https://example.invalid/never-fetch.tif"}},
    }


def page(items: list[dict[str, Any]], *, truncated: bool = False) -> bytes:
    """Return a synthetic STAC page, optionally advertising more results."""
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": items,
            "links": [{"rel": "next", "href": "https://example.invalid/next"}] if truncated else [],
            "context": {"matched": len(items) + int(truncated)},
        }
    ).encode()


def test_discovery_preserves_raw_metadata_and_private_labels(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path / "objects")
    requests: list[str] = []

    def fetch(url: str) -> bytes:
        requests.append(url)
        assert SITE.site_id not in url
        if url == f"{BASE}/collections/{COLLECTION}":
            return collection()
        assert url.startswith(f"{BASE}/search?")
        query = parse_qs(urlsplit(url).query)
        assert query["collections"] == [COLLECTION]
        return page([item()]) if query["datetime"] == [WINDOW.interval] else page([])

    outside = Window(date(2021, 1, 1), date(2022, 12, 31))
    report = discover([SITE], [WINDOW, outside], store, fetch=fetch)
    assert len(requests) == 3
    assert report["image_downloads"] == 0
    assert report["geometry_approved"] is False
    first, second = report["searches"]
    assert first["catalogue_extent_status"] == "within"
    assert first["returned_items"] == 1
    assert first["items"][0]["historical_availability"] == "unverified"
    assert first["items"][0]["asset_names"] == ["image"]
    assert second["catalogue_extent_status"] == "outside"
    assert second["returned_items"] == 0
    for receipt in [report["collection_response"], first["response"], second["response"]]:
        raw = store.get_bytes(receipt["key"])
        assert hashlib.sha256(raw).hexdigest() == receipt["sha256"]
        assert len(raw) == receipt["size_bytes"]
    assert store.get_bytes(first["response"]["key"]) == page([item()])
    output = tmp_path / "receipt.json"
    write_report(output, report)
    assert json.loads(output.read_text())["image_downloads"] == 0
    replay = discover([SITE], [WINDOW, outside], store, fetch=fetch)
    assert replay["collection_response"]["reused"] is True
    assert all(row["response"]["reused"] for row in replay["searches"])


def test_partial_extent_and_truncation_are_distinct(tmp_path: Path) -> None:
    def fetch(url: str) -> bytes:
        if "/collections/" in url:
            return collection()
        return page([item()], truncated=True)

    window = Window(date(2020, 1, 1), date(2021, 12, 31))
    report = discover([SITE], [window], LocalBlobStore(tmp_path), fetch=fetch)
    row = report["searches"][0]
    assert row["catalogue_extent_status"] == "partial"
    assert row["page_status"] == "truncated"
    assert row["returned_items"] == 1


def test_reject_out_of_window_and_duplicate_items() -> None:
    changed = item()
    changed["properties"]["datetime"] = "2021-01-01T12:00:00Z"
    with pytest.raises(ValueError, match="date interval"):
        parse_page(page([changed]), WINDOW, SITE.bbox(0.02))
    with pytest.raises(ValueError, match="duplicate"):
        parse_page(page([item(), item()]), WINDOW, SITE.bbox(0.02))


def test_reject_nonintersecting_bbox_and_unzoned_time() -> None:
    changed = item()
    changed["bbox"] = [-78.1, 38.8, -78.0, 39.0]
    with pytest.raises(ValueError, match="does not intersect"):
        parse_page(page([changed]), WINDOW, SITE.bbox(0.02))
    changed = item()
    changed["properties"]["datetime"] = "2020-06-15T12:00:00"
    with pytest.raises(ValueError, match="timezone"):
        parse_page(page([changed]), WINDOW, SITE.bbox(0.02))


def test_preflight_rejects_bad_plans_without_network(tmp_path: Path) -> None:
    def fetch(url: str) -> bytes:
        raise AssertionError(f"Unexpected network call: {url}")

    store = LocalBlobStore(tmp_path)
    sites = [Site(f"test-{i}", 38.9, -77.0) for i in range(MAX_SEARCHES + 1)]
    with pytest.raises(ValueError, match="oversized"):
        discover(sites, [WINDOW], store, fetch=fetch)
    with pytest.raises(ValueError, match="overlap"):
        discover(
            [SITE],
            [WINDOW, Window(date(2020, 2, 1), date(2021, 1, 1))],
            store,
            fetch=fetch,
        )
    with pytest.raises(ValueError, match="envelope"):
        discover([Site("bad", float("nan"), 0)], [WINDOW], store, fetch=fetch)


def test_private_csv_accepts_extra_columns(tmp_path: Path) -> None:
    path = tmp_path / "sites.csv"
    path.write_text("site_id,latitude,longitude,note\ntest,38.9,-77.0,local\n", encoding="utf-8")
    assert load_sites(path) == [Site("test", 38.9, -77.0)]
