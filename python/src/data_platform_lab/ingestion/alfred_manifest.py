"""Pin a private collection of verified ALFRED raw objects to an immutable manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from data_platform_connectors.object_storage.local import BlobStore, LocalBlobStore

from data_platform_lab.ingestion.alfred_import import validate


def _canonical(document: dict[str, Any]) -> bytes:
    """Serialize a manifest deterministically, independently of receipt order."""
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")


def pin_import(
    receipt: dict[str, Any], store: BlobStore, dataset_id: str
) -> dict[str, Any]:
    """Verify an import receipt and pin its exact objects without copying data."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", dataset_id):
        raise ValueError("Invalid dataset identifier")
    keys = receipt.get("objects")
    count = receipt.get("snapshots")
    if (
        not isinstance(keys, list)
        or type(count) is not int
        or count <= 0
        or len(keys) != count
    ):
        raise ValueError("Invalid receipt inventory")
    records: list[dict[str, Any]] = []
    requests: set[bytes] = set()
    seen: set[str] = set()
    for key in keys:
        if not isinstance(key, str) or not re.fullmatch(
            r"raw/alfred/[A-Za-z0-9_-]+/\d{4}-\d{2}-\d{2}/[0-9a-f]{64}\.json", key
        ):
            raise ValueError("Invalid raw object key")
        if key in seen:
            raise ValueError("Duplicate object key")
        seen.add(key)
        raw = store.get_bytes(key)
        if validate(raw) != key:
            raise ValueError("Raw object does not match its immutable identity")
        envelope = json.loads(raw)
        query = envelope["query"]
        request = _canonical(query)
        if request in requests:
            raise ValueError("Multiple envelopes for one historical request")
        requests.add(request)
        records.append(
            {
                "key": key,
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "response_sha256": envelope["sha256"],
                "retrieved_at": envelope["retrieved_at"],
                "endpoint": envelope["endpoint"],
                "query": query,
            }
        )
    document = {
        "schema_version": 1,
        "kind": "alfred-raw-snapshot-collection",
        "dataset_id": dataset_id,
        "visibility": "private",
        "redistribution_review": "pending",
        "snapshot_count": len(records),
        "objects": sorted(records, key=lambda record: record["key"]),
    }
    manifest = _canonical(document)
    digest = hashlib.sha256(manifest).hexdigest()
    key = f"manifests/alfred/v1/{digest}.json"
    reused = store.exists(key)
    if not reused:
        store.put_bytes(key, manifest)
    if store.get_bytes(key) != manifest:
        raise ValueError("Stored manifest checksum mismatch")
    return {
        "dataset_id": dataset_id,
        "snapshots": len(records),
        "manifest_sha256": digest,
        "manifest_key": key,
        "reused": reused,
    }


def main() -> None:
    """Create a local-only collection pin from a successful import receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text(encoding="utf-8-sig"))
    if not isinstance(receipt, dict):
        parser.error("Expected a JSON import receipt")
    print(json.dumps(pin_import(receipt, LocalBlobStore(args.root), args.dataset_id)))


if __name__ == "__main__":
    main()
