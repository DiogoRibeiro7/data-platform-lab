"""The lab's re-exports of data-platform-connectors v0.1.0 keep their behaviour (ADR 0004).

The lab modules listed under data-platform-connectors in ``docs/architecture/deprecations.md`` now
re-export ``data_platform_connectors``. These tests show that:

* every module connectors copied is, at runtime, the connectors module itself, so classes,
  exceptions and module globals agree whichever path a caller imports, and an attribute patched
  through the lab path reaches the connectors code;
* every public name each of those modules exposed before the change is still exposed;
* the lab keeps its own TiDB default database, which the connectors package does not have;
* object keys, S3 locations, the serialised S3 selection that job files embed and hash, the
  storage-role report and the TiDB settings report are the bytes the pre-shim code produced.

The frozen names and bytes below were derived from the pre-shim code at ``333d61c`` (``main``
before this change) by running the helpers in this file against it, not written by hand. Public
names are the names without a leading underscore that a module has when imported alone in a fresh
interpreter, less the names its source binds by importing from the standard library.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from functools import partial
from types import ModuleType
from typing import Any, cast

import pytest

# This module checks the deprecated lab paths themselves, so it imports them on purpose.
pytestmark = pytest.mark.filterwarnings(
    "ignore::data_platform_lab._deprecation.LabAliasDeprecationWarning"
)

# Lab module -> the connectors module that is now its code.
ALIASED = {
    "storage.local": "object_storage.local",
    "storage.s3": "object_storage.s3",
    "storage.config": "object_storage.selection",
    "config.object_storage": "object_storage.roles",
    "config.cloudflare": "object_storage.r2",
    "broker.kafka": "streaming.kafka",
    "metadata.postgres": "relational.postgresql.run_metadata",
    "config.tidb": "relational.tidb.settings",
    "config.neon": "relational.postgresql.neon",
    "config.mongodb": "document.mongodb.settings",
    "config.motherduck": "analytical.motherduck.settings",
    "config.gcp": "google.settings",
    "vector": "vector",
}


def _lab(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lab.{name}")


def _connectors(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_connectors.{name}")


# ---------------------------------------------------------------------------
# The helper that produced the frozen report from the pre-shim code
# ---------------------------------------------------------------------------

NORMALIZE_INPUTS = (
    "a/b.txt",
    "a\\b.txt",
    "./a//b",
    "a/./b",
    " a/b ",
    "research/curated/x.parquet",
    "Região/Évora.csv",
    "../x",
    "/abs",
    "",
    "a/../b",
    "C:/x",
)
SELECTIONS: tuple[dict[str, str], ...] = (
    {"bucket": "example-bucket"},
    {
        "bucket": "example-bucket",
        "endpoint_url": "https://0123456789abcdef0123456789abcdef.r2.cloudflarestorage.com",
        "region": "auto",
        "key_prefix": "research/curated",
    },
    {"bucket": "example-bucket", "endpoint_url": "https://s3.example.com", "region": "eu-west-1"},
    {"bucket": "example-bucket", "key_prefix": "research/curated/"},
    {"bucket": " "},
)


def _outcome(call: Callable[[], object]) -> object:
    try:
        return call()
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def connectors_report(
    local: ModuleType, s3: ModuleType, selection: ModuleType, roles: ModuleType, tidb: ModuleType
) -> bytes:
    """Object keys, S3 locations, serialised selections, role and TiDB reports, as JSON."""
    store = s3.S3BlobStore(cast(Any, object()), " example-bucket ", key_prefix="research\\curated/")
    reader_user, reader_password = tidb.CREDENTIALS[tidb.TidbRole.READER]
    environ = {
        tidb.HOST: "localhost",
        reader_user: "example_reader",
        reader_password: "example-password",
    }
    report = {
        "normalize_key": [
            _outcome(partial(local.normalize_key, value)) for value in NORMALIZE_INPUTS
        ],
        "remote_keys": [store._remote_key(key) for key in ("a.txt", "x/y.parquet")],
        "locations": [store._location(), store._location("a.txt")],
        "selections": [
            _outcome(lambda fields=fields: selection.S3Storage(**fields).to_dict())
            for fields in SELECTIONS
        ],
        "roles": roles.describe_roles(),
        "tidb_reader": _outcome(
            lambda: tidb.resolve_tidb(tidb.TidbRole.READER, environ=environ).describe()
        ),
        "tidb_default_database": tidb.DEFAULT_DATABASE,
    }
    return json.dumps(report, indent=2, ensure_ascii=False, default=repr).encode("utf-8")


# ---------------------------------------------------------------------------
# Frozen from the pre-shim code at 333d61c
# ---------------------------------------------------------------------------

BASE_PUBLIC_NAMES: dict[str, tuple[str, ...]] = {
    "data_platform_lab.broker.kafka": (
        "BrokerMessage",
        "DependencyError",
        "Factory",
        "KafkaEventBroker",
        "OperationTimeoutError",
        "ServiceConnectionError",
    ),
    "data_platform_lab.config.cloudflare": (
        "PROVIDER",
        "REGION",
        "account_of",
        "endpoint_for",
        "masked_endpoint",
        "valid_access_key_id",
        "valid_account_id",
        "valid_bucket",
        "valid_endpoint",
        "valid_secret_access_key",
    ),
    "data_platform_lab.config.gcp": (
        "ALLOW_BILLING",
        "ALL_NAMES",
        "AUTH_MODE",
        "AUTH_MODES",
        "BIGLAKE_CATALOG",
        "BIGQUERY_DATASET",
        "BIGQUERY_LOCATION",
        "BIGQUERY_MAX_BYTES_BILLED",
        "BIGQUERY_MODE",
        "BIGQUERY_MODES",
        "BIGQUERY_NAMES",
        "BigQuerySettings",
        "ConfigurationError",
        "DEFAULT_DATABASE",
        "DEFAULT_MAX_BYTES_BILLED",
        "FEDERATION_NAMES",
        "FIRESTORE_DATABASE",
        "FIRESTORE_LOCATION",
        "FIRESTORE_NAMES",
        "FederationSettings",
        "FirestoreSettings",
        "GCS_BUCKET",
        "GCS_LOCATION",
        "GcpProject",
        "INACTIVE_NAMES",
        "InactiveServices",
        "MAX_BYTES_CEILING",
        "PROJECT",
        "PROJECT_NAMES",
        "PROJECT_NUMBER",
        "PROVIDER_FILE",
        "PUBSUB_TOPIC",
        "ResolvedSettings",
        "SERVICE_ACCOUNT",
        "WORKLOAD_IDENTITY_PROVIDER",
        "credential_like_names",
        "load_settings",
        "present_names",
        "resolve_bigquery",
        "resolve_federation",
        "resolve_firestore",
        "resolve_inactive",
        "resolve_project",
    ),
    "data_platform_lab.config.mongodb": (
        "ATLAS_CLIENT_ID",
        "ATLAS_CLIENT_SECRET",
        "ATLAS_NAMES",
        "ATLAS_PROJECT_ID",
        "AtlasApiSettings",
        "CLUSTER",
        "CONNECT_TIMEOUT",
        "ConfigurationError",
        "DATABASE",
        "Deployment",
        "HOST",
        "LEGACY_DATABASE",
        "LEGACY_URI",
        "MAX_POOL",
        "MongoSettings",
        "NAMES",
        "PASSWORD",
        "PROVIDER_FILE",
        "PROVIDER_ID",
        "SOCKET_TIMEOUT",
        "Secret",
        "TEMPLATE_REFERENCES",
        "URI",
        "USERNAME",
        "is_loopback",
        "load_settings",
        "resolve_atlas_api",
        "resolve_mongodb",
    ),
    "data_platform_lab.config.motherduck": (
        "ConfigurationError",
        "DATABASE",
        "MotherDuckSettings",
        "NAMES",
        "ORGANIZATION",
        "PROVIDER_FILE",
        "PROVIDER_ID",
        "ResolvedSettings",
        "SCHEMA",
        "Secret",
        "TEMPLATE_REFERENCES",
        "TOKEN",
        "TokenExpiry",
        "URI",
        "load_settings",
        "resolve_motherduck",
        "resolve_target",
    ),
    "data_platform_lab.config.neon": (
        "ConfigurationError",
        "NeonEnvironmentError",
        "neon_connection_urls",
        "read_dotenv",
    ),
    "data_platform_lab.config.object_storage": (
        "ACCOUNT_ID",
        "ARGUMENT",
        "CURATED_PREFIX",
        "ConfigurationError",
        "CredentialPair",
        "DERIVED",
        "LEGACY_ACCESS_KEY_ID",
        "LEGACY_SECRET_ACCESS_KEY",
        "LEGACY_SESSION_TOKEN",
        "ObjectStoreSettings",
        "PROCESS",
        "PROVIDER_FILES",
        "ROLES",
        "RoleSpec",
        "S3BlobStore",
        "S3Storage",
        "Secret",
        "StorageConfigurationError",
        "StorageRole",
        "cloudflare",
        "describe_roles",
        "load_settings",
        "resolve_object_store",
    ),
    "data_platform_lab.config.tidb": (
        "CA_PATH",
        "CREDENTIALS",
        "ConfigurationError",
        "DATABASE",
        "DEFAULT_DATABASE",
        "DEFAULT_PORT",
        "HOST",
        "LOCATION_NAMES",
        "PORT",
        "PROVIDER_FILE",
        "PROVIDER_ID",
        "Secret",
        "TidbRole",
        "TidbSettings",
        "VERIFY_CERT",
        "VERIFY_IDENTITY",
        "cloud_region",
        "is_loopback",
        "load_settings",
        "mask_user",
        "resolve_tidb",
        "user_prefix",
    ),
    "data_platform_lab.metadata.postgres": (
        "Connection",
        "Cursor",
        "DatabaseConnectionError",
        "DependencyError",
        "PostgresRunStore",
        "QueryExecutionError",
        "RunMetadata",
        "TransactionError",
    ),
    "data_platform_lab.storage.config": (
        "S3BlobStore",
        "S3Storage",
        "StorageConfigurationError",
        "add_s3_arguments",
        "normalize_key",
        "s3_from_arguments",
    ),
    "data_platform_lab.storage.local": (
        "BlobStore",
        "LocalBlobStore",
        "StorageKeyError",
        "StoredObject",
        "normalize_key",
    ),
    "data_platform_lab.storage.s3": (
        "DependencyError",
        "MAX_ATTEMPTS",
        "S3BlobStore",
        "S3Client",
        "StorageError",
        "StoredObject",
        "normalize_key",
    ),
    "data_platform_lab.vector": (
        "Distance",
        "MAX_DIMENSIONS",
        "Vector",
        "check_dimensions",
        "cosine_distance",
        "distance",
        "l2_distance",
        "nearest",
        "synthetic_vectors",
        "validate",
    ),
}

CONNECTORS_REPORT = (
    "{\n"
    '  "normalize_key": [\n'
    '    "a/b.txt",\n'
    '    "a/b.txt",\n'
    '    "a/b",\n'
    '    "a/b",\n'
    '    "a/b",\n'
    '    "research/curated/x.parquet",\n'
    '    "Região/Évora.csv",\n'
    '    "StorageKeyError: key must not contain traversal components",\n'
    '    "StorageKeyError: key must be relative",\n'
    '    "StorageKeyError: key must not be empty",\n'
    '    "StorageKeyError: key must not contain traversal components",\n'
    '    "C:/x"\n'
    "  ],\n"
    '  "remote_keys": [\n'
    '    "research/curated/a.txt",\n'
    '    "research/curated/x/y.parquet"\n'
    "  ],\n"
    '  "locations": [\n'
    '    "s3://example-bucket/research/curated",\n'
    '    "s3://example-bucket/research/curated/a.txt"\n'
    "  ],\n"
    '  "selections": [\n'
    "    {\n"
    '      "backend": "s3",\n'
    '      "bucket": "example-bucket",\n'
    '      "key_prefix": ""\n'
    "    },\n"
    "    {\n"
    '      "backend": "s3",\n'
    '      "bucket": "example-bucket",\n'
    '      "key_prefix": "research/curated",\n'
    '      "endpoint_url": "https://0123456789abcdef0123456789abcdef.r2.cloudflarestorage.com",\n'
    '      "region": "auto"\n'
    "    },\n"
    "    {\n"
    '      "backend": "s3",\n'
    '      "bucket": "example-bucket",\n'
    '      "key_prefix": "",\n'
    '      "endpoint_url": "https://s3.example.com",\n'
    '      "region": "eu-west-1"\n'
    "    },\n"
    '    "StorageConfigurationError: Invalid S3 bucket, endpoint, region or key prefix.",\n'
    '    "StorageConfigurationError: Invalid S3 bucket, endpoint, region or key prefix."\n'
    "  ],\n"
    '  "roles": [\n'
    "    {\n"
    '      "role": "raw-mirror-read",\n'
    '      "purpose": "Read pinned raw objects from the registry\'s private R2 mirror.",\n'
    '      "writes": false,\n'
    '      "key_prefix": "",\n'
    '      "required": [\n'
    '        "DPL_MIRROR_BUCKET",\n'
    '        "DPL_MIRROR_ENDPOINT",\n'
    '        "DPL_MIRROR_ACCESS_KEY_ID",\n'
    '        "DPL_MIRROR_SECRET_ACCESS_KEY"\n'
    "      ],\n"
    '      "endpoint_alternative": "R2_ACCOUNT_ID",\n'
    '      "credential_order": [\n'
    "        [\n"
    '          "DPL_MIRROR_ACCESS_KEY_ID",\n'
    '          "DPL_MIRROR_SECRET_ACCESS_KEY"\n'
    "        ]\n"
    "      ],\n"
    '      "legacy_locations": [],\n'
    '      "cloudflare_token": "Object Read only, scoped to the bucket"\n'
    "    },\n"
    "    {\n"
    '      "role": "curated-read",\n'
    '      "purpose": "Resolve published Silver/Gold Parquet from the curated research archive.",\n'
    '      "writes": false,\n'
    '      "key_prefix": "research/curated",\n'
    '      "required": [\n'
    '        "DPL_CURATED_BUCKET",\n'
    '        "DPL_CURATED_ENDPOINT",\n'
    '        "DPL_CURATED_READ_ACCESS_KEY_ID",\n'
    '        "DPL_CURATED_READ_SECRET_ACCESS_KEY"\n'
    "      ],\n"
    '      "endpoint_alternative": "R2_ACCOUNT_ID",\n'
    '      "credential_order": [\n'
    "        [\n"
    '          "DPL_CURATED_READ_ACCESS_KEY_ID",\n'
    '          "DPL_CURATED_READ_SECRET_ACCESS_KEY"\n'
    "        ],\n"
    "        [\n"
    '          "DPL_CURATED_ACCESS_KEY_ID",\n'
    '          "DPL_CURATED_SECRET_ACCESS_KEY"\n'
    "        ]\n"
    "      ],\n"
    '      "legacy_locations": [\n'
    '        "DPL_S3_BUCKET",\n'
    '        "DPL_S3_ENDPOINT_URL"\n'
    "      ],\n"
    '      "cloudflare_token": "Object Read only, scoped to the bucket"\n'
    "    },\n"
    "    {\n"
    '      "role": "curated-publish",\n'
    '      "purpose": "Publish accepted Silver/Gold Parquet and catalogues to the curated'
    ' archive.",\n'
    '      "writes": true,\n'
    '      "key_prefix": "research/curated",\n'
    '      "required": [\n'
    '        "DPL_CURATED_BUCKET",\n'
    '        "DPL_CURATED_ENDPOINT",\n'
    '        "DPL_CURATED_ACCESS_KEY_ID",\n'
    '        "DPL_CURATED_SECRET_ACCESS_KEY"\n'
    "      ],\n"
    '      "endpoint_alternative": "R2_ACCOUNT_ID",\n'
    '      "credential_order": [\n'
    "        [\n"
    '          "DPL_CURATED_ACCESS_KEY_ID",\n'
    '          "DPL_CURATED_SECRET_ACCESS_KEY"\n'
    "        ]\n"
    "      ],\n"
    '      "legacy_locations": [\n'
    '        "DPL_S3_BUCKET",\n'
    '        "DPL_S3_ENDPOINT_URL"\n'
    "      ],\n"
    '      "cloudflare_token": "Object Read & Write, scoped to the bucket"\n'
    "    }\n"
    "  ],\n"
    '  "tidb_reader": {\n'
    '    "provider": "tidb-starter",\n'
    '    "role": "reader",\n'
    '    "host": "loopback",\n'
    '    "region": null,\n'
    '    "port": 4000,\n'
    '    "database": "data_platform_lab",\n'
    '    "user": "***",\n'
    '    "tls": {\n'
    '      "enabled": true,\n'
    '      "verify_cert": true,\n'
    '      "verify_identity": true,\n'
    '      "ca": "system trust store"\n'
    "    },\n"
    '    "sources": {\n'
    '      "TIDB_HOST": "process environment",\n'
    '      "TIDB_READER_USER": "process environment"\n'
    "    }\n"
    "  },\n"
    '  "tidb_default_database": "data_platform_lab"\n'
    "}"
).encode()


# ---------------------------------------------------------------------------
# Same objects through either path
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("lab_name", "connectors_name"), sorted(ALIASED.items()))
def test_copied_module_is_the_connectors_module(lab_name: str, connectors_name: str) -> None:
    module = _connectors(connectors_name)
    assert _lab(lab_name) is module
    parent, _, child = f"data_platform_lab.{lab_name}".rpartition(".")
    assert getattr(importlib.import_module(parent), child) is module


def test_the_storage_contract_is_still_core_s() -> None:
    local = _lab("storage.local")
    store = importlib.import_module("data_platform_core.storage.store")
    for name in ("BlobStore", "StoredObject", "StorageKeyError"):
        assert getattr(local, name) is getattr(store, name), name


@pytest.mark.parametrize("lab_name", ["storage.s3", "broker.kafka", "metadata.postgres"])
def test_patching_through_the_lab_path_reaches_the_connectors_code(
    lab_name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    replacement = object()
    monkeypatch.setattr(_lab(lab_name), "import_module", replacement)
    assert _connectors(ALIASED[lab_name]).import_module is replacement


def test_the_lab_keeps_its_own_tidb_default_database() -> None:
    assert _lab("config.tidb").DEFAULT_DATABASE == "data_platform_lab"
    assert _connectors("relational.tidb.settings").DEFAULT_DATABASE == "data_platform_lab"


# ---------------------------------------------------------------------------
# Every public name from before the change is still exposed
# ---------------------------------------------------------------------------


def test_public_names_cover_every_re_exported_module() -> None:
    assert set(BASE_PUBLIC_NAMES) == {f"data_platform_lab.{name}" for name in ALIASED}


@pytest.mark.parametrize("module_name", sorted(BASE_PUBLIC_NAMES))
def test_every_public_name_from_before_the_change_is_still_exposed(module_name: str) -> None:
    module = importlib.import_module(module_name)
    missing = sorted(set(BASE_PUBLIC_NAMES[module_name]) - set(dir(module)))
    assert missing == []


# ---------------------------------------------------------------------------
# Same bytes as the pre-shim code
# ---------------------------------------------------------------------------


def test_keys_selections_and_reports_match_the_pre_shim_code() -> None:
    report = connectors_report(
        _lab("storage.local"),
        _lab("storage.s3"),
        _lab("storage.config"),
        _lab("config.object_storage"),
        _lab("config.tidb"),
    )
    assert report == CONNECTORS_REPORT
