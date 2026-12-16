"""Prepare the pinned UCL TCWall observation file in the existing verified raw cache."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from math import isfinite
from pathlib import Path
from typing import BinaryIO
from urllib.request import Request, urlopen

from data_platform_access.cache import Cache, EntryKind, Fetcher

SOURCE_ID = "ucl-tcwall-heat-transfer"
SOURCE_URL = "https://discovery.ucl.ac.uk/id/eprint/1527422/1/DataTCWall.csv"
REGISTRY_COMMIT = "6f4143c138907f7dfaa6bcd68c574b8978cd2841"
REGISTRY_PATH = f"external/{SOURCE_ID}/metadata.yaml"
SHA256 = "a67d15d293d6b3f9bea229fe83e8d379ae6c9503516a8411149d9cdfb6e0538c"
SIZE_BYTES = 37_139
ROW_COUNT = 864
FIRST = datetime(2012, 4, 20, 16, 45)
INTERVAL = timedelta(minutes=5)
HEADERS = (
    ["", "Q_in", "Q_out", "T_int", "T_ext"],
    ["", "W/m2", "W/m2", "Deg C", "Deg C"],
    ["", "Avg", "Avg", "Avg", "Avg"],
)


def validate_csv(payload: bytes) -> None:
    """Check the original schema, finite values and exact observation grid."""
    if len(payload) != SIZE_BYTES:
        raise ValueError("TCWall byte length differs from the trusted pin")
    with io.StringIO(payload.decode("utf-8"), newline="") as stream:
        reader = csv.reader(stream, strict=True)
        for header in HEADERS:
            if next(reader, None) != header:
                raise ValueError("Unexpected TCWall header, units or aggregation labels")
        count = 0
        for index, row in enumerate(reader):
            expected = FIRST + INTERVAL * index
            if len(row) != 5 or row[0] != expected.isoformat(sep=" "):
                raise ValueError("Unexpected TCWall timestamp or row width")
            if not all(isfinite(float(item)) for item in row[1:]):
                raise ValueError("Non-finite TCWall observation")
            count += 1
        if count != ROW_COUNT:
            raise ValueError("Unexpected TCWall observation count")


def acquire() -> bytes:
    """Read at most the pinned size plus one byte from the authoritative source."""
    request = Request(SOURCE_URL, headers={"User-Agent": "data-platform-lab"})
    with urlopen(request, timeout=30) as response:
        payload: bytes = response.read(SIZE_BYTES + 1)
    return payload


def prepare(cache: Cache, *, source: Path | None = None, fetch: bool = False) -> dict[str, object]:
    """Verify or seed the shared cache; access the network only on an explicit miss.

    This is an external reference, not a canonical public dataset. The SDK's
    canonical read policy permits one selected retrieval on a miss; the
    registry and mirror transports are intentionally not selected here.
    """
    if source is not None and fetch:
        raise ValueError("Choose one acquisition source")

    @contextmanager
    def open_input() -> Iterator[tuple[int, BinaryIO]]:
        if source is not None:
            with source.open("rb") as stream:
                payload = stream.read(SIZE_BYTES + 1)
        else:
            payload = acquire()
        validate_csv(payload)
        # The SDK independently verifies the pinned SHA-256 and exact length
        # before atomically publishing the entry in its usual raw-cache layout.
        with io.BytesIO(payload) as data:
            yield len(payload), data

    fetcher = None
    if source is not None or fetch:
        location = "operator-supplied TCWall file" if source is not None else SOURCE_URL
        fetcher = Fetcher(location=location, open=open_input)
    entry = cache.resolve(
        EntryKind.RAW,
        SHA256,
        SIZE_BYTES,
        policy="canonical" if fetcher is not None else "offline",
        fetcher=fetcher,
    )
    validate_csv(entry.path.read_bytes())
    return {
        "source_id": SOURCE_ID,
        "source_url": SOURCE_URL,
        "registry_commit": REGISTRY_COMMIT,
        "registry_path": REGISTRY_PATH,
        "sha256": SHA256,
        "size_bytes": SIZE_BYTES,
        "observations": ROW_COUNT,
        "cache_key": EntryKind.RAW.key(SHA256),
        "path": str(entry.path),
        "transport": "cache" if entry.from_cache else ("local-file" if source else "upstream"),
        "redistribution": "unresolved",
    }


def main() -> None:
    """Run cache verification by default; acquisition requires an explicit option."""
    parser = argparse.ArgumentParser(description=__doc__)
    acquisition = parser.add_mutually_exclusive_group()
    acquisition.add_argument("--source", type=Path, help="Import an existing authorised CSV")
    acquisition.add_argument("--fetch", action="store_true", help="Acquire upstream on a miss")
    args = parser.parse_args()
    receipt = prepare(Cache.from_env(), source=args.source, fetch=args.fetch)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
