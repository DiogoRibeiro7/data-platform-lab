"""The lab's re-exports of data-platform-core keep their behaviour (ADR 0004).

The lab modules listed in ``docs/architecture/deprecations.md`` now re-export
``data_platform_core``. These tests show that:

* every module core copied is, at runtime, the core module itself, and the two package shims and
  the two sliced modules hand out the core objects, so ``isinstance``, ``except`` and enum
  identity agree whichever path a caller imports;
* every public name each of those modules exposed before the change is still exposed;
* the writers of manifests, dotenv keys and storage keys, the provider and run reports, and the
  table digests, document ids and validators produce the bytes the pre-shim code produced.

The frozen names and bytes below were derived from the pre-shim code by running the helpers in
this file against it, not written by hand: at ``d8ad4d5`` (``main`` before the v0.1.0 change),
and at ``48d94c8`` (``main`` before the v0.2.0 change) for ``tables``, ``config.extensions``
and ``documents.contracts``, which core took in v0.2.0. Public
names are the names without a leading underscore that a module has when imported alone in a fresh
interpreter, less the names its source binds by importing from the standard library (such as
``dataclass`` or ``Path``), which are implementation details.
"""

from __future__ import annotations

import importlib
import json
import logging
import os
from collections.abc import Callable
from datetime import UTC, date, datetime, tzinfo
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pytest

# This module checks the deprecated lab paths themselves, so it imports them on purpose.
pytestmark = pytest.mark.filterwarnings(
    "ignore::data_platform_lab._deprecation.LabAliasDeprecationWarning"
)

# Lab modules whose code core copied: the lab path is the core module itself.
ALIASED = (
    "arguments",
    "errors",
    "manifest",
    "config.dotenv",
    "config.environment",
    "config.errors",
    "config.secrets",
    "config.hosts",
    "config.pipeline",
    "validation.rules",
    "validation.runner",
    "observability.tracker",
    "observability.textfile",
    "metadata.store",
    "broker.store",
    "tables",
    "config.extensions",
    "documents.contracts",
)
# Lab packages that re-export a core package and keep their own lab submodules.
PACKAGES = ("validation", "observability")
# Lab modules that keep part of their code: lab module, core module, the names core took.
SLICES = (
    (
        "config.providers",
        "config.providers",
        (
            "GB",
            "GIB",
            "INFO_RATIO",
            "RESTRICT_RATIO",
            "STOP_RATIO",
            "Capability",
            "Evidence",
            "ProviderStatus",
            "Action",
            "Quota",
            "Provider",
            "UnsupportedCapabilityError",
            "Basis",
            "Measurement",
            "Assessment",
            "gate",
        ),
    ),
    ("storage.local", "storage.store", ("BlobStore", "StorageKeyError", "StoredObject")),
)
# Module loggers now carry the core module's name.
LOGGERS = (
    "manifest",
    "config.pipeline",
    "validation.rules",
    "validation.runner",
    "observability.tracker",
)


