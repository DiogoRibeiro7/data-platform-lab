"""The lab's aliases of data-platform-connectors v0.2.0 keep their behaviour (ADR 0004).

The lab modules listed under data-platform-connectors v0.2.0 in
``docs/architecture/deprecations.md`` are now the connectors modules. These tests show that:

* every module connectors 0.2.0 copied is, at runtime, the connectors module itself, so classes,
  exceptions, module globals and the state the CLIs share (the pinned-source resolver, the Parquet
  exporter, the provider registry) agree whichever path a caller imports, and an attribute
  patched through the lab path reaches the connectors code;
* every public name each of those modules exposed before the change is still exposed;
* the lab's package root keeps the lab's own start-up values, which connectors gives neutral
  defaults (the MongoDB and MotherDuck probe-vector seeds and the CLIs' source cache), and
  registers the lab's providers in the connectors provider registry;
* the CLIs' help texts, the configuration CLI's JSON reports and errors, the provider lookups,
  the capability reports, the probe vectors and the default source cache are the bytes the
  pre-shim code produced.

The frozen names and bytes below were derived from the pre-shim code at ``41d96ff`` (``main``
before this change) by running the helpers in this file against it, not written by hand. Public
names are the names without a leading underscore that a module has when imported alone in a fresh
interpreter, less the names its source binds by importing from the standard library.

One intended change since: four of the lab's provider ``service`` strings in ``REPORT`` name
their settings (``MONGODB_CLUSTER``, ``MOTHERDUCK_DATABASE``, ``BIGQUERY_DATASET``,
``BIGQUERY_LOCATION`` and ``FIRESTORE_LOCATION``) instead of the deployment's own cluster,
database, dataset and locations, which the private control plane now holds.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

# This module checks the deprecated lab paths themselves, so it imports them on purpose.
pytestmark = pytest.mark.filterwarnings(
    "ignore::data_platform_lab._deprecation.LabAliasDeprecationWarning"
)

# Lab module -> the connectors module that is now its code.
ALIASED = {
    "mysql.client": "relational.mysql.client",
    "mysql.types": "relational.mysql.types",
    "mysql.publication": "relational.mysql.publication",
    "tidb.vector": "relational.tidb.vector",
    "tidb.identities": "relational.tidb.identities",
    "tidb.capabilities": "relational.tidb.capabilities",
    "tidb.quota": "relational.tidb.quota",
    "publishing.cli_support": "cli.support",
    "config.cli": "cli.config",
    "tidb.cli": "cli.tidb",
    "analytical.engine": "analytical.engine",
    "motherduck.account": "analytical.motherduck.account",
    "motherduck.publication": "analytical.motherduck.publication",
    "motherduck.capabilities": "analytical.motherduck.capabilities",
    "motherduck.quota": "analytical.motherduck.quota",
    "motherduck.cli": "cli.motherduck",
    "gcp.errors": "google.errors",
    "gcp.auth": "google.auth",
    "gcp.project": "google.project",
    "gcp.bigquery": "google.bigquery",
    "gcp.storage": "google.storage",
    "gcp.pubsub": "google.pubsub",
    "gcp.firestore": "google.firestore",
    "gcp.publication": "google.publication",
    "gcp.capabilities": "google.capabilities",
    "gcp.quota": "google.quota",
    "gcp.cli": "cli.google",
    "gcp.runtime": "cli.google_runtime",
    "parquet_rows": "parquet",
    "documents.publication": "document.publication",
    "mongodb.store": "document.mongodb.store",
    "mongodb.atlas": "document.mongodb.atlas",
    "mongodb.capabilities": "document.mongodb.capabilities",
    "mongodb.quota": "document.mongodb.quota",
    "mongodb.cli": "cli.mongodb",
}
# Module globals the lab's tests and the lab's package root set through a lab path.
PATCHED = (
    ("mysql.client", "import_module"),
    ("analytical.engine", "_duckdb"),
    ("motherduck.publication", "import_module"),
    ("motherduck.cli", "pinned_source"),
    ("mongodb.cli", "pinned_source"),
    ("mongodb.cli", "time"),
    ("mongodb.store", "import_module"),
    ("mongodb.atlas", "urlopen"),
    ("gcp.cli", "pinned_source"),
    ("gcp.storage", "import_module"),
    ("gcp.pubsub", "import_module"),
    ("gcp.firestore", "time"),
    ("tidb.cli", "time"),
    ("parquet_rows", "import_module"),
    ("publishing.cli_support", "DEFAULT_CACHE"),
    ("mongodb.capabilities", "VECTOR_SEED"),
    ("motherduck.capabilities", "VECTOR_SEED"),
)
LAB_CACHE = Path.home() / ".cache/data-platform-lab/research"


def _lab(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lab.{name}")


def _connectors(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_connectors.{name}")


# ---------------------------------------------------------------------------
# The helpers that produced the frozen report from the pre-shim code
# ---------------------------------------------------------------------------

CLI_ENVIRONMENT = {"COLUMNS": "100", "PYTHON_COLORS": "0", "NO_COLOR": "1", "FORCE_COLOR": None}
"""Process settings while a command runs: argparse wraps at 100 columns, never in colour."""
_CHOICES = re.compile(r"\(choose from (?P<choices>.*)\)$")
PINS = ["--dataset", "example.observations", "--catalog", "c" * 64, "--parquet", "0" * 64]
# Command -> its subcommands, each run with --help.
COMMANDS = {
    "config": ("files", "check", "roles", "providers", "quota"),
    "tidb": (
        "check",
        "connect",
        "identities",
        "capabilities",
        "publish",
        "verify",
        "tiflash",
        "quota",
    ),
    "mongodb": (
        "check",
        "connect",
        "tier",
        "access",
        "capabilities",
        "inspect",
        "quota",
        "publish",
        "reconcile",
    ),
    "motherduck": (
        "check",
        "connect",
        "capabilities",
        "inspect",
        "quota",
        "publish",
        "reconcile",
        "compare",
        "query",
    ),
    "gcp": ("check", "auth", "health", "capabilities", "quota"),
    "bigquery": ("inspect", "query-plan", "query", "publish", "verify", "publications"),
    "firestore": ("inspect", "query", "publish", "verify"),
}


def _lines(text: str) -> list[str]:
    """``text`` as lines, with each argparse usage on one line and invalid choices unquoted.

    Python 3.13 wraps a long usage differently from 3.11 and 3.12, and Python 3.12 stopped
    quoting the choices of an invalid-choice error. Neither comes from the CLIs, so neither is
    frozen; every other character is.
    """
    lines: list[str] = []
    usage = False
    for line in text.splitlines():
        if usage and line.startswith(" "):
            lines[-1] = f"{lines[-1]} {line.strip()}"
            continue
        usage = line.startswith("usage: ")
        match = _CHOICES.search(line) if "invalid choice: " in line else None
        if match is not None:
            line = f"{line[: match.start('choices')]}{match['choices'].replace(chr(39), '')})"
        lines.append(line)
    return lines


@contextlib.contextmanager
def _cli_environment() -> Iterator[None]:
    saved = {name: os.environ.get(name) for name in CLI_ENVIRONMENT}
    try:
        for name, value in CLI_ENVIRONMENT.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _mains() -> dict[str, Callable[..., None]]:
    google = _lab("gcp.cli")
    return {
        "config": _lab("config.cli").main,
        "tidb": _lab("tidb.cli").main,
        "mongodb": _lab("mongodb.cli").main,
        "motherduck": _lab("motherduck.cli").main,
        "gcp": google.gcp_main,
        "bigquery": google.bigquery_main,
        "firestore": google.firestore_main,
    }


def _run(main: Callable[..., None], argv: list[str], environ: Mapping[str, str]) -> dict[str, Any]:
    """Exit code, standard output and standard error of one command, as lines."""
    out, err = io.StringIO(), io.StringIO()
    code: object = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            main(argv, environ=dict(environ))
        except SystemExit as exit:
            code = exit.code
        except Exception as error:
            code = f"{type(error).__name__}: {error}"
    return {"exit": code, "stdout": _lines(out.getvalue()), "stderr": _lines(err.getvalue())}


def _help_texts() -> dict[str, object]:
    texts: dict[str, object] = {}
    for command, main in _mains().items():
        texts[command] = _run(main, ["--help"], {})
        for sub in COMMANDS[command]:
            texts[f"{command} {sub}"] = _run(main, [sub, "--help"], {})
    return texts


def _measurements(providers: ModuleType) -> list[dict[str, object]]:
    """One figure for every documented quota: a spread of ratios, bases and an unknown."""
    ratios = (0.5, 0.72, 0.9, 0.97, None, 1.2)
    bases = ("measured", "lower-bound", "estimated")
    records: list[dict[str, object]] = []
    for item in providers.PROVIDERS.values():
        for quota in item.quotas:
            index = len(records)
            ratio = ratios[index % len(ratios)]
            records.append(
                {
                    "provider": item.provider_id,
                    "metric": quota.metric,
                    "value": None if ratio is None else quota.limit * ratio,
                    "unit": quota.unit,
                    "method": "example",
                    "measured_at": "2026-12-01T00:00:00Z",
                    "basis": bases[index % len(bases)],
                }
            )
    return records


def _config_outputs(root: Path) -> dict[str, object]:
    main = _lab("config.cli").main
    providers = _lab("config.providers")
    capabilities = [item.value for item in providers.Capability]
    valid = _measurements(providers)
    first = dict(valid[0])
    files = {
        "valid": valid,
        "unknown-provider": [{**first, "provider": "nowhere"}],
        "unknown-metric": [{**first, "metric": "nowhere"}],
        "wrong-unit": [{**first, "unit": "parsecs"}],
        "negative": [{**first, "value": -1}],
        "duplicate": [first, first],
    }
    for name, records in files.items():
        (root / f"{name}.json").write_text(json.dumps(records), encoding="utf-8")
    # An empty settings directory: the command never looks for the repository's files.
    empty = root / "settings"
    empty.mkdir()
    listing = _run(main, ["files"], {"DPL_ENV_DIR": str(empty)})
    escaped = json.dumps(str(empty))[1:-1]
    listing["stdout"] = [line.replace(escaped, "<root>") for line in listing["stdout"]]
    outputs: dict[str, object] = {
        "files": listing,
        "check": _run(main, ["check", "--role", "curated-read"], {}),
        "roles": _run(main, ["roles"], {}),
        "providers": _run(main, ["providers"], {}),
    }
    for capability in capabilities:
        outputs[f"providers --capability {capability}"] = _run(
            main, ["providers", "--capability", capability], {}
        )
    for name in files:
        outputs[f"quota {name}"] = _run(
            main, ["quota", "--measurements", str(root / f"{name}.json")], {}
        )
    outputs["quota valid tidb-starter"] = _run(
        main,
        ["quota", "--measurements", str(root / "valid.json"), "--provider", "tidb-starter"],
        {},
    )
    outputs["quota --provider nowhere"] = _run(main, ["quota", "--provider", "nowhere"], {})
    return outputs


def _outcome(call: Callable[[], object]) -> object:
    try:
        return call()
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def _lookups() -> dict[str, object]:
    providers = _lab("config.providers")
    measurements = [
        providers.Measurement(
            provider_id=str(record["provider"]),
            metric=str(record["metric"]),
            value=record["value"],
            unit=str(record["unit"]),
            method=str(record["method"]),
            measured_at=str(record["measured_at"]),
            basis=providers.Basis(record["basis"]),
        )
        for record in _measurements(providers)
    ]
    assessments = providers.assess(measurements)
    return {
        "provider nowhere": _outcome(lambda: providers.provider("nowhere")),
        "gate": {
            f"essential={essential},large={large}": providers.gate(
                assessments, essential=essential, large=large
            ).value
            for essential in (False, True)
            for large in (False, True)
        },
    }


def _capability_reports() -> dict[str, object]:
    capability = _lab("config.providers").Capability
    tidb, mongodb = _lab("tidb.capabilities"), _lab("mongodb.capabilities")
    motherduck, google = _lab("motherduck.capabilities"), _lab("gcp.capabilities")
    picked = (capability.RELATIONAL_SQL, capability.VECTOR_INDEX, capability.FULL_TEXT_SEARCH)
    statuses = ("verified", "failed", "skipped")
    reports: dict[str, object] = {
        "tidb-starter": tidb.CapabilityReport(
            tuple(
                tidb.ProbeResult(item, f"probe-{index}", status, "example", 1105)
                for index, (item, status) in enumerate(zip(picked, statuses, strict=True))
            )
        ).describe(),
        "motherduck": motherduck.CapabilityReport(
            tuple(
                motherduck.ProbeResult(item, f"probe-{index}", status, "example", "Kind")
                for index, (item, status) in enumerate(zip(picked, statuses, strict=True))
            ),
            {"version": "example"},
            {"note": "example"},
        ).describe(),
        "google": google.CapabilityReport(
            tuple(
                google.ProbeResult(service, item, f"{service}-{index}", status, "example")
                for service in ("bigquery", "firestore")
                for index, (item, status) in enumerate(
                    zip(picked, ("verified", "refused", "failed"), strict=True)
                )
            )
        ).describe(),
    }
    for provider_id in ("mongodb-atlas", "mongodb"):
        reports[provider_id] = mongodb.CapabilityReport(
            provider_id,
            tuple(
                mongodb.ProbeResult(item, f"probe-{index}", status, "example", 2)
                for index, (item, status) in enumerate(zip(picked, statuses, strict=True))
            ),
            {"version": "example"},
        ).describe()
    return reports


class _Engine:
    """A recording stand-in for a MotherDuck session whose queries return no rows."""

    def __init__(self) -> None:
        self.calls: list[object] = []

    def execute(self, sql: str, parameters: object = ()) -> None:
        self.calls.append([sql, parameters])

    def query(self, sql: str, parameters: object = ()) -> object:
        self.calls.append([sql, parameters])
        return SimpleNamespace(rows=[])


def _digest(value: object) -> str:
    text = json.dumps(value, sort_keys=True, default=repr)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _probe_vectors() -> dict[str, object]:
    motherduck = _lab("motherduck.capabilities")
    remote, hybrid = _Engine(), _Engine()
    settings = SimpleNamespace(database="example_db", schema="main")
    results = motherduck.Probes(settings, remote, hybrid).vectors()
    return {
        "mongodb": _digest(_lab("mongodb.capabilities")._vectors()),
        "motherduck results": [
            [item.capability.value, item.probe, item.status, item.detail] for item in results
        ],
        "motherduck statements": _digest([hybrid.calls, remote.calls]),
    }


def _home(path: object) -> str:
    return f"~/{Path(str(path)).relative_to(Path.home()).as_posix()}"


def _pin_parser(support: ModuleType) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="example")
    support.add_pin_arguments(parser)
    return parser


def _pin_defaults() -> dict[str, object]:
    support = _lab("publishing.cli_support")
    tables = _lab("tables")
    calls: list[list[str]] = []

    def resolver(
        dataset: str,
        catalog: str,
        parquet: str,
        *,
        backend: str,
        cache_root: Path,
        environ: object,
        root: object,
    ) -> tuple[object, int]:
        calls.append([dataset, catalog[:4], parquet[:4], backend, _home(cache_root)])
        raise tables.PublicationError("Refused by the example resolver.")

    mains = _mains()
    runs = {
        "tidb publish": ("tidb", ["publish", *PINS], {}),
        "mongodb publish": ("mongodb", ["publish", *PINS], {}),
        "motherduck publish": ("motherduck", ["publish", *PINS], {"MOTHERDUCK_DATABASE": "ex"}),
        "motherduck query": ("motherduck", ["query", "--sql", "SELECT 1", *PINS], {}),
        "bigquery publish": ("bigquery", ["publish", *PINS], {}),
        "firestore publish": ("firestore", ["publish", *PINS], {}),
    }
    report: dict[str, object] = {
        "add_pin_arguments": _home(_pin_parser(support).parse_args(PINS).cache_root),
        "motherduck.cli.DEFAULT_CACHE": _home(_lab("motherduck.cli").DEFAULT_CACHE),
    }
    previous = support.install_source_resolver(resolver)
    try:
        for name, (command, argv, environ) in runs.items():
            calls.clear()
            report[name] = {"run": _run(mains[command], argv, environ), "resolver": list(calls)}
    finally:
        support.install_source_resolver(previous)
    return report


def connectors_020_report() -> bytes:
    """Help texts, configuration reports, lookups, capability reports and pins, as JSON."""
    with _cli_environment(), tempfile.TemporaryDirectory() as directory:
        report = {
            "help": _help_texts(),
            "config": _config_outputs(Path(directory)),
            "lookups": _lookups(),
            "capability_reports": _capability_reports(),
            "probe_vectors": _probe_vectors(),
            "pins": _pin_defaults(),
        }
    return json.dumps(report, indent=2, ensure_ascii=False, default=repr).encode("utf-8")


# ---------------------------------------------------------------------------
# Frozen from the pre-shim code at 41d96ff
# ---------------------------------------------------------------------------

BASE_PUBLIC_NAMES: dict[str, tuple[str, ...]] = {
    "data_platform_lab.analytical.engine": (
        "AnalyticalEngine",
        "AnalyticalError",
        "Connector",
        "DEFAULT_POLICY",
        "ExecutionPlan",
        "MotherDuckSettings",
        "Policy",
        "QueryResult",
        "local_connector",
        "motherduck_connector",
        "parse_plan",
        "quote",
        "sanitise",
    ),
    "data_platform_lab.config.cli": (
        "Basis",
        "Capability",
        "ConfigurationError",
        "EXIT_CONFIGURATION",
        "Measurement",
        "PROVIDERS",
        "StorageRole",
        "assess",
        "default_root",
        "describe_roles",
        "find_environment_root",
        "load_settings",
        "main",
        "present_names",
        "providers_for",
        "resolve_object_store",
    ),
    "data_platform_lab.documents.publication": (
        "Document",
        "DocumentContract",
        "DocumentPlan",
        "DocumentReceipt",
        "DocumentSink",
        "LEDGER",
        "PublicationError",
        "SourceTable",
        "canonical_sha256",
        "publish",
        "verify",
    ),
    "data_platform_lab.gcp.auth": (
        "AdcCredentials",
        "CredentialKind",
        "CredentialPolicyError",
        "GcpError",
        "GcpPolicyError",
        "GcpProject",
        "Loader",
        "SCOPES",
        "Transport",
        "classify",
        "default_request",
        "guard",
        "load_credentials",
        "session_transport",
        "verify",
    ),
    "data_platform_lab.gcp.bigquery": (
        "AdcCredentials",
        "BigQueryAdapter",
        "BigQuerySettings",
        "ClientFactory",
        "FREE_QUERY_BYTES_PER_MONTH",
        "GcpError",
        "GcpPolicyError",
        "JOB_TIMEOUT_SECONDS",
        "JobInfo",
        "MAX_ROWS",
        "Parameters",
        "QueryPlan",
        "QueryRefusedError",
        "QueryResult",
        "READ_ONLY_TYPES",
        "SANDBOX_REFUSED_TYPES",
        "SandboxRestrictionError",
        "default_client",
        "guard",
        "table_name",
    ),
    "data_platform_lab.gcp.capabilities": (
        "BigQueryAdapter",
        "Capability",
        "CapabilityReport",
        "FirestoreAdapter",
        "GcpError",
        "GcpPolicyError",
        "PROBE_COLLECTION",
        "ProbeMismatchError",
        "ProbeResult",
        "QueryRefusedError",
        "SandboxRestrictionError",
        "Status",
        "TINY_CEILING",
        "bigquery_probes",
        "firestore_probes",
        "provider",
    ),
    "data_platform_lab.gcp.cli": (
        "Action",
        "DocumentPlan",
        "EXIT_REJECTED",
        "Hooks",
        "MAX_BATCH",
        "MAX_READ",
        "MAX_ROWS",
        "Measurement",
        "Now",
        "OPERATORS",
        "Rejected",
        "SERVICES",
        "Session",
        "add_pin_arguments",
        "assess",
        "bigquery_main",
        "bq_publication",
        "capabilities",
        "credential_like_names",
        "default_root",
        "emit",
        "estimated_storage",
        "firestore_main",
        "gate",
        "gcp_main",
        "is_large",
        "pinned_source",
        "publish_documents",
        "quota",
        "quota_gate",
        "read_project",
        "resolve_bigquery",
        "resolve_federation",
        "resolve_firestore",
        "resolve_inactive",
        "resolve_project",
        "run",
        "verify_documents",
    ),
    "data_platform_lab.gcp.errors": (
        "GcpError",
        "GcpPolicyError",
        "from_http",
        "guard",
        "sanitise",
    ),
    "data_platform_lab.gcp.firestore": (
        "AGGREGATIONS",
        "AdcCredentials",
        "CONTRACTS",
        "ClientFactory",
        "DATABASE_URL",
        "Document",
        "DocumentRejectedError",
        "FirestoreAdapter",
        "FirestoreSettings",
        "GcpError",
        "GcpPolicyError",
        "LEDGER",
        "MAX_BATCH",
        "MAX_DEPTH",
        "MAX_DOCUMENT_BYTES",
        "MAX_READ",
        "OPERATORS",
        "Page",
        "PartialWriteError",
        "Transport",
        "default_client",
        "document_id",
        "document_size",
        "estimated_storage",
        "get_json",
        "guard",
        "name_size",
        "value_size",
    ),
    "data_platform_lab.gcp.project": (
        "BILLING_URL",
        "BillingPolicyError",
        "BillingState",
        "GcpError",
        "GcpPolicyError",
        "GcpProject",
        "PROJECT_URL",
        "TargetMismatchError",
        "Transport",
        "enforce_billing",
        "from_http",
        "get_json",
        "guard",
        "read_billing",
        "read_project",
    ),
    "data_platform_lab.gcp.publication": (
        "BigQueryAdapter",
        "BigQuerySettings",
        "ExpiredPublicationError",
        "FirestoreAdapter",
        "JobInfo",
        "LEDGER_COLLECTION",
        "PublicationError",
        "Receipt",
        "SANDBOX_EXPIRY_DAYS",
        "SourceTable",
        "TablePlan",
        "accepted",
        "canonical_sha256",
        "ledger_entries",
        "publish",
        "reverify",
        "verify",
    ),
    "data_platform_lab.gcp.pubsub": (
        "AdcCredentials",
        "BrokerMessage",
        "ClientsFactory",
        "GcpError",
        "GcpPolicyError",
        "GcpProject",
        "InactiveServices",
        "KEY_ATTRIBUTE",
        "MAX_MESSAGE_BYTES",
        "PubSubEventBroker",
        "default_clients",
        "guard",
        "open_broker",
    ),
    "data_platform_lab.gcp.quota": (
        "Basis",
        "BigQueryAdapter",
        "CONTRACTS",
        "FirestoreAdapter",
        "FirestoreSettings",
        "GcpError",
        "GcpPolicyError",
        "LEDGER",
        "MAX_PAGES",
        "MAX_READ",
        "METRICS",
        "MONITORING_URL",
        "Measurement",
        "STORAGE_METRIC",
        "Transport",
        "bigquery_measurements",
        "document_id",
        "estimated_platform_storage",
        "estimated_storage",
        "firestore_measurements",
        "from_http",
        "guard",
        "month_start",
        "pacific_midnight",
        "projected",
    ),
    "data_platform_lab.gcp.runtime": (
        "AdcCredentials",
        "BigQuerySettings",
        "BillingState",
        "ConfigurationError",
        "EXIT_CONFIGURATION",
        "EXIT_DATABASE",
        "EXIT_REJECTED",
        "FirestoreSettings",
        "GcpError",
        "GcpPolicyError",
        "GcpProject",
        "Hooks",
        "Loader",
        "PublicationError",
        "Rejected",
        "Session",
        "Transport",
        "bigquery",
        "default_request",
        "default_transport",
        "enforce_billing",
        "fail",
        "firestore",
        "load_credentials",
        "read_billing",
        "run",
        "verify",
    ),
    "data_platform_lab.gcp.storage": (
        "AdcCredentials",
        "CONTENT_TYPE",
        "ClientFactory",
        "GcpError",
        "GcpPolicyError",
        "GcpProject",
        "GcsBlobStore",
        "InactiveServices",
        "StorageError",
        "StoredObject",
        "default_client",
        "normalize_key",
        "open_store",
        "sanitise",
    ),
    "data_platform_lab.mongodb.atlas": (
        "ACCESS_MEDIA",
        "AtlasApi",
        "AtlasApiError",
        "AtlasApiSettings",
        "BASE_URL",
        "CLUSTER_MEDIA",
        "COMMENT",
        "ClusterTier",
        "FREE_INSTANCE",
        "MAX_MINUTES",
        "MongoSettings",
        "TOKEN_PATH",
        "TierRejected",
        "Transport",
        "parse_cluster",
        "require_free_tier",
        "runner_address",
        "urllib_transport",
    ),
    "data_platform_lab.mongodb.capabilities": (
        "Capability",
        "CapabilityReport",
        "DIMENSIONS",
        "DOCUMENTS",
        "EVENTS",
        "MongoDocumentStore",
        "MongoStoreError",
        "PROBE_COLLECTIONS",
        "PROBE_PREFIX",
        "ProbeMismatch",
        "ProbeResult",
        "ProbeSkipped",
        "SEARCH_INDEX",
        "SEARCH_INDEX_LIMIT",
        "Status",
        "TEXTS",
        "VALIDATED",
        "VECTORS",
        "VECTOR_COUNT",
        "VECTOR_INDEX",
        "cleanup",
        "discover",
        "guard",
        "probe_aggregation",
        "probe_atlas_search",
        "probe_change_streams",
        "probe_crud",
        "probe_exact_similarity",
        "probe_text_index",
        "probe_transactions",
        "probe_validation",
        "probe_vector_search",
        "probe_vector_storage",
        "provider",
        "search_index_total",
        "similarity_pipeline",
        "vector",
    ),
    "data_platform_lab.mongodb.cli": (
        "Action",
        "AtlasApi",
        "AtlasApiError",
        "ConfigurationError",
        "DocumentPlan",
        "EXIT_CONFIGURATION",
        "EXIT_DATABASE",
        "EXIT_REJECTED",
        "MAX_MINUTES",
        "MongoDocumentStore",
        "MongoSettings",
        "MongoStoreError",
        "PublicationError",
        "Rejected",
        "TierRejected",
        "Transport",
        "add_pin_arguments",
        "assess",
        "capabilities",
        "default_root",
        "emit",
        "gate",
        "is_large",
        "main",
        "pinned_source",
        "publish",
        "quota",
        "require_free_tier",
        "resolve_atlas_api",
        "resolve_mongodb",
        "runner_address",
        "urllib_transport",
        "verify",
    ),
    "data_platform_lab.mongodb.quota": (
        "Basis",
        "CLUSTER_WIDE_ROLES",
        "Measurement",
        "MongoDocumentStore",
        "MongoStoreError",
        "PROVIDER_ID",
        "UNKNOWN",
        "measure",
        "search_index_total",
    ),
    "data_platform_lab.mongodb.store": (
        "Document",
        "LEDGER",
        "MAX_BATCH",
        "MongoDocumentStore",
        "MongoSettings",
        "MongoStoreError",
        "guard",
        "load_driver",
        "sanitise",
    ),
    "data_platform_lab.motherduck.account": (
        "Account",
        "AnalyticalEngine",
        "LITE_PLANS",
        "Policy",
        "Rejected",
        "read_account",
        "require_account",
    ),
    "data_platform_lab.motherduck.capabilities": (
        "AnalyticalEngine",
        "AnalyticalError",
        "Capability",
        "CapabilityReport",
        "DIMENSIONS",
        "DOCUMENTS",
        "EVENTS",
        "FACTS",
        "FACT_ROWS",
        "MotherDuckSettings",
        "PROBE_TABLES",
        "PROVIDER_ID",
        "Policy",
        "ProbeMismatch",
        "ProbeResult",
        "Probes",
        "Status",
        "VECTORS",
        "VECTOR_COUNT",
        "discover",
        "provider",
        "quote",
        "vector",
    ),
    "data_platform_lab.motherduck.cli": (
        "ACCEPTED",
        "Action",
        "AnalyticalEngine",
        "AnalyticalError",
        "ConfigurationError",
        "DEFAULT_CACHE",
        "DEFAULT_POLICY",
        "EXIT_CONFIGURATION",
        "EXIT_DATABASE",
        "EXIT_REJECTED",
        "EngineFactory",
        "ExportReport",
        "MAX_ROWS",
        "MotherDuckSettings",
        "PROVIDER_ID",
        "ParquetExporter",
        "Policy",
        "PublicationError",
        "QUERY_SOURCE",
        "Rejected",
        "SOURCE_VIEW",
        "TOKEN_WARNING",
        "TablePlan",
        "accepted",
        "add_pin_arguments",
        "arrow_table",
        "assess",
        "capabilities",
        "default_engines",
        "default_root",
        "emit",
        "export_parquet",
        "gate",
        "install_parquet_exporter",
        "is_large",
        "latest_accepted",
        "ledger_rows",
        "main",
        "pinned_source",
        "publish",
        "quota",
        "quote",
        "read_account",
        "reconcile",
        "require_account",
        "resolve_motherduck",
        "resolve_target",
    ),
    "data_platform_lab.motherduck.publication": (
        "AnalyticalEngine",
        "LEDGER",
        "LedgerEntry",
        "PublicationError",
        "Receipt",
        "SOURCE_VIEW",
        "SourceTable",
        "TablePlan",
        "accepted",
        "arrow_table",
        "canonical_sha256",
        "latest_accepted",
        "ledger_ddl",
        "ledger_rows",
        "publish",
        "quote",
        "reconcile",
        "table_exists",
    ),
    "data_platform_lab.motherduck.quota": (
        "ACTIVITY_SQL",
        "AnalyticalEngine",
        "AnalyticalError",
        "Basis",
        "COMPUTE_SQL",
        "Measurement",
        "PROVIDER_ID",
        "STORAGE_SQL",
        "activity",
        "measure",
    ),
    "data_platform_lab.mysql.client": (
        "Connection",
        "Connector",
        "Cursor",
        "MySQLClient",
        "MySQLError",
        "Params",
        "ReadOnlyViolation",
        "Row",
        "TidbSettings",
        "Timeouts",
        "Transaction",
        "as_int",
        "is_read_only_statement",
        "pymysql_connector",
        "quote_identifier",
        "sanitise",
    ),
    "data_platform_lab.mysql.publication": (
        "LEDGER",
        "LEDGER_DDL",
        "LedgerEntry",
        "MAX_ATTEMPTS",
        "MySQLClient",
        "MySQLSink",
        "MySQLVerifier",
        "PublicationError",
        "PublicationPlan",
        "Receipt",
        "Row",
        "Sink",
        "SourceTable",
        "Verifier",
        "as_int",
        "canonical_sha256",
        "family",
        "mysql_type",
        "publish",
        "quote_identifier",
        "read_parquet_rows",
        "verify",
    ),
    "data_platform_lab.mysql.types": (
        "KEY_VARCHAR",
        "family",
        "mysql_type",
    ),
    "data_platform_lab.parquet_rows": (
        "PublicationError",
        "Row",
        "read_parquet_rows",
    ),
    "data_platform_lab.publishing.cli_support": (
        "DEFAULT_CACHE",
        "EXIT_CONFIGURATION",
        "EXIT_DATABASE",
        "EXIT_REJECTED",
        "LARGE_BYTES",
        "LARGE_ROWS",
        "Rejected",
        "SourceResolver",
        "SourceTable",
        "add_pin_arguments",
        "emit",
        "in_github_actions",
        "install_source_resolver",
        "is_large",
        "pinned_source",
    ),
    "data_platform_lab.tidb.capabilities": (
        "Capability",
        "CapabilityReport",
        "DIMENSIONS",
        "DOCUMENTS",
        "EVENTS",
        "MySQLClient",
        "MySQLError",
        "PROVIDER_ID",
        "ProbeMismatch",
        "ProbeResult",
        "Status",
        "TEXTS",
        "VECTORS",
        "VECTOR_COUNT",
        "VECTOR_INDEX",
        "as_int",
        "discover",
        "explain",
        "probe_columnar",
        "probe_full_text",
        "probe_json_functions",
        "probe_json_storage",
        "probe_read_only",
        "probe_relational",
        "probe_transactions",
        "probe_vector_functions",
        "probe_vector_index",
        "probe_vector_search",
        "probe_vector_storage",
        "provider",
        "quote_identifier",
        "set_tiflash_replica",
        "tiflash_available",
        "vector",
    ),
    "data_platform_lab.tidb.cli": (
        "Action",
        "ConfigurationError",
        "EXIT_CONFIGURATION",
        "EXIT_DATABASE",
        "EXIT_REJECTED",
        "MySQLClient",
        "MySQLError",
        "MySQLSink",
        "MySQLVerifier",
        "PROVIDER_ID",
        "PublicationError",
        "PublicationPlan",
        "Rejected",
        "TidbRole",
        "assess",
        "capabilities",
        "default_root",
        "find_environment_root",
        "gate",
        "identities",
        "in_github_actions",
        "is_large",
        "main",
        "pinned_source",
        "publish",
        "pymysql_connector",
        "quota",
        "quote_identifier",
        "resolve_tidb",
        "verify",
    ),
    "data_platform_lab.tidb.identities": (
        "CREDENTIALS",
        "IdentityOutcome",
        "MySQLClient",
        "MySQLError",
        "PRIVILEGES",
        "ProvisioningError",
        "SUFFIX",
        "TidbRole",
        "TidbSettings",
        "generate_password",
        "granted_privileges",
        "mask_user",
        "provision",
        "quote_identifier",
        "read_dotenv",
        "set_dotenv_values",
        "user_prefix",
    ),
    "data_platform_lab.tidb.quota": (
        "Basis",
        "Measurement",
        "MySQLClient",
        "MySQLError",
        "PROVIDER_ID",
        "as_int",
        "measure",
    ),
    "data_platform_lab.tidb.vector": (
        "Distance",
        "MAX_DIMENSIONS",
        "Vector",
        "check_dimensions",
        "column_type",
        "cosine_distance",
        "distance",
        "distance_sql",
        "float32",
        "index_sql",
        "knn_sql",
        "l2_distance",
        "nearest",
        "parse_vector",
        "quote_identifier",
        "synthetic_vectors",
        "vector_literal",
    ),
}

REPORT = (
    b"{\n"
    b'  "help": {\n'
    b'    "config": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab config [-h] {files,check,roles,providers,quota} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {files,check,roles,providers,quota}",\n'
    b'        "    files               Show which environment files define which names.",\n'
    b'        "    check               Validate the settings one operation needs.",\n'
    b'        "    roles               List object-storage roles and their setting names.",\n'
    b'        "    providers           List providers and capability evidence.",\n'
    b'        "    quota               Compare documented quotas with measurements.",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "config files": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab config files [-h] [--provider PROVIDER]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help           show this help message and exit",\n'
    b'        "  --provider PROVIDER  e.g. r2, neon, tidb"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "config check": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab config check [-h] (--role '
    b"{raw-mirror-read,curated-read,curated-publish} | --names NAME [NAME ...]) [--provider "
    b"PROVIDER] [--bucket BUCKET] [--endpoint ENDPOINT] [--no-legacy] "
    b'[--require-least-privilege]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --role {raw-mirror-read,curated-read,curated-publish}",\n'
    b'        "  --names NAME [NAME ...]",\n'
    b'        "  --provider PROVIDER",\n'
    b'        "  --bucket BUCKET",\n'
    b'        "  --endpoint ENDPOINT",\n'
    b'        "  --no-legacy           Reject AWS_* credentials and DPL_S3_* locations (hosted '
    b'workflows).",\n'
    b'        "  --require-least-privilege",\n'
    b'        "                        Fail when a role would fall back to broader '
    b'credentials."\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "config roles": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab config roles [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "config providers": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab config providers [-h] [--capability '
    b"{object-storage,relational-sql,transactions,distributed-transactions,columnar-analytics,j"
    b"son-documents,vector-storage,vector-similarity,vector-index,full-text-search,document-sto"
    b're,change-streams,hybrid-execution,iceberg-tables,ducklake-tables,event-broker}]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --capability {object-storage,relational-sql,transactions,distributed-transacti'
    b"ons,columnar-analytics,json-documents,vector-storage,vector-similarity,vector-index,full-"
    b"text-search,document-store,change-streams,hybrid-execution,iceberg-tables,ducklake-tables"
    b',event-broker}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "config quota": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab config quota [-h] [--measurements MEASUREMENTS] '
    b"[--provider {biglake,bigquery,cloudflare-r2,firestore,gcs,mongodb,mongodb-atlas,motherduc"
    b'k,neon,pubsub,tidb-starter}]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --measurements MEASUREMENTS",\n'
    b'        "  --provider {biglake,bigquery,cloudflare-r2,firestore,gcs,mongodb,mongodb-atlas'
    b',motherduck,neon,pubsub,tidb-starter}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb [-h] {check,connect,identities,capabilities,publis'
    b'h,verify,tiflash,quota} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {check,connect,identities,capabilities,publish,verify,tiflash,quota}",\n'
    b'        "    check               Validate settings for one role; no connection.",\n'
    b'        "    connect             Connect over TLS and report value-free facts.",\n'
    b'        "    identities          Create the database, writer and reader.",\n'
    b'        "    capabilities        Documented versus verified capabilities.",\n'
    b'        "    publish             Preview or publish one pinned Parquet table.",\n'
    b'        "    verify              Re-verify an accepted table as the reader.",\n'
    b'        "    tiflash             TiFlash pilot on an accepted table.",\n'
    b'        "    quota               Measure what SQL exposes and assess it.",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb check": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb check [-h] --role {admin,writer,reader}",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --role {admin,writer,reader}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb connect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb connect [-h] --role {admin,writer,reader}",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --role {admin,writer,reader}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb identities": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb identities [-h] [--apply] [--rotate '
    b'{writer,reader}]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --apply",\n'
    b'        "  --rotate {writer,reader}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb capabilities": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb capabilities [-h] [--writer] [--tiflash] '
    b'[--wait-seconds WAIT_SECONDS] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --writer              Also run probes that write.",\n'
    b'        "  --tiflash             Also probe TiFlash and indexes.",\n'
    b'        "  --wait-seconds WAIT_SECONDS",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb publish": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb publish [-h] --dataset DATASET --catalog CATALOG '
    b"--parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--apply] "
    b'[--essential] [--batch-size BATCH_SIZE] [--receipt RECEIPT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --apply",\n'
    b'        "  --essential",\n'
    b'        "  --batch-size BATCH_SIZE",\n'
    b'        "  --receipt RECEIPT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb verify": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb verify [-h] --dataset DATASET --catalog CATALOG '
    b'--parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb tiflash": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb tiflash [-h] --dataset DATASET --catalog CATALOG '
    b"--parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--apply] "
    b'[--wait-seconds WAIT_SECONDS] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --apply               Request the replica (writer).",\n'
    b'        "  --wait-seconds WAIT_SECONDS",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "tidb quota": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab tidb quota [-h] [--role {reader,writer}] [--output '
    b'OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --role {reader,writer}",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb [-h] '
    b'{check,connect,tier,access,capabilities,inspect,quota,publish,reconcile} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {check,connect,tier,access,capabilities,inspect,quota,publish,reconcile}",\n'
    b'        "    check               Validate settings; no connection.",\n'
    b'        "    connect             Connect and report value-free facts.",\n'
    b'        "    tier                Read the cluster tier through the Atlas API.",\n'
    b'        "    access              Temporary network access for one address.",\n'
    b'        "    capabilities        Documented versus verified capabilities.",\n'
    b'        "    inspect             Collections, sizes, indexes and publications.",\n'
    b'        "    quota               Measure what a login can observe and assess it.",\n'
    b'        "    publish             Preview or publish one pinned Parquet table.",\n'
    b'        "    reconcile           Re-verify an accepted publication (read-only).",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb check": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb check [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb connect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb connect [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb tier": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb tier [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb access": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb access [-h] --ip IP [--minutes MINUTES] '
    b'{grant,revoke}",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {grant,revoke}",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help         show this help message and exit",\n'
    b'        "  --ip IP            One public IP address (no CIDR).",\n'
    b'        "  --minutes MINUTES"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb capabilities": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb capabilities [-h] [--search] [--wait-seconds '
    b'WAIT_SECONDS] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --search              Also probe Atlas Search.",\n'
    b'        "  --wait-seconds WAIT_SECONDS",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb inspect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb inspect [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb quota": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb quota [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb publish": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb publish [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--apply] "
    b'[--essential] [--batch-size BATCH_SIZE] [--receipt RECEIPT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --apply",\n'
    b'        "  --essential",\n'
    b'        "  --batch-size BATCH_SIZE",\n'
    b'        "  --receipt RECEIPT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "mongodb reconcile": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab mongodb reconcile [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output "
    b'OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck [-h] '
    b'{check,connect,capabilities,inspect,quota,publish,reconcile,compare,query} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {check,connect,capabilities,inspect,quota,publish,reconcile,compare,query}",\n'
    b'        "    check               Validate settings; no connection.",\n'
    b'        "    connect             Connect (SaaS mode) and report the account.",\n'
    b'        "    capabilities        Documented versus verified capabilities.",\n'
    b'        "    inspect             Tables and accepted publications.",\n'
    b'        "    quota               Lite consumption that SQL exposes.",\n'
    b'        "    publish             Preview or publish one pinned Parquet table.",\n'
    b'        "    reconcile           Re-reconcile an accepted table (read-only).",\n'
    b'        "    compare             Run one aggregate under each policy.",\n'
    b'        "    query               Run one read-only SELECT under an explicit policy.",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck check": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck check [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck connect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck connect [-h] [--create-database]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help         show this help message and exit",\n'
    b'        "  --create-database  Create the database if it is missing."\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck capabilities": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck capabilities [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck inspect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck inspect [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck quota": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck quota [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck publish": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck publish [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--apply] "
    b'[--essential] [--receipt RECEIPT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --apply",\n'
    b'        "  --essential",\n'
    b'        "  --receipt RECEIPT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck reconcile": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck reconcile [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output "
    b'OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck compare": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck compare [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output "
    b'OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "motherduck query": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab motherduck query [-h] --sql SQL [--params PARAMS] '
    b"[--policy {local,remote,hybrid}] [--max-rows MAX_ROWS] [--explain] [--parquet-out "
    b"PARQUET_OUT] [--accepted DATASET_ID] [--dataset DATASET] [--catalog CATALOG] [--parquet "
    b'PARQUET] [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --sql SQL",\n'
    b'        "  --params PARAMS       JSON array of parameters for ? markers.",\n'
    b'        "  --policy {local,remote,hybrid}",\n'
    b'        "  --max-rows MAX_ROWS   Rows printed (1-10000).",\n'
    b'        "  --explain             Report where operators run.",\n'
    b'        "  --parquet-out PARQUET_OUT",\n'
    b'        "                        Write the full result as verified Parquet.",\n'
    b'        "  --accepted DATASET_ID",\n'
    b'        "                        Replace {accepted} with its accepted table.",\n'
    b"        \"  --dataset DATASET     Pinned source, registered locally as 'source'.\",\n"
    b'        "  --catalog CATALOG",\n'
    b'        "  --parquet PARQUET",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "gcp": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab gcp [-h] {check,auth,health,capabilities,quota} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {check,auth,health,capabilities,quota}",\n'
    b'        "    check               Validate settings; no credentials, no network.",\n'
    b'        "    auth                Load ADC, refresh it, and read project and billing.",\n'
    b'        "    health              Read-only health of BigQuery and Firestore.",\n'
    b'        "    capabilities        Documented versus verified capabilities.",\n'
    b'        "    quota               Free-tier consumption with its basis.",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "gcp check": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab gcp check [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "gcp auth": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab gcp auth [-h]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help  show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "gcp health": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab gcp health [-h] [--service {bigquery,firestore,all}] '
    b'[--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --service {bigquery,firestore,all}",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "gcp capabilities": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab gcp capabilities [-h] [--service '
    b'{bigquery,firestore,all}] [--write-probes] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --service {bigquery,firestore,all}",\n'
    b'        "  --write-probes        Also write, page, transact and delete three Firestore '
    b'probe documents.",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "gcp quota": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab gcp quota [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery [-h] '
    b'{inspect,query-plan,query,publish,verify,publications} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {inspect,query-plan,query,publish,verify,publications}",\n'
    b'        "    inspect             Dataset metadata, tables and schemas.",\n'
    b'        "    query-plan          Dry run: statement type and byte estimate.",\n'
    b'        "    query               Run one read-only SELECT under the byte ceiling.",\n'
    b'        "    publish             Plan, or with --apply load, verify and accept, one '
    b'pinned table.",\n'
    b'        "    verify              Re-verify an accepted publication (read-only).",\n'
    b'        "    publications        Accepted publications and whether each table still '
    b'exists.",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery inspect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery inspect [-h] [--schemas] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --schemas        Include each table\'s columns.",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery query-plan": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery query-plan [-h] --sql SQL [--params '
    b'PARAMS]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --sql SQL",\n'
    b'        "  --params PARAMS  JSON array (?) or object (@name) of scalar values."\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery query": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery query [-h] --sql SQL [--params PARAMS] '
    b'[--max-rows MAX_ROWS] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help           show this help message and exit",\n'
    b'        "  --sql SQL",\n'
    b'        "  --params PARAMS      JSON array (?) or object (@name) of scalar values.",\n'
    b'        "  --max-rows MAX_ROWS",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery publish": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery publish [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--apply] "
    b'[--essential] [--receipt RECEIPT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --apply               Write. Without it, print the plan (no credentials).",\n'
    b'        "  --essential           Allowed at 95% of a quota (still not above).",\n'
    b'        "  --receipt RECEIPT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery verify": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery verify [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output "
    b'OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "bigquery publications": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab bigquery publications [-h] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "firestore": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab firestore [-h] {inspect,query,publish,verify} ...",\n'
    b'        "",\n'
    b'        "positional arguments:",\n'
    b'        "  {inspect,query,publish,verify}",\n'
    b'        "    inspect             Database metadata, collections, publications.",\n'
    b'        "    query               One bounded, filtered, ordered page.",\n'
    b'        "    publish             Plan, or with --apply write, verify and accept, one '
    b'pinned table.",\n'
    b'        "    verify              Re-verify an accepted publication (read-only).",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "firestore inspect": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab firestore inspect [-h] [--counts] [--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help       show this help message and exit",\n'
    b'        "  --counts         Count documents per collection (one read per 1,000 index '
    b'entries each).",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "firestore query": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab firestore query [-h] --collection COLLECTION [--where '
    b"FIELD OP JSON] [--order-by ORDER_BY] [--descending] [--limit LIMIT] [--after AFTER] "
    b'[--output OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --collection COLLECTION",\n'
    b'        "  --where FIELD OP JSON",\n'
    b'        "  --order-by ORDER_BY",\n'
    b'        "  --descending",\n'
    b'        "  --limit LIMIT",\n'
    b'        "  --after AFTER         The last document ID of the previous page.",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "firestore publish": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab firestore publish [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--apply] "
    b'[--essential] [--receipt RECEIPT] [--batch-size BATCH_SIZE]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --apply               Write. Without it, print the plan (no credentials).",\n'
    b'        "  --essential           Allowed at 95% of a quota (still not above).",\n'
    b'        "  --receipt RECEIPT",\n'
    b'        "  --batch-size BATCH_SIZE"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "firestore verify": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "usage: data-platform-lab firestore verify [-h] --dataset DATASET --catalog '
    b"CATALOG --parquet PARQUET [--backend {r2,cache}] [--cache-root CACHE_ROOT] [--output "
    b'OUTPUT]",\n'
    b'        "",\n'
    b'        "options:",\n'
    b'        "  -h, --help            show this help message and exit",\n'
    b'        "  --dataset DATASET     e.g. gdp-resilience.wdi_observations",\n'
    b'        "  --catalog CATALOG     Catalogue SHA-256 (exact pin).",\n'
    b'        "  --parquet PARQUET     Parquet SHA-256 (exact pin).",\n'
    b'        "  --backend {r2,cache}",\n'
    b'        "  --cache-root CACHE_ROOT",\n'
    b'        "  --output OUTPUT"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    }\n"
    b"  },\n"
    b'  "config": {\n'
    b'    "files": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"files\\": {},",\n'
    b'        "  \\"root\\": \\"<root>\\"",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "check": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [\n'
    b'        "{\\"error\\": \\"Object storage role curated-read is not usable.\\", '
    b'\\"invalid\\": [], \\"missing\\": [\\"DPL_CURATED_BUCKET\\", \\"DPL_CURATED_ENDPOINT\\", '
    b'\\"DPL_CURATED_READ_ACCESS_KEY_ID\\", \\"DPL_CURATED_READ_SECRET_ACCESS_KEY\\"], '
    b'\\"status\\": \\"invalid\\"}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "roles": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"roles\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"cloudflare_token\\": \\"Object Read only, scoped to the bucket\\",",\n'
    b'        "      \\"credential_order\\": [",\n'
    b'        "        [",\n'
    b'        "          \\"DPL_MIRROR_ACCESS_KEY_ID\\",",\n'
    b'        "          \\"DPL_MIRROR_SECRET_ACCESS_KEY\\"",\n'
    b'        "        ]",\n'
    b'        "      ],",\n'
    b'        "      \\"endpoint_alternative\\": \\"R2_ACCOUNT_ID\\",",\n'
    b'        "      \\"key_prefix\\": \\"\\",",\n'
    b'        "      \\"legacy_locations\\": [],",\n'
    b'        "      \\"purpose\\": \\"Read pinned raw objects from the registry\'s private '
    b'R2 mirror.\\",",\n'
    b'        "      \\"required\\": [",\n'
    b'        "        \\"DPL_MIRROR_BUCKET\\",",\n'
    b'        "        \\"DPL_MIRROR_ENDPOINT\\",",\n'
    b'        "        \\"DPL_MIRROR_ACCESS_KEY_ID\\",",\n'
    b'        "        \\"DPL_MIRROR_SECRET_ACCESS_KEY\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"role\\": \\"raw-mirror-read\\",",\n'
    b'        "      \\"writes\\": false",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"cloudflare_token\\": \\"Object Read only, scoped to the bucket\\",",\n'
    b'        "      \\"credential_order\\": [",\n'
    b'        "        [",\n'
    b'        "          \\"DPL_CURATED_READ_ACCESS_KEY_ID\\",",\n'
    b'        "          \\"DPL_CURATED_READ_SECRET_ACCESS_KEY\\"",\n'
    b'        "        ],",\n'
    b'        "        [",\n'
    b'        "          \\"DPL_CURATED_ACCESS_KEY_ID\\",",\n'
    b'        "          \\"DPL_CURATED_SECRET_ACCESS_KEY\\"",\n'
    b'        "        ]",\n'
    b'        "      ],",\n'
    b'        "      \\"endpoint_alternative\\": \\"R2_ACCOUNT_ID\\",",\n'
    b'        "      \\"key_prefix\\": \\"research/curated\\",",\n'
    b'        "      \\"legacy_locations\\": [",\n'
    b'        "        \\"DPL_S3_BUCKET\\",",\n'
    b'        "        \\"DPL_S3_ENDPOINT_URL\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"purpose\\": \\"Resolve published Silver/Gold Parquet from the curated '
    b'research archive.\\",",\n'
    b'        "      \\"required\\": [",\n'
    b'        "        \\"DPL_CURATED_BUCKET\\",",\n'
    b'        "        \\"DPL_CURATED_ENDPOINT\\",",\n'
    b'        "        \\"DPL_CURATED_READ_ACCESS_KEY_ID\\",",\n'
    b'        "        \\"DPL_CURATED_READ_SECRET_ACCESS_KEY\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"role\\": \\"curated-read\\",",\n'
    b'        "      \\"writes\\": false",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"cloudflare_token\\": \\"Object Read & Write, scoped to the '
    b'bucket\\",",\n'
    b'        "      \\"credential_order\\": [",\n'
    b'        "        [",\n'
    b'        "          \\"DPL_CURATED_ACCESS_KEY_ID\\",",\n'
    b'        "          \\"DPL_CURATED_SECRET_ACCESS_KEY\\"",\n'
    b'        "        ]",\n'
    b'        "      ],",\n'
    b'        "      \\"endpoint_alternative\\": \\"R2_ACCOUNT_ID\\",",\n'
    b'        "      \\"key_prefix\\": \\"research/curated\\",",\n'
    b'        "      \\"legacy_locations\\": [",\n'
    b'        "        \\"DPL_S3_BUCKET\\",",\n'
    b'        "        \\"DPL_S3_ENDPOINT_URL\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"purpose\\": \\"Publish accepted Silver/Gold Parquet and catalogues to '
    b'the curated archive.\\",",\n'
    b'        "      \\"required\\": [",\n'
    b'        "        \\"DPL_CURATED_BUCKET\\",",\n'
    b'        "        \\"DPL_CURATED_ENDPOINT\\",",\n'
    b'        "        \\"DPL_CURATED_ACCESS_KEY_ID\\",",\n'
    b'        "        \\"DPL_CURATED_SECRET_ACCESS_KEY\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"role\\": \\"curated-publish\\",",\n'
    b'        "      \\"writes\\": true",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Bucket-scoped S3 access keys, one pair per role\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unknown\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"unknown\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"unknown\\",",\n'
    b'        "        \\"object-storage\\": \\"verified\\",",\n'
    b'        "        \\"relational-sql\\": \\"unknown\\",",\n'
    b'        "        \\"transactions\\": \\"unknown\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"object-storage\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"DPL_CURATED_ACCESS_KEY_ID\\",",\n'
    b'        "        \\"DPL_CURATED_SECRET_ACCESS_KEY\\",",\n'
    b'        "        \\"DPL_CURATED_READ_ACCESS_KEY_ID\\",",\n'
    b'        "        \\"DPL_CURATED_READ_SECRET_ACCESS_KEY\\",",\n'
    b'        "        \\"DPL_MIRROR_ACCESS_KEY_ID\\",",\n'
    b'        "        \\"DPL_MIRROR_SECRET_ACCESS_KEY\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/cloudflare-r2.md\\",",\n'
    b'        "      \\"engine\\": \\"r2\\",",\n'
    b'        "      \\"env_file\\": \\".env.r2\\",",\n'
    b'        "      \\"plan\\": \\"Free tier (Standard storage)\\",",\n'
    b'        "      \\"provider\\": \\"cloudflare-r2\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10000000000,",\n'
    b'        "          \\"metric\\": \\"storage\\",",\n'
    b'        "          \\"note\\": \\"10 GB-month of Standard storage.\\",",\n'
    b'        "          \\"period\\": \\"month-average\\",",\n'
    b'        "          \\"scope\\": \\"account\\",",\n'
    b'        "          \\"source\\": \\"https://developers.cloudflare.com/r2/pricing/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 1000000,",\n'
    b'        "          \\"metric\\": \\"class-a-operations\\",",\n'
    b'        "          \\"note\\": \\"Writes, lists and other mutating operations.\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"account\\",",\n'
    b'        "          \\"source\\": \\"https://developers.cloudflare.com/r2/pricing/\\",",\n'
    b'        "          \\"unit\\": \\"operations\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10000000,",\n'
    b'        "          \\"metric\\": \\"class-b-operations\\",",\n'
    b'        "          \\"note\\": \\"Reads (GET/HEAD).\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"account\\",",\n'
    b'        "          \\"source\\": \\"https://developers.cloudflare.com/r2/pricing/\\",",\n'
    b'        "          \\"unit\\": \\"operations\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"R2 object storage (S3-compatible API)\\",",\n'
    b'        "      \\"spending_guard\\": \\"Usage beyond the free tier is billed; there is '
    b'no automatic cap.\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"Cloudflare\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Connection string with a database role password\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unknown\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"documented\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"documented\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"verified\\",",\n'
    b'        "        \\"transactions\\": \\"verified\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"relational\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"DATABASE_URL\\",",\n'
    b'        "        \\"DATABASE_URL_UNPOOLED\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/neon-integration.md\\",",\n'
    b'        "      \\"engine\\": \\"postgresql\\",",\n'
    b'        "      \\"env_file\\": \\".env.neon\\",",\n'
    b'        "      \\"plan\\": \\"Free\\",",\n'
    b'        "      \\"provider\\": \\"neon\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 1000000000,",\n'
    b'        "          \\"metric\\": \\"storage\\",",\n'
    b'        "          \\"note\\": \\"Writes fail when the project exceeds its storage '
    b'allowance.\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 100,",\n'
    b'        "          \\"metric\\": \\"compute\\",",\n'
    b'        "          \\"note\\": \\"Compute is suspended (SQLSTATE 53000) when '
    b'exhausted.\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "          \\"unit\\": \\"cu-hours\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 5000000000,",\n'
    b'        "          \\"metric\\": \\"network-transfer\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10,",\n'
    b'        "          \\"metric\\": \\"branches\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "          \\"unit\\": \\"branches\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"Serverless PostgreSQL\\",",\n'
    b'        "      \\"spending_guard\\": \\"The Free plan has no billing; limits suspend '
    b'compute or block writes.\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"Neon\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Separate reader and writer database users over verified '
    b'TLS\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"verified\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"documented\\",",\n'
    b'        "        \\"document-store\\": \\"unknown\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"verified\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"verified\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"verified\\",",\n'
    b'        "        \\"transactions\\": \\"verified\\",",\n'
    b'        "        \\"vector-index\\": \\"verified\\",",\n'
    b'        "        \\"vector-similarity\\": \\"verified\\",",\n'
    b'        "        \\"vector-storage\\": \\"verified\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"relational\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"TIDB_READER_USER\\",",\n'
    b'        "        \\"TIDB_READER_PASSWORD\\",",\n'
    b'        "        \\"TIDB_WRITER_USER\\",",\n'
    b'        "        \\"TIDB_WRITER_PASSWORD\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/tidb.md\\",",\n'
    b'        "      \\"engine\\": \\"tidb\\",",\n'
    b'        "      \\"env_file\\": \\".env.tidb\\",",\n'
    b'        "      \\"plan\\": \\"Starter with a $0 monthly spending limit\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 5368709120,",\n'
    b'        "          \\"metric\\": \\"row-storage\\",",\n'
    b'        "          \\"note\\": \\"Free allowance for each of the first five '
    b'instances.\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"instance\\",",\n'
    b'        "          \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing'
    b'/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 5368709120,",\n'
    b'        "          \\"metric\\": \\"columnar-storage\\",",\n'
    b'        "          \\"note\\": \\"TiFlash replicas; Starter keeps two replicas of each '
    b'table.\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"instance\\",",\n'
    b'        "          \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing'
    b'/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 50000000,",\n'
    b'        "          \\"metric\\": \\"request-units\\",",\n'
    b'        "          \\"note\\": \\"New connections are refused when exhausted at '
    b'$0.\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"instance\\",",\n'
    b'        "          \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing'
    b'/\\",",\n'
    b'        "          \\"unit\\": \\"request-units\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 400,",\n'
    b'        "          \\"metric\\": \\"connections\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"instance\\",",\n'
    b'        "          \\"source\\": \\"https://docs.pingcap.com/tidbcloud/serverless-limitat'
    b'ions/\\",",\n'
    b'        "          \\"unit\\": \\"connections\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"TiDB Cloud Starter (MySQL-compatible, '
    b'distributed)\\",",\n'
    b'        "      \\"spending_guard\\": \\"Keep the monthly spending limit at $0 (console, '
    b'manual check).\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"PingCAP\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"One database user; Atlas Administration API service '
    b'account for tier checks\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"verified\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"verified\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"verified\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"verified\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"unsupported\\",",\n'
    b'        "        \\"transactions\\": \\"verified\\",",\n'
    b'        "        \\"vector-index\\": \\"verified\\",",\n'
    b'        "        \\"vector-similarity\\": \\"verified\\",",\n'
    b'        "        \\"vector-storage\\": \\"verified\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"document\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"MONGODB_USERNAME\\",",\n'
    b'        "        \\"MONGODB_PASSWORD\\",",\n'
    b'        "        \\"MONGODB_ATLAS_CLIENT_ID\\",",\n'
    b'        "        \\"MONGODB_ATLAS_CLIENT_SECRET\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/mongodb-atlas.md\\",",\n'
    b'        "      \\"engine\\": \\"mongodb\\",",\n'
    b'        "      \\"env_file\\": \\".env.mongodb\\",",\n'
    b'        "      \\"plan\\": \\"Free (M0)\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 500000000.0,",\n'
    b'        "          \\"metric\\": \\"storage\\",",\n'
    b'        "          \\"note\\": \\"Documented as 0.5 GB; writes are refused once it is '
    b'exceeded.\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 500,",\n'
    b'        "          \\"metric\\": \\"connections\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"connections\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 100,",\n'
    b'        "          \\"metric\\": \\"operations-per-second\\",",\n'
    b'        "          \\"note\\": \\"Operations beyond the rate are throttled.\\",",\n'
    b'        "          \\"period\\": \\"second\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"operations\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10000000000,",\n'
    b'        "          \\"metric\\": \\"data-transfer-in\\",",\n'
    b'        "          \\"period\\": \\"rolling-7-days\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10000000000,",\n'
    b'        "          \\"metric\\": \\"data-transfer-out\\",",\n'
    b'        "          \\"period\\": \\"rolling-7-days\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 100,",\n'
    b'        "          \\"metric\\": \\"databases\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"databases\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 500,",\n'
    b'        "          \\"metric\\": \\"collections\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-sha'
    b'red-limitations/\\",",\n'
    b'        "          \\"unit\\": \\"collections\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 3,",\n'
    b'        "          \\"metric\\": \\"search-indexes\\",",\n'
    b'        "          \\"note\\": \\"Atlas Search and Vector Search indexes '
    b'combined.\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"cluster\\",",\n'
    b'        "          \\"source\\": \\"https://www.mongodb.com/docs/atlas/atlas-search/limit'
    b'ations/\\",",\n'
    b'        "          \\"unit\\": \\"indexes\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"MongoDB Atlas document database (cluster '
    b'MONGODB_CLUSTER)\\",",\n'
    b'        "      \\"spending_guard\\": \\"M0 is free and has no billing; never upgrade the '
    b'tier or enable paid backup or search nodes (console, manual check).\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"MongoDB\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Access token passed only in the DuckDB connection '
    b'configuration\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"verified\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unsupported\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"documented\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"unknown\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"verified\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"documented\\",",\n'
    b'        "        \\"json-documents\\": \\"verified\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"verified\\",",\n'
    b'        "        \\"transactions\\": \\"verified\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"verified\\",",\n'
    b'        "        \\"vector-storage\\": \\"verified\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"analytical\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"MOTHERDUCK_TOKEN\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/motherduck.md\\",",\n'
    b'        "      \\"engine\\": \\"duckdb\\",",\n'
    b'        "      \\"env_file\\": \\".env.motherduck\\",",\n'
    b'        "      \\"plan\\": \\"Lite (md_user_info() org_type \'free\', checked on every '
    b'hosted write)\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10000000000,",\n'
    b'        "          \\"metric\\": \\"storage\\",",\n'
    b'        "          \\"note\\": \\"10 GB included on Lite.\\",",\n'
    b'        "          \\"period\\": \\"month-average\\",",\n'
    b'        "          \\"scope\\": \\"organization\\",",\n'
    b'        "          \\"source\\": \\"https://motherduck.com/pricing/\\",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10,",\n'
    b'        "          \\"metric\\": \\"compute\\",",\n'
    b'        "          \\"note\\": \\"10 Compute Unit hours of Pulse per month.\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"organization\\",",\n'
    b'        "          \\"source\\": \\"https://motherduck.com/docs/about-motherduck/billing/'
    b'pricing/\\",",\n'
    b'        "          \\"unit\\": \\"cu-hours\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 3,",\n'
    b'        "          \\"metric\\": \\"users\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"organization\\",",\n'
    b'        "          \\"source\\": \\"https://motherduck.com/docs/about-motherduck/billing/'
    b'pricing/\\",",\n'
    b'        "          \\"unit\\": \\"users\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 2,",\n'
    b'        "          \\"metric\\": \\"service-accounts\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"organization\\",",\n'
    b'        "          \\"source\\": \\"https://motherduck.com/docs/about-motherduck/billing/'
    b'pricing/\\",",\n'
    b'        "          \\"unit\\": \\"accounts\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"MotherDuck serverless DuckDB (database '
    b'MOTHERDUCK_DATABASE)\\",",\n'
    b'        "      \\"spending_guard\\": \\"No payment method; never upgrade (console, '
    b"manual check). Hosted writes require plan Lite. Without a card MotherDuck does not "
    b"invoice Lite and throttles to a daily CPU budget instead, but its pricing page still "
    b"says overage is billed, so the quota gate stops publications early. Internal use only: "
    b'no public-facing dashboards.\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"MotherDuck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Loopback connection to a disposable local server\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"documented\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"unknown\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"unknown\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"unknown\\",",\n'
    b'        "        \\"transactions\\": \\"unknown\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"document\\",",\n'
    b'        "      \\"credential_references\\": [],",\n'
    b'        "      \\"docs\\": \\"docs/ons-pay-portable-publishing.md\\",",\n'
    b'        "      \\"engine\\": \\"mongodb\\",",\n'
    b'        "      \\"env_file\\": null,",\n'
    b'        "      \\"plan\\": \\"Self-hosted on the developer machine or CI runner\\",",\n'
    b'        "      \\"provider\\": \\"mongodb\\",",\n'
    b'        "      \\"quotas\\": [],",\n'
    b'        "      \\"service\\": \\"Local disposable MongoDB (Docker Compose serving '
    b'sink)\\",",\n'
    b'        "      \\"spending_guard\\": \\"Runs locally; no hosted resources.\\",",\n'
    b'        "      \\"status\\": \\"local\\",",\n'
    b'        "      \\"supplier\\": \\"MongoDB\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Application Default Credentials: gcloud user login '
    b'locally; Workload Identity Federation (short-lived, no keys) in GitHub Actions\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"verified\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unsupported\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"verified\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unsupported\\",",\n'
    b'        "        \\"json-documents\\": \\"verified\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"verified\\",",\n'
    b'        "        \\"transactions\\": \\"unsupported\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"analytical\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"GCP_WORKLOAD_IDENTITY_PROVIDER\\",",\n'
    b'        "        \\"GCP_SERVICE_ACCOUNT\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/google-cloud.md\\",",\n'
    b'        "      \\"engine\\": \\"bigquery\\",",\n'
    b'        "      \\"env_file\\": \\".env.gcp\\",",\n'
    b'        "      \\"plan\\": \\"BigQuery Sandbox (no billing account; billing state read '
    b'on every hosted command)\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10737418240,",\n'
    b'        "          \\"metric\\": \\"storage-lifetime\\",",\n'
    b'        "          \\"note\\": \\"A lifetime Sandbox allowance: deleting or expiring '
    b'data does not refund it.\\",",\n'
    b'        "          \\"period\\": \\"lifetime\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://docs.cloud.google.com/bigquery/docs/sandbox\\'
    b'",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 1099511627776,",\n'
    b'        "          \\"metric\\": \\"query-bytes\\",",\n'
    b'        "          \\"note\\": \\"1 TiB of processed query data per month; at least 10 '
    b'MiB per table per query.\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://docs.cloud.google.com/bigquery/docs/sandbox\\'
    b'",",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"BigQuery dataset BIGQUERY_DATASET (location '
    b'BIGQUERY_LOCATION)\\",",\n'
    b'        "      \\"spending_guard\\": \\"No billing account. Every hosted command reads '
    b"the project's billing state and stops if billing is found enabled while "
    b"GCP_ALLOW_BILLING=false (an application policy, not a Google Cloud spending limit); "
    b"unknown billing state blocks writes. Every query is dry-run first and capped by "
    b"BIGQUERY_MAX_BYTES_BILLED; tables expire after 60 days, so the Sandbox is never the "
    b'durable copy (R2 is).\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"Google Cloud\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Application Default Credentials: gcloud user login '
    b'locally; Workload Identity Federation (short-lived, no keys) in GitHub Actions\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"documented\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"verified\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"unsupported\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"verified\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"unsupported\\",",\n'
    b'        "        \\"transactions\\": \\"verified\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"document\\",",\n'
    b'        "      \\"credential_references\\": [",\n'
    b'        "        \\"GCP_WORKLOAD_IDENTITY_PROVIDER\\",",\n'
    b'        "        \\"GCP_SERVICE_ACCOUNT\\"",\n'
    b'        "      ],",\n'
    b'        "      \\"docs\\": \\"docs/google-cloud.md\\",",\n'
    b'        "      \\"engine\\": \\"firestore\\",",\n'
    b'        "      \\"env_file\\": \\".env.gcp\\",",\n'
    b'        "      \\"plan\\": \\"Free quota, Standard edition (no billing account)\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\",",\n'
    b'        "      \\"quotas\\": [",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 1073741824,",\n'
    b'        "          \\"metric\\": \\"storage\\",",\n'
    b'        "          \\"note\\": \\"Documents plus index entries.\\",",\n'
    b'        "          \\"period\\": \\"instant\\",",\n'
    b'        "          \\"scope\\": \\"database\\",",\n'
    b'        "          \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\"'
    b',",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 50000,",\n'
    b'        "          \\"metric\\": \\"document-reads\\",",\n'
    b'        "          \\"note\\": \\"Resets at midnight Pacific time; every query costs at '
    b'least one read.\\",",\n'
    b'        "          \\"period\\": \\"day-pacific\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\"'
    b',",\n'
    b'        "          \\"unit\\": \\"operations\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 20000,",\n'
    b'        "          \\"metric\\": \\"document-writes\\",",\n'
    b'        "          \\"note\\": \\"Resets at midnight Pacific time.\\",",\n'
    b'        "          \\"period\\": \\"day-pacific\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\"'
    b',",\n'
    b'        "          \\"unit\\": \\"operations\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 20000,",\n'
    b'        "          \\"metric\\": \\"document-deletes\\",",\n'
    b'        "          \\"note\\": \\"Resets at midnight Pacific time.\\",",\n'
    b'        "          \\"period\\": \\"day-pacific\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\"'
    b',",\n'
    b'        "          \\"unit\\": \\"operations\\"",\n'
    b'        "        },",\n'
    b'        "        {",\n'
    b'        "          \\"limit\\": 10737418240,",\n'
    b'        "          \\"metric\\": \\"outbound-transfer\\",",\n'
    b'        "          \\"period\\": \\"month\\",",\n'
    b'        "          \\"scope\\": \\"project\\",",\n'
    b'        "          \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\"'
    b',",\n'
    b'        "          \\"unit\\": \\"bytes\\"",\n'
    b'        "        }",\n'
    b'        "      ],",\n'
    b'        "      \\"service\\": \\"Firestore Native database (default) (location '
    b'FIRESTORE_LOCATION, Standard edition)\\",",\n'
    b'        "      \\"spending_guard\\": \\"No billing account. Every hosted command reads '
    b"the project's billing state and stops if billing is found enabled while "
    b"GCP_ALLOW_BILLING=false (an application policy, not a Google Cloud spending limit); "
    b"unknown billing state blocks writes. Only the (default) database qualifies for the free "
    b'quota; no backups, point-in-time recovery or TTL policies.\\",",\n'
    b'        "      \\"status\\": \\"operational\\",",\n'
    b'        "      \\"supplier\\": \\"Google Cloud\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Application Default Credentials: gcloud user login '
    b'locally; Workload Identity Federation (short-lived, no keys) in GitHub Actions\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unknown\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"unknown\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"unknown\\",",\n'
    b'        "        \\"object-storage\\": \\"documented\\",",\n'
    b'        "        \\"relational-sql\\": \\"unknown\\",",\n'
    b'        "        \\"transactions\\": \\"unknown\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"object-storage\\",",\n'
    b'        "      \\"credential_references\\": [],",\n'
    b'        "      \\"docs\\": \\"docs/google-cloud.md\\",",\n'
    b'        "      \\"engine\\": \\"gcs\\",",\n'
    b'        "      \\"env_file\\": \\".env.gcp\\",",\n'
    b'        "      \\"plan\\": \\"Not provisioned: buckets require billing\\",",\n'
    b'        "      \\"provider\\": \\"gcs\\",",\n'
    b'        "      \\"quotas\\": [],",\n'
    b'        "      \\"service\\": \\"Cloud Storage (no bucket)\\",",\n'
    b'        "      \\"spending_guard\\": \\"Inactive. GCS_BUCKET stays empty until the owner '
    b'authorises a bucket.\\",",\n'
    b'        "      \\"status\\": \\"inactive\\",",\n'
    b'        "      \\"supplier\\": \\"Google Cloud\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Application Default Credentials: gcloud user login '
    b'locally; Workload Identity Federation (short-lived, no keys) in GitHub Actions\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unknown\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"unknown\\",",\n'
    b'        "        \\"full-text-search\\": \\"unknown\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"documented\\",",\n'
    b'        "        \\"json-documents\\": \\"unknown\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"unknown\\",",\n'
    b'        "        \\"transactions\\": \\"unknown\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"lakehouse-catalogue\\",",\n'
    b'        "      \\"credential_references\\": [],",\n'
    b'        "      \\"docs\\": \\"docs/google-cloud.md\\",",\n'
    b'        "      \\"engine\\": \\"iceberg-rest\\",",\n'
    b'        "      \\"env_file\\": \\".env.gcp\\",",\n'
    b'        "      \\"plan\\": \\"Not provisioned: the BigLake API requires billing\\",",\n'
    b'        "      \\"provider\\": \\"biglake\\",",\n'
    b'        "      \\"quotas\\": [],",\n'
    b'        "      \\"service\\": \\"BigLake Iceberg REST catalogue (not provisioned)\\",",\n'
    b'        "      \\"spending_guard\\": \\"Inactive. The local PostgreSQL Iceberg catalogue '
    b'remains in use.\\",",\n'
    b'        "      \\"status\\": \\"inactive\\",",\n'
    b'        "      \\"supplier\\": \\"Google Cloud\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"auth\\": \\"Application Default Credentials: gcloud user login '
    b'locally; Workload Identity Federation (short-lived, no keys) in GitHub Actions\\",",\n'
    b'        "      \\"capabilities\\": {",\n'
    b'        "        \\"change-streams\\": \\"unknown\\",",\n'
    b'        "        \\"columnar-analytics\\": \\"unknown\\",",\n'
    b'        "        \\"distributed-transactions\\": \\"unknown\\",",\n'
    b'        "        \\"document-store\\": \\"unknown\\",",\n'
    b'        "        \\"ducklake-tables\\": \\"unknown\\",",\n'
    b'        "        \\"event-broker\\": \\"documented\\",",\n'
    b'        "        \\"full-text-search\\": \\"unknown\\",",\n'
    b'        "        \\"hybrid-execution\\": \\"unknown\\",",\n'
    b'        "        \\"iceberg-tables\\": \\"unknown\\",",\n'
    b'        "        \\"json-documents\\": \\"unknown\\",",\n'
    b'        "        \\"object-storage\\": \\"unknown\\",",\n'
    b'        "        \\"relational-sql\\": \\"unknown\\",",\n'
    b'        "        \\"transactions\\": \\"unknown\\",",\n'
    b'        "        \\"vector-index\\": \\"unknown\\",",\n'
    b'        "        \\"vector-similarity\\": \\"unknown\\",",\n'
    b'        "        \\"vector-storage\\": \\"unknown\\"",\n'
    b'        "      },",\n'
    b'        "      \\"category\\": \\"event-broker\\",",\n'
    b'        "      \\"credential_references\\": [],",\n'
    b'        "      \\"docs\\": \\"docs/google-cloud.md\\",",\n'
    b'        "      \\"engine\\": \\"pubsub\\",",\n'
    b'        "      \\"env_file\\": \\".env.gcp\\",",\n'
    b'        "      \\"plan\\": \\"Not provisioned: Pub/Sub requires billing\\",",\n'
    b'        "      \\"provider\\": \\"pubsub\\",",\n'
    b'        "      \\"quotas\\": [],",\n'
    b'        "      \\"service\\": \\"Pub/Sub (no topics or subscriptions)\\",",\n'
    b'        "      \\"spending_guard\\": \\"Inactive. Kafka remains the event broker.\\",",\n'
    b'        "      \\"status\\": \\"inactive\\",",\n'
    b'        "      \\"supplier\\": \\"Google Cloud\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability object-storage": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"object-storage\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"cloudflare-r2\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability relational-sql": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"relational-sql\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"neon\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability transactions": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"transactions\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"neon\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability distributed-transactions": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"distributed-transactions\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability columnar-analytics": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"columnar-analytics\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability json-documents": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"json-documents\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"neon\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability vector-storage": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"vector-storage\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability vector-similarity": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"vector-similarity\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability vector-index": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"vector-index\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability full-text-search": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"full-text-search\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"neon\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability document-store": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"document-store\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"mongodb\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability change-streams": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"change-streams\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\"",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability hybrid-execution": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"hybrid-execution\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"verified\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability iceberg-tables": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"iceberg-tables\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability ducklake-tables": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"ducklake-tables\\",",\n'
    b'        "  \\"providers\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"evidence\\": \\"documented\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\"",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "providers --capability event-broker": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"capability\\": \\"event-broker\\",",\n'
    b'        "  \\"providers\\": []",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "quota valid": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"assessments\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"ok\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": true,",\n'
    b'        "      \\"limit\\": 10000000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"storage\\",",\n'
    b'        "      \\"period\\": \\"month-average\\",",\n'
    b'        "      \\"provider\\": \\"cloudflare-r2\\",",\n'
    b'        "      \\"ratio\\": 0.5,",\n'
    b'        "      \\"source\\": \\"https://developers.cloudflare.com/r2/pricing/\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 5000000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"info\\",",\n'
    b'        "      \\"basis\\": \\"lower-bound\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 1000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"class-a-operations\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"cloudflare-r2\\",",\n'
    b'        "      \\"ratio\\": 0.72,",\n'
    b'        "      \\"source\\": \\"https://developers.cloudflare.com/r2/pricing/\\",",\n'
    b'        "      \\"unit\\": \\"operations\\",",\n'
    b'        "      \\"used\\": 720000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"restrict-large\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"class-b-operations\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"cloudflare-r2\\",",\n'
    b'        "      \\"ratio\\": 0.9,",\n'
    b'        "      \\"source\\": \\"https://developers.cloudflare.com/r2/pricing/\\",",\n'
    b'        "      \\"unit\\": \\"operations\\",",\n'
    b'        "      \\"used\\": 9000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 1000000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"neon\\",",\n'
    b'        "      \\"ratio\\": 0.97,",\n'
    b'        "      \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 970000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"unknown\\",",\n'
    b'        "      \\"basis\\": null,",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 100,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"compute\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"neon\\",",\n'
    b'        "      \\"ratio\\": null,",\n'
    b'        "      \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "      \\"unit\\": \\"cu-hours\\",",\n'
    b'        "      \\"used\\": null",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 5000000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"network-transfer\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"neon\\",",\n'
    b'        "      \\"ratio\\": 1.2,",\n'
    b'        "      \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 6000000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"ok\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": true,",\n'
    b'        "      \\"limit\\": 10,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"branches\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"neon\\",",\n'
    b'        "      \\"ratio\\": 0.5,",\n'
    b'        "      \\"source\\": \\"https://neon.com/docs/introduction/plans\\",",\n'
    b'        "      \\"unit\\": \\"branches\\",",\n'
    b'        "      \\"used\\": 5.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"info\\",",\n'
    b'        "      \\"basis\\": \\"lower-bound\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 5368709120,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"row-storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": 0.72,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/\\"'
    b',",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 3865470566.3999996",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"restrict-large\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 5368709120,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"columnar-storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": 0.9,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/\\"'
    b',",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 4831838208.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 50000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"request-units\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": 0.97,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/\\"'
    b',",\n'
    b'        "      \\"unit\\": \\"request-units\\",",\n'
    b'        "      \\"used\\": 48500000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"unknown\\",",\n'
    b'        "      \\"basis\\": null,",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 400,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"connections\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": null,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/serverless-limitations'
    b'/\\",",\n'
    b'        "      \\"unit\\": \\"connections\\",",\n'
    b'        "      \\"used\\": null",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 500000000.0,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 1.2,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 600000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"ok\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": true,",\n'
    b'        "      \\"limit\\": 500,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"connections\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 0.5,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"connections\\",",\n'
    b'        "      \\"used\\": 250.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"info\\",",\n'
    b'        "      \\"basis\\": \\"lower-bound\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 100,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"operations-per-second\\",",\n'
    b'        "      \\"period\\": \\"second\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 0.72,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"operations\\",",\n'
    b'        "      \\"used\\": 72.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"restrict-large\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10000000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"data-transfer-in\\",",\n'
    b'        "      \\"period\\": \\"rolling-7-days\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 0.9,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 9000000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10000000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"data-transfer-out\\",",\n'
    b'        "      \\"period\\": \\"rolling-7-days\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 0.97,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 9700000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"unknown\\",",\n'
    b'        "      \\"basis\\": null,",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 100,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"databases\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": null,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"databases\\",",\n'
    b'        "      \\"used\\": null",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 500,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"collections\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 1.2,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/reference/free-shared-'
    b'limitations/\\",",\n'
    b'        "      \\"unit\\": \\"collections\\",",\n'
    b'        "      \\"used\\": 600.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"ok\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": true,",\n'
    b'        "      \\"limit\\": 3,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"search-indexes\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"mongodb-atlas\\",",\n'
    b'        "      \\"ratio\\": 0.5,",\n'
    b'        "      \\"source\\": \\"https://www.mongodb.com/docs/atlas/atlas-search/limitatio'
    b'ns/\\",",\n'
    b'        "      \\"unit\\": \\"indexes\\",",\n'
    b'        "      \\"used\\": 1.5",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"info\\",",\n'
    b'        "      \\"basis\\": \\"lower-bound\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10000000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"storage\\",",\n'
    b'        "      \\"period\\": \\"month-average\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\",",\n'
    b'        "      \\"ratio\\": 0.72,",\n'
    b'        "      \\"source\\": \\"https://motherduck.com/pricing/\\",",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 7200000000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"restrict-large\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"compute\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\",",\n'
    b'        "      \\"ratio\\": 0.9,",\n'
    b'        "      \\"source\\": \\"https://motherduck.com/docs/about-motherduck/billing/pric'
    b'ing/\\",",\n'
    b'        "      \\"unit\\": \\"cu-hours\\",",\n'
    b'        "      \\"used\\": 9.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 3,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"users\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\",",\n'
    b'        "      \\"ratio\\": 0.97,",\n'
    b'        "      \\"source\\": \\"https://motherduck.com/docs/about-motherduck/billing/pric'
    b'ing/\\",",\n'
    b'        "      \\"unit\\": \\"users\\",",\n'
    b'        "      \\"used\\": 2.91",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"unknown\\",",\n'
    b'        "      \\"basis\\": null,",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 2,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"service-accounts\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"motherduck\\",",\n'
    b'        "      \\"ratio\\": null,",\n'
    b'        "      \\"source\\": \\"https://motherduck.com/docs/about-motherduck/billing/pric'
    b'ing/\\",",\n'
    b'        "      \\"unit\\": \\"accounts\\",",\n'
    b'        "      \\"used\\": null",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10737418240,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"storage-lifetime\\",",\n'
    b'        "      \\"period\\": \\"lifetime\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\",",\n'
    b'        "      \\"ratio\\": 1.2,",\n'
    b'        "      \\"source\\": \\"https://docs.cloud.google.com/bigquery/docs/sandbox\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 12884901888.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"ok\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": true,",\n'
    b'        "      \\"limit\\": 1099511627776,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"query-bytes\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"bigquery\\",",\n'
    b'        "      \\"ratio\\": 0.5,",\n'
    b'        "      \\"source\\": \\"https://docs.cloud.google.com/bigquery/docs/sandbox\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 549755813888.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"info\\",",\n'
    b'        "      \\"basis\\": \\"lower-bound\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 1073741824,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\",",\n'
    b'        "      \\"ratio\\": 0.72,",\n'
    b'        "      \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 773094113.28",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"restrict-large\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 50000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"document-reads\\",",\n'
    b'        "      \\"period\\": \\"day-pacific\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\",",\n'
    b'        "      \\"ratio\\": 0.9,",\n'
    b'        "      \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"operations\\",",\n'
    b'        "      \\"used\\": 45000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 20000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"document-writes\\",",\n'
    b'        "      \\"period\\": \\"day-pacific\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\",",\n'
    b'        "      \\"ratio\\": 0.97,",\n'
    b'        "      \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"operations\\",",\n'
    b'        "      \\"used\\": 19400.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"unknown\\",",\n'
    b'        "      \\"basis\\": null,",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 20000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"document-deletes\\",",\n'
    b'        "      \\"period\\": \\"day-pacific\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\",",\n'
    b'        "      \\"ratio\\": null,",\n'
    b'        "      \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"operations\\",",\n'
    b'        "      \\"used\\": null",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 10737418240,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"outbound-transfer\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"firestore\\",",\n'
    b'        "      \\"ratio\\": 1.2,",\n'
    b'        "      \\"source\\": \\"https://firebase.google.com/docs/firestore/pricing\\",",'
    b"\n"
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 12884901888.0",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "quota unknown-provider": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [],\n'
    b'      "stderr": [\n'
    b'        "\\"Unknown provider \'nowhere\' in measurements.\\""\n'
    b"      ]\n"
    b"    },\n"
    b'    "quota unknown-metric": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [],\n'
    b'      "stderr": [\n'
    b'        "\\"cloudflare-r2 has no quota named \'nowhere\'.\\""\n'
    b"      ]\n"
    b"    },\n"
    b'    "quota wrong-unit": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [],\n'
    b'      "stderr": [\n'
    b'        "cloudflare-r2 storage must be measured in bytes."\n'
    b"      ]\n"
    b"    },\n"
    b'    "quota negative": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [],\n'
    b'      "stderr": [\n'
    b'        "cloudflare-r2 storage cannot be negative."\n'
    b"      ]\n"
    b"    },\n"
    b'    "quota duplicate": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [],\n'
    b'      "stderr": [\n'
    b'        "Duplicate measurement for cloudflare-r2 storage."\n'
    b"      ]\n"
    b"    },\n"
    b'    "quota valid tidb-starter": {\n'
    b'      "exit": 0,\n'
    b'      "stdout": [\n'
    b'        "{",\n'
    b'        "  \\"assessments\\": [",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"info\\",",\n'
    b'        "      \\"basis\\": \\"lower-bound\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 5368709120,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"row-storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": 0.72,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/\\"'
    b',",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 3865470566.3999996",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"restrict-large\\",",\n'
    b'        "      \\"basis\\": \\"estimated\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 5368709120,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"columnar-storage\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": 0.9,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/\\"'
    b',",\n'
    b'        "      \\"unit\\": \\"bytes\\",",\n'
    b'        "      \\"used\\": 4831838208.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"stop-non-essential\\",",\n'
    b'        "      \\"basis\\": \\"measured\\",",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 50000000,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"request-units\\",",\n'
    b'        "      \\"period\\": \\"month\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": 0.97,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/tidb-cloud-billing/\\"'
    b',",\n'
    b'        "      \\"unit\\": \\"request-units\\",",\n'
    b'        "      \\"used\\": 48500000.0",\n'
    b'        "    },",\n'
    b'        "    {",\n'
    b'        "      \\"action\\": \\"unknown\\",",\n'
    b'        "      \\"basis\\": null,",\n'
    b'        "      \\"confirms_capacity\\": false,",\n'
    b'        "      \\"limit\\": 400,",\n'
    b'        "      \\"measured_at\\": \\"2026-12-01T00:00:00Z\\",",\n'
    b'        "      \\"method\\": \\"example\\",",\n'
    b'        "      \\"metric\\": \\"connections\\",",\n'
    b'        "      \\"period\\": \\"instant\\",",\n'
    b'        "      \\"provider\\": \\"tidb-starter\\",",\n'
    b'        "      \\"ratio\\": null,",\n'
    b'        "      \\"source\\": \\"https://docs.pingcap.com/tidbcloud/serverless-limitations'
    b'/\\",",\n'
    b'        "      \\"unit\\": \\"connections\\",",\n'
    b'        "      \\"used\\": null",\n'
    b'        "    }",\n'
    b'        "  ]",\n'
    b'        "}"\n'
    b"      ],\n"
    b'      "stderr": []\n'
    b"    },\n"
    b'    "quota --provider nowhere": {\n'
    b'      "exit": 2,\n'
    b'      "stdout": [],\n'
    b'      "stderr": [\n'
    b'        "usage: data-platform-lab config quota [-h] [--measurements MEASUREMENTS] '
    b"[--provider {biglake,bigquery,cloudflare-r2,firestore,gcs,mongodb,mongodb-atlas,motherduc"
    b'k,neon,pubsub,tidb-starter}]",\n'
    b'        "data-platform-lab config quota: error: argument --provider: invalid choice: '
    b"'nowhere' (choose from biglake, bigquery, cloudflare-r2, firestore, gcs, mongodb, "
    b'mongodb-atlas, motherduck, neon, pubsub, tidb-starter)"\n'
    b"      ]\n"
    b"    }\n"
    b"  },\n"
    b'  "lookups": {\n'
    b'    "provider nowhere": "KeyError: \\"Unknown provider \'nowhere\'; known: biglake, '
    b"bigquery, cloudflare-r2, firestore, gcs, mongodb, mongodb-atlas, motherduck, neon, "
    b'pubsub, tidb-starter.\\"",\n'
    b'    "gate": {\n'
    b'      "essential=False,large=False": "stop-non-essential",\n'
    b'      "essential=False,large=True": "stop-non-essential",\n'
    b'      "essential=True,large=False": "ok",\n'
    b'      "essential=True,large=True": "restrict-large"\n'
    b"    }\n"
    b"  },\n"
    b'  "capability_reports": {\n'
    b'    "tidb-starter": {\n'
    b'      "provider": "tidb-starter",\n'
    b'      "capabilities": {\n'
    b'        "relational-sql": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "verified"\n'
    b"        },\n"
    b'        "transactions": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "skipped"\n'
    b"        },\n"
    b'        "distributed-transactions": {\n'
    b'          "documented": "documented",\n'
    b'          "observed": "skipped"\n'
    b"        },\n"
    b'        "columnar-analytics": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "skipped"\n'
    b"        },\n"
    b'        "json-documents": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "skipped"\n'
    b"        },\n"
    b'        "vector-storage": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "skipped"\n'
    b"        },\n"
    b'        "vector-similarity": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "skipped"\n'
    b"        },\n"
    b'        "vector-index": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "failed"\n'
    b"        },\n"
    b'        "full-text-search": {\n'
    b'          "documented": "verified",\n'
    b'          "observed": "skipped"\n'
    b"        }\n"
    b"      },\n"
    b'      "probes": [\n'
    b"        {\n"
    b'          "capability": "relational-sql",\n'
    b'          "probe": "probe-0",\n'
    b'          "status": "verified",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 1105,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "vector-index",\n'
    b'          "probe": "probe-1",\n'
    b'          "status": "failed",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 1105,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "full-text-search",\n'
    b'          "probe": "probe-2",\n'
    b'          "status": "skipped",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 1105,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        }\n"
    b"      ]\n"
    b"    },\n"
    b'    "motherduck": {\n'
    b'      "provider": "motherduck",\n'
    b'      "server": {\n'
    b'        "version": "example"\n'
    b"      },\n"
    b'      "capabilities": {\n'
    b'        "relational-sql": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "verified"\n'
    b"        },\n"
    b'        "transactions": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "columnar-analytics": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "json-documents": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "vector-storage": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "vector-similarity": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "vector-index": {\n'
    b'          "documented": "unknown",\n'
    b'          "probe": "failed"\n'
    b"        },\n"
    b'        "full-text-search": {\n'
    b'          "documented": "unknown",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "document-store": {\n'
    b'          "documented": "unsupported",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "hybrid-execution": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "iceberg-tables": {\n'
    b'          "documented": "documented",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "ducklake-tables": {\n'
    b'          "documented": "documented",\n'
    b'          "probe": "skipped"\n'
    b"        }\n"
    b"      },\n"
    b'      "probes": [\n'
    b"        {\n"
    b'          "capability": "relational-sql",\n'
    b'          "probe": "probe-0",\n'
    b'          "status": "verified",\n'
    b'          "detail": "example",\n'
    b'          "error_kind": "Kind",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "vector-index",\n'
    b'          "probe": "probe-1",\n'
    b'          "status": "failed",\n'
    b'          "detail": "example",\n'
    b'          "error_kind": "Kind",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "full-text-search",\n'
    b'          "probe": "probe-2",\n'
    b'          "status": "skipped",\n'
    b'          "detail": "example",\n'
    b'          "error_kind": "Kind",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        }\n"
    b"      ],\n"
    b'      "investigations": {\n'
    b'        "note": "example"\n'
    b"      }\n"
    b"    },\n"
    b'    "google": {\n'
    b'      "status": "failed",\n'
    b'      "capabilities": {\n'
    b'        "bigquery": {\n'
    b'          "relational-sql": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "verified"\n'
    b"          },\n"
    b'          "transactions": {\n'
    b'            "documented": "unsupported",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "columnar-analytics": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "json-documents": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "full-text-search": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "failed"\n'
    b"          },\n"
    b'          "document-store": {\n'
    b'            "documented": "unsupported",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "iceberg-tables": {\n'
    b'            "documented": "unsupported",\n'
    b'            "probe": "not probed"\n'
    b"          }\n"
    b"        },\n"
    b'        "firestore": {\n'
    b'          "relational-sql": {\n'
    b'            "documented": "unsupported",\n'
    b'            "probe": "verified"\n'
    b"          },\n"
    b'          "transactions": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "json-documents": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "full-text-search": {\n'
    b'            "documented": "unsupported",\n'
    b'            "probe": "failed"\n'
    b"          },\n"
    b'          "document-store": {\n'
    b'            "documented": "verified",\n'
    b'            "probe": "not probed"\n'
    b"          },\n"
    b'          "change-streams": {\n'
    b'            "documented": "documented",\n'
    b'            "probe": "not probed"\n'
    b"          }\n"
    b"        }\n"
    b"      },\n"
    b'      "probes": [\n'
    b"        {\n"
    b'          "service": "bigquery",\n'
    b'          "capability": "relational-sql",\n'
    b'          "probe": "bigquery-0",\n'
    b'          "status": "verified",\n'
    b'          "detail": "example",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "service": "bigquery",\n'
    b'          "capability": "vector-index",\n'
    b'          "probe": "bigquery-1",\n'
    b'          "status": "refused",\n'
    b'          "detail": "example",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "service": "bigquery",\n'
    b'          "capability": "full-text-search",\n'
    b'          "probe": "bigquery-2",\n'
    b'          "status": "failed",\n'
    b'          "detail": "example",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "service": "firestore",\n'
    b'          "capability": "relational-sql",\n'
    b'          "probe": "firestore-0",\n'
    b'          "status": "verified",\n'
    b'          "detail": "example",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "service": "firestore",\n'
    b'          "capability": "vector-index",\n'
    b'          "probe": "firestore-1",\n'
    b'          "status": "refused",\n'
    b'          "detail": "example",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "service": "firestore",\n'
    b'          "capability": "full-text-search",\n'
    b'          "probe": "firestore-2",\n'
    b'          "status": "failed",\n'
    b'          "detail": "example",\n'
    b'          "elapsed_ms": 0.0\n'
    b"        }\n"
    b"      ],\n"
    b'      "failed_probes": [\n'
    b'        "bigquery-2",\n'
    b'        "firestore-2"\n'
    b"      ]\n"
    b"    },\n"
    b'    "mongodb-atlas": {\n'
    b'      "provider": "mongodb-atlas",\n'
    b'      "server": {\n'
    b'        "version": "example"\n'
    b"      },\n"
    b'      "capabilities": {\n'
    b'        "relational-sql": {\n'
    b'          "documented": "unsupported",\n'
    b'          "probe": "verified"\n'
    b"        },\n"
    b'        "transactions": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "json-documents": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "vector-storage": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "vector-similarity": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "vector-index": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "failed"\n'
    b"        },\n"
    b'        "full-text-search": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "document-store": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "change-streams": {\n'
    b'          "documented": "verified",\n'
    b'          "probe": "skipped"\n'
    b"        }\n"
    b"      },\n"
    b'      "probes": [\n'
    b"        {\n"
    b'          "capability": "relational-sql",\n'
    b'          "probe": "probe-0",\n'
    b'          "status": "verified",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 2,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "vector-index",\n'
    b'          "probe": "probe-1",\n'
    b'          "status": "failed",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 2,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "full-text-search",\n'
    b'          "probe": "probe-2",\n'
    b'          "status": "skipped",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 2,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        }\n"
    b"      ]\n"
    b"    },\n"
    b'    "mongodb": {\n'
    b'      "provider": "mongodb",\n'
    b'      "server": {\n'
    b'        "version": "example"\n'
    b"      },\n"
    b'      "capabilities": {\n'
    b'        "relational-sql": {\n'
    b'          "documented": "unknown",\n'
    b'          "probe": "verified"\n'
    b"        },\n"
    b'        "vector-index": {\n'
    b'          "documented": "unknown",\n'
    b'          "probe": "failed"\n'
    b"        },\n"
    b'        "full-text-search": {\n'
    b'          "documented": "unknown",\n'
    b'          "probe": "skipped"\n'
    b"        },\n"
    b'        "document-store": {\n'
    b'          "documented": "documented",\n'
    b'          "probe": "skipped"\n'
    b"        }\n"
    b"      },\n"
    b'      "probes": [\n'
    b"        {\n"
    b'          "capability": "relational-sql",\n'
    b'          "probe": "probe-0",\n'
    b'          "status": "verified",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 2,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "vector-index",\n'
    b'          "probe": "probe-1",\n'
    b'          "status": "failed",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 2,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        },\n"
    b"        {\n"
    b'          "capability": "full-text-search",\n'
    b'          "probe": "probe-2",\n'
    b'          "status": "skipped",\n'
    b'          "detail": "example",\n'
    b'          "error_code": 2,\n'
    b'          "elapsed_ms": 0.0\n'
    b"        }\n"
    b"      ]\n"
    b"    }\n"
    b"  },\n"
    b'  "probe_vectors": {\n'
    b'    "mongodb": "758f920ae3cb6590b2b75c3d45853aa67a21f51897a58cf06bd55058e0093039",\n'
    b'    "motherduck results": [\n'
    b"      [\n"
    b'        "vector-storage",\n'
    b'        "double-arrays",\n'
    b'        "failed",\n'
    b'        "stored vectors differ from the source"\n'
    b"      ]\n"
    b"    ],\n"
    b'    "motherduck statements": "c2e52a2dbcd81c147e37b15eab4b72c42a7caea739a4b1d6de97979aa0b'
    b'964b9"\n'
    b"  },\n"
    b'  "pins": {\n'
    b'    "add_pin_arguments": "~/.cache/data-platform-lab/research",\n'
    b'    "motherduck.cli.DEFAULT_CACHE": "~/.cache/data-platform-lab/research",\n'
    b'    "tidb publish": {\n'
    b'      "run": {\n'
    b'        "exit": 4,\n'
    b'        "stdout": [\n'
    b'          "{\\"error\\": \\"Refused by the example resolver.\\", \\"status\\": '
    b'\\"failed\\"}"\n'
    b"        ],\n"
    b'        "stderr": []\n'
    b"      },\n"
    b'      "resolver": [\n'
    b"        [\n"
    b'          "example.observations",\n'
    b'          "cccc",\n'
    b'          "0000",\n'
    b'          "cache",\n'
    b'          "~/.cache/data-platform-lab/research"\n'
    b"        ]\n"
    b"      ]\n"
    b"    },\n"
    b'    "mongodb publish": {\n'
    b'      "run": {\n'
    b'        "exit": 4,\n'
    b'        "stdout": [\n'
    b'          "{\\"error\\": \\"Refused by the example resolver.\\", \\"status\\": '
    b'\\"failed\\"}"\n'
    b"        ],\n"
    b'        "stderr": []\n'
    b"      },\n"
    b'      "resolver": [\n'
    b"        [\n"
    b'          "example.observations",\n'
    b'          "cccc",\n'
    b'          "0000",\n'
    b'          "cache",\n'
    b'          "~/.cache/data-platform-lab/research"\n'
    b"        ]\n"
    b"      ]\n"
    b"    },\n"
    b'    "motherduck publish": {\n'
    b'      "run": {\n'
    b'        "exit": 4,\n'
    b'        "stdout": [\n'
    b'          "{\\"error\\": \\"Refused by the example resolver.\\", \\"status\\": '
    b'\\"failed\\"}"\n'
    b"        ],\n"
    b'        "stderr": []\n'
    b"      },\n"
    b'      "resolver": [\n'
    b"        [\n"
    b'          "example.observations",\n'
    b'          "cccc",\n'
    b'          "0000",\n'
    b'          "cache",\n'
    b'          "~/.cache/data-platform-lab/research"\n'
    b"        ]\n"
    b"      ]\n"
    b"    },\n"
    b'    "motherduck query": {\n'
    b'      "run": {\n'
    b'        "exit": 4,\n'
    b'        "stdout": [\n'
    b'          "{\\"error\\": \\"Refused by the example resolver.\\", \\"status\\": '
    b'\\"failed\\"}"\n'
    b"        ],\n"
    b'        "stderr": []\n'
    b"      },\n"
    b'      "resolver": [\n'
    b"        [\n"
    b'          "example.observations",\n'
    b'          "cccc",\n'
    b'          "0000",\n'
    b'          "cache",\n'
    b'          "~/.cache/data-platform-lab/research"\n'
    b"        ]\n"
    b"      ]\n"
    b"    },\n"
    b'    "bigquery publish": {\n'
    b'      "run": {\n'
    b'        "exit": 2,\n'
    b'        "stdout": [\n'
    b'          "{\\"error\\": \\"BigQuery settings are incomplete, invalid or '
    b'conflicting.\\", \\"invalid\\": [], \\"missing\\": [\\"GOOGLE_CLOUD_PROJECT\\", '
    b'\\"GOOGLE_CLOUD_PROJECT_NUMBER\\", \\"BIGQUERY_DATASET\\", \\"BIGQUERY_LOCATION\\"], '
    b'\\"status\\": \\"failed\\"}"\n'
    b"        ],\n"
    b'        "stderr": []\n'
    b"      },\n"
    b'      "resolver": []\n'
    b"    },\n"
    b'    "firestore publish": {\n'
    b'      "run": {\n'
    b'        "exit": 2,\n'
    b'        "stdout": [\n'
    b'          "{\\"error\\": \\"Firestore settings are incomplete or invalid.\\", '
    b'\\"invalid\\": [], \\"missing\\": [\\"GOOGLE_CLOUD_PROJECT\\", '
    b'\\"GOOGLE_CLOUD_PROJECT_NUMBER\\", \\"FIRESTORE_LOCATION\\"], \\"status\\": '
    b'\\"failed\\"}"\n'
    b"        ],\n"
    b'        "stderr": []\n'
    b"      },\n"
    b'      "resolver": []\n'
    b"    }\n"
    b"  }\n"
    b"}"
)


# ---------------------------------------------------------------------------
# Same objects through either path
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("lab_name", "connectors_name"), sorted(ALIASED.items()))
def test_copied_module_is_the_connectors_module(lab_name: str, connectors_name: str) -> None:
    module = _connectors(connectors_name)
    assert _lab(lab_name) is module
    parent, _, child = f"data_platform_lab.{lab_name}".rpartition(".")
    assert getattr(importlib.import_module(parent), child) is module


@pytest.mark.parametrize(("lab_name", "attribute"), PATCHED)
def test_patching_through_the_lab_path_reaches_the_connectors_code(
    lab_name: str, attribute: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    replacement = object()
    monkeypatch.setattr(_lab(lab_name), attribute, replacement)
    assert getattr(_connectors(ALIASED[lab_name]), attribute) is replacement


def test_the_shared_cli_state_lives_in_the_connectors_modules() -> None:
    main = importlib.import_module("data_platform_lab.cli.main")
    source, export = _lab("publishing.source"), _lab("analytical.export")
    support, motherduck = _connectors("cli.support"), _connectors("cli.motherduck")
    for command, module, name in (
        ("config", "cli.config", "main"),
        ("tidb", "cli.tidb", "main"),
        ("mongodb", "cli.mongodb", "main"),
        ("motherduck", "cli.motherduck", "main"),
        ("gcp", "cli.google", "gcp_main"),
        ("bigquery", "cli.google", "bigquery_main"),
        ("firestore", "cli.google", "firestore_main"),
    ):
        assert main._COMMANDS[command] is getattr(_connectors(module), name), command
    previous = _lab("publishing.cli_support").install_source_resolver(None)
    exporter = _lab("motherduck.cli").install_parquet_exporter(None)
    try:
        assert previous is source.resolve_pinned_source
        assert exporter is export.export_parquet
        assert support._resolver is None and motherduck._exporter is None
    finally:
        _lab("publishing.cli_support").install_source_resolver(previous)
        _lab("motherduck.cli").install_parquet_exporter(exporter)
    assert support._resolver is source.resolve_pinned_source
    assert motherduck._exporter is export.export_parquet


# ---------------------------------------------------------------------------
# The lab's start-up values and providers
# ---------------------------------------------------------------------------


def test_the_lab_keeps_its_own_start_up_values() -> None:
    assert _connectors("cli.support").DEFAULT_CACHE == LAB_CACHE
    assert _lab("publishing.cli_support").DEFAULT_CACHE == LAB_CACHE
    assert _lab("motherduck.cli").DEFAULT_CACHE == LAB_CACHE
    assert _connectors("document.mongodb.capabilities").VECTOR_SEED == "dpl-mongodb"
    assert _connectors("analytical.motherduck.capabilities").VECTOR_SEED == "dpl-motherduck"
    assert _connectors("relational.tidb.settings").DEFAULT_DATABASE == "data_platform_lab"


def test_the_lab_registers_its_providers_in_order() -> None:
    registry = _connectors("providers.registry")
    providers = _lab("config.providers")
    registered = registry.registry()
    assert list(registered) == list(providers.PROVIDERS)
    assert all(registered[key] is item for key, item in providers.PROVIDERS.items())
    assert providers.provider is registry.provider
    assert providers.providers_for is registry.providers_for
    assert providers.assess is registry.assess


# ---------------------------------------------------------------------------
# Every public name from before the change is still exposed
# ---------------------------------------------------------------------------


def test_public_names_cover_every_aliased_module() -> None:
    assert set(BASE_PUBLIC_NAMES) == {f"data_platform_lab.{name}" for name in ALIASED}


@pytest.mark.parametrize("module_name", sorted(BASE_PUBLIC_NAMES))
def test_every_public_name_from_before_the_change_is_still_exposed(module_name: str) -> None:
    module = importlib.import_module(module_name)
    missing = sorted(set(BASE_PUBLIC_NAMES[module_name]) - set(dir(module)))
    assert missing == []


# ---------------------------------------------------------------------------
# Same bytes as the pre-shim code
# ---------------------------------------------------------------------------


def test_reports_match_the_pre_shim_code() -> None:
    assert connectors_020_report() == REPORT


def test_the_configuration_cli_still_runs_as_a_script(tmp_path: Path) -> None:
    src = Path(importlib.import_module("data_platform_lab").__file__ or "").parents[1]
    report = json.loads(connectors_020_report())
    path = os.pathsep.join(filter(None, (str(src), os.environ.get("PYTHONPATH"))))
    environ = {**os.environ, "PYTHONPATH": path, "COLUMNS": "100"}
    completed = subprocess.run(
        [sys.executable, "-m", "data_platform_lab.config.cli", "providers"],
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
        env=environ,
    )
    assert completed.stdout.splitlines() == report["config"]["providers"]["stdout"]
