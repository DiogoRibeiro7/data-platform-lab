"""Plan and acquire bounded, retrospective NAIP review crops from pinned metadata."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from data_platform_connectors.object_storage.local import BlobStore, LocalBlobStore

from data_platform_lab.ingestion.naip_metadata import (
    BASE,
    COLLECTION,
    MAX_SEARCHES,
    BBox,
    Window,
    _bbox,
    _day,
    _NoRedirect,
    parse_page,
    write_report,
)

DATA_ENDPOINT = "https://planetarycomputer.microsoft.com/api/data/v1/item/crop.tif"
MAX_PIXELS = 1024
MAX_BYTES = 8 * 1024 * 1024
MAX_BATCH = 16
MAX_PLAN = 128
Row = dict[str, Any]


def _canonical(value: Row) -> bytes:
    """Encode the exact request identity deterministically."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _valid_item_id(value: object) -> bool:
    """Accept bounded opaque STAC identifiers, not a guessed filename format.

    Identifiers originate in verified catalogue responses and are passed only
    through URL query encoding. They are never used as local object paths.
    """
    return (
        isinstance(value, str)
        and bool(value.strip())
        and value.isprintable()
        and len(value.encode("utf-8")) <= 512
    )


def _page(store: BlobStore, search: Row) -> list[Row]:
    """Recover and verify a previously saved complete catalogue response."""
    response = search["response"]
    digest = response["sha256"]
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Invalid metadata digest")
    key = f"raw/naip-stac/v1/{digest}.json"
    if response["key"] != key:
        raise ValueError("Unexpected metadata object key")
    raw = store.get_bytes(key)
    if _sha(raw) != digest or len(raw) != response["size_bytes"]:
        raise ValueError("Metadata response checksum or size mismatch")
    window = Window(
        date.fromisoformat(search["window_start"]), date.fromisoformat(search["window_end"])
    )
    bbox = _bbox(search["search_bbox"])
    west, south, east, north = bbox
    if not 0 < east - west <= 0.10000001 or not 0 < north - south <= 0.10000001:
        raise ValueError("Oversized or empty review envelope")
    query = {
        "collections": COLLECTION,
        "bbox": ",".join(format(value, ".8f") for value in bbox),
        "datetime": window.interval,
        "limit": "100",
    }
    if response["source_url"] != f"{BASE}/search?{urlencode(query)}":
        raise ValueError("Metadata request differs from the search receipt")
    items, status = parse_page(raw, window, bbox)
    if (
        status != "page_complete"
        or search["page_status"] != status
        or items != search["items"]
        or len(items) != search["returned_items"]
    ):
        raise ValueError("Incomplete or inconsistent metadata search")
    return items


def _intersection(a: BBox, b: BBox) -> BBox | None:
    """Clip the review envelope to the item bounding box, not its true footprint."""
    west, south = max(a[0], b[0]), max(a[1], b[1])
    east, north = min(a[2], b[2]), min(a[3], b[3])
    return (west, south, east, north) if west < east and south < north else None