def _lab(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lab.{name}")


def _core(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_core.{name}")


# ---------------------------------------------------------------------------
# Deterministic inputs, shared with the script that froze the expected output
# ---------------------------------------------------------------------------


class _FrozenDatetime(datetime):
    """A clock that always reads 2026-12-06T12:34:56.789012Z."""

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> datetime:
        return cls(2026, 12, 6, 12, 34, 56, 789012, tzinfo=UTC)


def write_reference_manifest(manifest: ModuleType, directory: Path) -> Path:
    """Write one manifest with every optional field, on the frozen clock."""
    with patch.object(manifest, "datetime", _FrozenDatetime):
        run_id = manifest.generate_run_id()
        path: Path = manifest.write_manifest(
            "core_compatibility",
            run_id,
            source=["data/raw/orders.csv", "data/raw/customers.csv"],
            output="data/silver/orders.parquet",
            row_count=1234,
            schema_hint=["order_id:int", "amount:float", "note:str"],
            warnings=["2 rows rejected: amount < 0"],
            extras={
                "lineage": {"upstream": ["orders", "customers"], "ratio": 0.25},
                "note": "café ☃",
            },
            manifest_dir=directory,
        )
    return path


DOTENV_INPUTS = {
    "lf.env": (
        b"# Example provider settings\n"
        b"export EXAMPLE_BUCKET=raw-bucket\n"
        b"EXAMPLE_ENDPOINT='https://example.invalid'  # trailing comment\n"
        b"\n"
        b"EXAMPLE_REGION=auto\n"
    ),
    "crlf-bom.env": (
        b"\xef\xbb\xbf# Example provider settings\r\n"
        b'EXAMPLE_NAME="quoted \\" value"\r\n'
        b"EXAMPLE_REGION=eu\r\n"
    ),
}
DOTENV_UPDATES = {
    "EXAMPLE_REGION": "new value with spaces",
    "EXAMPLE_TOKEN": 'it\'s "quoted" \\ here',
    "EXAMPLE_PLAIN": "abc-123_./:@+",
}


def write_reference_dotenv(dotenv: ModuleType, directory: Path) -> dict[str, bytes]:
    """Apply the same key updates to each input file and return the bytes written."""
    written: dict[str, bytes] = {}
    for name, payload in DOTENV_INPUTS.items():
        path = directory / name
        path.write_bytes(payload)
        dotenv.set_dotenv_values(path, dict(DOTENV_UPDATES))
        written[name] = path.read_bytes()
    return written


STORAGE_OBJECTS = (
    ("raw\\2026\\orders.csv", b"id,amount\n1,2.5\n"),
    (" curated/orders.parquet ", b"PAR1"),
    ("raw/2026/customers.csv", b""),
)


def store_reference_objects(local: ModuleType, directory: Path) -> list[str]:
    """Store objects under unnormalised keys; return what the store reports, in order."""
    store = local.LocalBlobStore(directory / "store")
    written = [store.put_bytes(key, payload) for key, payload in STORAGE_OBJECTS]
    for item, (_, payload) in zip(written, STORAGE_OBJECTS, strict=True):
        assert store.get_bytes(item.key) == payload
    return [repr(item) for item in [*written, *store.list_objects(), *store.list_objects("raw")]]


def provider_report(providers: ModuleType) -> bytes:
    """Describe a fictional provider, assess three quotas and gate every publication kind."""
    pricing = "https://example.invalid/pricing"
    quotas = (
        providers.Quota("storage", 10 * providers.GB, "bytes", "month", "account", pricing, "GB"),
        providers.Quota("requests", 1_000_000, "requests", "month", "account", pricing),
        providers.Quota("egress", 2 * providers.GIB, "bytes", "day", "bucket", pricing),
    )
    provider = providers.Provider(
        provider_id="example-object-store",
        supplier="Example",
        service="Object storage",
        plan="Free",
        env_file=".env.example",
        capabilities={
            providers.Capability.OBJECT_STORAGE: providers.Evidence.VERIFIED,
            providers.Capability.ICEBERG_TABLES: providers.Evidence.UNSUPPORTED,
        },
        quotas=quotas,
        spending_guard="Free tier only",
        docs="docs/example.md",
        category="object-storage",
        engine="s3",
        status=providers.ProviderStatus.UNVERIFIED,
        auth="Access key",
        credential_references=("EXAMPLE_KEY_ID", "EXAMPLE_SECRET"),
    )
    measurements = (
        providers.Measurement(
            "example-object-store", "storage", 8.6e9, "bytes", "listing", "2026-12-06T00:00:00Z"
        ),
        providers.Measurement(
            "example-object-store",
            "requests",
            120_000,
            "requests",
            "dashboard",
            basis=providers.Basis.LOWER_BOUND,
        ),
        None,
    )
    assessments = [
        providers.Assessment("example-object-store", quota, measurement)
        for quota, measurement in zip(quotas, measurements, strict=True)
    ]
    report = {
        "provider": provider.describe(),
        "assessments": [item.describe() for item in assessments],
        "gates": {
            f"essential={essential},large={large}": providers.gate(
                assessments, essential=essential, large=large
            ).value
            for essential in (False, True)
            for large in (False, True)
        },
    }
    return json.dumps(report, indent=2).encode("utf-8")


def run_report(tracker: ModuleType) -> bytes:
    """Format one finished run as text and as the JSON dictionary run stores record."""
    meta = tracker.RunMetadata(
        pipeline_name="core_compatibility",
        run_id="20261206_123456",
        status="success",
        started_at="2026-12-06T12:34:56+00:00",
        ended_at="2026-12-06T12:35:02+00:00",
        duration_seconds=5.5,
        rows_read=10,
        rows_written=8,
        rows_rejected=2,
        files_processed=1,
        warnings=["2 rows rejected"],
        extra={"source": "orders.csv"},
    )
    text = tracker.format_run_metadata(meta) + "\n"
    return (text + json.dumps(tracker.metadata_to_dict(meta), indent=2)).encode("utf-8")


TABLE_COLUMNS = (
    ("country_iso3", "VARCHAR"),
    ("year", "SMALLINT"),
    ("rank", "INTEGER"),
    ("population", "BIGINT"),
    ("gdp", "DOUBLE"),
    ("observed", "DATE"),
    ("recorded_at", "TIMESTAMP"),
    ("recession", "BOOLEAN"),
)
TABLE_ROWS = (
    ("PRT", 2020, 1, 10_300_000, 1.5, date(2020, 12, 31), datetime(2021, 1, 15, 9, 30), True),
    ("PRT", 2021, 2, 10_400_000, None, date(2021, 12, 31), None, False),
    ("ESP", 2020, 3, 47_400_000, -0.25, None, datetime(2021, 2, 1), None),
    ("Évora", 2019, 4, 0, 0.1, date(2019, 1, 1), datetime(2019, 6, 30, 23, 59, 59), False),
)
CANONICAL_VALUES = (
    None,
    "Região Norte",
    True,
    False,
    7,
    -3,
    1.5,
    0.1,
    -0.0,
    Decimal("1.50"),
    Decimal("1E+2"),
    date(2020, 1, 2),
    datetime(2020, 1, 2, 3, 4, 5),
    datetime(2020, 1, 2, 3, 4, 5, tzinfo=UTC),
    b"\x00\xff",
)


def _error(call: Callable[[], object]) -> str:
    try:
        call()
    except Exception as error:
        return f"{type(error).__name__}: {error}"
    return "no error"


def table_report(tables: ModuleType, contracts: ModuleType) -> bytes:
    """Digests, document ids, the validator, documents and errors, as one JSON report."""
    source = tables.SourceTable(
        dataset_id="example.country_year",
        name="country_year",
        columns=TABLE_COLUMNS,
        keys=("country_iso3", "year"),
        catalog_sha256="a" * 64,
        parquet_sha256="b" * 64,
        rows=TABLE_ROWS,
    )
    source.check_keys()
    contract = contracts.DocumentContract.from_source(source)
    documents = [contract.to_document(row) for row in source.rows]
    report = {
        "values": [tables.canonical_value(value) for value in CANONICAL_VALUES],
        "table_sha256": tables.canonical_sha256(source.column_names, source.rows),
        "reversed_sha256": tables.canonical_sha256(source.column_names, source.rows[::-1]),
        "empty_sha256": tables.canonical_sha256(("a", "b"), []),
        "contract_version": contract.version,
        "names": list(contract.names),
        "json_schema": contract.json_schema(),
        "document_ids": [contract.document_id(row) for row in source.rows],
        "documents": documents,
        "rows": [contract.to_row(document) for document in documents],
        "errors": [
            _error(lambda: tables.canonical_value(float("nan"))),
            _error(lambda: tables.canonical_value(object())),
            _error(lambda: contract.to_row({**documents[0], "_id": '["ESP",2020]'})),
            _error(lambda: contract.to_document(("PRT", "2020", 1, 1, 1.0, None, None, None))),
            _error(
                lambda: contracts.DocumentContract.from_source(
                    tables.SourceTable(
                        dataset_id="example.x",
                        name="x",
                        columns=(("_id", "VARCHAR"),),
                        keys=("_id",),
                        catalog_sha256="a" * 64,
                        parquet_sha256="b" * 64,
                        rows=(),
                    )
                )
            ),
        ],
    }
    return json.dumps(report, indent=2, ensure_ascii=False, default=repr).encode("utf-8")


# ---------------------------------------------------------------------------
# Frozen from the pre-shim code at d8ad4d5 (48d94c8 for the v0.2.0 modules)
# ---------------------------------------------------------------------------

BASE_PUBLIC_NAMES: dict[str, tuple[str, ...]] = {
    "data_platform_lab.arguments": ("ArgumentError", "SafeParser"),
    "data_platform_lab.broker.store": ("BrokerMessage", "EventBroker"),
    "data_platform_lab.config.dotenv": (
        "ConfigurationError",
        "MAX_FILE_BYTES",
        "is_valid_key",
        "parse_dotenv",
        "read_dotenv",
        "set_dotenv_values",
    ),
    "data_platform_lab.config.environment": (
        "ConfigurationError",
        "ENV_DIRECTORY_VARIABLE",
        "LOCAL_FILE",
        "PROCESS",
        "ROOT_MARKER",
        "ResolvedSettings",
        "SHARED_FILE",
        "default_root",
        "environment_files",
        "find_environment_root",
        "is_valid_key",
        "load_settings",
        "present_names",
        "read_dotenv",
    ),
    "data_platform_lab.config.errors": ("ConfigurationError",),
    "data_platform_lab.config.extensions": ("ExtensionPoint", "Loader", "RegistryError"),
    "data_platform_lab.config.hosts": ("is_loopback",),
    "data_platform_lab.config.pipeline": (
        "ConfigError",
        "load_config",
        "logger",
        "merge_config",
        "validate_config",
    ),
    "data_platform_lab.config.providers": (
        "Action",
        "Assessment",
        "Basis",
        "Capability",
        "Evidence",
        "GB",
        "GIB",
        "INFO_RATIO",
        "Measurement",
        "PROVIDERS",
        "Provider",
        "ProviderStatus",
        "Quota",
        "RESTRICT_RATIO",
        "STOP_RATIO",
        "UnsupportedCapabilityError",
        "assess",
        "gate",
        "provider",
        "providers_for",
    ),
    "data_platform_lab.config.secrets": ("REDACTED", "Secret", "redact"),
    "data_platform_lab.documents.contracts": (
        "CONTRACT_VERSION",
        "DocumentContract",
        "PublicationError",
        "Row",
        "SourceTable",
    ),
    "data_platform_lab.errors": ("Rejected",),
    "data_platform_lab.manifest": (
        "DataValidationError",
        "FileReadError",
        "FileWriteError",
        "MANIFEST_REQUIRED_KEYS",
        "ParsingError",
        "generate_run_id",
        "logger",
        "read_manifest",
        "validate_manifest",
        "write_manifest",
    ),
    "data_platform_lab.metadata.store": ("RunMetadata", "RunStore"),
    "data_platform_lab.observability": (
        "RunMetadata",
        "RunTracker",
        "Timer",
        "format_run_metadata",
        "generate_run_id",
        "metadata_to_dict",
        "tracker",
    ),
    "data_platform_lab.observability.textfile": (
        "TextfileExportError",
        "write_prometheus_textfile",
    ),
    "data_platform_lab.observability.tracker": (
        "RunMetadata",
        "RunTracker",
        "Timer",
        "format_run_metadata",
        "generate_run_id",
        "logger",
        "metadata_to_dict",
    ),
    "data_platform_lab.storage.local": (
        "BlobStore",
        "LocalBlobStore",
        "StorageKeyError",
        "StoredObject",
        "normalize_key",
    ),
    "data_platform_lab.tables": (
        "PublicationError",
        "Row",
        "SourceTable",
        "canonical_sha256",
        "canonical_value",
    ),
    "data_platform_lab.validation": (
        "CheckResult",
        "Severity",
        "ValidationReport",
        "check_allowed_values",
        "check_date_format",
        "check_no_nulls",
        "check_numeric_range",
        "check_required_columns",
        "check_unique",
        "format_report",
        "rules",
        "run_validation",
        "runner",
    ),
    "data_platform_lab.validation.rules": (
        "CheckResult",
        "Severity",
        "check_allowed_values",
        "check_date_format",
        "check_no_nulls",
        "check_numeric_range",
        "check_required_columns",
        "check_unique",
        "logger",
    ),
    "data_platform_lab.validation.runner": (
        "CheckResult",
        "Severity",
        "ValidationReport",
        "format_report",
        "logger",
        "run_validation",
    ),
}
MANIFEST_BYTES = (
    b"{\n"
    b'  "pipeline_name": "core_compatibility",\n'
    b'  "run_id": "20261206_123456",\n'
    b'  "created_at": "2026-12-06T12:34:56.789012+00:00",\n'
    b'  "source": [\n'
    b'    "data/raw/orders.csv",\n'
    b'    "data/raw/customers.csv"\n'
    b"  ],\n"
    b'  "output": "data/silver/orders.parquet",\n'
    b'  "row_count": 1234,\n'
    b'  "status": "success",\n'
    b'  "schema_hint": [\n'
    b'    "order_id:int",\n'
    b'    "amount:float",\n'
    b'    "note:str"\n'
    b"  ],\n"
    b'  "warnings": [\n'
    b'    "2 rows rejected: amount < 0"\n'
    b"  ],\n"
    b'  "lineage": {\n'
    b'    "upstream": [\n'
    b'      "orders",\n'
    b'      "customers"\n'
    b"    ],\n"
    b'    "ratio": 0.25\n'
    b"  },\n"
    b'  "note": "caf\\u00e9 \\u2603"\n'
    b"}"
)
DOTENV_BYTES: dict[str, bytes] = {
    "lf.env": (
        b"# Example provider settings\n"
        b"export EXAMPLE_BUCKET=raw-bucket\n"
        b"EXAMPLE_ENDPOINT='https://example.invalid'  # trailing comment\n"
        b"\n"
        b"EXAMPLE_REGION='new value with spaces'\n"
        b'EXAMPLE_TOKEN="it\'s \\"quoted\\" \\\\ here"\n'
        b"EXAMPLE_PLAIN=abc-123_./:@+\n"
    ),
    "crlf-bom.env": (
        b"\xef\xbb\xbf# Example provider settings\r\n"
        b'EXAMPLE_NAME="quoted \\" value"\r\n'
        b"EXAMPLE_REGION='new value with spaces'\r\n"
        b'EXAMPLE_TOKEN="it\'s \\"quoted\\" \\\\ here"\r\n'
        b"EXAMPLE_PLAIN=abc-123_./:@+\r\n"
    ),
}
STORED_OBJECTS: list[str] = [
    "StoredObject(key='raw/2026/orders.csv', size_bytes=16)",
    "StoredObject(key='curated/orders.parquet', size_bytes=4)",
    "StoredObject(key='raw/2026/customers.csv', size_bytes=0)",
    "StoredObject(key='curated/orders.parquet', size_bytes=4)",
    "StoredObject(key='raw/2026/customers.csv', size_bytes=0)",
    "StoredObject(key='raw/2026/orders.csv', size_bytes=16)",
    "StoredObject(key='raw/2026/customers.csv', size_bytes=0)",
    "StoredObject(key='raw/2026/orders.csv', size_bytes=16)",
]
PROVIDER_REPORT = (
    b"{\n"
    b'  "provider": {\n'
    b'    "provider": "example-object-store",\n'
    b'    "supplier": "Example",\n'
    b'    "service": "Object storage",\n'
    b'    "plan": "Free",\n'
    b'    "env_file": ".env.example",\n'
    b'    "capabilities": {\n'
    b'      "object-storage": "verified",\n'
    b'      "relational-sql": "unknown",\n'
    b'      "transactions": "unknown",\n'
    b'      "distributed-transactions": "unknown",\n'
    b'      "columnar-analytics": "unknown",\n'
    b'      "json-documents": "unknown",\n'
    b'      "vector-storage": "unknown",\n'
    b'      "vector-similarity": "unknown",\n'
    b'      "vector-index": "unknown",\n'
    b'      "full-text-search": "unknown",\n'
    b'      "document-store": "unknown",\n'
    b'      "change-streams": "unknown",\n'
    b'      "hybrid-execution": "unknown",\n'
    b'      "iceberg-tables": "unsupported",\n'
    b'      "ducklake-tables": "unknown",\n'
    b'      "event-broker": "unknown"\n'
    b"    },\n"
    b'    "quotas": [\n'
    b"      {\n"
    b'        "metric": "storage",\n'
    b'        "limit": 10000000000,\n'
    b'        "unit": "bytes",\n'
    b'        "period": "month",\n'
    b'        "scope": "account",\n'
    b'        "source": "https://example.invalid/pricing",\n'
    b'        "note": "GB"\n'
    b"      },\n"
    b"      {\n"
    b'        "metric": "requests",\n'
    b'        "limit": 1000000,\n'
    b'        "unit": "requests",\n'
    b'        "period": "month",\n'
    b'        "scope": "account",\n'
    b'        "source": "https://example.invalid/pricing"\n'
    b"      },\n"
    b"      {\n"
    b'        "metric": "egress",\n'
    b'        "limit": 2147483648,\n'
    b'        "unit": "bytes",\n'
    b'        "period": "day",\n'
    b'        "scope": "bucket",\n'
    b'        "source": "https://example.invalid/pricing"\n'
    b"      }\n"
    b"    ],\n"
    b'    "spending_guard": "Free tier only",\n'
    b'    "docs": "docs/example.md",\n'
    b'    "category": "object-storage",\n'
    b'    "engine": "s3",\n'
    b'    "status": "unverified",\n'
    b'    "auth": "Access key",\n'
    b'    "credential_references": [\n'
    b'      "EXAMPLE_KEY_ID",\n'
    b'      "EXAMPLE_SECRET"\n'
    b"    ]\n"
    b"  },\n"
    b'  "assessments": [\n'
    b"    {\n"
    b'      "provider": "example-object-store",\n'
    b'      "metric": "storage",\n'
    b'      "limit": 10000000000,\n'
    b'      "unit": "bytes",\n'
    b'      "period": "month",\n'
    b'      "used": 8600000000.0,\n'
    b'      "basis": "measured",\n'
    b'      "ratio": 0.86,\n'
    b'      "action": "restrict-large",\n'
    b'      "confirms_capacity": false,\n'
    b'      "method": "listing",\n'
    b'      "measured_at": "2026-12-06T00:00:00Z",\n'
    b'      "source": "https://example.invalid/pricing"\n'
    b"    },\n"
    b"    {\n"
    b'      "provider": "example-object-store",\n'
    b'      "metric": "requests",\n'
    b'      "limit": 1000000,\n'
    b'      "unit": "requests",\n'
    b'      "period": "month",\n'
    b'      "used": 120000,\n'
    b'      "basis": "lower-bound",\n'
    b'      "ratio": 0.12,\n'
    b'      "action": "ok",\n'
    b'      "confirms_capacity": false,\n'
    b'      "method": "dashboard",\n'
    b'      "measured_at": null,\n'
    b'      "source": "https://example.invalid/pricing"\n'
    b"    },\n"
    b"    {\n"
    b'      "provider": "example-object-store",\n'
    b'      "metric": "egress",\n'
    b'      "limit": 2147483648,\n'
    b'      "unit": "bytes",\n'
    b'      "period": "day",\n'
    b'      "used": null,\n'
    b'      "basis": null,\n'
    b'      "ratio": null,\n'
    b'      "action": "unknown",\n'
    b'      "confirms_capacity": false,\n'
    b'      "method": null,\n'
    b'      "measured_at": null,\n'
    b'      "source": "https://example.invalid/pricing"\n'
    b"    }\n"
    b"  ],\n"
    b'  "gates": {\n'
    b'    "essential=False,large=False": "ok",\n'
    b'    "essential=False,large=True": "restrict-large",\n'
    b'    "essential=True,large=False": "ok",\n'
    b'    "essential=True,large=True": "restrict-large"\n'
    b"  }\n"
    b"}"
)
RUN_REPORT = (
    b"=== Run: core_compatibility (20261206_123456) ===\n"
    b"Status: success\n"
    b"Started: 2026-12-06T12:34:56+00:00\n"
    b"Ended:   2026-12-06T12:35:02+00:00\n"
    b"Duration: 5.50s\n"
    b"\n"
    b"Rows read:     10\n"
    b"Rows written:  8\n"
    b"Rows rejected: 2\n"
    b"Files processed: 1\n"
    b"Files rejected:  0\n"
    b"\n"
    b"Warnings (1):\n"
    b"  - 2 rows rejected\n"
    b"\n"
    b"Extra:\n"
    b"  source: orders.csv\n"
    b"{\n"
    b'  "pipeline_name": "core_compatibility",\n'
    b'  "run_id": "20261206_123456",\n'
    b'  "status": "success",\n'
    b'  "started_at": "2026-12-06T12:34:56+00:00",\n'
    b'  "ended_at": "2026-12-06T12:35:02+00:00",\n'
    b'  "duration_seconds": 5.5,\n'
    b'  "rows_read": 10,\n'
    b'  "rows_written": 8,\n'
    b'  "rows_rejected": 2,\n'
    b'  "files_processed": 1,\n'
    b'  "files_rejected": 0,\n'
    b'  "warnings": [\n'
    b'    "2 rows rejected"\n'
    b"  ],\n"
    b'  "errors": [],\n'
    b'  "extra": {\n'
    b'    "source": "orders.csv"\n'
    b"  }\n"
    b"}"
)

TABLE_REPORT = (
    "{\n"
    '  "values": [\n'
    "    null,\n"
    '    "Região Norte",\n'
    "    1,\n"
    "    0,\n"
    "    7,\n"
    "    -3,\n"
    '    "1.5",\n'
    '    "0.1",\n'
    '    "-0.0",\n'
    '    "1.5",\n'
    '    "1E+2",\n'
    '    "2020-01-02",\n'
    '    "2020-01-02T03:04:05",\n'
    '    "2020-01-02T03:04:05+00:00",\n'
    '    "00ff"\n'
    "  ],\n"
    '  "table_sha256": "731087a77d15dd3b6eaf1896417f1e42850d57274523dbc9baae2c72ab6941d8",\n'
    '  "reversed_sha256": "731087a77d15dd3b6eaf1896417f1e42850d57274523dbc9baae2c72ab6941d8",\n'
    '  "empty_sha256": "3e0529f999136e8e7bdef5bbb813a664e06d0b8a3efc5691d67205616b2c8dd0",\n'
    '  "contract_version": 1,\n'
    '  "names": [\n'
    '    "country_iso3",\n'
    '    "year",\n'
    '    "rank",\n'
    '    "population",\n'
    '    "gdp",\n'
    '    "observed",\n'
    '    "recorded_at",\n'
    '    "recession"\n'
    "  ],\n"
    '  "json_schema": {\n'
    '    "bsonType": "object",\n'
    '    "title": "example.country_year contract v1",\n'
    '    "required": [\n'
    '      "_id",\n'
    '      "country_iso3",\n'
    '      "year",\n'
    '      "rank",\n'
    '      "population",\n'
    '      "gdp",\n'
    '      "observed",\n'
    '      "recorded_at",\n'
    '      "recession"\n'
    "    ],\n"
    '    "additionalProperties": false,\n'
    '    "properties": {\n'
    '      "_id": {\n'
    '        "bsonType": "string"\n'
    "      },\n"
    '      "country_iso3": {\n'
    '        "bsonType": "string"\n'
    "      },\n"
    '      "year": {\n'
    '        "bsonType": "int"\n'
    "      },\n"
    '      "rank": {\n'
    '        "bsonType": [\n'
    '          "int",\n'
    '          "long",\n'
    '          "null"\n'
    "        ]\n"
    "      },\n"
    '      "population": {\n'
    '        "bsonType": [\n'
    '          "int",\n'
    '          "long",\n'
    '          "null"\n'
    "        ]\n"
    "      },\n"
    '      "gdp": {\n'
    '        "bsonType": [\n'
    '          "double",\n'
    '          "null"\n'
    "        ]\n"
    "      },\n"
    '      "observed": {\n'
    '        "bsonType": [\n'
    '          "date",\n'
    '          "null"\n'
    "        ]\n"
    "      },\n"
    '      "recorded_at": {\n'
    '        "bsonType": [\n'
    '          "date",\n'
    '          "null"\n'
    "        ]\n"
    "      },\n"
    '      "recession": {\n'
    '        "bsonType": [\n'
    '          "bool",\n'
    '          "null"\n'
    "        ]\n"
    "      }\n"
    "    }\n"
    "  },\n"
    '  "document_ids": [\n'
    '    "[\\"PRT\\",2020]",\n'
    '    "[\\"PRT\\",2021]",\n'
    '    "[\\"ESP\\",2020]",\n'
    '    "[\\"Évora\\",2019]"\n'
    "  ],\n"
    '  "documents": [\n'
    "    {\n"
    '      "_id": "[\\"PRT\\",2020]",\n'
    '      "country_iso3": "PRT",\n'
    '      "year": 2020,\n'
    '      "rank": 1,\n'
    '      "population": 10300000,\n'
    '      "gdp": 1.5,\n'
    '      "observed": "datetime.datetime(2020, 12, 31, 0, 0, tzinfo=datetime.timezone.utc)",\n'
    '      "recorded_at": "datetime.datetime(2021, 1, 15, 9, 30)",\n'
    '      "recession": true\n'
    "    },\n"
    "    {\n"
    '      "_id": "[\\"PRT\\",2021]",\n'
    '      "country_iso3": "PRT",\n'
    '      "year": 2021,\n'
    '      "rank": 2,\n'
    '      "population": 10400000,\n'
    '      "gdp": null,\n'
    '      "observed": "datetime.datetime(2021, 12, 31, 0, 0, tzinfo=datetime.timezone.utc)",\n'
    '      "recorded_at": null,\n'
    '      "recession": false\n'
    "    },\n"
    "    {\n"
    '      "_id": "[\\"ESP\\",2020]",\n'
    '      "country_iso3": "ESP",\n'
    '      "year": 2020,\n'
    '      "rank": 3,\n'
    '      "population": 47400000,\n'
    '      "gdp": -0.25,\n'
    '      "observed": null,\n'
    '      "recorded_at": "datetime.datetime(2021, 2, 1, 0, 0)",\n'
    '      "recession": null\n'
    "    },\n"
    "    {\n"
    '      "_id": "[\\"Évora\\",2019]",\n'
    '      "country_iso3": "Évora",\n'
    '      "year": 2019,\n'
    '      "rank": 4,\n'
    '      "population": 0,\n'
    '      "gdp": 0.1,\n'
    '      "observed": "datetime.datetime(2019, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)",\n'
    '      "recorded_at": "datetime.datetime(2019, 6, 30, 23, 59, 59)",\n'
    '      "recession": false\n'
    "    }\n"
    "  ],\n"
    '  "rows": [\n'
    "    [\n"
    '      "PRT",\n'
    "      2020,\n"
    "      1,\n"
    "      10300000,\n"
    "      1.5,\n"
    '      "datetime.date(2020, 12, 31)",\n'
    '      "datetime.datetime(2021, 1, 15, 9, 30)",\n'
    "      true\n"
    "    ],\n"
    "    [\n"
    '      "PRT",\n'
    "      2021,\n"
    "      2,\n"
    "      10400000,\n"
    "      null,\n"
    '      "datetime.date(2021, 12, 31)",\n'
    "      null,\n"
    "      false\n"
    "    ],\n"
    "    [\n"
    '      "ESP",\n'
    "      2020,\n"
    "      3,\n"
    "      47400000,\n"
    "      -0.25,\n"
    "      null,\n"
    '      "datetime.datetime(2021, 2, 1, 0, 0)",\n'
    "      null\n"
    "    ],\n"
    "    [\n"
    '      "Évora",\n'
    "      2019,\n"
    "      4,\n"
    "      0,\n"
    "      0.1,\n"
    '      "datetime.date(2019, 1, 1)",\n'
    '      "datetime.datetime(2019, 6, 30, 23, 59, 59)",\n'
    "      false\n"
    "    ]\n"
    "  ],\n"
    '  "errors": [\n'
    '    "PublicationError: A non-finite number cannot be published.",\n'
    '    "PublicationError: Unsupported value type object.",\n'
    '    "PublicationError: A document\'s _id does not match its key fields.",\n'
    '    "PublicationError: Field year does not hold a SMALLINT value.",\n'
    '    "PublicationError: Column _id cannot be a document field."\n'
    "  ]\n"
    "}"
).encode()


# ---------------------------------------------------------------------------
# Same objects through either path
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ALIASED)
def test_copied_module_is_the_core_module(name: str) -> None:
    core = _core(name)
    assert _lab(name) is core
    assert importlib.import_module(f"data_platform_lab.{name}") is core
    parent, _, child = f"data_platform_lab.{name}".rpartition(".")
    assert getattr(importlib.import_module(parent), child) is core


@pytest.mark.parametrize("name", PACKAGES)
def test_package_shim_re_exports_the_core_package(name: str) -> None:
    lab, core = _lab(name), _core(name)
    assert lab is not core
    assert lab.__name__ == f"data_platform_lab.{name}"
    assert lab.__all__ == core.__all__
    for exported in core.__all__:
        assert getattr(lab, exported) is getattr(core, exported), exported


def test_package_shims_alias_their_copied_submodules() -> None:
    assert _lab("validation").rules is _core("validation.rules")
    assert _lab("validation").runner is _core("validation.runner")
    assert _lab("observability").tracker is _core("observability.tracker")
    # The last lab-only observability submodule, ons_pay_monitor, moved to pipelines in P6-6.
    monitor = importlib.import_module("data_platform_pipelines.ons_pay.monitoring.monitor")
    assert importlib.import_module("data_platform_lab.observability.ons_pay_monitor") is monitor
    assert _lab("observability").ons_pay_monitor is monitor


@pytest.mark.parametrize(("lab_name", "core_name", "names"), SLICES)
def test_sliced_module_hands_out_the_core_objects(
    lab_name: str, core_name: str, names: tuple[str, ...]
) -> None:
    lab, core = _lab(lab_name), _core(core_name)
    assert lab is not core
    for name in names:
        assert getattr(lab, name) is getattr(core, name), name


def test_provider_enums_classes_and_errors_agree_across_paths() -> None:
    lab, core = _lab("config.providers"), _core("config.providers")
    assert lab.ProviderStatus.OPERATIONAL is core.ProviderStatus.OPERATIONAL
    assert lab.Capability("object-storage") is core.Capability.OBJECT_STORAGE
    assert all(isinstance(item, core.Provider) for item in lab.PROVIDERS.values())
    assert all(item.status in core.ProviderStatus for item in lab.PROVIDERS.values())
    inactive = lab.Provider(
        provider_id="example-inactive",
        supplier="Example",
        service="Broker",
        plan="None",
        env_file=None,
        capabilities={lab.Capability.EVENT_BROKER: lab.Evidence.DOCUMENTED},
        quotas=(),
        spending_guard="Inactive",
        docs="docs/example.md",
        status=lab.ProviderStatus.INACTIVE,
    )
    with pytest.raises(core.UnsupportedCapabilityError):
        inactive.require(core.Capability.EVENT_BROKER)


def test_storage_contract_agrees_across_paths(tmp_path: Path) -> None:
    local, store = _lab("storage.local"), _core("storage.store")
    blob_store = local.LocalBlobStore(tmp_path)
    assert isinstance(blob_store, store.BlobStore)
    assert isinstance(blob_store.put_bytes("a/b.txt", b"x"), store.StoredObject)
    with pytest.raises(store.StorageKeyError):
        local.normalize_key("../escape")


def test_lab_extension_points_are_core_extension_points() -> None:
    extension_point = _core("config.extensions").ExtensionPoint
    registry = importlib.import_module("data_platform_lab.research.registry")
    raw = importlib.import_module("data_platform_lab.research.raw_extensions")
    for point in (
        registry.MODELS,
        registry.MANIFEST_PARSERS,
        registry.COMMANDS,
        raw.CONTRACT_RESOLVERS,
    ):
        assert isinstance(point, extension_point), point
    assert _lab("config.extensions").RegistryError is _core("config.extensions").RegistryError


def test_errors_raised_by_core_are_caught_through_the_lab_path(tmp_path: Path) -> None:
    lab_errors = _lab("config.errors")
    with pytest.raises(lab_errors.ConfigurationError):
        _core("config.dotenv").parse_dotenv("NOT AN ASSIGNMENT")
    lab_manifest = _lab("manifest")
    (tmp_path / "list.json").write_text("[]", encoding="utf-8")
    with pytest.raises(lab_manifest.DataValidationError):
        _core("manifest").read_manifest(tmp_path / "list.json")


def test_patching_through_the_lab_path_reaches_the_core_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_lab("manifest"), "datetime", _FrozenDatetime)
    assert _core("manifest").generate_run_id() == "20261206_123456"


