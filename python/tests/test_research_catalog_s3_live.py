"""Live archive and cache proof against only the disposable local Garage fixture."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from data_platform_lakehouse.archive.catalogue import (
    ARTIFACT_PREFIX,
    CATALOG_PREFIX,
    DataCatalog,
    canonical,
    publish_catalogue,
    sha256,
)
from data_platform_pipelines.archive.adapters import from_ons
from data_platform_pipelines.ons_pay.curation import curate_ons_pay
from test_ons_pay_curation import _ingested_fixture
from test_ons_pay_s3_live import garage as garage

from data_platform_lab.storage import S3BlobStore

pytestmark = pytest.mark.skipif(
    os.environ.get("ONS_PAY_LIVE_S3") != "1",
    reason="Requires disposable local Garage and its explicit opt-in.",
)


def test_archive_replay_and_offline_cache_over_real_s3(tmp_path: Path, garage: Any) -> None:
    config, client, keys = garage
    source, receipt = _ingested_fixture(tmp_path)
    root = tmp_path / "curated"
    curated = curate_ons_pay(input_receipt=receipt, store=source, output_root=root)
    pins = json.loads(curated.receipt_path.read_text())["input"]
    manifest, candidates = from_ons(root, pins["registry_commit"], pins["source_sha256"])
    identity = sha256(canonical(manifest))
    keys.extend(
        f"{config.key_prefix}/{ARTIFACT_PREFIX}/{item.metadata['parquet_sha256']}.parquet"
        for item in candidates
    )
    keys.append(f"{config.key_prefix}/{CATALOG_PREFIX}/{identity}.json")
    store = S3BlobStore(client, bucket=config.bucket, key_prefix=config.key_prefix)
    first = publish_catalogue(store, manifest, candidates)
    assert first["files_published"] == 3 and first["catalogue_published"] is True
    with patch.object(client, "put_object", side_effect=AssertionError("archive rewrite")):
        replay = publish_catalogue(store, manifest, candidates)
    assert replay["files_reused"] == 3 and replay["catalogue_published"] is False
    catalog = DataCatalog(tmp_path / "cache", store=store)
    (entry,) = catalog.search("unweighted")
    resolved = catalog.load(entry.pin())
    assert sha256(resolved.path.read_bytes()) == entry.parquet_sha256
    with patch.object(client, "get_object", side_effect=AssertionError("unexpected GET")):
        assert catalog.load(entry.pin()).path == resolved.path
        assert DataCatalog(catalog.cache_root).load(entry.pin()).path == resolved.path
