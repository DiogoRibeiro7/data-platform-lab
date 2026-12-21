"""Discover bounded NAIP scene metadata; never request imagery assets."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from itertools import pairwise
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from data_platform_connectors.object_storage.local import BlobStore, LocalBlobStore

BASE = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "naip"
PAGE_LIMIT = 100
MAX_SEARCHES = 32
MAX_BYTES = 2 * 1024 * 1024
BBox = tuple[float, float, float, float]


@dataclass(frozen=True)
class Site:
    """A private local search label and WGS84 locator, not a plant polygon."""

    site_id: str
    latitude: float
    longitude: float

    def bbox(self, half_width: float) -> BBox:
        """Return a bounded angular search envelope in longitude/latitude order."""
        if (
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}", self.site_id)
            or not isfinite(half_width)
            or not 0.0001 <= half_width <= 0.05
            or not isfinite(self.latitude)
            or not isfinite(self.longitude)
            or abs(self.latitude) + half_width > 90
            or abs(self.longitude) + half_width > 180
        ):
            raise ValueError("Invalid site or search envelope")
        return (
            round(self.longitude - half_width, 8),
            round(self.latitude - half_width, 8),
            round(self.longitude + half_width, 8),
            round(self.latitude + half_width, 8),
        )


@dataclass(frozen=True)
class Window:
    """Inclusive acquisition-date bounds, not assumed publication dates."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError("Invalid search window")

    @property
    def interval(self) -> str:
        """Return the inclusive UTC interval used by STAC."""
        return f"{self.start.isoformat()}T00:00:00Z/{self.end.isoformat()}T23:59:59Z"


class _NoRedirect(HTTPRedirectHandler):
    """Keep all metadata requests on the selected catalogue."""

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def download(url: str) -> bytes:
    """Fetch one public metadata page with a bounded body and no redirects."""
    request = Request(url, headers={"Accept": "application/json, application/geo+json"})
    time.sleep(1)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=30) as response:
            raw: bytes = response.read(MAX_BYTES + 1)
    except OSError:
        raise RuntimeError("NAIP metadata request failed") from None
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Empty or oversized NAIP metadata response")
    return raw


def _object(raw: bytes) -> dict[str, Any]:
    """Accept only a bounded JSON object."""
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Empty or oversized NAIP metadata response")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("Expected STAC JSON object")
    return document


def _day(value: Any) -> date:
    """Extract the UTC observation day from an offset-aware STAC timestamp."""
    if not isinstance(value, str):
        raise ValueError("Missing STAC datetime")
    timestamp = datetime.fromisoformat(value)
    if timestamp.utcoffset() is None:
        raise ValueError("STAC datetime requires a timezone")
    return timestamp.astimezone(UTC).date()


def _extent(collection: dict[str, Any]) -> tuple[date, date | None]:
    """Read the currently supported single collection temporal interval."""
    if collection.get("id") != COLLECTION or collection.get("type") != "Collection":
        raise ValueError("Unexpected STAC collection")
    extent = collection.get("extent")
    temporal = extent.get("temporal") if isinstance(extent, dict) else None
    if not isinstance(temporal, dict):
        raise ValueError("Missing collection temporal extent")
    intervals = temporal.get("interval")
    if (
        not isinstance(intervals, list)
        or len(intervals) != 1
        or not isinstance(intervals[0], list)
        or len(intervals[0]) != 2
    ):
        raise ValueError("Unsupported collection temporal extent")
    start = _day(intervals[0][0])
    end = _day(intervals[0][1]) if intervals[0][1] is not None else None
    if end is not None and end < start:
        raise ValueError("Invalid collection temporal extent")
    return start, end


def _extent_status(window: Window, start: date, end: date | None) -> str:
    """Distinguish a catalogue extent limitation from an empty local search."""
    if window.end < start or (end is not None and window.start > end):
        return "outside"
    if window.start < start or (end is not None and window.end > end):
        return "partial"
    return "within"


def _bbox(value: Any) -> BBox:
    """Validate a WGS84 bounding box from JSON or an in-memory receipt."""
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 4
        or any(type(v) not in (int, float) or not isfinite(v) for v in value)
    ):
        raise ValueError("Invalid item bbox")
    west, south, east, north = (float(v) for v in value)
    if not (-180 <= west <= east <= 180 and -90 <= south <= north <= 90):
        raise ValueError("Invalid item bbox")
    return west, south, east, north