@pytest.mark.parametrize("name", LOGGERS)
def test_module_loggers_are_the_core_loggers(name: str) -> None:
    logger = _lab(name).logger
    assert logger is logging.getLogger(f"data_platform_core.{name}")
    assert logger is _core(name).logger


# ---------------------------------------------------------------------------
# Every public name from before the change is still exposed
# ---------------------------------------------------------------------------


def test_public_names_cover_every_re_exported_module() -> None:
    expected = {f"data_platform_lab.{name}" for name in ALIASED + PACKAGES}
    expected |= {f"data_platform_lab.{lab_name}" for lab_name, _, _ in SLICES}
    assert set(BASE_PUBLIC_NAMES) == expected


@pytest.mark.parametrize("module_name", sorted(BASE_PUBLIC_NAMES))
def test_every_public_name_from_before_the_change_is_still_exposed(module_name: str) -> None:
    module = importlib.import_module(module_name)
    missing = sorted(set(BASE_PUBLIC_NAMES[module_name]) - set(dir(module)))
    assert missing == []


# ---------------------------------------------------------------------------
# Same bytes as the pre-shim code
# ---------------------------------------------------------------------------


def test_manifest_bytes_match_the_pre_shim_writer(tmp_path: Path) -> None:
    manifest = _lab("manifest")
    path = write_reference_manifest(manifest, tmp_path)
    assert path.name == "core_compatibility_20261206_123456.json"
    # The writer opens the file in text mode, so lines end with the platform's separator; the
    # frozen bytes are the LF form, which is what it writes on Linux.
    assert path.read_bytes() == MANIFEST_BYTES.replace(b"\n", os.linesep.encode("ascii"))
    assert manifest.validate_manifest(manifest.read_manifest(path)) == []


def test_dotenv_bytes_match_the_pre_shim_writer(tmp_path: Path) -> None:
    assert write_reference_dotenv(_lab("config.dotenv"), tmp_path) == DOTENV_BYTES


def test_storage_keys_match_the_pre_shim_store(tmp_path: Path) -> None:
    assert store_reference_objects(_lab("storage.local"), tmp_path) == STORED_OBJECTS


def test_provider_report_matches_the_pre_shim_model() -> None:
    assert provider_report(_lab("config.providers")) == PROVIDER_REPORT


def test_run_report_matches_the_pre_shim_tracker() -> None:
    assert run_report(_lab("observability.tracker")) == RUN_REPORT


def test_table_and_document_bytes_match_the_pre_shim_code() -> None:
    assert table_report(_lab("tables"), _lab("documents.contracts")) == TABLE_REPORT