def plan_crops(report: Row, store: BlobStore) -> list[Row]:
    """Choose the earliest available year first, latest year in later windows.

    Retain all overlapping items within each selected year; never merge
    acquisition dates or infer that bounding boxes certify usable coverage.
    """
    searches = report.get("searches")
    if (
        report.get("schema_version") != 1
        or report.get("kind") != "naip-metadata-discovery"
        or report.get("collection") != COLLECTION
        or not isinstance(searches, list)
        or not 0 < len(searches) <= MAX_SEARCHES
    ):
        raise ValueError("Invalid discovery receipt")
    result: list[Row] = []
    baseline: dict[str, str] = {}
    seen: set[tuple[str, str]] = set()
    for search in searches:
        site, start = search["site_id"], search["window_start"]
        if not isinstance(site, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", site):
            raise ValueError("Invalid local site label")
        if (site, start) in seen:
            raise ValueError("Duplicate site-window search")
        seen.add((site, start))
        baseline[site] = min(start, baseline.get(site, start))
    for search in sorted(searches, key=lambda row: (row["site_id"], row["window_start"])):
        site, start = search["site_id"], search["window_start"]
        items = _page(store, search)
        if not items:
            continue
        first = start == baseline[site]
        years = [_day(item["acquired_at"]).year for item in items]
        year = min(years) if first else max(years)
        for item, observed_year in zip(items, years, strict=True):
            if observed_year != year:
                continue
            item_id = item["item_id"]
            if not _valid_item_id(item_id):
                raise ValueError("Invalid NAIP item identifier")
            if "image" not in item["asset_names"]:
                raise ValueError("Selected item lacks the image asset")
            bbox = _intersection(_bbox(search["search_bbox"]), _bbox(item["bbox"]))
            if bbox is None:
                continue
            result.append(
                {
                    "site_id": site,
                    "window_start": start,
                    "window_end": search["window_end"],
                    "baseline": first,
                    "item_id": item_id,
                    "acquired_at": item["acquired_at"],
                    "bbox": list(bbox),
                    "metadata_sha256": search["response"]["sha256"],
                }
            )
    if not result or len(result) > MAX_PLAN:
        raise ValueError("Empty or oversized crop plan")
    return result


def crop_request(row: Row) -> Row:
    """Build a bounded GeoJSON crop on the public rendering API, not an asset URL."""
    west, south, east, north = _bbox(row["bbox"])
    item_id = row["item_id"]
    if (
        not _valid_item_id(item_id)
        or not 0 < east - west <= 0.10000001
        or not 0 < north - south <= 0.10000001
    ):
        raise ValueError("Invalid crop request")
    query = urlencode(
        {
            "collection": COLLECTION,
            "item": item_id,
            "assets": "image",
            "asset_bidx": "image|1,2,3",
            "max_size": str(MAX_PIXELS),
        }
    )
    polygon = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {
        "url": f"{DATA_ENDPOINT}?{query}",
        "body": {
            "type": "Feature",
            "properties": {},
            "geometry": {"type": "Polygon", "coordinates": [polygon]},
        },
    }


def download(request: Row) -> bytes:
    """Request a rendered review crop only; cap response bytes and refuse redirects."""
    http = Request(
        request["url"],
        data=_canonical(request["body"]),
        headers={"Accept": "image/tiff", "Content-Type": "application/json"},
        method="POST",
    )
    time.sleep(1)
    try:
        with build_opener(_NoRedirect()).open(http, timeout=60) as response:
            if response.headers.get_content_type() not in {"image/tiff", "image/geotiff"}:
                raise ValueError("Unexpected crop media type")
            raw: bytes = response.read(MAX_BYTES + 1)
    except OSError:
        raise RuntimeError("NAIP crop request failed") from None
    return raw


def validate_tiff(raw: bytes) -> tuple[int, int]:
    """Check a bounded classic TIFF directory, dimensions and georeferencing tags.

    This is not a raster decoder or verification of actual CRS, pixels or extent.
    """
    if not 8 <= len(raw) <= MAX_BYTES or raw[:2] not in {b"II", b"MM"}:
        raise ValueError("Invalid or oversized TIFF")
    order = "<" if raw[:2] == b"II" else ">"
    magic, offset = struct.unpack_from(order + "HI", raw, 2)
    if magic != 42 or not 8 <= offset <= len(raw) - 2:
        raise ValueError("Expected classic TIFF")
    count = struct.unpack_from(order + "H", raw, offset)[0]
    if offset + 2 + count * 12 + 4 > len(raw):
        raise ValueError("Truncated TIFF directory")
    tags: set[int] = set()
    dimensions: dict[int, int] = {}
    for i in range(count):
        pos = offset + 2 + 12 * i
        tag, kind, size = struct.unpack_from(order + "HHI", raw, pos)
        tags.add(tag)
        if tag in {256, 257}:
            if size != 1 or kind not in {3, 4} or tag in dimensions:
                raise ValueError("Invalid TIFF dimensions")
            fmt = order + ("H" if kind == 3 else "I")
            dimensions[tag] = struct.unpack_from(fmt, raw, pos + 8)[0]
    width, height = dimensions.get(256, 0), dimensions.get(257, 0)
    if not 0 < width <= MAX_PIXELS or not 0 < height <= MAX_PIXELS:
        raise ValueError("Crop exceeds dimension limit")
    if 34735 not in tags or not (34264 in tags or {33550, 33922} <= tags):
        raise ValueError("Missing GeoTIFF referencing tags")
    return width, height


def acquire(
    rows: list[Row], store: BlobStore, *, fetch: Callable[[Row], bytes] = download
) -> list[Row]:
    """Acquire one explicit small batch, verify stored bytes and reuse exact requests."""
    if not 0 < len(rows) <= MAX_BATCH:
        raise ValueError("Select a batch of at most 16 crops")
    requests = [crop_request(row) for row in rows]
    result: list[Row] = []
    for row, request in zip(rows, requests, strict=True):
        request_sha = _sha(_canonical(request))
        pointer = f"manifests/naip-crops/v1/{request_sha}.json"
        reused = store.exists(pointer)
        if reused:
            receipt = json.loads(store.get_bytes(pointer))
            digest = receipt["sha256"]
            if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ValueError("Invalid cached crop digest")
            key = f"raw/naip-crops/v1/{digest}.tif"
            if receipt["request"] != request or receipt["key"] != key:
                raise ValueError("Cached crop request differs")
            raw = store.get_bytes(key)
            if _sha(raw) != digest or len(raw) != receipt["size_bytes"]:
                raise ValueError("Cached crop checksum mismatch")
            width, height = validate_tiff(raw)
            if [width, height] != receipt["dimensions"]:
                raise ValueError("Cached crop dimensions differ")
        else:
            raw = fetch(request)
            width, height = validate_tiff(raw)
            digest = _sha(raw)
            key = f"raw/naip-crops/v1/{digest}.tif"
            if not store.exists(key):
                store.put_bytes(key, raw)
            if store.get_bytes(key) != raw:
                raise ValueError("Stored crop checksum mismatch")
            receipt = {
                "request": request,
                "key": key,
                "sha256": digest,
                "size_bytes": len(raw),
                "dimensions": [width, height],
                "retrieved_at": datetime.now(UTC).isoformat(),
            }
            encoded = _canonical(receipt)
            store.put_bytes(pointer, encoded)
            if store.get_bytes(pointer) != encoded:
                raise ValueError("Stored crop receipt mismatch")
        result.append({**row, **receipt, "request_sha256": request_sha, "reused": reused})
    return result


def main() -> None:
    """Plan offline by default; acquire only an explicitly selected small batch."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discovery", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--window-start", type=date.fromisoformat)
    parser.add_argument("--site")
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    output = args.report.resolve()
    if output == args.discovery.resolve() or output.is_relative_to(args.root.resolve()):
        parser.error("Report must be separate from input and object storage")
    raw = args.discovery.read_bytes()
    store = LocalBlobStore(args.root)
    plan = plan_crops(json.loads(raw), store)
    selected = [
        row
        for row in plan
        if (not args.baseline_only or row["baseline"])
        and (args.site is None or row["site_id"] == args.site)
        and (args.window_start is None or row["window_start"] == args.window_start.isoformat())
    ]
    if not selected:
        parser.error("Selection contains no crops")
    crops = acquire(selected, store) if args.apply else []
    report = {
        "schema_version": 1,
        "kind": "naip-review-crops",
        "discovery_sha256": _sha(raw),
        "selection_policy": "earliest-year-first-window-latest-year-later-windows",
        "mode": "acquired" if args.apply else "plan",
        "selected": selected,
        "crops": crops,
        "geometry_approved": False,
        "historical_availability": "unverified",
    }
    write_report(args.report, report)
    print(
        json.dumps(
            {
                "planned_crops": len(selected),
                "acquired_crops": len(crops),
                "reused": sum(row["reused"] for row in crops),
                "bytes": sum(row["size_bytes"] for row in crops),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
