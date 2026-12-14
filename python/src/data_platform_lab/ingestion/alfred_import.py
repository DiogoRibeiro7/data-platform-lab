"""Import credential-free historical FRED response envelopes into local storage."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from data_platform_connectors.object_storage.local import BlobStore, LocalBlobStore

ENDPOINT = "https://api.stlouisfed.org/fred/series/observations"
QUERY_KEYS = frozenset(
    {
        "series_id",
        "realtime_start",
        "realtime_end",
        "observation_start",
        "observation_end",
        "units",
        "output_type",
        "file_type",
        "limit",
        "offset",
        "sort_order",
    }
)


def validate(raw: bytes) -> str:
    """Check the envelope and return its immutable content-addressed key."""
    envelope = json.loads(raw)
    if (
        not isinstance(envelope, dict)
        or set(envelope) != {"endpoint", "query", "body", "sha256", "retrieved_at"}
        or envelope["endpoint"] != ENDPOINT
    ):
        raise ValueError("Invalid source envelope")
    query = envelope["query"]
    if not isinstance(query, dict) or set(query) != QUERY_KEYS:
        raise ValueError("Unexpected query parameters")
    if not all(isinstance(v, str) for v in query.values()):
        raise ValueError("Invalid query values")
    series = query["series_id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", series):
        raise ValueError("Invalid series identifier")
    vintage = date.fromisoformat(query["realtime_start"])
    if query["realtime_end"] != vintage.isoformat():
        raise ValueError("Expected one historical vintage")
    if datetime.fromisoformat(envelope["retrieved_at"]).utcoffset() != timedelta(0):
        raise ValueError("Expected UTC retrieval timestamp")
    body = envelope["body"]
    if not isinstance(body, str):
        raise ValueError("Expected original response text")
    if hashlib.sha256(body.encode("utf-8")).hexdigest() != envelope["sha256"]:
        raise ValueError("Response checksum mismatch")
    payload = json.loads(body)
    if not isinstance(payload, dict) or set(payload) - {
        "realtime_start",
        "realtime_end",
        "observation_start",
        "observation_end",
        "units",
        "output_type",
        "file_type",
        "order_by",
        "sort_order",
        "count",
        "offset",
        "limit",
        "observations",
    }:
        raise ValueError("Unexpected response fields")
    for field in (
        "realtime_start",
        "realtime_end",
        "observation_start",
        "observation_end",
        "units",
        "output_type",
        "file_type",
        "offset",
    ):
        if str(payload.get(field)) != query[field]:
            raise ValueError("Response does not match request")
    rows = payload.get("observations")
    if not isinstance(rows, list) or len(rows) != payload.get("count"):
        raise ValueError("Incomplete response")
    seen: set[date] = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "date",
            "realtime_start",
            "realtime_end",
            "value",
        }:
            raise ValueError("Unexpected observation fields")
        month = date.fromisoformat(row["date"])
        if (
            month in seen
            or not date.fromisoformat(query["observation_start"])
            <= month
            <= date.fromisoformat(query["observation_end"])
            or row["realtime_start"] != vintage.isoformat()
            or row["realtime_end"] != vintage.isoformat()
        ):
            raise ValueError("Invalid observation dates")
        if not isinstance(row["value"], str) or not re.fullmatch(
            r"\.|[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", row["value"]
        ):
            raise ValueError("Invalid observation value")
        seen.add(month)
    digest = hashlib.sha256(raw).hexdigest()
    return f"raw/alfred/{series}/{vintage.isoformat()}/{digest}.json"


def ingest(source: Path, store: BlobStore, expected: int) -> dict[str, Any]:
    """Preflight every envelope, then load exact bytes and verify readback."""
    files = sorted(source.glob("*/*.json"))
    if expected <= 0 or len(files) != expected:
        raise ValueError("Unexpected snapshot count")
    entries: dict[str, bytes] = {}
    for path in files:
        raw = path.read_bytes()
        key = validate(raw)
        if key in entries:
            raise ValueError("Duplicate source envelope")
        entries[key] = raw
    reused = 0
    for key, raw in entries.items():
        if store.exists(key):
            reused += 1
        else:
            store.put_bytes(key, raw)
        if store.get_bytes(key) != raw:
            raise ValueError("Stored object checksum mismatch")
    return {
        "snapshots": len(entries),
        "reused": reused,
        "published": len(entries) - reused,
        "objects": sorted(entries),
    }


def main() -> None:
    """Run an offline local import; never fetch or publish to a cloud."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected", type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(ingest(args.source, LocalBlobStore(args.root), args.expected)))


if __name__ == "__main__":
    main()
