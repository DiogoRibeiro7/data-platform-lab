"""Tests for pinned economic snapshot handoffs."""

import json
from pathlib import Path

import pytest

from data_platform_lab.serving.economic_dashboard import digest, publish, retrieve
from data_platform_lab.storage.local import LocalBlobStore


def test_publish_replay_and_retrieve(tmp_path: Path) -> None:
    root = tmp_path / "input"
    root.mkdir()
    files = {
        "worldbank/PRT/test.csv": b"year,value\n2023,1\n",
        "worldbank/PRT/test.csv.meta.json": b"{}",
    }
    for name, payload in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    manifest = json.dumps(
        {
            "schemaVersion": 1,
            "sourceRepository": "DiogoRibeiro7/portugal-econ-dashboard",
            "sourceCommit": "a" * 40,
            "seriesCount": 1,
            "files": [
                {"path": name, "sha256": digest(payload), "size": len(payload)}
                for name, payload in files.items()
            ],
        }
    ).encode()
    (root / "manifest.json").write_bytes(manifest)
    pin = digest(manifest)
    store = LocalBlobStore(tmp_path / "archive")
    publish(store, root, pin)
    publish(store, root, pin)
    output = tmp_path / "output"
    retrieve(store, output, pin)
    for name, payload in files.items():
        assert (output / name).read_bytes() == payload
    with pytest.raises(ValueError, match="Manifest hash mismatch"):
        publish(store, root, "0" * 64)
    (root / next(iter(files))).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Object integrity mismatch"):
        publish(store, root, pin)
