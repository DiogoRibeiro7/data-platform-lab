"""Exercise historical acquisition without live requests or credentials."""

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest
from data_platform_connectors.object_storage.local import LocalBlobStore

from data_platform_lab.ingestion.alfred_acquire import SnapshotRequest, acquire
from data_platform_lab.ingestion.alfred_import import ENDPOINT, validate

KEY = "a" * 32


def request() -> SnapshotRequest:
    """Construct a synthetic historical request."""
    return SnapshotRequest("TEST", date(2020, 4, 1), date(2019, 1, 1), date(2020, 3, 1))


def response(query: dict[str, str], api_key: str) -> str:
    """Return a synthetic API response for exactly the requested vintage."""
    assert api_key == KEY
    return json.dumps(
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
            "count": 1,
            "observations": [
                {
                    "date": "2020-03-01",
                    "realtime_start": query["realtime_start"],
                    "realtime_end": query["realtime_end"],
                    "value": "123",
                }
            ],
        }
    )


def test_reuse_imported_envelope(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    spec = request()
    body = response(spec.query(), KEY)
    raw = json.dumps(
        {
            "endpoint": ENDPOINT,
            "query": spec.query(),
            "body": body,
            "sha256": hashlib.sha256(body.encode()).hexdigest(),
            "retrieved_at": "2020-04-02T00:00:00+00:00",
        }
    ).encode()
    key = validate(raw)
    store.put_bytes(key, raw)
    assert acquire(spec, store, cache_only=True) == {"status": "reused", "key": key}
    assert acquire(spec, store) == {"status": "reused", "key": key}


def test_new_acquisition_and_replay(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    spec = request()
    with pytest.raises(FileNotFoundError):
        acquire(spec, store, cache_only=True)
    with pytest.raises(ValueError, match="FRED_API_KEY"):
        acquire(spec, store)
    result = acquire(spec, store, api_key=KEY, fetch=response)
    assert result["status"] == "published"
    raw = store.get_bytes(result["key"])
    assert validate(raw) == result["key"]
    assert KEY.encode() not in raw
    assert acquire(spec, store, cache_only=True)["key"] == result["key"]
    assert len(store.list_objects()) == 1


def test_reject_credential_response(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)

    def contaminated(query: dict[str, str], api_key: str) -> str:
        return api_key

    with pytest.raises(ValueError, match="credential"):
        acquire(request(), store, api_key=KEY, fetch=contaminated)
    assert not store.list_objects()


def test_reject_corrupt_cache(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    spec = request()
    result = acquire(spec, store, api_key=KEY, fetch=response)
    store.put_bytes(result["key"], b"{}")
    with pytest.raises(ValueError):
        acquire(spec, store, cache_only=True)


def test_invalid_observation_window() -> None:
    with pytest.raises(ValueError, match="historical"):
        SnapshotRequest("TEST", date(2020, 4, 1), date(2020, 1, 1), date(2020, 5, 1))
