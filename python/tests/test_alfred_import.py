"""Synthetic tests for offline vintage ingestion."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from data_platform_connectors.object_storage.local import LocalBlobStore

from data_platform_lab.ingestion.alfred_import import ENDPOINT, ingest, validate


def envelope() -> dict[str, Any]:
    query = {
        "series_id": "TEST",
        "realtime_start": "2020-04-01",
        "realtime_end": "2020-04-01",
        "observation_start": "2020-01-01",
        "observation_end": "2020-03-01",
        "units": "lin",
        "output_type": "1",
        "file_type": "json",
        "limit": "1000",
        "offset": "0",
        "sort_order": "asc",
    }
    body = json.dumps(
        {
            **{
                k: query[k]
                for k in (
                    "realtime_start",
                    "realtime_end",
                    "observation_start",
                    "observation_end",
                    "units",
                    "output_type",
                    "file_type",
                    "offset",
                )
            },
            "count": 0,
            "observations": [],
        }
    )
    return {
        "endpoint": ENDPOINT,
        "query": query,
        "body": body,
        "sha256": hashlib.sha256(body.encode()).hexdigest(),
        "retrieved_at": "2020-04-02T00:00:00+00:00",
    }


def test_import_and_replay(tmp_path: Path) -> None:
    source = tmp_path / "source"
    path = source / "TEST" / "2020-04-01.json"
    path.parent.mkdir(parents=True)
    raw = json.dumps(envelope()).encode()
    path.write_bytes(raw)
    store = LocalBlobStore(tmp_path / "store")
    first = ingest(source, store, 1)
    assert first["published"] == 1
    assert store.get_bytes(first["objects"][0]) == raw
    assert ingest(source, store, 1)["reused"] == 1
    with pytest.raises(ValueError, match="count"):
        ingest(source, store, 2)


def test_reject_corruption_and_unexpected_query() -> None:
    data = envelope()
    data["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="checksum"):
        validate(json.dumps(data).encode())
    data = envelope()
    data["query"]["api_key"] = "synthetic"
    with pytest.raises(ValueError, match="query"):
        validate(json.dumps(data).encode())
