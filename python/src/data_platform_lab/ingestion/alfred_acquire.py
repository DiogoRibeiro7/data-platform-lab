"""Acquire point-in-time FRED observations using the platform's ALFRED store."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from data_platform_connectors.object_storage.local import BlobStore, LocalBlobStore

from data_platform_lab.ingestion.alfred_import import ENDPOINT, validate

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class SnapshotRequest:
    """One historical information date and inclusive observation window."""

    series_id: str
    as_of: date
    start: date
    end: date

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", self.series_id):
            raise ValueError("Invalid series identifier")
        if not self.start <= self.end <= self.as_of <= datetime.now(UTC).date():
            raise ValueError("Expected an ordered historical observation window")

    def query(self) -> dict[str, str]:
        """Match the existing offline envelope contract without credentials."""
        return {
            "series_id": self.series_id,
            "realtime_start": self.as_of.isoformat(),
            "realtime_end": self.as_of.isoformat(),
            "observation_start": self.start.isoformat(),
            "observation_end": self.end.isoformat(),
            "units": "lin",
            "output_type": "1",
            "file_type": "json",
            "limit": "1000",
            "offset": "0",
            "sort_order": "asc",
        }

    @property
    def prefix(self) -> str:
        """Return the prefix shared by vintages with this series and date."""
        return f"raw/alfred/{self.series_id}/{self.as_of.isoformat()}/"


class _NoRedirect(HTTPRedirectHandler):
    """Refuse redirects of credential-bearing requests."""

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def download(query: dict[str, str], api_key: str) -> str:
    """Retrieve bounded UTF-8 response text without logging the secret."""
    if not re.fullmatch(r"[a-z0-9]{32}", api_key):
        raise ValueError("Configure a valid FRED_API_KEY locally")
    request = Request(
        ENDPOINT + "?" + urlencode({**query, "api_key": api_key}),
        headers={"Accept": "application/json"},
    )
    time.sleep(1)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=30) as response:
            raw: bytes = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        raise RuntimeError(f"FRED request failed with HTTP {exc.code}") from None
    except OSError:
        raise RuntimeError("FRED transport failed") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("FRED response exceeds the configured limit")
    try:
        body = raw.decode("utf-8")
    except UnicodeError:
        raise ValueError("FRED response is not UTF-8") from None
    if api_key in body:
        raise ValueError("Refusing to store a credential-bearing response")
    return body


def find_cached(spec: SnapshotRequest, store: BlobStore) -> str | None:
    """Verify immutable objects and reuse only an exact request match."""
    matches: list[str] = []
    for item in store.list_objects(spec.prefix):
        if not item.key.startswith(spec.prefix):
            continue
        raw = store.get_bytes(item.key)
        if validate(raw) != item.key:
            raise ValueError("Stored envelope does not match its object key")
        if json.loads(raw)["query"] == spec.query():
            matches.append(item.key)
    if len(matches) > 1:
        raise ValueError("Multiple matching envelopes; explicit version selection required")
    return matches[0] if matches else None


def acquire(
    spec: SnapshotRequest,
    store: BlobStore,
    *,
    api_key: str = "",
    cache_only: bool = False,
    fetch: Callable[[dict[str, str], str], str] = download,
) -> dict[str, str]:
    """Reuse verified data or fetch and persist a new immutable envelope."""
    cached = find_cached(spec, store)
    if cached is not None:
        return {"status": "reused", "key": cached}
    if cache_only:
        raise FileNotFoundError("No matching verified ALFRED snapshot")
    if not re.fullmatch(r"[a-z0-9]{32}", api_key):
        raise ValueError("Configure a valid FRED_API_KEY locally")
    query = spec.query()
    body = fetch(query, api_key)
    if api_key in body:
        raise ValueError("Refusing to store a credential-bearing response")
    envelope = {
        "endpoint": ENDPOINT,
        "query": query,
        "body": body,
        "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "retrieved_at": datetime.now(UTC).isoformat(),
    }
    raw = json.dumps(envelope, sort_keys=True).encode("utf-8")
    key = validate(raw)
    if not store.exists(key):
        store.put_bytes(key, raw)
    if store.get_bytes(key) != raw:
        raise ValueError("Stored object checksum mismatch")
    return {"status": "published", "key": key}


def main() -> None:
    """Acquire one generic vintage in local storage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cache-only", action="store_true")
    args = parser.parse_args()
    spec = SnapshotRequest(args.series, args.as_of, args.start, args.end)
    result = acquire(
        spec,
        LocalBlobStore(args.root),
        api_key=os.environ.get("FRED_API_KEY", ""),
        cache_only=args.cache_only,
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