def parse_page(
    raw: bytes, window: Window, requested_bbox: BBox
) -> tuple[list[dict[str, Any]], str]:
    """Validate one search page; a truncated result is never treated as complete."""
    document = _object(raw)
    features = document.get("features")
    links = document.get("links")
    if (
        document.get("type") != "FeatureCollection"
        or not isinstance(features, list)
        or len(features) > PAGE_LIMIT
        or not isinstance(links, list)
        or any(not isinstance(link, dict) for link in links)
    ):
        raise ValueError("Invalid STAC search response")
    truncated = len(features) == PAGE_LIMIT or any(link.get("rel") == "next" for link in links)
    context = document.get("context", {})
    if not isinstance(context, dict):
        raise ValueError("Invalid STAC search context")
    for matched in (document.get("numberMatched"), context.get("matched")):
        if matched is not None:
            if type(matched) is not int or matched < len(features):
                raise ValueError("Invalid STAC matched count")
            truncated = truncated or matched > len(features)

    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in features:
        if not isinstance(item, dict):
            raise ValueError("Invalid STAC item")
        item_id = item.get("id")
        properties = item.get("properties")
        assets = item.get("assets")
        if (
            item.get("type") != "Feature"
            or item.get("collection") != COLLECTION
            or not isinstance(item_id, str)
            or not item_id
            or item_id in seen
            or not isinstance(properties, dict)
            or not isinstance(assets, dict)
        ):
            raise ValueError("Unexpected or duplicate STAC item")
        observed = _day(properties.get("datetime"))
        west, south, east, north = _bbox(item.get("bbox"))
        x0, y0, x1, y1 = requested_bbox
        if not window.start <= observed <= window.end:
            raise ValueError("Item lies outside requested date interval")
        if east < x0 or west > x1 or north < y0 or south > y1:
            raise ValueError("Item bbox does not intersect requested envelope")
        seen.add(item_id)
        result.append(
            {
                "item_id": item_id,
                "acquired_at": properties["datetime"],
                "bbox": [west, south, east, north],
                "gsd_m": properties.get("gsd"),
                "projection": properties.get("proj:code", properties.get("proj:epsg")),
                "asset_names": sorted(assets),
                "historical_availability": "unverified",
            }
        )
    result.sort(key=lambda item: (item["acquired_at"], item["item_id"]))
    return result, "truncated" if truncated else "page_complete"


def _save(store: BlobStore, raw: bytes, url: str) -> dict[str, Any]:
    """Keep exact response bytes in the existing content-addressed local store."""
    digest = hashlib.sha256(raw).hexdigest()
    key = f"raw/naip-stac/v1/{digest}.json"
    reused = store.exists(key)
    if not reused:
        store.put_bytes(key, raw)
    if store.get_bytes(key) != raw:
        raise ValueError("STAC object checksum mismatch")
    return {
        "source_url": url,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "sha256": digest,
        "size_bytes": len(raw),
        "key": key,
        "reused": reused,
    }


def discover(
    sites: list[Site],
    windows: list[Window],
    store: BlobStore,
    *,
    half_width: float = 0.02,
    fetch: Callable[[str], bytes] = download,
) -> dict[str, Any]:
    """Perform a bounded metadata-only batch; site labels never leave the machine."""
    if (
        not sites
        or not windows
        or len(sites) * len(windows) > MAX_SEARCHES
        or len({site.site_id for site in sites}) != len(sites)
        or len(set(windows)) != len(windows)
    ):
        raise ValueError("Invalid or oversized metadata search plan")
    envelopes = [(site, site.bbox(half_width)) for site in sites]
    ordered_windows = sorted(windows, key=lambda window: window.start)
    if any(a.end >= b.start for a, b in pairwise(ordered_windows)):
        raise ValueError("Search windows must not overlap")

    collection_url = f"{BASE}/collections/{COLLECTION}"
    raw = fetch(collection_url)
    collection = _object(raw)
    start, end = _extent(collection)
    collection_receipt = _save(store, raw, collection_url)
    searches: list[dict[str, Any]] = []
    for site, bbox in envelopes:
        for window in ordered_windows:
            query = {
                "collections": COLLECTION,
                "bbox": ",".join(format(value, ".8f") for value in bbox),
                "datetime": window.interval,
                "limit": str(PAGE_LIMIT),
            }
            url = f"{BASE}/search?{urlencode(query)}"
            raw = fetch(url)
            items, page_status = parse_page(raw, window, bbox)
            searches.append(
                {
                    "site_id": site.site_id,
                    "window_start": window.start.isoformat(),
                    "window_end": window.end.isoformat(),
                    "search_bbox": bbox,
                    "catalogue_extent_status": _extent_status(window, start, end),
                    "page_status": page_status,
                    "returned_items": len(items),
                    "items": items,
                    "response": _save(store, raw, url),
                }
            )
    return {
        "schema_version": 1,
        "kind": "naip-metadata-discovery",
        "collection": COLLECTION,
        "declared_license": collection.get("license"),
        "catalogue_extent": [start.isoformat(), end.isoformat() if end else None],
        "collection_response": collection_receipt,
        "searches": searches,
        "image_downloads": 0,
        "geometry_approved": False,
    }


def load_sites(path: Path) -> list[Site]:
    """Read private local labels and coordinates; ignore unrelated CSV columns."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [
            Site(row["site_id"], float(row["latitude"]), float(row["longitude"]))
            for row in csv.DictReader(stream)
        ]


def write_report(path: Path, report: dict[str, Any]) -> None:
    """Publish the complete local metadata receipt atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> None:
    """Run explicitly bounded anonymous searches; never sign or open assets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sites", type=Path, required=True)
    parser.add_argument(
        "--window", nargs=2, action="append", type=date.fromisoformat, required=True
    )
    parser.add_argument("--half-width-deg", type=float, default=0.02)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.resolve() == args.sites.resolve():
        parser.error("Report must not overwrite the site inventory")
    if args.report.resolve().is_relative_to(args.root.resolve()):
        parser.error("Report must be outside object storage")
    windows = [Window(start, end) for start, end in args.window]
    sites = load_sites(args.sites)
    report = discover(sites, windows, LocalBlobStore(args.root), half_width=args.half_width_deg)
    write_report(args.report, report)
    print(
        json.dumps(
            {
                "searches": len(report["searches"]),
                "returned_items": sum(row["returned_items"] for row in report["searches"]),
                "truncated_searches": sum(
                    row["page_status"] == "truncated" for row in report["searches"]
                ),
                "image_downloads": 0,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
