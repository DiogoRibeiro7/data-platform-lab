"""Test deterministic collection pins using synthetic imported vintages."""

import json
from pathlib import Path
from typing import Any

import pytest
from data_platform_connectors.object_storage.local import LocalBlobStore
from test_alfred_acquire import KEY, request, response

from data_platform_lab.ingestion.alfred_acquire import acquire
from data_platform_lab.ingestion.alfred_manifest import pin_import


def _receipt(store: LocalBlobStore) -> dict[str, Any]:
    result = acquire(request(), store, api_key=KEY, fetch=response)
    return {"snapshots": 1, "objects": [result["key"]]}


def test_pin_and_replay(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    receipt = _receipt(store)
    first = pin_import(receipt, store, "test-vintages")
    assert first["snapshots"] == 1
    assert first["reused"] is False
    document = json.loads(store.get_bytes(first["manifest_key"]))
    assert document["visibility"] == "private"
    assert document["redistribution_review"] == "pending"
    assert document["objects"][0]["key"] == receipt["objects"][0]
    second = pin_import(receipt, store, "test-vintages")
    assert second["reused"] is True
    assert second["manifest_sha256"] == first["manifest_sha256"]
    assert len(store.list_objects()) == 2


def test_reject_duplicate_and_corrupt_objects(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    receipt = _receipt(store)
    key = receipt["objects"][0]
    with pytest.raises(ValueError, match="Duplicate"):
        pin_import({"snapshots": 2, "objects": [key, key]}, store, "test-vintages")
    store.put_bytes(key, b"{}")
    with pytest.raises(ValueError):
        pin_import(receipt, store, "test-vintages")
    assert not store.list_objects("manifests/")


def test_reject_wrong_inventory(tmp_path: Path) -> None:
    store = LocalBlobStore(tmp_path)
    receipt = _receipt(store)
    receipt["snapshots"] = 2
    with pytest.raises(ValueError, match="inventory"):
        pin_import(receipt, store, "test-vintages")
