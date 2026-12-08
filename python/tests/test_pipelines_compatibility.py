"""The lab's aliases of data-platform-pipelines keep their behaviour (ADR 0004).

The lab modules listed under data-platform-pipelines in ``docs/architecture/deprecations.md``
are now the pipelines modules. These tests show that:

* every module pipelines copied is, at runtime, the pipelines module itself, so classes,
  exceptions and module globals agree whichever path a caller imports, and an attribute patched
  through the lab path reaches the pipelines code;
* the modules the lab keeps for now (``DEFERRED``) are still the lab's own code;
* every public name each aliased module exposed before the change is still exposed, but for the
  driver and web-framework names (``DROPPED_NAMES``) that the pipelines modules import only
  where they use them;
* the lab's command table runs the pipelines mains under the lab's command names, the lab paths
  still run as scripts, and the registrations the lab's package root makes still hold;
* the SQL the pipelines modules load is the SQL the lab's modules loaded;
* the help texts and usage errors of every aliased command, and the JSON output of the commands
  that run offline over temporary local fixtures (registry ingestion, the dataset-service
  migrations through a stand-in connection, the ONS pay refresh, load, transform, monitor,
  curation, publication plan, history, status and comparison, and the research refresh), are the
  bytes the pre-shim code produced.

The frozen names and bytes below were derived from the pre-shim code at ``25de60c`` (the lab's
main branch before this change) by running the helpers in this file against it, in its own
environment, not written by hand. Public names are the names without a leading underscore that a
module has when imported alone in a fresh interpreter, less the names its source binds by
importing from the standard library. The part of the report whose bytes depend on the Parquet
writers (DuckDB 2.0.1 and pyarrow 26.0.1, the lock's) is compared only under those versions.
Every fixture is synthetic; no settings file is read and no network is used.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib
import importlib.metadata
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Callable, Iterator
from dataclasses import fields, is_dataclass
from datetime import UTC, date, datetime, timedelta, tzinfo
from functools import partial
from pathlib import Path
from types import ModuleType
from typing import Any, NamedTuple, Self
from unittest.mock import patch

import pytest

# This module checks the deprecated lab paths themselves, so it imports them on purpose.
pytestmark = pytest.mark.filterwarnings(
    "ignore::data_platform_lab._deprecation.LabAliasDeprecationWarning"
)

# Lab module -> the pipelines module that is now its code, by pipelines change.
ALIASED = {
    # P6-1
    "ingestion.registry_handoff": "registry.handoff",
    "ingestion.registry_fetch": "registry.fetch",
    "ingestion.registry_cli": "registry.cli",
    "orchestration.local_run_guard": "orchestration.run_guard",
    "serving.postgres_service": "serving.postgres_service",
    "serving.postgres_service_cli": "serving.postgres_service_cli",
    # P6-2
    "ingestion.gdp_resilience_batch": "gdp_resilience.bronze",
    "curation.gdp_silver_decode": "gdp_resilience.decode",
    "curation.gdp_silver": "gdp_resilience.silver",
    "curation.gdp_silver_cli": "gdp_resilience.silver_cli",
    "curation.gdp_gold": "gdp_resilience.gold",
    "curation.gdp_gold_cli": "gdp_resilience.gold_cli",
    # P6-3
    "serving.gdp_postgres": "gdp_resilience.postgres",
    "serving.gdp_postgres_cli": "gdp_resilience.postgres_cli",
    "serving.gdp_reader": "gdp_resilience.reader",
    "serving.gdp_reader_api": "gdp_resilience.reader_api",
    "serving.gdp_reader_cli": "gdp_resilience.reader_cli",
    "orchestration.gdp_deploy": "gdp_resilience.deploy",
    "orchestration.gdp_deploy_cli": "gdp_resilience.deploy_cli",
    # P6-4
    "curation.ons_pay": "ons_pay.curation",
    "curation.ons_pay_cli": "ons_pay.curation_cli",
    "serving.catalog": "ons_pay.catalog",
    "orchestration.ons_pay_refresh": "ons_pay.refresh",
    "orchestration.ons_pay_refresh_job": "ons_pay.refresh_job",
    "orchestration.ons_pay_job_preparation": "ons_pay.job_preparation",
    "orchestration.ons_pay_refresh_cli": "ons_pay.refresh_cli",
    "orchestration.ons_pay_transform": "ons_pay.transform",
    "orchestration.ons_pay_transform_cli": "ons_pay.transform_cli",
    "observability.ons_pay_batch_audit": "ons_pay.monitoring.batch_audit",
    "observability.ons_pay_transform_audits": "ons_pay.monitoring.transform_audits",
    "observability.ons_pay_monitor": "ons_pay.monitoring.monitor",
    "observability.ons_pay_monitor_cli": "ons_pay.monitoring.monitor_cli",
    "observability.ons_pay_job_status": "ons_pay.monitoring.job_status",
    "observability.ons_pay_job_status_cli": "ons_pay.monitoring.job_status_cli",
    "observability.ons_pay_load_verification": "ons_pay.monitoring.load_verification",
    "observability.ons_pay_load_verification_cli": "ons_pay.monitoring.load_verification_cli",
    # P6-5a
    "serving.publish_plan": "ons_pay.publish_plan",
    "serving.publish_plan_cli": "ons_pay.publish_plan_cli",
    "serving.publish_sinks": "ons_pay.publish_sinks",
    "serving.publish_reconcile": "ons_pay.publish_reconcile",
    "serving.publish_gate": "ons_pay.publish_gate",
    "serving.publish_evidence": "ons_pay.publish_evidence",
    "serving.publish_evidence_cli": "ons_pay.publish_evidence_cli",
    "serving.publish_cli": "ons_pay.publish_cli",
    "observability.ons_pay_publication_status": "ons_pay.monitoring.publication_status",
    "observability.ons_pay_publication_status_cli": "ons_pay.monitoring.publication_status_cli",
    # P6-5b
    "serving.postgres_catalog": "ons_pay.postgres_catalog",
    "serving.api": "ons_pay.api",
    "serving.cli": "ons_pay.serving_cli",
    "serving.ons_pay_compare": "ons_pay.compare",
    "serving.ons_pay_compare_cli": "ons_pay.compare_cli",
    "serving.release_store": "ons_pay.release_store",
    # P6-6
    "observability.ons_pay_release_health": "ons_pay.monitoring.release_health",
    "observability.ons_pay_release_history": "ons_pay.monitoring.release_history",
    "observability.ons_pay_alert_policy": "ons_pay.monitoring.alert_policy",
    "observability.ons_pay_history_alerts": "ons_pay.monitoring.history_alerts",
    "observability.ons_pay_history_replay": "ons_pay.monitoring.history_replay",
    "observability.ons_pay_alert_comparison": "ons_pay.monitoring.alert_comparison",
    "observability.ons_pay_alert_comparison_gate": "ons_pay.monitoring.alert_comparison_gate",
    "serving.release_cli": "ons_pay.release_cli",
    # P6-7
    "orchestration.neon_production": "promotion.neon",
    "orchestration.ons_pay_postgres_cli": "ons_pay.postgres_cli",
    # P6-9
    "orchestration.research_refresh": "research_refresh.refresh",
    "orchestration.research_refresh_cli": "research_refresh.cli",
    "research.adapters": "archive.adapters",
    "research.adapters_cli": "archive.adapters_cli",
}
# Lab modules that pipelines copied but changed on purpose: they stay the lab's own code for now.
# Lab module -> (the pipelines module that differs, why the lab keeps its own).
DEFERRED = {
    "serving.economic_dashboard": (
        "economic_dashboard.bundle",
        "deferred until LAB-3a: pipelines' bundle takes the source repository as a required "
        "argument (--source-repository), where the lab's names the lab repository itself",
    ),
    "research.definitions": (
        "archive.definitions",
        "pipelines' module defines its own register() where the lab's re-exports the lakehouse's "
        "models_v1.register, which the lab's lakehouse compatibility tests check",
    ),
}
# Module globals the lab's tests patch through a lab path, and those the report fixes.
PATCHED = (
    ("curation.gdp_gold_cli", "materialize_gold"),
    ("curation.gdp_gold_cli", "prepare_gold"),
    ("curation.ons_pay", "import_module"),
    ("orchestration.gdp_deploy", "S3BlobStore"),
    ("orchestration.gdp_deploy_cli", "prepare_deployment"),
    ("orchestration.gdp_deploy_cli", "preview_sources"),
    ("orchestration.research_refresh", "curate"),
    ("orchestration.research_refresh_cli", "_store"),
    ("orchestration.research_refresh_cli", "open_registry_mirror"),
    ("serving.api", "create_app"),
    ("serving.cli", "import_module"),
    ("serving.postgres_service_cli", "_neon_connection_urls"),
    ("serving.postgres_service_cli", "verify_service"),
    ("serving.publish_cli", "importlib"),
    ("serving.publish_gate", "accept_publication"),
    ("serving.publish_plan", "_id"),
    ("serving.publish_sinks", "validate_publishing_plan"),
    ("serving.release_store", "ReleaseStore"),
    ("serving.release_store", "os"),
    ("serving.postgres_catalog", "reconcile_postgres"),
    ("observability.ons_pay_release_history", "os"),
    ("orchestration.ons_pay_postgres_cli", "refresh_ons_pay"),
    ("orchestration.ons_pay_postgres_cli", "LocalBlobStore"),
    ("orchestration.ons_pay_postgres_cli", "_postgres_address"),
    ("orchestration.ons_pay_postgres_cli", "_apply"),
    ("orchestration.ons_pay_postgres_cli", "S3Storage"),
    ("serving.publish_evidence", "os"),
    ("serving.publish_evidence", "_sync_directory"),
    ("ingestion.registry_handoff", "datetime"),
    ("ingestion.registry_handoff", "uuid4"),
    ("curation.ons_pay", "datetime"),
    ("curation.ons_pay", "uuid4"),
    ("orchestration.ons_pay_refresh", "time"),
    ("orchestration.ons_pay_transform", "time"),
    ("observability.ons_pay_monitor", "datetime"),
    ("observability.ons_pay_publication_status", "datetime"),
    ("serving.publish_cli", "time"),
)
# The lab's command names -> the module whose ``main`` each one runs.
COMMANDS = {
    "registry-ingest": "ingestion.registry_cli",
    "postgres-service": "serving.postgres_service_cli",
    "gdp-resilience-ingest": "ingestion.gdp_resilience_batch",
    "gdp-resilience-silver": "curation.gdp_silver_cli",
    "gdp-resilience-gold": "curation.gdp_gold_cli",
    "gdp-resilience-postgres": "serving.gdp_postgres_cli",
    "gdp-resilience-serve": "serving.gdp_reader_cli",
    "gdp-resilience-deploy": "orchestration.gdp_deploy_cli",
    "ons-pay-curate": "curation.ons_pay_cli",
    "ons-pay-refresh": "orchestration.ons_pay_refresh_cli",
    "ons-pay-transform": "orchestration.ons_pay_transform_cli",
    "ons-pay-monitor": "observability.ons_pay_monitor_cli",
    "ons-pay-job-status": "observability.ons_pay_job_status_cli",
    "ons-pay-load-verify": "observability.ons_pay_load_verification_cli",
    "ons-pay-publish": "serving.publish_cli",
    "ons-pay-publish-plan": "serving.publish_plan_cli",
    "ons-pay-publication-history": "serving.publish_evidence_cli",
    "ons-pay-publication-status": "observability.ons_pay_publication_status_cli",
    "ons-pay-serve": "serving.cli",
    "ons-pay-compare": "serving.ons_pay_compare_cli",
    "research-refresh": "orchestration.research_refresh_cli",
    "ons-pay-release": "serving.release_cli",
    "neon-production": "orchestration.neon_production",
    "ons-pay-postgres": "orchestration.ons_pay_postgres_cli",
}
ENVIRON = frozenset(
    {
        "postgres-service",
        "gdp-resilience-postgres",
        "gdp-resilience-deploy",
        "ons-pay-publish",
        "research-refresh",
        "neon-production",
    }
)
"""Commands whose ``main`` takes its settings as ``environ``; the report gives them none."""
SCRIPTS = tuple(sorted(set(COMMANDS) - {"postgres-service", "ons-pay-postgres"}))
"""Commands whose lab module runs ``main`` as a script (postgres_service_cli and
ons_pay_postgres_cli never did)."""


def _lab(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lab.{name}")


def _pipelines(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_pipelines.{name}")


# ---------------------------------------------------------------------------
# The helpers that produced the frozen reports from the pre-shim code
# ---------------------------------------------------------------------------

CLI_ENVIRONMENT = {"COLUMNS": "1000", "PYTHON_COLORS": "0", "NO_COLOR": "1", "FORCE_COLOR": None}
"""Process settings while a command runs: argparse never wraps and never uses colour."""
SETTINGS = ("DPL_", "AWS_", "ONS_PAY_", "NEON_", "PG", "MONGODB_", "R2_", "DATABASE_URL")
"""Prefixes of the variables the commands read settings or credentials from; unset in reports."""
PROG = "example-command"
"""The program name of the parsers that take theirs from the process."""
START = datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)
"""The fixed clock's origin; its first reading is one second later."""
AT = START - timedelta(days=1)
COMMIT_TIME = 1767225600
"""2026-01-01T00:00:00Z: the author and committer time of every fixture commit."""
_CHOICES = re.compile(r"\(choose from [^)]*\)")
NEON = ("--db-host", "ep-example-000000.eu-central-1.aws.neon.tech", "--db-name", "example")
"""A direct Neon host of the shape the production target accepts; nothing connects to it."""


def _digest(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


class _Clock(datetime):
    """Stands in for ``datetime`` in the modules under test: each reading is one second on."""

    ticks = 0

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> Self:
        _Clock.ticks += 1
        return cls.fromtimestamp(START.timestamp() + _Clock.ticks, UTC)


class _Ticks:
    """Stands in for ``time``: monotonic clocks that read, and move on, the fixed clock."""

    @staticmethod
    def perf_counter() -> float:
        _Clock.ticks += 1
        return float(_Clock.ticks)

    @staticmethod
    def monotonic() -> float:
        _Clock.ticks += 1
        return float(_Clock.ticks)


class _Ids:
    """Stands in for ``uuid4``: identifiers 1, 2, 3 and so on."""

    calls = 0

    @staticmethod
    def uuid4() -> uuid.UUID:
        _Ids.calls += 1
        return uuid.UUID(int=_Ids.calls)


CLOCKED = (
    "ingestion.registry_handoff",
    "curation.ons_pay",
    "orchestration.ons_pay_refresh",
    "orchestration.ons_pay_transform",
    "observability.ons_pay_monitor",
    "observability.ons_pay_job_status",
    "observability.ons_pay_load_verification",
    "observability.ons_pay_publication_status",
    "observability.ons_pay_release_health",
    "observability.ons_pay_release_history",
    "observability.ons_pay_history_alerts",
    "serving.publish_cli",
    "serving.release_store",
)
IDENTIFIED = (
    "ingestion.registry_handoff",
    "curation.ons_pay",
    "orchestration.ons_pay_refresh",
    "orchestration.ons_pay_transform",
    "serving.publish_cli",
)
TIMED = ("orchestration.ons_pay_refresh", "orchestration.ons_pay_transform", "serving.publish_cli")


@contextlib.contextmanager
def _patched(target: Any, **values: Any) -> Iterator[None]:
    saved = {name: getattr(target, name) for name in values}
    for name, value in values.items():
        setattr(target, name, value)
    try:
        yield
    finally:
        for name, value in saved.items():
            setattr(target, name, value)


@contextlib.contextmanager
def _fixed() -> Iterator[None]:
    """Fixed clocks, timers and run identifiers, patched through the lab paths."""
    _Clock.ticks = _Ids.calls = 0
    with contextlib.ExitStack() as stack:
        for name in CLOCKED:
            stack.enter_context(_patched(_lab(name), datetime=_Clock))
        for name in IDENTIFIED:
            stack.enter_context(_patched(_lab(name), uuid4=_Ids.uuid4))
        for name in TIMED:
            stack.enter_context(_patched(_lab(name), time=_Ticks))
        yield


class _PosixOs:
    """The ``os`` module, with the ``O_NOFOLLOW`` flag a host without it lacks."""

    O_NOFOLLOW = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(os, name)


@contextlib.contextmanager
def _posix() -> Iterator[None]:
    """Stand-ins, on a host without POSIX locks and directory handles, for those the evidence
    archive takes before it writes: a lock that always succeeds and a directory sync that does
    nothing. Neither changes what the archive writes or reads; on POSIX it runs as it is."""
    if os.name == "posix":
        yield
        return
    lock = ModuleType("fcntl")
    vars(lock).update(LOCK_EX=2, LOCK_UN=8, flock=lambda descriptor, operation: None)
    saved = sys.modules.get("fcntl")
    sys.modules["fcntl"] = lock
    try:
        with contextlib.ExitStack() as stack:
            for name in ("serving.publish_evidence", "serving.release_store"):
                stack.enter_context(
                    _patched(_lab(name), os=_PosixOs(), _sync_directory=lambda path: None)
                )
            yield
    finally:
        if saved is None:
            del sys.modules["fcntl"]
        else:
            sys.modules["fcntl"] = saved


@contextlib.contextmanager
def _report_environment() -> Iterator[Path]:
    """A temporary root, fixed CLI settings and program name, no settings or credentials in the
    environment, and ``<root>/work`` as the working directory; all restored afterwards.

    Python 3.14 argparse names a program "<python> <argv[0]>" when ``__main__`` has a module spec
    (a pytest.exe launcher, python -m pytest); without one it uses argv[0] alone.
    """
    saved = dict(os.environ)
    directory = Path.cwd()
    main = sys.modules["__main__"]
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary).resolve()
        work = root / "work"
        work.mkdir()
        try:
            for name in [name for name in os.environ if name.startswith(SETTINGS)]:
                del os.environ[name]
            for name, value in CLI_ENVIRONMENT.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            os.chdir(work)
            with _patched(sys, argv=[PROG]), _patched(main, __spec__=None):
                yield root
        finally:
            os.chdir(directory)
            for name in set(os.environ) - set(saved):
                del os.environ[name]
            os.environ.update(saved)


def _plain(value: Any) -> Any:
    """``value`` as JSON holds it: dataclasses as objects, tuples and sets as lists, paths as
    POSIX text, and other values JSON lacks as their type and text."""
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: _plain(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    if isinstance(value, set | frozenset):
        return sorted((_plain(item) for item in value), key=partial(json.dumps, sort_keys=True))
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, float) and value != value:
        return "float: nan"
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, datetime):
        return f"datetime: {value.isoformat()}"
    if isinstance(value, date):
        return f"date: {value.isoformat()}"
    return f"{type(value).__name__}: {value}"


class _Neutral:
    """Gives what depends on the run neutral names: the temporary root, and file digests.

    Paths become ``<tmp>/...`` with ``/`` separators, also where JSON escapes them, and ``file:``
    URIs ``file:///<tmp>/...``. A SHA-256 that is the digest of a file in an indexed directory
    becomes ``<sha256 of PATH>``, naming the file it was first seen as: such files hold paths, or
    are JSON that Windows writes with CRLF line ends, so their digests differ per run and per
    platform, but which file each digest names does not. Other digests are kept.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        texts = {str(root), root.as_posix()}
        self.prefixes = [(root.as_uri(), "file:///<tmp>")]
        self.prefixes += [(text, "<tmp>") for text in sorted(texts, key=len, reverse=True)]
        self.names: dict[str, str] = {}

    def index(self, directory: Path) -> None:
        """Name the digest of every file under ``directory`` after the file."""
        if not directory.exists():
            return
        for path in sorted(directory.rglob("*"), key=lambda item: item.as_posix()):
            if path.is_file():
                name = f"<sha256 of {path.relative_to(self.root).as_posix()}>"
                self.names.setdefault(_digest(path.read_bytes()), name)

    def paths(self, text: str) -> str:
        for prefix, name in self.prefixes:
            for depth in (4, 2, 1):
                text = text.replace(prefix.replace("\\", "\\" * depth), name)
        return re.sub(r"<tmp>[^\s'\"]*", lambda match: re.sub(r"\\+", "/", match[0]), text)

    def text(self, text: str) -> str:
        """Text with LF line ends, neutral paths, digests of files named, choices unquoted."""
        text = re.sub(
            r"\"([0-9a-f]{64})\"",
            lambda match: json.dumps(self.names.get(match[1], match[1])),
            self.paths(text.replace("\r\n", "\n")),
        )
        return _CHOICES.sub(lambda match: match[0].replace("'", ""), text)

    def document(self, path: Path) -> str:
        return self.text(path.read_bytes().decode("utf-8"))


def _lines(text: str) -> list[str]:
    """``text`` as lines, with each argparse usage on one line.

    Python versions wrap a long usage differently, and Python 3.12 stopped quoting the choices
    of an invalid-choice error (``_Neutral.text`` unquotes them). Neither comes from the
    commands, so neither is frozen; every other character is.
    """
    lines: list[str] = []
    usage = False
    for line in text.splitlines():
        if usage and line.startswith(" "):
            lines[-1] = f"{lines[-1]} {line.strip()}"
            continue
        usage = line.startswith("usage: ")
        lines.append(line)
    return lines


def _outcome(call: Callable[[], object]) -> Any:
    """What ``call()`` returned, as JSON holds it, or the class and message of what it raised."""
    try:
        return _plain(call())
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def _main(command: str, argv: list[str], environ: dict[str, str] | None = None) -> None:
    main = _lab(COMMANDS[command]).main
    if command in ENVIRON:
        main(argv, environ={} if environ is None else environ)
    else:
        main(argv)


def _output(call: Callable[[], object]) -> tuple[Any, str, str]:
    out, err = io.StringIO(), io.StringIO()
    status: Any = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            call()
        except SystemExit as stop:
            status = stop.code
    return status, out.getvalue(), err.getvalue()


def _run(command: str, argv: list[str], neutral: _Neutral) -> dict[str, Any]:
    """Exit code, standard output and standard error of one command, as lines."""
    status, out, err = _output(partial(_main, command, argv))
    return {
        "exit": status,
        "stdout": _lines(neutral.text(out)),
        "stderr": _lines(neutral.text(err)),
    }


def _captured(
    command: str,
    arguments: tuple[Path | str, ...],
    neutral: _Neutral,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The exit status, stdout and the last line of stderr of one command."""
    argv = [str(argument) for argument in arguments]
    status, out, err = _output(partial(_main, command, argv, environ))
    lines = err.strip().splitlines()
    return {
        "status": status,
        "stdout": neutral.text(out),
        "stderr": neutral.text(lines[-1]) if lines else "",
    }


def _git(root: Path, *args: str, stdin: bytes | None = None) -> str:
    command = ["git", "-C", str(root), *args]
    result = subprocess.run(command, input=stdin, capture_output=True, check=True)
    return result.stdout.decode("utf-8").strip()


def _checkout(root: Path, files: dict[str, bytes], message: str) -> str:
    """A Git checkout of ``files`` whose HEAD is one commit with a fixed identity and time.

    The commit object is written directly, so its SHA depends on nothing but these inputs.
    """
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "core.autocrlf", "false")
    for name, payload in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    _git(root, "add", "--", *files)
    tree = _git(root, "write-tree")
    identity = f"Example <example@example.org> {COMMIT_TIME} +0000"
    body = f"tree {tree}\nauthor {identity}\ncommitter {identity}\n\n{message}\n"
    commit = _git(root, "hash-object", "-t", "commit", "-w", "--stdin", stdin=body.encode())
    _git(root, "update-ref", "HEAD", commit)
    return commit


def _write_json(path: Path, value: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, indent=2).encode("utf-8"))
    return path


def _listing(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): _digest(path.read_bytes())
        for path in sorted(root.rglob("*"), key=lambda item: item.as_posix())
        if path.is_file()
    }


# Help texts and usage errors.


def _usage_report(neutral: _Neutral) -> dict[str, Any]:
    """Each command's refusal of an unknown option, of no arguments where it needs some, and of
    arguments it refuses before any input or output."""
    target = ["--backend", "postgresql", "--target-id"]
    cases: dict[str, list[list[str]]] = {
        "registry-ingest": [[], ["--manifest", "m.json", "--backend", "gcs"]],
        "postgres-service": [["--apply", "--verify"], ["--verify"]],
        "gdp-resilience-ingest": [[]],
        "gdp-resilience-silver": [[]],
        "gdp-resilience-gold": [[]],
        "gdp-resilience-postgres": [[]],
        "gdp-resilience-serve": [[]],
        "gdp-resilience-deploy": [
            [],
            ["publish-all"],
            ["plan"],
            ["init-schema"],
            ["plan", "--sources", "s.json", "--handoff-dir", "h", "--work-root", "w"],
            ["preview", "--sources", "s.json", "--handoff-dir", "h", "--work-root", "w"],
        ],
        "ons-pay-curate": [[]],
        "ons-pay-refresh": [[]],
        "ons-pay-transform": [[]],
        "ons-pay-monitor": [[]],
        "ons-pay-job-status": [[]],
        "ons-pay-load-verify": [[]],
        "ons-pay-publish": [[]],
        "ons-pay-publish-plan": [[]],
        "ons-pay-publication-history": [["--target-id", "Bad"], ["--las", "1"]],
        "ons-pay-publication-status": [[]],
        "ons-pay-serve": [
            ["--port", "0"],
            ["--backend", "postgresql", "--host", "192.0.2.1"],
            ["--backend", "postgresql"],
            [*target, "Bad"],
            [*target, "example-target"],
        ],
        "ons-pay-compare": [[]],
        "research-refresh": [[], ["publish", "--job", "j.json"], ["verify", "--job", "j.json"]],
        "ons-pay-release": [[], ["promote"], ["compare-policies"], ["activate"]],
        "neon-production": [
            [],
            ["plan"],
            ["publish-gdp", *NEON, "--confirm-host", "other.example.neon.tech"],
            ["plan", *NEON, "--confirm-host", NEON[1]],
            ["plan", "--db-host", "db.example.org", "--db-name", "example"],
            ["status", *NEON],
            ["preview-ons", *NEON],
            ["preview-ons", *NEON, "--data-root", "d", "--registry-commit", "a" * 40],
            ["publish-gdp", *NEON, "--confirm-host", NEON[1]],
        ],
        "ons-pay-postgres": [[]],
    }
    return {
        command: [_run(command, argv, neutral) for argv in [["--no-such-option"], *extra]]
        for command, extra in cases.items()
    }


def _neon_report(neutral: _Neutral) -> dict[str, Any]:
    """The production plan, which previews the ONS service and the GDP schema offline."""
    return _run("neon-production", ["plan", *NEON], neutral)


# Registry ingestion: the registry-ingest command over a local checkout.

REPOSITORY = "example-owner/example-registry"
DATASET_ID = "example-events"
RAW = f"datasets/{DATASET_ID}/raw/events.csv"
RAW_BYTES = b"event_id,value\n1,10\n2,20\n"


def _handoff(commit: str) -> dict[str, Any]:
    sha = _digest(RAW_BYTES)
    return {
        "manifest_version": 1,
        "dataset_id": DATASET_ID,
        "title": "Example events",
        "lifecycle_status": "active",
        "registry": {"repository": REPOSITORY, "commit": commit},
        "source": {
            "publisher": "Example publisher",
            "url": "https://example.org/events",
            "snapshot": "2026-11",
            "retrieved_at": "2026-11-30",
        },
        "license": {
            "name": "CC0-1.0",
            "url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "redistribution": "allowed",
        },
        "citation": "Example publisher, Example events (2026)",
        "local_bytes_verified": True,
        "objects": [
            {
                "source_path": RAW,
                "source_uri": f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{RAW}",
                "sha256": sha,
                "role": "raw",
                "format": "csv",
                "storage_key": f"canonical/{DATASET_ID}/{sha}/raw/events.csv",
                "size_bytes": len(RAW_BYTES),
            }
        ],
    }


def _registry_report(scratch: Path, neutral: _Neutral) -> dict[str, Any]:
    """The registry-ingest command: defaults, dry runs, refusals, ingestion and its receipt."""
    registry = scratch / "registry"
    commit = _checkout(registry, {RAW: RAW_BYTES}, "Example registry")
    path = _write_json(scratch / "handoff.json", _handoff(commit))
    objects, receipts = scratch / "objects", scratch / "receipts"
    local = ("--root", objects, "--receipt-dir", receipts)
    fetch = ("--manifest", path, "--fetch", "--registry-repository", REPOSITORY)
    fetch += ("--registry-commit", commit, "--dataset-id", DATASET_ID)
    limits = ("--reuse-verified", "--timeout-seconds", "12.5", "--max-attempts", "3")
    limits += (
        "--retry-delay-seconds",
        "2",
        "--max-object-bytes",
        "100",
        "--max-total-bytes",
        "200",
    )
    run = partial(_captured, "registry-ingest", neutral=neutral)
    parser = _lab("ingestion.registry_cli")._build_parser()
    results: dict[str, Any] = {
        "defaults": _plain(vars(parser.parse_args(["--manifest", "m.json", "--fetch"]))),
        "dry_run": run((*fetch, "--dry-run")),
        "dry_run_limits": run((*fetch, "--dry-run", *limits)),
        "refusals": [
            run(arguments)
            for arguments in (
                ("--manifest", path, "--registry-root", registry, "--dry-run"),
                ("--manifest", path, "--registry-root", registry, "--max-attempts", "2"),
                ("--manifest", path),
                ("--manifest", path, "--fetch", "--unknown", "secret-value"),
                (*fetch[:-1], "Other-Dataset", "--dry-run"),
                ("--manifest", path, "--registry-root", scratch / "missing", *local),
            )
        ],
        "ingest": run(("--manifest", path, "--registry-root", registry, *local)),
        "reingest": run(("--manifest", path, "--registry-root", registry, *local)),
    }
    results["receipts"] = {item.name: neutral.document(item) for item in sorted(receipts.iterdir())}
    results["objects"] = _listing(objects)
    return results


# The dataset service: its migrations, and the postgres-service command on a stand-in connection.


class _Cursor:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self.rows = rows

    def fetchone(self) -> tuple[Any, ...] | None:
        return self.rows[0] if self.rows else None

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self.rows


class _Database:
    """A PostgreSQL connection stand-in that records every statement and answers the checks.

    ``ledger`` holds the rows of ``dpl_curated.schema_migrations``; ``present`` says whether
    the managed relations exist; ``columns`` answers the catalogue's column query per relation.
    """

    def __init__(self, service: Any, *, present: bool = True, locked: bool = True) -> None:
        self.service = service
        self.present = present
        self.locked = locked
        self.ledger: list[tuple[Any, ...]] = []
        self.autocommit = False
        self.info = type("Info", (), {"transaction_status": 0})()
        self.log: list[Any] = []

    def execute(self, query: str, params: Any = None) -> _Cursor:
        self.log.append([query, _plain(params)])
        text = " ".join(query.split())
        answers: tuple[tuple[str, list[tuple[Any, ...]]], ...] = (
            ("SELECT pg_try_advisory_xact_lock", [(self.locked,)]),
            ("SELECT version, name, sha256", list(self.ledger)),
            ("SELECT count(*) FROM unnest", [(4 if self.present else 0,)]),
            ("SELECT rolname", [("dpl_curated_reader",), ("dpl_curated_writer",)]),
            ("SELECT count(*) FROM pg_catalog.pg_constraint", [(1,)]),
            ("SELECT has_table_privilege('dpl_curated_reader'", [(True, False, False)]),
            ("SELECT has_schema_privilege('dpl_curated_reader'", [(True, False)]),
            ("SELECT has_table_privilege('dpl_curated_writer', %s, %s)", [(True,)]),
            (
                "SELECT has_schema_privilege('dpl_curated_writer'",
                [(True, True, True, False, False, False)],
            ),
        )
        if text.startswith("INSERT INTO dpl_curated.schema_migrations"):
            self.ledger.append(tuple(params))
            return _Cursor([])
        if text.startswith("SELECT a.attname"):
            return _Cursor(self._columns(params[0]))
        for start, rows in answers:
            if text.startswith(start):
                return _Cursor(rows)
        return _Cursor([])

    def _columns(self, relation: str) -> list[tuple[Any, ...]]:
        service = self.service
        if relation in service.MANAGED_TABLES:
            return [
                tuple(column)
                for column in service._expected_columns(service.MANAGED_TABLES[relation])
            ]
        if relation == "dpl_curated.publications":
            return [(name, kind, True) for name, kind in service._PUBLICATION_COLUMNS]
        return [
            ("version", "integer", True),
            ("name", "text", True),
            ("sha256", "character(64)", True),
            ("applied_at", "timestamp with time zone", True),
        ]

    def commit(self) -> None:
        self.log.append(["COMMIT", None])

    def rollback(self) -> None:
        self.log.append(["ROLLBACK", None])


def _service_report(neutral: _Neutral) -> dict[str, Any]:
    """Migrations, the preview, the statements of verify and apply, and the command."""
    service = _lab("serving.postgres_service")
    results: dict[str, Any] = {
        "migrations": [
            [item.version, item.name, item.sha256, _digest(item.sql), len(item.sql)]
            for item in service.migrations()
        ],
        "bootstrap_sha256": _digest(service._BOOTSTRAP),
        "preview": _plain(service.preview_service()),
        "managed_tables": _plain(service.MANAGED_TABLES),
    }
    runs: list[Any] = []

    def run(database: _Database, operation: Callable[[Any], Any]) -> None:
        outcome = _outcome(lambda: operation(database))
        runs.append([outcome, len(database.log), _digest(json.dumps(database.log))])

    run(_Database(service, present=False), service.verify_service)
    database = _Database(service)
    run(database, service.apply_migrations)
    run(database, service.apply_migrations)
    run(database, service.verify_service)
    changed = _Database(service)
    changed.ledger.append((1, "0001_curated_dataset_service.sql", "0" * 64))
    run(changed, service.apply_migrations)
    run(changed, service.verify_service)
    run(_Database(service, locked=False), service.apply_migrations)
    automatic = _Database(service)
    automatic.autocommit = True
    run(automatic, service.apply_migrations)
    results["runs"] = runs

    connections: list[Any] = []

    def connect(dsn: str, **options: Any) -> Any:
        connections.append([dsn, sorted(options.items())])
        ready = _Database(service)
        ready.ledger.extend((item.version, item.name, item.sha256) for item in service.migrations())
        return contextlib.nullcontext(ready)

    stub = ModuleType("psycopg")
    stub.__dict__["connect"] = connect
    dsn = {"DPL_POSTGRES_SERVICE_DSN": "postgresql://example@localhost/example"}
    with patch.dict(sys.modules, {"psycopg": stub}):
        results["command"] = [
            _captured("postgres-service", arguments, neutral, environ)
            for arguments, environ in (
                ((), {}),
                (("--verify",), {}),
                (("--apply",), {"DPL_POSTGRES_SERVICE_DSN": " "}),
                (("--verify",), dsn),
                (("--apply",), dsn),
            )
        ]
    results["connections"] = connections
    return results


# GDP resilience: the constants grains and refusals are built from, and a decoded example cube.

A10 = "eurostat-services-energy-time"
WDI = "world-bank-wdi-gdp-resilience-2026-11-26"
DELETE = object()


def _changed(document: Any, keys: tuple[Any, ...], value: Any = DELETE) -> Any:
    """A deep copy of ``document`` with the item at ``keys`` replaced, or removed."""
    copied = copy.deepcopy(document)
    target = copied
    for key in keys[:-1]:
        target = target[key]
    if value is DELETE:
        del target[keys[-1]]
    else:
        target[keys[-1]] = value
    return copied


def _example_cube() -> dict[str, Any]:
    """A Eurostat JSON-stat cube in a different axis order from the A10 table's."""
    dimensions = {
        "unit": ["CP_MEUR", "CLV20_MEUR"],
        "geo": ["PT"],
        "nace_r2": ["C"],
        "na_item": ["B1G"],
        "freq": ["A"],
        "time": ["2000", "2001"],
    }
    return {
        "id": list(dimensions),
        "size": [len(codes) for codes in dimensions.values()],
        "dimension": {
            name: {"category": {"index": {code: i for i, code in enumerate(codes)}}}
            for name, codes in dimensions.items()
        },
        "value": {"0": 0, "1": None, "2": 1.25},
        "status": {"1": "u", "3": "p"},
    }


def _gdp_report() -> dict[str, Any]:
    bronze, decode = _lab("ingestion.gdp_resilience_batch"), _lab("curation.gdp_silver_decode")
    silver, gold = _lab("curation.gdp_silver"), _lab("curation.gdp_gold")
    constants = {
        "bronze": [
            bronze.REPOSITORY,
            bronze.MAX_PLAN_BYTES,
            bronze.MAX_OBJECT_BYTES,
            bronze.MAX_TOTAL_BYTES,
        ],
        "decode": [
            decode.WDI,
            decode.CWON,
            decode.A10,
            decode.A64,
            decode.EUROSTAT,
            decode.WDI_UNITS,
            decode.CWON_UNITS,
            decode.COUNTRIES,
            decode.DIMENSIONS,
            decode.MAX_CELLS,
        ],
        "silver": [
            silver.MODEL_VERSION,
            silver.NULL_MARKER,
            silver.WORLD_BANK_COLUMNS,
            silver.EUROSTAT_COLUMNS,
            silver.WORLD_BANK_KEY,
            silver.EUROSTAT_KEY,
        ],
        "gold": [
            gold.MODEL_VERSION,
            gold.SILVER_VERSION,
            gold.HASH.pattern,
            gold.TABLE_DATASET,
            gold.MODELS,
            gold.SILVER_COUNTS,
        ],
    }
    cube = _example_cube()

    def rows(document: Any, dataset: str = A10, table: str = "nama_10_a10") -> Any:
        payload = json.dumps(document).encode("utf-8")
        file = decode.RawFile("raw/nama_10_a10.json", _digest(payload), payload)
        return _outcome(lambda: list(decode.eurostat_rows(dataset, "a" * 40, table, file)))

    return {
        "constants": _plain(constants),
        "example": rows(cube),
        "refusals": [
            rows(cube, WDI),
            rows(cube, A10, "nama_10_a64"),
            rows(_changed(cube, ("id", 0), "frequency")),
            rows(_changed(cube, ("size", 0), 0)),
            rows(_changed(cube, ("size", 0), True)),
            rows(_changed(cube, ("value",), [1.0])),
            rows(_changed(cube, ("value", "0"), True)),
            rows(_changed(cube, ("status", "1"), 2)),
            rows(_changed(cube, ("dimension", "freq", "category", "index"), {"Q": 0})),
            rows(_changed(cube, ("dimension", "unit", "category", "index"), "CP_MEUR")),
            rows(_changed(cube, ("dimension", "time", "category", "index", "2001"), 0)),
        ],
    }


def pipelines_report() -> bytes:
    """The driver-free report: help texts, usage errors, and offline command output."""
    with _report_environment() as root, _fixed():
        neutral = _Neutral(root)
        registry = root / "registry"
        registry.mkdir()
        report = {
            "help": {name: _run(name, ["--help"], neutral) for name in COMMANDS},
            "usage": _usage_report(neutral),
            "registry": _registry_report(registry, neutral),
            "postgres_service": _service_report(neutral),
            "gdp": _gdp_report(),
            "neon_production": _neon_report(neutral),
        }
        return json.dumps(report, indent=1, ensure_ascii=False).encode("utf-8")


# ONS pay: refresh, load, transform, monitor, job status and curation commands over a checkout.

REGISTRY = "DiogoRibeiro7/data"
"""The public registry the ONS modules accept: its name is hashed into curation receipts."""
DATASET = "ons-gross-median-weekly-pay"
SOURCE_PATH = f"datasets/{DATASET}/raw/gross-median-weekly-pay.csv"
HEADER = (
    "areacd,areanm,geography,indicator,period,observation,measure,unit,lci_95,uci_95,status,notes\n"
)
PAY = "Gross median weekly pay"
FIRST_CSV = (
    HEADER
    + f"A001,Area A,Local Authority District,{PAY},2022-04-01,100,Pounds,£,90,110,,\n"
    + f"A001,Area A,Local Authority District,{PAY},2023-04-01,110,Pounds,£,100,120,,\n"
    + f"A001,Area A,Local Authority District,{PAY},2024-04-01,,Pounds,£,,,x,\n"
    + f"A001,Area A,Local Authority District,{PAY},2025-04-01,130,Pounds,£,120,140,,\n"
    + f"B001,Area B,Local Authority District,{PAY},2022-04-01,200,Pounds,£,,,,\n"
    + f"B001,Area B,Local Authority District,{PAY},2024-04-01,220,Pounds,£,,,,\n"
    + f"R001,Region A,Region,{PAY},2023-04-01,500,Pounds,£,,,,\n"
)
SECOND_CSV = FIRST_CSV.replace("2024-04-01,220,", "2024-04-01,225.5,") + (
    f"B001,Area B,Local Authority District,{PAY},2025-04-01,231,Pounds,£,,,,\n"
)
CANDIDATE_CSV = (
    FIRST_CSV.replace("2022-04-01,100,Pounds,£,90,110,,", "2022-04-01,105,Pounds,£,90,110,,")
    .replace("2024-04-01,,Pounds,£,,,x,", "2024-04-01,140,Pounds,£,,,,")
    .replace(
        f"Area A,Local Authority District,{PAY},2025",
        f"Area Alpha,Local Authority District,{PAY},2025",
    )
    .replace("2022-04-01,200,Pounds,£,,,,", "2022-04-01,,Pounds,£,,,x,")
    .replace(f"B001,Area B,Local Authority District,{PAY},2024-04-01,220,Pounds,£,,,,\n", "")
    + f"C001,Area C,Local Authority District,{PAY},2025-04-01,330,Pounds,£,,,,\n"
)
"""A later vintage: one row added, one removed, a pay value revised, an area renamed, and pay
newly reported for one row and newly missing for another."""
COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
TARGET = "example-target"


class _Source(NamedTuple):
    manifest: Path
    root: Path
    commit: str
    sha256: str


def _source(scratch: Path, name: str, csv_text: str, retrieved_at: str) -> _Source:
    """A pinned checkout of one ONS pay CSV and its registry handoff."""
    payload = csv_text.encode("utf-8-sig")
    root = scratch / f"registry-{name}"
    commit = _checkout(root, {SOURCE_PATH: payload}, f"Example ONS pay, {name}")
    sha = _digest(payload)
    manifest = {
        "manifest_version": 1,
        "dataset_id": DATASET,
        "title": "Example gross median weekly pay",
        "lifecycle_status": "active",
        "registry": {"repository": REGISTRY, "commit": commit},
        "source": {
            "publisher": "Example publisher",
            "url": "https://example.org/weekly-pay",
            "snapshot": f"example-{name}",
            "retrieved_at": retrieved_at,
        },
        "license": {
            "name": "CC0-1.0",
            "url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "redistribution": "allowed",
        },
        "citation": "Example publisher, Example weekly pay (2026)",
        "local_bytes_verified": True,
        "objects": [
            {
                "source_path": SOURCE_PATH,
                "source_uri": f"https://raw.githubusercontent.com/{REGISTRY}/{commit}/{SOURCE_PATH}",
                "sha256": sha,
                "role": "raw",
                "format": "csv",
                "storage_key": f"canonical/{DATASET}/{sha}/raw/gross-median-weekly-pay.csv",
                "size_bytes": len(payload),
            }
        ],
    }
    path = _write_json(scratch / f"handoff-{name}.json", manifest)
    return _Source(path, root, commit, sha)


def _refresh_report(scratch: Path, neutral: _Neutral) -> dict[str, Any]:
    """Each command's output: saving, previewing and running jobs, job status, load
    verification, transformation, curation and the monitor's JSON, metrics and textfile."""
    first = _source(scratch, "first", FIRST_CSV, "2026-11-30")
    second = _source(scratch, "second", SECOND_CSV, "2026-10-20")
    objects, data, job = scratch / "objects", scratch / "data", scratch / "jobs" / "refresh.json"
    raw, loads, load_job = scratch / "raw", scratch / "loads", scratch / "jobs" / "load.json"
    curated, textfile = scratch / "curated", scratch / "metrics" / "ons_pay.prom"

    def run(command: str, *arguments: Path | str) -> dict[str, Any]:
        result = _captured(command, arguments, neutral)
        for directory in (data, loads, curated):
            neutral.index(directory)
        return {**result, "stdout": neutral.text(result["stdout"])}

    sources = ("--source", first.manifest, first.root, "--source", second.manifest, second.root)
    vintage = ("--registry-commit", first.commit, "--source-sha256", first.sha256)
    results: dict[str, Any] = {}
    results["save_job"] = run(
        "ons-pay-refresh",
        *sources,
        "--object-root",
        objects,
        "--output-root",
        data,
        "--max-source-age-days",
        "60",
        "--save-job",
        job,
    )
    results["saved_job"] = neutral.document(job)
    results["preview_job"] = run("ons-pay-refresh", "--job", job, "--dry-run")
    results["run_job"] = run("ons-pay-refresh", "--job", job)
    results["job_status"] = run("ons-pay-job-status", "--job", job, "--max-success-age-hours", "24")
    textfile.parent.mkdir()
    results["monitor_textfile"] = run(
        "ons-pay-monitor",
        "--data-root",
        data,
        *vintage,
        "--max-source-age-days",
        "30",
        "--max-refresh-age-hours",
        "24",
        "--format",
        "prometheus",
        "--textfile",
        textfile,
    )
    written = textfile.read_bytes()
    results["textfile_is_stdout"] = b"\r" not in written and (
        neutral.text(written.decode("utf-8")) == results["monitor_textfile"]["stdout"]
    )
    results["monitor_json"] = run(
        "ons-pay-monitor",
        "--data-root",
        data,
        "--registry-commit",
        second.commit,
        "--source-sha256",
        second.sha256,
        "--max-source-age-days",
        "30",
    )
    results["load"] = run(
        "ons-pay-refresh", *sources, "--object-root", raw, "--output-root", loads, "--load-only"
    )
    results["save_load_job"] = run(
        "ons-pay-refresh",
        *sources[:3],
        "--object-root",
        raw,
        "--output-root",
        loads,
        "--load-only",
        "--save-job",
        load_job,
    )
    results["run_load_job"] = run("ons-pay-refresh", "--job", load_job)
    audit = sorted((loads / "manifests").glob("ons_pay_load_*.json"))[0]
    results["load_verify"] = run(
        "ons-pay-load-verify",
        "--load-audit",
        audit,
        "--object-root",
        raw,
        "--max-source-age-days",
        "60",
    )
    transform = ("--load-audit", audit, "--object-root", raw, "--output-root", loads)
    results["transform_preview"] = run("ons-pay-transform", *transform, "--dry-run")
    results["transform"] = run(
        "ons-pay-transform", *transform, "--load-sha256", _digest(audit.read_bytes())
    )
    results["monitor_transform"] = run(
        "ons-pay-monitor",
        "--data-root",
        loads,
        *vintage,
        "--workflow",
        "transform",
        "--max-transform-age-hours",
        "24",
        "--format",
        "prometheus",
    )
    receipt = sorted((data / "manifests").glob("registry_handoff_ingestion_*.json"))[0]
    results["curate"] = run(
        "ons-pay-curate", "--receipt", receipt, "--object-root", objects, "--output-root", curated
    )
    results["refusals"] = {
        "job_status_without_job": run("ons-pay-job-status"),
        "job_with_settings": run("ons-pay-refresh", "--job", job, "--output-root", data),
        "transform_without_store": run(
            "ons-pay-transform", "--load-audit", audit, "--output-root", loads
        ),
        "load_verify_missing_audit": run(
            "ons-pay-load-verify",
            "--load-audit",
            scratch / "missing.json",
            "--object-root",
            raw,
        ),
    }
    results["files"] = {
        name: sorted(
            path.relative_to(directory).as_posix()
            for path in directory.rglob("*")
            if path.is_file()
        )
        for name, directory in (("data", data), ("loads", loads), ("curated", curated))
    }
    return results


# ONS pay publication: the plan, history and status commands, and the comparison command.


def _curated(scratch: Path, commit: str = COMMIT_A, text: str = FIRST_CSV) -> tuple[Path, Any]:
    """Curate ``text``, as ingested from the registry at ``commit``, into ``scratch/curated``;
    return that root and the vintage's key."""
    root = scratch / "curated"
    payload = text.encode("utf-8-sig")
    sha256 = _digest(payload)
    storage_key = f"canonical/{DATASET}/{sha256}/raw/gross-median-weekly-pay.csv"
    store = _lab("storage").LocalBlobStore(scratch / "objects" / commit[:8])
    store.put_bytes(storage_key, payload)
    receipt = {
        "pipeline_name": "registry_handoff_ingestion",
        "status": "success",
        "manifest_version": 1,
        "dataset_id": DATASET,
        "run_id": f"ingestion-{commit[:8]}",
        "manifest_sha256": "1" * 64,
        "registry": {"repository": REGISTRY, "commit": commit},
        "objects": [
            {
                "role": "raw",
                "status": "published",
                "source_path": SOURCE_PATH,
                "source_uri": (
                    f"https://raw.githubusercontent.com/{REGISTRY}/{commit}/{SOURCE_PATH}"
                ),
                "sha256": sha256,
                "format": "csv",
                "storage_key": storage_key,
                "size_bytes": len(payload),
            }
        ],
        "source": {
            "publisher": "Example publisher",
            "url": "https://example.org/weekly-pay",
            "snapshot": "synthetic-test",
            "retrieved_at": "2026-10-31",
        },
        "citation": "Example publisher, Synthetic gross median weekly pay",
        "license_name": "Open Government Licence v3.0",
        "license_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
    }
    path = scratch / f"ingestion-{commit}.json"
    path.write_bytes(json.dumps(receipt).encode("utf-8"))
    _lab("curation.ons_pay").curate_ons_pay(input_receipt=path, store=store, output_root=root)
    return root, _lab("serving.catalog").VintageKey(1, commit, sha256)


def _failed(plan: Any, number: int, target_id: str | None = None) -> Any:
    """The evidence of example attempt ``number``, which failed with a database error before
    any write, ``number`` minutes after AT."""
    end = AT + timedelta(minutes=number)
    return _lab("serving.publish_evidence")._build(
        plan,
        sink="postgresql" if plan.shape == "relational" else "mongodb",
        attempt_id=str(uuid.UUID(int=number)),
        started_at=end - timedelta(seconds=30),
        ended_at=end,
        receipt=None,
        report=None,
        failure_code="database_error",
        target_id=target_id,
    )


def _store(root: Path, *records: Any) -> Path:
    """Write ``records`` into the evidence archive under ``root`` as the archive names them."""
    directory = root / "manifests" / "ons_pay_publication"
    directory.mkdir(parents=True, exist_ok=True)
    for evidence in records:
        (directory / f"{evidence.record_sha256}.json").write_bytes(evidence.payload)
    return root


def _publication_report(scratch: Path, neutral: _Neutral) -> dict[str, Any]:
    """The plan command's JSON and refusals, and the history and status commands over an
    archive of failed attempts, a missing archive and a corrupt one."""
    root, vintage = _curated(scratch)
    neutral.index(root)

    def plan(*flags: str, commit: str = COMMIT_A, sha256: str = vintage.source_sha256) -> Any:
        argv = ("--data-root", root, "--registry-commit", commit, "--source-sha256", sha256)
        return _captured("ons-pay-publish-plan", (*argv, *flags), neutral)

    planner = _lab("serving.publish_plan").plan_ons_pay_publishing
    relational = planner(
        data_root=root, vintage=vintage, table="local_authority_yoy", shape="relational"
    )
    document = planner(data_root=root, vintage=vintage, table="geography_year", shape="document")
    data = _store(
        scratch / "data",
        _failed(relational, 1),
        _failed(relational, 2, TARGET),
        _failed(document, 3, TARGET),
    )
    corrupt = _store(scratch / "corrupt", _failed(relational, 1))
    (corrupt / "manifests" / "ons_pay_publication" / "notes.txt").write_bytes(b"notes")

    def history(*flags: str, data_root: Path = data) -> Any:
        return _captured("ons-pay-publication-history", ("--data-root", data_root, *flags), neutral)

    def status(*flags: str, data_root: Path = data, sha256: str = vintage.source_sha256) -> Any:
        argv = ("--data-root", data_root, "--model-version", "1")
        argv += ("--registry-commit", vintage.registry_commit, "--source-sha256", sha256)
        argv += ("--sink", "postgresql", "--table", "local_authority_yoy")
        return _captured("ons-pay-publication-status", (*argv, *flags), neutral)

    metrics = scratch / "metrics"
    metrics.mkdir()
    return {
        "plan": {
            "geography_year_relational": plan("--table", "geography_year", "--shape", "relational"),
            "local_authority_yoy_document": plan(
                "--table", "local_authority_yoy", "--shape", "document", "--max-rows", "6"
            ),
            "max_rows_below_rows": plan(
                "--table", "local_authority_yoy", "--shape", "document", "--max-rows", "5"
            ),
            "max_rows_0": plan(
                "--table", "geography_year", "--shape", "relational", "--max-rows", "0"
            ),
            "uncurated_vintage": plan(
                "--table", "geography_year", "--shape", "relational", commit=COMMIT_B
            ),
            "bad_sha256": plan("--table", "geography_year", "--shape", "relational", sha256="x"),
        },
        "history": {
            "all": history(),
            "last_1": history("--last", "1"),
            "target": history("--target-id", TARGET),
            "attempt": history("--attempt-id", str(uuid.UUID(int=2))),
            "unknown_attempt": history("--attempt-id", str(uuid.UUID(int=99))),
            "missing_archive": history(data_root=scratch / "missing"),
            "bad_attempt": history("--attempt-id", "1"),
            "last_0": history("--last", "0"),
            "last_text": history("--last", "one"),
            "corrupt_archive": history(data_root=corrupt),
        },
        "status": {
            "json": status(),
            "json_target": status("--target-id", TARGET),
            "prometheus": status("--format", "prometheus", "--max-age-hours", "48"),
            "textfile": status(
                "--format", "prometheus", "--textfile", metrics / "publication.prom"
            ),
            "no_attempts": status(data_root=scratch / "missing"),
            "textfile_without_prometheus": status("--textfile", metrics / "other.prom"),
            "textfile_name": status("--format", "prometheus", "--textfile", metrics / "other.txt"),
            "bad_sha256": status(sha256="x"),
            "bad_target": status("--target-id", "Bad"),
            "age_0": status("--max-age-hours", "0"),
            "age_nan": status("--max-age-hours", "nan"),
            "unknown_format": status("--format", "yaml"),
            "abbreviated_flag": status("--max-age", "1"),
            "corrupt_archive": status(data_root=corrupt),
        },
        "textfiles": _listing(metrics),
    }


def _compare_report(scratch: Path, neutral: _Neutral) -> dict[str, Any]:
    """The comparison command over two curated vintages, and what it refuses."""
    root, baseline = _curated(scratch)
    _, candidate = _curated(scratch, COMMIT_B, CANDIDATE_CSV)
    key = _lab("serving.catalog").VintageKey

    def compare(*options: str, pins: tuple[Any, Any] = (baseline, candidate)) -> Any:
        argv: list[Path | str] = ["--data-root", root]
        for name, pin in zip(("baseline", "candidate"), pins, strict=True):
            argv += [f"--{name}-registry-commit", pin.registry_commit]
            argv += [f"--{name}-source-sha256", pin.source_sha256]
        return _captured("ons-pay-compare", (*argv, *options), neutral)

    return {
        "defaults": compare(),
        "strict": compare(
            "--max-added-rows", "0", "--max-removed-rows", "0", "--max-revised-rows", "0"
        ),
        "examples": compare("--examples-per-change", "1"),
        "same_vintage": compare(pins=(baseline, baseline)),
        "refusals": {
            "no_pins": _captured("ons-pay-compare", ("--data-root", root), neutral),
            "unknown": compare(pins=(baseline, key(1, COMMIT_B, "f" * 64))),
            "bad_commit": compare(pins=(baseline, key(1, "latest", "0" * 64))),
            "negative": compare("--max-added-rows", "-1"),
            "percent": compare("--max-missing-pay-increase-pp", "101"),
            "nan": compare("--max-absolute-pay-revision-gbp", "nan"),
            "examples": compare("--examples-per-change", "101"),
            "not_a_number": compare("--max-revised-rows", "three"),
        },
    }


# The research refresh: plan, apply and verify a reviewed job over a local raw cache.

REFRESH_COMMIT = "4" * 40
PRICES = "example-prices"
POPULATION = "example-population"
FILES = {
    f"datasets/{PRICES}/raw/2023.csv": (
        b"year,region,price,provisional\n2023,North,101.5,false\n2023,South,99.25,false\n"
    ),
    f"datasets/{PRICES}/raw/2024.csv": (
        b"year,region,price,provisional\n2024,North,104.0,true\n2024,South,,true\n"
    ),
    f"datasets/{POPULATION}/raw/population.csv": (
        b"year,population\n2022,1000\n2023,1015\n2024,1031\n"
    ),
}


def _column(name: str, kind: str, nullable: bool = False) -> dict[str, Any]:
    return {"name": name, "type": kind, "nullable": nullable}


def _dataset(dataset: str, title: str) -> dict[str, Any]:
    return {
        "id": dataset,
        "path": f"datasets/{dataset}",
        "title": title,
        "description": f"{title}, synthetic values",
        "snapshot": "2024",
        "source": {"publisher": "Example publisher", "url": f"https://example.org/{dataset}"},
        "license": {
            "name": "CC BY 4.0",
            "url": "https://creativecommons.org/licenses/by/4.0/",
            "redistribution": "allowed",
        },
    }


def _refresh_job(directory: Path) -> Path:
    """A reviewed job over a synthetic registry's inventory, catalogue and recipe, with a raw
    cache holding the registry's files under ``directory / "cache"``."""
    inputs = directory / "inputs"
    inputs.mkdir(parents=True)
    files = []
    for path, payload in FILES.items():
        pin = _lab("research.raw").RawPin(_digest(payload), len(payload))
        target = directory / "cache" / pin.key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        files.append(
            {
                "dataset_id": path.split("/")[1],
                "path": path,
                "sha256": pin.sha256,
                "bytes": pin.size_bytes,
                "key": pin.key,
            }
        )
    tables = [
        {
            "dataset_id": f"{PRICES}.regional_price",
            "sources": [f"datasets/{PRICES}/raw/2023.csv", f"datasets/{PRICES}/raw/2024.csv"],
            "format": "csv",
            "columns": [
                _column("year", "INTEGER"),
                _column("region", "VARCHAR"),
                _column("price", "DOUBLE", True),
                _column("provisional", "BOOLEAN"),
            ],
            "grain": ["year", "region"],
            "expected_rows": 4,
        },
        {
            "dataset_id": f"{POPULATION}.annual",
            "sources": [f"datasets/{POPULATION}/raw/population.csv"],
            "format": "csv",
            "columns": [_column("year", "INTEGER"), _column("population", "BIGINT")],
            "grain": ["year"],
        },
    ]
    documents = {
        "inventory.json": {
            "commit": REFRESH_COMMIT,
            "key_format": "sha256/<sha256 of the file bytes>",
            "files": files,
        },
        "catalog.json": {
            "schema_version": 1,
            "datasets": [
                _dataset(PRICES, "Example regional prices"),
                _dataset(POPULATION, "Example population"),
            ],
        },
        "recipe.json": {"schema_version": 1, "tables": tables},
    }
    job: dict[str, Any] = {"schema_version": 1, "registry_commit": REFRESH_COMMIT}
    for field, name in (("inventory", "inventory.json"), ("catalog", "catalog.json")):
        payload = (json.dumps(documents[name], indent=2) + "\n").encode("utf-8")
        (inputs / name).write_bytes(payload)
        job[field] = {"path": f"inputs/{name}", "sha256": _digest(payload)}
    payload = (json.dumps(documents["recipe.json"], indent=2) + "\n").encode("utf-8")
    (inputs / "recipe.json").write_bytes(payload)
    job["recipe"] = {"path": "inputs/recipe.json", "sha256": _digest(payload)}
    path = directory / "refresh.json"
    path.write_bytes((json.dumps(job, indent=2) + "\n").encode("utf-8"))
    return path


def _research_refresh_report(scratch: Path, neutral: _Neutral) -> dict[str, Any]:
    job = _refresh_job(scratch)
    cache, work, archive = scratch / "cache", scratch / "work", scratch / "archive"
    options = ("--job", job, "--archive-backend", "local", "--archive-root", archive)
    options += ("--cache-root", cache)
    run = partial(_captured, "research-refresh", neutral=neutral)
    other = ("--job", job, "--cache-root", cache)
    results: dict[str, Any] = {
        "plan": run(("plan", "--job", job)),
        "apply": run(("apply", *options, "--work-root", work)),
        "archive": _listing(archive),
        "verify": run(("verify", *options)),
        "reapply": run(("apply", *options, "--work-root", work)),
        "refusals": {
            "no_job": run(("plan",)),
            "abbreviated": run(("plan", "--jo", job)),
            "backend": run(("verify", "--job", job, "--archive-backend", "s3")),
            "no_work_root": run(("apply", *options)),
            "no_archive_root": run(("verify", *other, "--archive-backend", "local")),
            "root_for_r2": run(
                ("verify", *other, "--archive-backend", "r2", "--archive-root", "a")
            ),
            "missing_archive": run(
                ("verify", *other, "--archive-backend", "local", "--archive-root", "missing")
            ),
            "archive_in_cache": run(
                ("verify", *other, "--archive-backend", "local", "--archive-root", cache / "a")
            ),
            "work_in_cache": run(("apply", *options, "--work-root", cache / "work")),
            "offline_miss": run(
                (
                    "apply",
                    "--job",
                    job,
                    "--cache-root",
                    scratch / "empty-cache",
                    "--archive-backend",
                    "local",
                    "--archive-root",
                    scratch / "fresh",
                    "--work-root",
                    work,
                )
            ),
        },
    }
    return results


def _release_report(scratch: Path, neutral: _Neutral) -> dict[str, Any]:
    """The release command's read-only operations over a curated root with no release yet, its
    activation preview and policy checks, and the production command's ONS preview."""
    root, vintage = _curated(scratch)
    neutral.index(root)
    pins = ("--candidate-registry-commit", vintage.registry_commit)
    pins += ("--candidate-source-sha256", vintage.source_sha256)
    empty = _write_json(scratch / "empty.json", {})

    def release(*arguments: Path | str, data_root: Path = root) -> Any:
        return _captured("ons-pay-release", ("--data-root", data_root, *arguments), neutral)

    ons = ("--data-root", root, "--registry-commit", vintage.registry_commit)
    ons += ("--source-sha256", vintage.source_sha256)
    return {
        "status": release("status"),
        "assess": release("assess"),
        "trends": release("trends"),
        "alerts": release("alerts"),
        "replay": release("replay-alerts"),
        "activate_preview": release(
            "activate", *pins, "--expected-generation", "0", "--reason", "Example", "--bootstrap"
        ),
        "activate_without_bootstrap": release(
            "activate", *pins, "--expected-generation", "0", "--reason", "Example"
        ),
        "policy_missing": release("validate-alert-policy", "--policy-file", scratch / "no.json"),
        "policy_empty": release("validate-alert-policy", "--policy-file", empty),
        "gate_empty": release("validate-alert-comparison-gate", "--gate-file", empty),
        "missing_root": release("status", data_root=scratch / "missing"),
        "neon_preview_ons": _captured("neon-production", ("preview-ons", *NEON, *ons), neutral),
    }


def duckdb_report() -> bytes:
    """The ONS pay commands and the research refresh, which curate and query through DuckDB."""
    with _report_environment() as root, _fixed(), _posix():
        neutral = _Neutral(root)
        report: dict[str, Any] = {}
        for name, section in (
            ("refresh", _refresh_report),
            ("publication", _publication_report),
            ("compare", _compare_report),
            ("research_refresh", _research_refresh_report),
            ("release", _release_report),
        ):
            directory = root / name
            directory.mkdir()
            report[name] = section(directory, neutral)
        return json.dumps(report, indent=1, ensure_ascii=False).encode("utf-8")


# ---------------------------------------------------------------------------
# Frozen names and reports
# ---------------------------------------------------------------------------

PUBLIC_NAMES = {
    "ingestion.registry_handoff": (
        "BlobStore",
        "CanonicalObject",
        "HandoffError",
        "HandoffPlan",
        "IngestionResult",
        "LocalBlobStore",
        "S3BlobStore",
        "ingest_handoff",
        "parse_handoff",
    ),
    "ingestion.registry_fetch": (
        "BlobStore",
        "CanonicalObject",
        "HandoffError",
        "HandoffPlan",
        "IngestionResult",
        "RegistryFetchOptions",
        "ingest_registry_fetch",
        "parse_handoff",
        "plan_registry_fetch",
    ),
    "ingestion.registry_cli": (
        "ArgumentError",
        "BlobStore",
        "HandoffError",
        "LocalBlobStore",
        "RegistryFetchOptions",
        "S3BlobStore",
        "SafeParser",
        "ingest_handoff",
        "ingest_registry_fetch",
        "main",
        "plan_registry_fetch",
    ),
    "orchestration.local_run_guard": (
        "LocalRunBusyError",
        "LocalRunGuardError",
        "guard_local_roots",
    ),
    "serving.postgres_service": (
        "ColumnDefinition",
        "MANAGED_TABLES",
        "Migration",
        "PostgresServiceError",
        "TableDefinitions",
        "apply_migrations",
        "migrations",
        "preview_service",
        "verify_service",
    ),
    "serving.postgres_service_cli": (
        "ArgumentError",
        "NeonEnvironmentError",
        "PostgresServiceError",
        "SafeParser",
        "apply_migrations",
        "main",
        "preview_service",
        "verify_service",
    ),
    "ingestion.gdp_resilience_batch": (
        "BlobStore",
        "HandoffError",
        "LocalBlobStore",
        "MAX_OBJECT_BYTES",
        "MAX_PLAN_BYTES",
        "MAX_TOTAL_BYTES",
        "ObjectPin",
        "PreparedSource",
        "REPOSITORY",
        "RegistryFetchOptions",
        "S3BlobStore",
        "SourcePin",
        "execute_batch",
        "ingest_registry_fetch",
        "main",
        "plan_registry_fetch",
        "prepare_batch",
        "read_sources",
    ),
    "curation.gdp_silver_decode": (
        "A10",
        "A64",
        "COUNTRIES",
        "CWON",
        "CWON_UNITS",
        "DIMENSIONS",
        "EUROSTAT",
        "MAX_CELLS",
        "RawFile",
        "Row",
        "Scalar",
        "SilverError",
        "WDI",
        "WDI_UNITS",
        "eurostat_rows",
        "world_bank_rows",
    ),
    "curation.gdp_silver": (
        "A10",
        "A64",
        "BlobStore",
        "CWON",
        "EUROSTAT",
        "EUROSTAT_COLUMNS",
        "EUROSTAT_KEY",
        "HandoffPlan",
        "MODEL_VERSION",
        "NULL_MARKER",
        "REPOSITORY",
        "RawFile",
        "Row",
        "SilverArtifact",
        "SilverError",
        "SilverResult",
        "VerifiedInput",
        "WDI",
        "WORLD_BANK_COLUMNS",
        "WORLD_BANK_KEY",
        "curate_silver",
        "eurostat_rows",
        "parse_handoff",
        "prepare_batch",
        "prepare_silver",
        "read_sources",
        "verified_files",
        "world_bank_rows",
        "write_parquet",
    ),
    "curation.gdp_silver_cli": (
        "curate_silver",
        "main",
        "prepare_silver",
    ),
    "curation.gdp_gold": (
        "A10",
        "A64",
        "CWON",
        "EUROSTAT_COLUMNS",
        "EUROSTAT_KEY",
        "GoldError",
        "GoldInput",
        "GoldPlan",
        "HASH",
        "MODELS",
        "MODEL_VERSION",
        "SILVER_COUNTS",
        "SILVER_VERSION",
        "TABLE_DATASET",
        "WDI",
        "WORLD_BANK_COLUMNS",
        "WORLD_BANK_KEY",
        "digest",
        "fingerprint",
        "load_silver",
        "materialize_gold",
        "prepare_batch",
        "prepare_gold",
        "read_sources",
    ),
    "curation.gdp_gold_cli": (
        "MODELS",
        "main",
        "materialize_gold",
        "prepare_gold",
    ),
    "serving.gdp_postgres": (
        "Artifact",
        "LOCK_ID",
        "MODELS",
        "PG_TYPES",
        "PublicationError",
        "PublicationPlan",
        "READER",
        "Row",
        "SCHEMA",
        "SHA256",
        "Scalar",
        "TABLES",
        "TableSpec",
        "VerifiedTable",
        "WRITER",
        "checked_rows",
        "content_sha256",
        "fingerprint",
        "initialize_schema",
        "load_gold",
        "prepare_gold",
        "prepare_publication",
        "publish",
        "schema_sha256",
        "schema_statements",
        "verify_schema",
    ),
    "serving.gdp_postgres_cli": (
        "TABLES",
        "initialize_schema",
        "load_gold",
        "main",
        "prepare_publication",
        "publish",
        "schema_sha256",
    ),
    "serving.gdp_reader": (
        "GDPReader",
        "PageQuery",
        "PublicationPlan",
        "READER",
        "ReaderError",
        "Row",
        "SCHEMA",
        "Scalar",
        "SelectionError",
        "TABLES",
        "VerifiedTable",
        "VintageNotFound",
        "WRITER",
        "checked_rows",
        "content_sha256",
        "require_reader",
        "verify_schema",
    ),
    "serving.gdp_reader_api": (
        "FastAPI",
        "GDPReader",
        "HTTPException",
        "Limit",
        "Offset",
        "PageQuery",
        "Query",
        "ReaderError",
        "SelectionError",
        "TableName",
        "Vintage",
        "VintageNotFound",
        "Year",
        "create_app",
    ),
    "serving.gdp_reader_cli": (
        "GDPReader",
        "load_gold",
        "main",
        "prepare_publication",
    ),
    "orchestration.gdp_deploy": (
        "A10",
        "A64",
        "BlobStore",
        "COUNTS",
        "CWON",
        "DatabaseTarget",
        "DeploymentError",
        "GDPReader",
        "Inputs",
        "LocalBlobStore",
        "PreparedSource",
        "PublicationPlan",
        "R2_ENDPOINT",
        "R2_PREFIX",
        "S3BlobStore",
        "SCHEMA",
        "StorageTarget",
        "TABLES",
        "TOTAL_BYTES",
        "WDI",
        "WRITER",
        "curate_silver",
        "deploy_database",
        "execute_batch",
        "fingerprint",
        "initialize_schema",
        "initialize_target",
        "load_gold",
        "materialize_gold",
        "prepare_batch",
        "prepare_deployment",
        "prepare_gold",
        "prepare_publication",
        "prepare_silver",
        "preview_sources",
        "publish",
        "read_sources",
        "require_reader",
        "selected_publication",
        "verify_schema",
    ),
    "orchestration.gdp_deploy_cli": (
        "DatabaseTarget",
        "Inputs",
        "StorageTarget",
        "deploy_database",
        "initialize_target",
        "load_gold",
        "main",
        "prepare_deployment",
        "preview_sources",
        "selected_publication",
    ),
    "curation.ons_pay": (
        "BlobStore",
        "CuratedArtifact",
        "CurationError",
        "CurationResult",
        "DATASET_ID",
        "DependencyError",
        "FUTURE_TIMESTAMP_TOLERANCE",
        "IngestedPay",
        "MODEL_VERSION",
        "curate_ons_pay",
        "parse_ingestion_receipt",
    ),
    "curation.ons_pay_cli": (
        "LocalBlobStore",
        "curate_ons_pay",
        "main",
    ),
    "serving.catalog": (
        "CatalogError",
        "CuratedCatalog",
        "CuratedVintage",
        "DATASET_ID",
        "MODEL_VERSION",
        "ParquetArtifact",
        "QueryPage",
        "VintageKey",
        "VintageNotFound",
        "duckdb",
    ),
    "orchestration.ons_pay_refresh": (
        "BlobStore",
        "DATASET_ID",
        "LoadResult",
        "LoadedSource",
        "LocalBlobStore",
        "LocalRunBusyError",
        "LocalRunGuardError",
        "MODEL_VERSION",
        "PlannedSource",
        "RefreshBusyError",
        "RefreshError",
        "RefreshInput",
        "RefreshResult",
        "RefreshSource",
        "RefreshedSource",
        "RegistryFetchOptions",
        "RemoteRefreshSource",
        "curate_ons_pay",
        "guard_local_roots",
        "ingest_handoff",
        "ingest_registry_fetch",
        "parse_handoff",
        "parse_retrieved_date",
        "plan_ons_pay_refresh",
        "refresh_ons_pay",
    ),
    "orchestration.ons_pay_refresh_job": (
        "DATASET_ID",
        "HandoffError",
        "RefreshInput",
        "RefreshJob",
        "RefreshJobError",
        "RefreshSource",
        "RegistryFetchOptions",
        "RemoteRefreshSource",
        "S3Storage",
        "load_refresh_job",
    ),
    "orchestration.ons_pay_job_preparation": (
        "PreparedRefreshJob",
        "RefreshInput",
        "RefreshJob",
        "RefreshJobError",
        "RefreshJobWriteError",
        "RefreshSource",
        "RemoteRefreshSource",
        "S3Storage",
        "plan_ons_pay_refresh",
        "prepare_refresh_job",
        "save_refresh_job",
    ),
    "orchestration.ons_pay_refresh_cli": (
        "ArgumentError",
        "BlobStore",
        "DATASET_ID",
        "LocalBlobStore",
        "RefreshBusyError",
        "RefreshError",
        "RefreshInput",
        "RefreshJobError",
        "RefreshJobWriteError",
        "RefreshResult",
        "RefreshSource",
        "RegistryFetchOptions",
        "RemoteRefreshSource",
        "SafeParser",
        "StorageConfigurationError",
        "add_s3_arguments",
        "load_refresh_job",
        "main",
        "plan_ons_pay_refresh",
        "prepare_refresh_job",
        "refresh_ons_pay",
        "s3_from_arguments",
        "save_refresh_job",
    ),
    "orchestration.ons_pay_transform": (
        "BlobStore",
        "CurationResult",
        "FUTURE_TIMESTAMP_TOLERANCE",
        "IngestedPay",
        "LocalBlobStore",
        "LocalRunBusyError",
        "LocalRunGuardError",
        "MODEL_VERSION",
        "TransformBusyError",
        "TransformError",
        "TransformPlan",
        "TransformResult",
        "TransformSource",
        "TransformedSource",
        "curate_ons_pay",
        "guard_local_roots",
        "parse_ingestion_receipt",
        "parse_retrieved_date",
        "plan_ons_pay_transform",
        "transform_ons_pay",
    ),
    "orchestration.ons_pay_transform_cli": (
        "ArgumentError",
        "BlobStore",
        "LocalBlobStore",
        "MODEL_VERSION",
        "SafeParser",
        "TransformBusyError",
        "TransformError",
        "add_s3_arguments",
        "main",
        "plan_ons_pay_transform",
        "s3_from_arguments",
        "transform_ons_pay",
    ),
    "observability.ons_pay_batch_audit": (
        "BatchAudit",
        "BatchStatus",
        "MonitorError",
        "VintageKey",
        "aware_utc",
    ),
    "observability.ons_pay_transform_audits": (
        "BatchAudit",
        "FUTURE_TIMESTAMP_TOLERANCE",
        "MODEL_VERSION",
        "MonitorError",
        "VintageKey",
        "parse_ingestion_receipt",
        "read_transform_audits",
    ),
    "observability.ons_pay_monitor": (
        "BatchAudit",
        "BatchStatus",
        "CatalogError",
        "CheckState",
        "CuratedCatalog",
        "FUTURE_TIMESTAMP_TOLERANCE",
        "MODEL_VERSION",
        "MonitorCheck",
        "MonitorError",
        "MonitorReport",
        "RefreshAudit",
        "RefreshError",
        "TransformMonitorReport",
        "VintageKey",
        "VintageNotFound",
        "format_prometheus",
        "monitor_ons_pay",
        "parse_retrieved_date",
    ),
    "observability.ons_pay_monitor_cli": ("main",),
    "observability.ons_pay_job_status": (
        "FUTURE_TIMESTAMP_TOLERANCE",
        "JobRun",
        "JobStatusError",
        "JobStatusReport",
        "MODEL_VERSION",
        "RefreshJob",
        "RemoteRefreshSource",
        "inspect_ons_pay_job",
        "load_refresh_job",
    ),
    "observability.ons_pay_job_status_cli": (
        "ArgumentError",
        "JobStatusError",
        "SafeParser",
        "inspect_ons_pay_job",
        "main",
    ),
    "observability.ons_pay_load_verification": (
        "Integrity",
        "LoadObjectCheck",
        "LoadVerificationError",
        "LoadVerificationReport",
        "LoadVerificationStorageError",
        "S3BlobStore",
        "S3Storage",
        "TransformError",
        "TransformSource",
        "normalize_key",
        "parse_retrieved_date",
        "plan_ons_pay_transform",
        "verify_ons_pay_load",
    ),
    "observability.ons_pay_load_verification_cli": (
        "ArgumentError",
        "LoadVerificationError",
        "LoadVerificationStorageError",
        "SafeParser",
        "StorageConfigurationError",
        "add_s3_arguments",
        "main",
        "s3_from_arguments",
        "verify_ons_pay_load",
    ),
    "serving.publish_plan": (
        "CatalogError",
        "CuratedCatalog",
        "DATASET_ID",
        "JsonScalar",
        "JsonValue",
        "MODEL_VERSION",
        "ProjectedRecord",
        "PublishPlan",
        "PublishPlanError",
        "SinkShape",
        "TableName",
        "VintageKey",
        "duckdb",
        "plan_ons_pay_publishing",
        "validate_publishing_plan",
    ),
    "serving.publish_plan_cli": ("main",),
    "serving.publish_sinks": (
        "ColumnDefinition",
        "MongoCollection",
        "PostgresConnection",
        "PostgresCursor",
        "ProjectedRecord",
        "PublishPlan",
        "PublishPlanError",
        "PublishReceipt",
        "PublishSinkError",
        "ReplaceResult",
        "SinkName",
        "TableName",
        "VintageKey",
        "postgres_schema_sql",
        "postgres_service_tables",
        "postgres_upsert_sql",
        "publish_mongodb",
        "publish_postgres",
        "validate_publishing_plan",
    ),
    "serving.publish_reconcile": (
        "MongoCursor",
        "MongoReader",
        "PostgresReader",
        "PostgresRows",
        "PublishPlan",
        "ReconciliationError",
        "ReconciliationReadError",
        "ReconciliationReport",
        "SafeValue",
        "SinkName",
        "Snapshot",
        "TableName",
        "VintageKey",
        "expected_sink_fingerprint",
        "reconcile_mongodb",
        "reconcile_postgres",
        "validate_publishing_plan",
    ),
    "serving.publish_gate": (
        "AcceptedPublication",
        "MongoCollection",
        "MongoReader",
        "PostgresConnection",
        "PostgresReader",
        "PublicationAcceptanceError",
        "PublishPlan",
        "PublishPlanError",
        "PublishReceipt",
        "ReconciliationError",
        "ReconciliationReport",
        "SinkName",
        "TableName",
        "VintageKey",
        "accept_publication",
        "expected_sink_fingerprint",
        "publish_and_accept_mongodb",
        "publish_and_accept_postgres",
        "publish_mongodb",
        "publish_postgres",
        "reconcile_mongodb",
        "reconcile_postgres",
    ),
    "serving.publish_evidence": (
        "PublicationArchive",
        "PublicationEvidence",
        "PublicationEvidenceError",
        "validate_attempt_id",
        "validate_manifest",
        "validate_publication_selection",
        "validate_target_id",
    ),
    "serving.publish_evidence_cli": (
        "ArgumentError",
        "PublicationArchive",
        "PublicationEvidenceError",
        "SafeParser",
        "main",
        "validate_target_id",
    ),
    "serving.publish_cli": (
        "ArgumentError",
        "NeonEnvironmentError",
        "SafeParser",
        "main",
        "neon_connection_urls",
        "run_publication",
    ),
    "observability.ons_pay_publication_status": (
        "AttemptStatus",
        "PublicationArchive",
        "PublicationEvidenceError",
        "PublicationStatusError",
        "PublicationStatusReport",
        "format_publication_prometheus",
        "publication_status",
        "validate_publication_selection",
    ),
    "observability.ons_pay_publication_status_cli": (
        "ArgumentError",
        "PublicationEvidenceError",
        "PublicationStatusError",
        "SafeParser",
        "TextfileExportError",
        "format_publication_prometheus",
        "main",
        "publication_status",
        "write_prometheus_textfile",
    ),
    "serving.postgres_catalog": (
        "CatalogError",
        "Connection",
        "CuratedCatalog",
        "CuratedVintage",
        "DATASET_ID",
        "PostgresCatalog",
        "PublicationArchive",
        "PublicationReference",
        "PublishPlan",
        "PublishedTable",
        "PublishedVintage",
        "QueryPage",
        "TableName",
        "VintageKey",
        "VintageNotFound",
        "plan_ons_pay_publishing",
        "psycopg",
        "reconcile_postgres",
        "validate_target_id",
    ),
    "serving.api": (
        "ActiveReleaseResponse",
        "AreaTrendPage",
        "AreaTrendRow",
        "BaseModel",
        "CatalogError",
        "Commit",
        "ConfigDict",
        "CuratedCatalog",
        "CuratedVintage",
        "FastAPI",
        "GeographyYearPage",
        "GeographyYearRow",
        "HTTPException",
        "JSONResponse",
        "ModelVersion",
        "PageLimit",
        "PageOffset",
        "PostgresCatalog",
        "PublicationReferenceResponse",
        "PublishedTableResponse",
        "PublishedVintage",
        "PublishedVintageResponse",
        "Query",
        "ReleaseError",
        "ReleaseStore",
        "Request",
        "RoutePath",
        "SourceHash",
        "ValidationError",
        "VintageKey",
        "VintageNotFound",
        "VintageResponse",
        "VintagesResponse",
        "Year",
        "create_app",
    ),
    "serving.cli": ("main",),
    "serving.ons_pay_compare": (
        "CatalogError",
        "ChangeExample",
        "ChangeType",
        "ComparisonCounts",
        "ComparisonError",
        "ComparisonReport",
        "CuratedCatalog",
        "JsonScalar",
        "MODEL_VERSION",
        "PolicyCheck",
        "PolicyState",
        "VintageKey",
        "compare_ons_pay_vintages",
        "duckdb",
    ),
    "serving.ons_pay_compare_cli": ("main",),
    "serving.release_store": (
        "Action",
        "CatalogError",
        "ComparisonError",
        "ComparisonReport",
        "CuratedCatalog",
        "MODEL_VERSION",
        "ReleaseError",
        "ReleaseEvent",
        "ReleasePlan",
        "ReleaseState",
        "ReleaseStore",
        "VintageKey",
        "VintageNotFound",
        "compare_ons_pay_vintages",
    ),
    "observability.ons_pay_release_health": (
        "Advice",
        "CandidateStatus",
        "MonitorReport",
        "ReleaseError",
        "ReleaseHealthError",
        "ReleaseHealthReport",
        "ReleaseStore",
        "ReviewedCandidate",
        "RollbackAdvice",
        "VintageKey",
        "assess_ons_pay_release",
        "format_prometheus",
        "format_release_prometheus",
        "monitor_ons_pay",
    ),
    "observability.ons_pay_release_history": (
        "Advice",
        "FUTURE_TIMESTAMP_TOLERANCE",
        "GenerationTrend",
        "HealthSample",
        "HealthStatus",
        "HealthTrends",
        "MODEL_VERSION",
        "ReleaseHealthArchive",
        "ReleaseHealthReport",
        "ReleaseHistoryError",
        "ReleaseState",
        "ReleaseStore",
        "TrendSummary",
        "VintageKey",
        "format_trends_csv",
    ),
    "observability.ons_pay_alert_policy": (
        "AlertPolicy",
        "AlertPolicyError",
        "load_alert_policy",
    ),
    "observability.ons_pay_history_alerts": (
        "AlertPolicy",
        "AlertPolicyError",
        "AlertStatus",
        "HealthSample",
        "HistoryAlertCheck",
        "HistoryAlertError",
        "HistoryAlertReport",
        "PolicyState",
        "ReleaseHealthArchive",
        "ReleaseStore",
        "VintageKey",
        "evaluate_ons_pay_history_alerts",
        "format_history_alerts_prometheus",
    ),
    "observability.ons_pay_history_replay": (
        "AlertPolicy",
        "AlertStatus",
        "HealthSample",
        "HealthStatus",
        "HistoryAlertCheck",
        "HistoryAlertError",
        "HistoryReplay",
        "ReleaseHealthArchive",
        "ReleaseStore",
        "ReplayPoint",
        "ReplaySummary",
        "VintageKey",
        "format_history_replay_csv",
        "replay_ons_pay_history_alerts",
    ),
    "observability.ons_pay_alert_comparison": (
        "AlertPolicy",
        "AlertStatus",
        "CheckDifference",
        "ComparisonPoint",
        "ComparisonSummary",
        "HealthStatus",
        "HistoryAlertCheck",
        "HistoryAlertError",
        "PolicyComparison",
        "ReleaseHealthArchive",
        "ReleaseStore",
        "ReplayPoint",
        "StatusTransition",
        "VintageKey",
        "compare_ons_pay_alert_policies",
        "format_alert_policy_comparison_csv",
    ),
    "observability.ons_pay_alert_comparison_gate": (
        "AlertComparisonGate",
        "AlertComparisonGateError",
        "GateCheck",
        "GateEvaluation",
        "GateOperator",
        "GateStatus",
        "evaluate_alert_comparison_gate",
        "load_alert_comparison_gate",
    ),
    "serving.release_cli": ("main",),
    "orchestration.neon_production": (
        "ColumnDefinition",
        "DatabaseTarget",
        "DeploymentError",
        "GDP_TARGET",
        "Inputs",
        "ONS_TARGET",
        "SCHEMA",
        "TABLES",
        "apply_migrations",
        "deploy_database",
        "initialize_schema",
        "load_gold",
        "main",
        "ons_workflow",
        "preview_service",
        "require_reader",
        "run_publication",
        "schema_sha256",
        "selected_publication",
        "validate_attempt_id",
        "verify_schema",
        "verify_service",
    ),
    "orchestration.ons_pay_postgres_cli": (
        "DATASET_ID",
        "LocalBlobStore",
        "PublicationArchive",
        "RefreshInput",
        "RefreshSource",
        "RegistryFetchOptions",
        "RemoteRefreshSource",
        "S3Storage",
        "SafeParser",
        "TABLES",
        "add_s3_arguments",
        "main",
        "plan_ons_pay_refresh",
        "refresh_ons_pay",
        "run_publication",
        "s3_from_arguments",
        "validate_attempt_id",
        "validate_target_id",
    ),
    "orchestration.research_refresh": (
        "BlobStore",
        "MAX_MANIFEST",
        "Plan",
        "REFRESH_PREFIX",
        "RawResolver",
        "RefreshJob",
        "ResearchDataError",
        "TableEntry",
        "canonical",
        "curate",
        "from_generic",
        "hash_value",
        "parse_manifest",
        "publish_catalogue",
        "read_file",
        "read_inventory",
        "read_job",
        "read_plan",
        "refresh",
        "sha256",
        "verify_refresh",
    ),
    "orchestration.research_refresh_cli": (
        "ConfigurationError",
        "RawMirror",
        "RawResolver",
        "ResearchDataError",
        "canonical",
        "default_root",
        "main",
        "open_registry_mirror",
        "read_job",
        "refresh",
        "verify_refresh",
    ),
    "research.adapters": (
        "Candidate",
        "DEFINITIONS",
        "Definition",
        "Inputs",
        "MAX_ARTIFACT",
        "ONS",
        "ResearchDataError",
        "candidate",
        "canonical",
        "columns",
        "from_gdp",
        "from_ons",
        "hash_value",
        "load_gold",
        "load_silver",
        "parse_manifest",
        "prepare_gold",
        "read_file",
        "selected_publication",
        "sha256",
    ),
    "research.adapters_cli": (
        "Candidate",
        "Inputs",
        "archive_gdp",
        "archive_ons",
        "describe_models",
        "from_gdp",
        "from_ons",
        "models",
        "register",
        "register_archive_source",
        "register_report",
    ),
}
"""The public names each aliased lab module had before the change, from its own source."""
DROPPED_NAMES = {
    "serving.catalog": frozenset({"duckdb"}),
    "serving.publish_plan": frozenset({"duckdb"}),
    "serving.ons_pay_compare": frozenset({"duckdb"}),
    "serving.postgres_catalog": frozenset({"Connection", "psycopg"}),
    "serving.gdp_reader_api": frozenset(
        {"FastAPI", "HTTPException", "Limit", "Offset", "Query", "Vintage", "Year"}
    ),
    "serving.api": frozenset(
        {
            "ActiveReleaseResponse",
            "AreaTrendPage",
            "AreaTrendRow",
            "BaseModel",
            "Commit",
            "ConfigDict",
            "FastAPI",
            "GeographyYearPage",
            "GeographyYearRow",
            "HTTPException",
            "JSONResponse",
            "ModelVersion",
            "PageLimit",
            "PageOffset",
            "PublicationReferenceResponse",
            "PublishedTableResponse",
            "PublishedVintageResponse",
            "Query",
            "Request",
            "RoutePath",
            "SourceHash",
            "ValidationError",
            "VintageResponse",
            "VintagesResponse",
            "Year",
        }
    ),
}
"""Driver modules, driver classes and FastAPI and pydantic names the lab modules bound at import
time and the pipelines modules import only inside the functions that use them; nothing in the
lab imported them from these paths."""
PRIVATE_NAMES = {
    "curation.gdp_gold": ("_models",),
    "curation.gdp_silver": ("_connect",),
    "observability.ons_pay_alert_comparison": ("_pair_points",),
    "observability.ons_pay_monitor": ("_METRIC_HELP",),
    "orchestration.gdp_deploy": ("_receipt_path",),
    "orchestration.neon_production": ("_ons_plans", "_publish_ons"),
    "serving.ons_pay_compare": ("_check_unique_grain",),
    "serving.publish_cli": ("_ConfigurationError", "_postgres_address"),
    "serving.publish_plan": (
        "_NULLABLE_FIELDS",
        "_TABLES",
        "_canonical_json",
        "_convert_row",
        "_scalar",
    ),
    "serving.publish_sinks": ("_SQL_TYPES",),
}
"""Private helpers that lab code outside the aliased modules imports through a lab path."""
SQL = {
    "curation": ("gdp_resilience", "gdp_gold_"),
    "curation ": ("ons_pay", "ons_pay_"),
    "serving": ("serving", "0001_"),
}
"""Lab package -> the pipelines package whose ``sql`` directory now holds its files, by prefix."""
DUCKDB_VERSIONS = {"duckdb": "2.0.1", "pyarrow": "26.0.1"}
"""The Parquet writers (the lock's versions) whose bytes the DuckDB report froze."""

REPORT = (
    b'{\n "help": {\n  "registry-ingest": {\n   "exit": 0,\n   "stdout": [\n    "usage: example-com'
    b"mand [-h] --manifest MANIFEST (--registry-root REGISTRY_ROOT | --fetch) [--registry-repositor"
    b"y REGISTRY_REPOSITORY] [--registry-commit REGISTRY_COMMIT] [--dataset-id DATASET_ID] [--timeo"
    b"ut-seconds TIMEOUT_SECONDS] [--max-attempts MAX_ATTEMPTS] [--retry-delay-seconds RETRY_DELAY_"
    b"SECONDS] [--max-object-bytes MAX_OBJECT_BYTES] [--max-total-bytes MAX_TOTAL_BYTES] [--reuse-v"
    b"erified] [--dry-run] [--backend {local,s3}] [--root ROOT] [--receipt-dir RECEIPT_DIR] [--buck"
    b'et BUCKET] [--endpoint-url ENDPOINT_URL] [--region REGION] [--key-prefix KEY_PREFIX]",\n    "'
    b'",\n    "Ingest a SHA-pinned canonical registry handoff into a local or S3 store.",\n    "",'
    b'\n    "options:",\n    "  -h, --help            show this help message and exit",\n    "  --m'
    b'anifest MANIFEST   Handoff v1 JSON file",\n    "  --registry-root REGISTRY_ROOT",\n    "     '
    b'                   Load from an exact pinned Git checkout",\n    "  --fetch               Exp'
    b'licitly fetch pinned public HTTPS objects",\n    "  --registry-repository REGISTRY_REPOSITORY'
    b'",\n    "                        Independently trusted owner/repo; required with --fetch",\n '
    b'   "  --registry-commit REGISTRY_COMMIT",\n    "                        Independently trusted'
    b' full Git SHA; required with --fetch",\n    "  --dataset-id DATASET_ID",\n    "              '
    b'          Expected canonical dataset; required with --fetch",\n    "  --timeout-seconds TIMEO'
    b'UT_SECONDS",\n    "                        Fetch socket timeout, at most 300 (default: 30)",'
    b'\n    "  --max-attempts MAX_ATTEMPTS",\n    "                        Fetch attempts per objec'
    b't, 1-5 (default: 1; no retries)",\n    "  --retry-delay-seconds RETRY_DELAY_SECONDS",\n    " '
    b'                       Initial fetch retry delay, at most 30 (default: 1)",\n    "  --max-obj'
    b'ect-bytes MAX_OBJECT_BYTES",\n    "                        Fetch limit per object (default: 1'
    b'6777216)",\n    "  --max-total-bytes MAX_TOTAL_BYTES",\n    "                        Fetch li'
    b'mit per run (default: 67108864)",\n    "  --reuse-verified      Verify existing store objects'
    b' and fetch only missing ones (requires --fetch).",\n    "  --dry-run             Validate fet'
    b'ch selection without network access or writes",\n    "  --backend {local,s3}",\n    "  --root'
    b' ROOT",\n    "  --receipt-dir RECEIPT_DIR",\n    "  --bucket BUCKET",\n    "  --endpoint-url '
    b'ENDPOINT_URL",\n    "  --region REGION",\n    "  --key-prefix KEY_PREFIX"\n   ],\n   "stderr"'
    b': []\n  },\n  "postgres-service": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform'
    b'-lab postgres-service [-h] [--env-file ENV_FILE] [--apply | --verify]",\n    "",\n    "option'
    b's:",\n    "  -h, --help           show this help message and exit",\n    "  --env-file ENV_FI'
    b'LE  Explicit Neon .env.local for direct admin access during --apply/--verify.",\n    "  --app'
    b'ly              Apply pending schema migrations.",\n    "  --verify             Read-only con'
    b'nection/schema readiness."\n   ],\n   "stderr": []\n  },\n  "gdp-resilience-ingest": {\n   "e'
    b'xit": 0,\n   "stdout": [\n    "usage: example-command [-h] --sources SOURCES --handoff-dir HA'
    b"NDOFF_DIR [--root ROOT] [--receipt-dir RECEIPT_DIR] [--backend {local,s3}] [--bucket BUCKET] "
    b'[--endpoint-url ENDPOINT_URL] [--region REGION] [--key-prefix KEY_PREFIX] [--apply]",\n    ""'
    b",\n    \"Load the research study's immutable source snapshots through the existing BlobStore."
    b" The independently pinned inventory is compared with every trusted registry handoff before an"
    b'y destination is constructed. This command does not curate or publish SQL.",\n    "",\n    "o'
    b'ptions:",\n    "  -h, --help            show this help message and exit",\n    "  --sources S'
    b'OURCES",\n    "  --handoff-dir HANDOFF_DIR",\n    "  --root ROOT",\n    "  --receipt-dir RECE'
    b'IPT_DIR",\n    "  --backend {local,s3}",\n    "  --bucket BUCKET",\n    "  --endpoint-url END'
    b'POINT_URL",\n    "  --region REGION",\n    "  --key-prefix KEY_PREFIX",\n    "  --apply"\n   '
    b'],\n   "stderr": []\n  },\n  "gdp-resilience-silver": {\n   "exit": 0,\n   "stdout": [\n    "'
    b"usage: example-command [-h] --sources SOURCES --handoff-dir HANDOFF_DIR --bronze-summary BRON"
    b"ZE_SUMMARY --receipt-dir RECEIPT_DIR [--root ROOT] [--output-root OUTPUT_ROOT] [--backend {lo"
    b"cal,s3}] [--bucket BUCKET] [--endpoint-url ENDPOINT_URL] [--region REGION] [--key-prefix KEY_"
    b'PREFIX] [--apply]",\n    "",\n    "Preview and explicitly materialize the receipt-bound GDP r'
    b'esilience Silver model.",\n    "",\n    "options:",\n    "  -h, --help            show this h'
    b'elp message and exit",\n    "  --sources SOURCES",\n    "  --handoff-dir HANDOFF_DIR",\n    "'
    b'  --bronze-summary BRONZE_SUMMARY",\n    "  --receipt-dir RECEIPT_DIR",\n    "  --root ROOT",'
    b'\n    "  --output-root OUTPUT_ROOT",\n    "  --backend {local,s3}",\n    "  --bucket BUCKET",'
    b'\n    "  --endpoint-url ENDPOINT_URL",\n    "  --region REGION",\n    "  --key-prefix KEY_PRE'
    b'FIX",\n    "  --apply"\n   ],\n   "stderr": []\n  },\n  "gdp-resilience-gold": {\n   "exit": '
    b'0,\n   "stdout": [\n    "usage: example-command [-h] --sources SOURCES --handoff-dir HANDOFF_'
    b"DIR --silver-receipt SILVER_RECEIPT [--silver-root SILVER_ROOT] [--output-root OUTPUT_ROOT] ["
    b'--apply]",\n    "",\n    "Preview or explicitly materialize the receipt-bound GDP resilience '
    b'Gold tables.",\n    "",\n    "options:",\n    "  -h, --help            show this help message'
    b' and exit",\n    "  --sources SOURCES",\n    "  --handoff-dir HANDOFF_DIR",\n    "  --silver-'
    b'receipt SILVER_RECEIPT",\n    "  --silver-root SILVER_ROOT",\n    "  --output-root OUTPUT_ROO'
    b'T",\n    "  --apply"\n   ],\n   "stderr": []\n  },\n  "gdp-resilience-postgres": {\n   "exit"'
    b': 0,\n   "stdout": [\n    "usage: example-command [-h] --target-id TARGET_ID [--sources SOURC'
    b"ES] [--handoff-dir HANDOFF_DIR] [--silver-receipt SILVER_RECEIPT] [--silver-root SILVER_ROOT]"
    b" [--gold-receipt GOLD_RECEIPT] [--gold-root GOLD_ROOT] [--vintage-sha256 VINTAGE_SHA256] {pre"
    b'view,init-schema,apply,verify}",\n    "",\n    "Explicit local or Neon-development publicatio'
    b'n of an immutable Gold vintage.",\n    "",\n    "positional arguments:",\n    "  {preview,ini'
    b't-schema,apply,verify}",\n    "",\n    "options:",\n    "  -h, --help            show this he'
    b'lp message and exit",\n    "  --target-id TARGET_ID",\n    "                        Local or '
    b'Neon development label",\n    "  --sources SOURCES",\n    "  --handoff-dir HANDOFF_DIR",\n   '
    b' "  --silver-receipt SILVER_RECEIPT",\n    "  --silver-root SILVER_ROOT",\n    "  --gold-rece'
    b'ipt GOLD_RECEIPT",\n    "  --gold-root GOLD_ROOT",\n    "  --vintage-sha256 VINTAGE_SHA256"\n'
    b'   ],\n   "stderr": []\n  },\n  "gdp-resilience-serve": {\n   "exit": 0,\n   "stdout": [\n   '
    b' "usage: example-command [-h] --target-id TARGET_ID [--production] [--db-host DB_HOST] [--db-'
    b"name DB_NAME] --vintage-sha256 VINTAGE_SHA256 --sources SOURCES --handoff-dir HANDOFF_DIR --s"
    b"ilver-receipt SILVER_RECEIPT [--silver-root SILVER_ROOT] --gold-receipt GOLD_RECEIPT [--gold-"
    b'root GOLD_ROOT] [--port PORT]",\n    "",\n    "Serve one exact accepted GDP Gold vintage on n'
    b'umeric IPv4 loopback.",\n    "",\n    "options:",\n    "  -h, --help            show this hel'
    b'p message and exit",\n    "  --target-id TARGET_ID",\n    "  --production",\n    "  --db-host'
    b' DB_HOST",\n    "  --db-name DB_NAME",\n    "  --vintage-sha256 VINTAGE_SHA256",\n    "  --so'
    b'urces SOURCES",\n    "  --handoff-dir HANDOFF_DIR",\n    "  --silver-receipt SILVER_RECEIPT",'
    b'\n    "  --silver-root SILVER_ROOT",\n    "  --gold-receipt GOLD_RECEIPT",\n    "  --gold-roo'
    b't GOLD_ROOT",\n    "  --port PORT"\n   ],\n   "stderr": []\n  },\n  "gdp-resilience-deploy": '
    b'{\n   "exit": 0,\n   "stdout": [\n    "usage: example-command [-h] [--sources SOURCES] [--han'
    b"doff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--backend {local,r2}] [--object-root OBJECT_RO"
    b"OT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--prepared-receipt PREPARED_RECEIPT]"
    b" [--vintage-sha256 VINTAGE_SHA256] [--target-id TARGET_ID] [--db-host DB_HOST] [--db-name DB_"
    b'NAME] [--db-port DB_PORT] {plan,prepare,preview,init-schema,publish,verify}",\n    "",\n    "'
    b'Run the GDP resilience deployment in separately approved stages.",\n    "",\n    "positional '
    b'arguments:",\n    "  {plan,prepare,preview,init-schema,publish,verify}",\n    "",\n    "optio'
    b'ns:",\n    "  -h, --help            show this help message and exit",\n    "  --sources SOURC'
    b'ES",\n    "  --handoff-dir HANDOFF_DIR",\n    "  --work-root WORK_ROOT",\n    "  --backend {l'
    b'ocal,r2}",\n    "  --object-root OBJECT_ROOT",\n    "                        Local developmen'
    b't store only.",\n    "  --r2-bucket R2_BUCKET",\n    "  --r2-endpoint R2_ENDPOINT",\n    "  -'
    b'-prepared-receipt PREPARED_RECEIPT",\n    "  --vintage-sha256 VINTAGE_SHA256",\n    "  --targ'
    b'et-id TARGET_ID",\n    "  --db-host DB_HOST",\n    "  --db-name DB_NAME",\n    "  --db-port D'
    b'B_PORT"\n   ],\n   "stderr": []\n  },\n  "ons-pay-curate": {\n   "exit": 0,\n   "stdout": [\n'
    b'    "usage: example-command [-h] --receipt RECEIPT [--object-root OBJECT_ROOT] [--output-root'
    b' OUTPUT_ROOT]",\n    "",\n    "Model ONS pay as Silver/Gold Parquet tables",\n    "",\n    "o'
    b'ptions:",\n    "  -h, --help            show this help message and exit",\n    "  --receipt R'
    b'ECEIPT     Successful registry ingestion JSON",\n    "  --object-root OBJECT_ROOT",\n    "  -'
    b'-output-root OUTPUT_ROOT"\n   ],\n   "stderr": []\n  },\n  "ons-pay-refresh": {\n   "exit": 0'
    b',\n   "stdout": [\n    "usage: data-platform-lab ons-pay-refresh [-h] (--source HANDOFF_JSON '
    b"PINNED_CHECKOUT | --fetch-source HANDOFF_JSON REGISTRY_COMMIT | --job JOB) [--save-job SAVE_J"
    b"OB] [--timeout-seconds TIMEOUT_SECONDS] [--max-attempts MAX_ATTEMPTS] [--retry-delay-seconds "
    b"RETRY_DELAY_SECONDS] [--max-object-bytes MAX_OBJECT_BYTES] [--max-source-bytes MAX_SOURCE_BYT"
    b"ES] [--reuse-verified] [--object-root OBJECT_ROOT] [--backend {local,s3}] [--bucket BUCKET] ["
    b"--endpoint-url ENDPOINT_URL] [--region REGION] [--key-prefix KEY_PREFIX] [--output-root OUTPU"
    b'T_ROOT] [--max-source-age-days MAX_SOURCE_AGE_DAYS] [--load-only] [--dry-run]",\n    "",\n   '
    b' "Verify, ingest and curate pinned ONS pay vintages, or stop after raw loading.",\n    "",\n '
    b'   "options:",\n    "  -h, --help            show this help message and exit",\n    "  --sour'
    b'ce HANDOFF_JSON PINNED_CHECKOUT",\n    "                        Repeat for historical snapsho'
    b'ts, in intended backfill order.",\n    "  --fetch-source HANDOFF_JSON REGISTRY_COMMIT",\n    '
    b'"                        Explicitly fetch a pinned ONS registry snapshot; repeat in backfill '
    b'order.",\n    "  --job JOB             Run a saved JSON refresh job; only --dry-run may accom'
    b'pany it.",\n    "  --save-job SAVE_JOB   Save a new pinned job without running it; add --dry-'
    b'run to preview without writes.",\n    "  --timeout-seconds TIMEOUT_SECONDS",\n    "          '
    b'              Fetch socket timeout, at most 300 (default: 30)",\n    "  --max-attempts MAX_AT'
    b'TEMPTS",\n    "                        Fetch attempts per object, 1-5 (default: 1; no retries'
    b')",\n    "  --retry-delay-seconds RETRY_DELAY_SECONDS",\n    "                        Initial'
    b' fetch retry delay, at most 30 (default: 1)",\n    "  --max-object-bytes MAX_OBJECT_BYTES",\n'
    b'    "                        Fetch budget per object (default: 16777216)",\n    "  --max-sour'
    b'ce-bytes MAX_SOURCE_BYTES",\n    "                        Fetch budget per handoff (default: '
    b'67108864)",\n    "  --reuse-verified      Verify existing raw objects and fetch only missing '
    b'ones (requires --fetch-source).",\n    "  --object-root OBJECT_ROOT",\n    "                 '
    b'       Default: ../data/object-store",\n    "  --backend {local,s3}  Raw storage backend (def'
    b'ault: local).",\n    "  --bucket BUCKET       Explicit bucket required with --backend s3.",\n'
    b'    "  --endpoint-url ENDPOINT_URL",\n    "                        Optional S3-compatible HTT'
    b'P(S) endpoint.",\n    "  --region REGION       Optional S3 signing region.",\n    "  --key-pr'
    b'efix KEY_PREFIX",\n    "                        Optional literal S3 key prefix.",\n    "  --o'
    b'utput-root OUTPUT_ROOT",\n    "                        Default: ../data",\n    "  --max-sourc'
    b'e-age-days MAX_SOURCE_AGE_DAYS",\n    "                        Optional retrieval-age SLA; om'
    b'it for intentionally historical backfills.",\n    "  --load-only           Stop after verifie'
    b'd raw loading and write a separate load audit.",\n    "  --dry-run             Read-only mani'
    b'fest/freshness preflight; no source reads, network access or writes."\n   ],\n   "stderr": []'
    b'\n  },\n  "ons-pay-transform": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-la'
    b"b ons-pay-transform [-h] --load-audit LOAD_AUDIT [--load-sha256 LOAD_SHA256] [--object-root O"
    b"BJECT_ROOT] [--backend {local,s3}] [--bucket BUCKET] [--endpoint-url ENDPOINT_URL] [--region "
    b'REGION] [--key-prefix KEY_PREFIX] --output-root OUTPUT_ROOT [--dry-run]",\n    "",\n    "Tran'
    b'sform a successful raw-load batch without downloading sources.",\n    "",\n    "options:",\n '
    b'   "  -h, --help            show this help message and exit",\n    "  --load-audit LOAD_AUDIT'
    b'",\n    "  --load-sha256 LOAD_SHA256",\n    "                        Optional exact SHA-256 f'
    b'rom a previous preview.",\n    "  --object-root OBJECT_ROOT",\n    "                        R'
    b'equired for local raw storage.",\n    "  --backend {local,s3}  Raw storage backend (default: '
    b'local).",\n    "  --bucket BUCKET       Explicit bucket required with --backend s3.",\n    " '
    b' --endpoint-url ENDPOINT_URL",\n    "                        Optional S3-compatible HTTP(S) e'
    b'ndpoint.",\n    "  --region REGION       Optional S3 signing region.",\n    "  --key-prefix K'
    b'EY_PREFIX",\n    "                        Optional literal S3 key prefix.",\n    "  --output-'
    b'root OUTPUT_ROOT",\n    "  --dry-run             Validate receipt links only; do not read sto'
    b'red data or write files."\n   ],\n   "stderr": []\n  },\n  "ons-pay-monitor": {\n   "exit": 0'
    b',\n   "stdout": [\n    "usage: data-platform-lab ons-pay-monitor [-h] [--data-root DATA_ROOT]'
    b" --registry-commit REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 [--model-version {1}] [--max"
    b"-source-age-days MAX_SOURCE_AGE_DAYS] [--max-refresh-age-hours MAX_REFRESH_AGE_HOURS] [--work"
    b"flow {refresh,transform}] [--max-transform-age-hours MAX_TRANSFORM_AGE_HOURS] [--max-missing-"
    b'pay-percent MAX_MISSING_PAY_PERCENT] [--format {json,prometheus}] [--textfile TEXTFILE]",\n  '
    b'  "",\n    "Read-only integrity, freshness and audit checks for a pinned ONS vintage.",\n    '
    b'"",\n    "options:",\n    "  -h, --help            show this help message and exit",\n    "  '
    b'--data-root DATA_ROOT",\n    "  --registry-commit REGISTRY_COMMIT",\n    "                   '
    b'     Exact 40-hex Git commit",\n    "  --source-sha256 SOURCE_SHA256",\n    "                '
    b'        Exact 64-hex canonical CSV hash",\n    "  --model-version {1}",\n    "  --max-source-'
    b'age-days MAX_SOURCE_AGE_DAYS",\n    "  --max-refresh-age-hours MAX_REFRESH_AGE_HOURS",\n    "'
    b'  --workflow {refresh,transform}",\n    "                        Audit workflow to assess; de'
    b'fault: refresh.",\n    "  --max-transform-age-hours MAX_TRANSFORM_AGE_HOURS",\n    "  --max-m'
    b'issing-pay-percent MAX_MISSING_PAY_PERCENT",\n    "  --format {json,prometheus}",\n    "  --t'
    b"extfile TEXTFILE   Opt-in atomic .prom output for a local textfile collector (requires --form"
    b'at prometheus)"\n   ],\n   "stderr": []\n  },\n  "ons-pay-job-status": {\n   "exit": 0,\n   "'
    b'stdout": [\n    "usage: data-platform-lab ons-pay-job-status [-h] --job JOB [--max-success-ag'
    b'e-hours MAX_SUCCESS_AGE_HOURS]",\n    "",\n    "Read completed audits for the exact saved job'
    b'; no ingestion or data checks.",\n    "",\n    "options:",\n    "  -h, --help            show'
    b' this help message and exit",\n    "  --job JOB",\n    "  --max-success-age-hours MAX_SUCCESS'
    b'_AGE_HOURS",\n    "                        Optional non-negative limit on hours since the las'
    b't complete success."\n   ],\n   "stderr": []\n  },\n  "ons-pay-load-verify": {\n   "exit": 0,'
    b'\n   "stdout": [\n    "usage: data-platform-lab ons-pay-load-verify [-h] --load-audit LOAD_AU'
    b"DIT [--object-root OBJECT_ROOT] [--backend {local,s3}] [--bucket BUCKET] [--endpoint-url ENDP"
    b"OINT_URL] [--region REGION] [--key-prefix KEY_PREFIX] [--load-sha256 LOAD_SHA256] [--max-sour"
    b"ce-age-days MAX_SOURCE_AGE_DAYS] [--max-object-bytes MAX_OBJECT_BYTES] [--max-total-bytes MAX"
    b'_TOTAL_BYTES]",\n    "",\n    "Read-only integrity and optional source-age checks for local o'
    b'r S3 raw loads.",\n    "",\n    "options:",\n    "  -h, --help            show this help mess'
    b'age and exit",\n    "  --load-audit LOAD_AUDIT",\n    "  --object-root OBJECT_ROOT",\n    "  '
    b'                      Required for local raw storage.",\n    "  --backend {local,s3}  Raw sto'
    b'rage backend (default: local).",\n    "  --bucket BUCKET       Explicit bucket required with '
    b'--backend s3.",\n    "  --endpoint-url ENDPOINT_URL",\n    "                        Optional '
    b'S3-compatible HTTP(S) endpoint.",\n    "  --region REGION       Optional S3 signing region.",'
    b'\n    "  --key-prefix KEY_PREFIX",\n    "                        Optional literal S3 key pref'
    b'ix.",\n    "  --load-sha256 LOAD_SHA256",\n    "                        Optional exact SHA-25'
    b'6 of the selected load audit.",\n    "  --max-source-age-days MAX_SOURCE_AGE_DAYS",\n    "   '
    b'                     Optional non-negative source age limit.",\n    "  --max-object-bytes MAX'
    b'_OBJECT_BYTES",\n    "  --max-total-bytes MAX_TOTAL_BYTES"\n   ],\n   "stderr": []\n  },\n  "'
    b'ons-pay-publish": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab ons-pay-pub'
    b"lish [-h] [--data-root DATA_ROOT] [--env-file ENV_FILE] --model-version {1} --registry-commit"
    b" REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 --table {geography_year,local_authority_yoy} -"
    b"-sink {postgresql,mongodb} [--target-id TARGET_ID] [--max-rows MAX_ROWS] [--statement-timeout"
    b"-ms STATEMENT_TIMEOUT_MS] [--lock-timeout-ms LOCK_TIMEOUT_MS] [--apply | --verify] [--baselin"
    b'e-attempt-id BASELINE_ATTEMPT_ID] [--record-evidence] [--attempt-id ATTEMPT_ID]",\n    "",\n '
    b'   "Preview, explicitly publish, or verify one pinned ONS pay Gold vintage.",\n    "",\n    "'
    b'options:",\n    "  -h, --help            show this help message and exit",\n    "  --data-roo'
    b't DATA_ROOT",\n    "  --env-file ENV_FILE   Neon .env.local for PostgreSQL; used only with --'
    b'apply/--verify.",\n    "  --model-version {1}",\n    "  --registry-commit REGISTRY_COMMIT",\n'
    b'    "  --source-sha256 SOURCE_SHA256",\n    "  --table {geography_year,local_authority_yoy}",'
    b'\n    "  --sink {postgresql,mongodb}",\n    "  --target-id TARGET_ID",\n    "                '
    b'        Non-secret target label (1-64 lowercase letters/digits/_/-, starting with a letter)."'
    b',\n    "  --max-rows MAX_ROWS   Source row cap (1-100000).",\n    "  --statement-timeout-ms S'
    b'TATEMENT_TIMEOUT_MS",\n    "                        PostgreSQL per-statement timeout in milli'
    b'seconds (1-2147483647).",\n    "  --lock-timeout-ms LOCK_TIMEOUT_MS",\n    "                 '
    b'       PostgreSQL per-lock-wait timeout in milliseconds (1-2147483647).",\n    "  --apply    '
    b'           Publish and require acceptance.",\n    "  --verify              Read and reconcile'
    b'; never write.",\n    "  --baseline-attempt-id BASELINE_ATTEMPT_ID",\n    "                  '
    b'      With --verify, require a matching accepted archive UUID before reading the sink.",\n   '
    b' "  --record-evidence     Persist an immutable outcome; requires --apply and a POSIX filesyst'
    b'em.",\n    "  --attempt-id ATTEMPT_ID",\n    "                        Canonical UUID for --re'
    b'cord-evidence; generated if omitted."\n   ],\n   "stderr": []\n  },\n  "ons-pay-publish-plan"'
    b': {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab ons-pay-publish-plan [-h] ['
    b"--data-root DATA_ROOT] [--model-version {1}] --registry-commit REGISTRY_COMMIT --source-sha25"
    b"6 SOURCE_SHA256 --table {geography_year,local_authority_yoy} --shape {relational,document} [-"
    b'-max-rows MAX_ROWS]",\n    "",\n    "Preview pinned ONS pay Gold rows for a future SQL or doc'
    b'ument sink.",\n    "",\n    "options:",\n    "  -h, --help            show this help message '
    b'and exit",\n    "  --data-root DATA_ROOT",\n    "  --model-version {1}",\n    "  --registry-c'
    b'ommit REGISTRY_COMMIT",\n    "  --source-sha256 SOURCE_SHA256",\n    "  --table {geography_ye'
    b'ar,local_authority_yoy}",\n    "  --shape {relational,document}",\n    "  --max-rows MAX_ROWS'
    b'   Fail above this row count (1-100000)"\n   ],\n   "stderr": []\n  },\n  "ons-pay-publicatio'
    b'n-history": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab ons-pay-publicati'
    b"on-history [-h] [--data-root DATA_ROOT] [--last LAST] [--target-id TARGET_ID] [--attempt-id A"
    b'TTEMPT_ID]",\n    "",\n    "options:",\n    "  -h, --help            show this help message a'
    b'nd exit",\n    "  --data-root DATA_ROOT",\n    "  --last LAST           Latest records (1-100'
    b'00).",\n    "  --target-id TARGET_ID",\n    "                        Show only records with t'
    b'his non-secret target label.",\n    "  --attempt-id ATTEMPT_ID",\n    "                      '
    b'  Inspect one canonical UUID, after validating all history."\n   ],\n   "stderr": []\n  },\n '
    b' "ons-pay-publication-status": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-la'
    b"b ons-pay-publication-status [-h] [--data-root DATA_ROOT] --model-version {1} --registry-comm"
    b"it REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 --sink {postgresql,mongodb} --table {geograp"
    b"hy_year,local_authority_yoy} [--target-id TARGET_ID] [--max-age-hours MAX_AGE_HOURS] [--forma"
    b't {json,prometheus}] [--textfile TEXTFILE]",\n    "",\n    "options:",\n    "  -h, --help    '
    b'        show this help message and exit",\n    "  --data-root DATA_ROOT",\n    "  --model-ver'
    b'sion {1}",\n    "  --registry-commit REGISTRY_COMMIT",\n    "  --source-sha256 SOURCE_SHA256"'
    b',\n    "  --sink {postgresql,mongodb}",\n    "  --table {geography_year,local_authority_yoy}"'
    b',\n    "  --target-id TARGET_ID",\n    "                        Exact target label; omit to s'
    b'elect only unlabeled records.",\n    "  --max-age-hours MAX_AGE_HOURS",\n    "               '
    b'         Maximum age of the latest accepted attempt; positive finite hours.",\n    "  --forma'
    b't {json,prometheus}",\n    "  --textfile TEXTFILE   Atomic .prom output; requires --format pr'
    b'ometheus."\n   ],\n   "stderr": []\n  },\n  "ons-pay-serve": {\n   "exit": 0,\n   "stdout": ['
    b'\n    "usage: data-platform-lab ons-pay-serve [-h] [--data-root DATA_ROOT] [--host HOST] [--p'
    b"ort PORT] [--backend {parquet,postgresql}] [--target-id TARGET_ID] [--reader-env-file READER_"
    b'ENV_FILE]",\n    "",\n    "Serve SHA-pinned ONS Gold from Parquet or accepted PostgreSQL publ'
    b'ications.",\n    "",\n    "options:",\n    "  -h, --help            show this help message an'
    b'd exit",\n    "  --data-root DATA_ROOT",\n    "  --host HOST           Loopback by default (n'
    b'o auth).",\n    "  --port PORT",\n    "  --backend {parquet,postgresql}",\n    "  --target-id'
    b' TARGET_ID",\n    "                        Exact publication target; required for PostgreSQL.'
    b'",\n    "  --reader-env-file READER_ENV_FILE",\n    "                        Private file wit'
    b'h one JSON-quoted reader setting; PostgreSQL only."\n   ],\n   "stderr": []\n  },\n  "ons-pay'
    b'-compare": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab ons-pay-compare [-'
    b"h] [--data-root DATA_ROOT] [--model-version {1}] --baseline-registry-commit BASELINE_REGISTRY"
    b"_COMMIT --baseline-source-sha256 BASELINE_SOURCE_SHA256 --candidate-registry-commit CANDIDATE"
    b"_REGISTRY_COMMIT --candidate-source-sha256 CANDIDATE_SOURCE_SHA256 [--max-added-rows MAX_ADDE"
    b"D_ROWS] [--max-removed-rows MAX_REMOVED_ROWS] [--max-revised-rows MAX_REVISED_ROWS] [--max-ne"
    b"wly-missing-pay-rows MAX_NEWLY_MISSING_PAY_ROWS] [--max-missing-pay-increase-pp MAX_MISSING_P"
    b"AY_INCREASE_PP] [--max-absolute-pay-revision-gbp MAX_ABSOLUTE_PAY_REVISION_GBP] [--examples-p"
    b'er-change EXAMPLES_PER_CHANGE]",\n    "",\n    "Compare two SHA-pinned Silver vintages before'
    b' candidate publication.",\n    "",\n    "options:",\n    "  -h, --help            show this h'
    b'elp message and exit",\n    "  --data-root DATA_ROOT",\n    "  --model-version {1}",\n    "  '
    b'--baseline-registry-commit BASELINE_REGISTRY_COMMIT",\n    "  --baseline-source-sha256 BASELI'
    b'NE_SOURCE_SHA256",\n    "  --candidate-registry-commit CANDIDATE_REGISTRY_COMMIT",\n    "  --'
    b'candidate-source-sha256 CANDIDATE_SOURCE_SHA256",\n    "  --max-added-rows MAX_ADDED_ROWS",\n'
    b'    "  --max-removed-rows MAX_REMOVED_ROWS",\n    "  --max-revised-rows MAX_REVISED_ROWS",\n '
    b'   "  --max-newly-missing-pay-rows MAX_NEWLY_MISSING_PAY_ROWS",\n    "  --max-missing-pay-inc'
    b'rease-pp MAX_MISSING_PAY_INCREASE_PP",\n    "  --max-absolute-pay-revision-gbp MAX_ABSOLUTE_P'
    b'AY_REVISION_GBP",\n    "  --examples-per-change EXAMPLES_PER_CHANGE"\n   ],\n   "stderr": []'
    b'\n  },\n  "research-refresh": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab'
    b" research-refresh [-h] --job JOB [--archive-backend {local,r2}] [--archive-root ARCHIVE_ROOT]"
    b" [--work-root WORK_ROOT] [--raw-backend {offline,r2}] [--cache-root CACHE_ROOT] {plan,apply,v"
    b'erify}",\n    "",\n    "positional arguments:",\n    "  {plan,apply,verify}",\n    "",\n    "'
    b'options:",\n    "  -h, --help            show this help message and exit",\n    "  --job JOB"'
    b',\n    "  --archive-backend {local,r2}",\n    "  --archive-root ARCHIVE_ROOT",\n    "  --work'
    b'-root WORK_ROOT",\n    "  --raw-backend {offline,r2}",\n    "  --cache-root CACHE_ROOT"\n   ]'
    b',\n   "stderr": []\n  },\n  "ons-pay-release": {\n   "exit": 0,\n   "stdout": [\n    "usage: '
    b"data-platform-lab ons-pay-release [-h] [--data-root DATA_ROOT] {status,assess,trends,alerts,r"
    b"eplay-alerts,compare-alert-policies,validate-alert-policy,validate-alert-comparison-gate,acti"
    b'vate,rollback} ...",\n    "",\n    "Review and optionally apply a pinned local ONS pay releas'
    b'e decision.",\n    "",\n    "positional arguments:",\n    "  {status,assess,trends,alerts,rep'
    b"lay-alerts,compare-alert-policies,validate-alert-policy,validate-alert-comparison-gate,activa"
    b'te,rollback}",\n    "    status              Validate and show active release history (read-o'
    b'nly)",\n    "    assess              Check active health and advise on rollback",\n    "    t'
    b'rends              Read validated historical assessments",\n    "    alerts              Read'
    b'-only history-based quality alert policies",\n    "    replay-alerts       Replay verified hi'
    b'storical quality checks",\n    "    compare-alert-policies",\n    "                        Co'
    b'mpare two policies at the same verified checkpoints",\n    "    validate-alert-policy",\n    '
    b'"                        Validate a policy file without requiring a release",\n    "    valid'
    b'ate-alert-comparison-gate",\n    "                        Validate an acceptance gate without'
    b' reading release history",\n    "    activate            Preview or apply an exact candidate"'
    b',\n    "    rollback            Preview or apply a prior active version",\n    "",\n    "opti'
    b'ons:",\n    "  -h, --help            show this help message and exit",\n    "  --data-root DA'
    b'TA_ROOT"\n   ],\n   "stderr": []\n  },\n  "neon-production": {\n   "exit": 0,\n   "stdout": ['
    b'\n    "usage: data-platform-lab neon-production [-h] --db-host DB_HOST --db-name DB_NAME [--c'
    b"onfirm-host CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_R"
    b"OOT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--data-root DAT"
    b"A_ROOT] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--attempt-id ATT"
    b"EMPT_ID] {plan,status,init-schema,preview-gdp,publish-gdp,verify-gdp,preview-ons,publish-ons,"
    b'verify-ons}",\n    "",\n    "positional arguments:",\n    "  {plan,status,init-schema,preview'
    b'-gdp,publish-gdp,verify-gdp,preview-ons,publish-ons,verify-ons}",\n    "",\n    "options:",\n'
    b'    "  -h, --help            show this help message and exit",\n    "  --db-host DB_HOST",\n '
    b'   "  --db-name DB_NAME",\n    "  --confirm-host CONFIRM_HOST",\n    "                       '
    b' Repeat the reviewed host for production writes.",\n    "  --sources SOURCES",\n    "  --hand'
    b'off-dir HANDOFF_DIR",\n    "  --work-root WORK_ROOT",\n    "  --prepared-receipt PREPARED_REC'
    b'EIPT",\n    "  --vintage-sha256 VINTAGE_SHA256",\n    "  --data-root DATA_ROOT",\n    "  --re'
    b'gistry-commit REGISTRY_COMMIT",\n    "  --source-sha256 SOURCE_SHA256",\n    "  --attempt-id '
    b'ATTEMPT_ID"\n   ],\n   "stderr": []\n  },\n  "ons-pay-postgres": {\n   "exit": 0,\n   "stdout'
    b'": [\n    "usage: data-platform-lab ons-pay-postgres [-h] --handoff HANDOFF [--registry-root '
    b"REGISTRY_ROOT] --registry-commit REGISTRY_COMMIT --dataset-id DATASET_ID --source-sha256 SOUR"
    b"CE_SHA256 --data-root DATA_ROOT [--env-file ENV_FILE] [--object-root OBJECT_ROOT] [--backend "
    b"{local,s3}] [--bucket BUCKET] [--endpoint-url ENDPOINT_URL] [--region REGION] [--key-prefix K"
    b"EY_PREFIX] [--reuse-verified] --target-id TARGET_ID --attempt-id ATTEMPT_ID [--statement-time"
    b'out-ms STATEMENT_TIMEOUT_MS] [--lock-timeout-ms LOCK_TIMEOUT_MS] [--apply]",\n    "",\n    "P'
    b'review or explicitly ingest, curate and publish both pinned ONS Gold tables.",\n    "",\n    '
    b'"options:",\n    "  -h, --help            show this help message and exit",\n    "  --handoff'
    b' HANDOFF",\n    "  --registry-root REGISTRY_ROOT",\n    "                        Pinned check'
    b'out; omit for pinned HTTPS.",\n    "  --registry-commit REGISTRY_COMMIT",\n    "  --dataset-i'
    b'd DATASET_ID",\n    "  --source-sha256 SOURCE_SHA256",\n    "  --data-root DATA_ROOT",\n    "'
    b'  --env-file ENV_FILE   Optional Neon .env.local; read only for an explicit --apply.",\n    "'
    b'  --object-root OBJECT_ROOT",\n    "  --backend {local,s3}  Raw storage backend (default: loc'
    b'al).",\n    "  --bucket BUCKET       Explicit bucket required with --backend s3.",\n    "  --'
    b'endpoint-url ENDPOINT_URL",\n    "                        Optional S3-compatible HTTP(S) endp'
    b'oint.",\n    "  --region REGION       Optional S3 signing region.",\n    "  --key-prefix KEY_'
    b'PREFIX",\n    "                        Optional literal S3 key prefix.",\n    "  --reuse-veri'
    b'fied      HTTPS raw cache reuse.",\n    "  --target-id TARGET_ID",\n    "  --attempt-id ATTEM'
    b'PT_ID",\n    "                        UUID namespace for two table attempts.",\n    "  --stat'
    b'ement-timeout-ms STATEMENT_TIMEOUT_MS",\n    "  --lock-timeout-ms LOCK_TIMEOUT_MS",\n    "  -'
    b'-apply               Enable storage and database writes."\n   ],\n   "stderr": []\n  }\n },\n'
    b' "usage": {\n  "registry-ingest": [\n   {\n    "exit": 2,\n    "stdout": [\n     "{\\"error\\'
    b'": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"Invalid or missing arguments; use '
    b'example-command --help.\\"}}"\n    ],\n    "stderr": []\n   },\n   {\n    "exit": 2,\n    "st'
    b'dout": [\n     "{\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"Invalid'
    b' or missing arguments; use example-command --help.\\"}}"\n    ],\n    "stderr": []\n   },\n  '
    b' {\n    "exit": 2,\n    "stdout": [\n     "{\\"error\\": {\\"code\\": \\"invalid_arguments\\"'
    b', \\"message\\": \\"Invalid or missing arguments; use example-command --help.\\"}}"\n    ],\n'
    b'    "stderr": []\n   }\n  ],\n  "postgres-service": [\n   {\n    "exit": 2,\n    "stdout": []'
    b',\n    "stderr": [\n     "Invalid PostgreSQL service arguments."\n    ]\n   },\n   {\n    "ex'
    b'it": 2,\n    "stdout": [],\n    "stderr": [\n     "Invalid PostgreSQL service arguments."\n  '
    b'  ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "Set DPL_POSTGRES_'
    b'SERVICE_DSN or provide an unpooled Neon URL with --env-file."\n    ]\n   }\n  ],\n  "gdp-resi'
    b'lience-ingest": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: exa'
    b"mple-command [-h] --sources SOURCES --handoff-dir HANDOFF_DIR [--root ROOT] [--receipt-dir RE"
    b"CEIPT_DIR] [--backend {local,s3}] [--bucket BUCKET] [--endpoint-url ENDPOINT_URL] [--region R"
    b'EGION] [--key-prefix KEY_PREFIX] [--apply]",\n     "example-command: error: the following arg'
    b'uments are required: --sources, --handoff-dir"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdo'
    b'ut": [],\n    "stderr": [\n     "usage: example-command [-h] --sources SOURCES --handoff-dir '
    b"HANDOFF_DIR [--root ROOT] [--receipt-dir RECEIPT_DIR] [--backend {local,s3}] [--bucket BUCKET"
    b'] [--endpoint-url ENDPOINT_URL] [--region REGION] [--key-prefix KEY_PREFIX] [--apply]",\n    '
    b' "example-command: error: the following arguments are required: --sources, --handoff-dir"\n  '
    b'  ]\n   }\n  ],\n  "gdp-resilience-silver": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "'
    b'stderr": [\n     "usage: example-command [-h] --sources SOURCES --handoff-dir HANDOFF_DIR --b'
    b"ronze-summary BRONZE_SUMMARY --receipt-dir RECEIPT_DIR [--root ROOT] [--output-root OUTPUT_RO"
    b"OT] [--backend {local,s3}] [--bucket BUCKET] [--endpoint-url ENDPOINT_URL] [--region REGION] "
    b'[--key-prefix KEY_PREFIX] [--apply]",\n     "example-command: error: the following arguments '
    b'are required: --sources, --handoff-dir, --bronze-summary, --receipt-dir"\n    ]\n   },\n   {'
    b'\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-command [-h] --sou'
    b"rces SOURCES --handoff-dir HANDOFF_DIR --bronze-summary BRONZE_SUMMARY --receipt-dir RECEIPT_"
    b"DIR [--root ROOT] [--output-root OUTPUT_ROOT] [--backend {local,s3}] [--bucket BUCKET] [--end"
    b'point-url ENDPOINT_URL] [--region REGION] [--key-prefix KEY_PREFIX] [--apply]",\n     "exampl'
    b"e-command: error: the following arguments are required: --sources, --handoff-dir, --bronze-su"
    b'mmary, --receipt-dir"\n    ]\n   }\n  ],\n  "gdp-resilience-gold": [\n   {\n    "exit": 2,\n '
    b'   "stdout": [],\n    "stderr": [\n     "usage: example-command [-h] --sources SOURCES --hand'
    b"off-dir HANDOFF_DIR --silver-receipt SILVER_RECEIPT [--silver-root SILVER_ROOT] [--output-roo"
    b't OUTPUT_ROOT] [--apply]",\n     "example-command: error: the following arguments are require'
    b'd: --sources, --handoff-dir, --silver-receipt"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdo'
    b'ut": [],\n    "stderr": [\n     "usage: example-command [-h] --sources SOURCES --handoff-dir '
    b"HANDOFF_DIR --silver-receipt SILVER_RECEIPT [--silver-root SILVER_ROOT] [--output-root OUTPUT"
    b'_ROOT] [--apply]",\n     "example-command: error: the following arguments are required: --sou'
    b'rces, --handoff-dir, --silver-receipt"\n    ]\n   }\n  ],\n  "gdp-resilience-postgres": [\n  '
    b' {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-command [-h] --t'
    b"arget-id TARGET_ID [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--silver-receipt SILVER_R"
    b"ECEIPT] [--silver-root SILVER_ROOT] [--gold-receipt GOLD_RECEIPT] [--gold-root GOLD_ROOT] [--"
    b'vintage-sha256 VINTAGE_SHA256] {preview,init-schema,apply,verify}",\n     "example-command: e'
    b'rror: the following arguments are required: operation, --target-id"\n    ]\n   },\n   {\n    '
    b'"exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-command [-h] --target-id'
    b" TARGET_ID [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--silver-receipt SILVER_RECEIPT] "
    b"[--silver-root SILVER_ROOT] [--gold-receipt GOLD_RECEIPT] [--gold-root GOLD_ROOT] [--vintage-"
    b'sha256 VINTAGE_SHA256] {preview,init-schema,apply,verify}",\n     "example-command: error: th'
    b'e following arguments are required: operation, --target-id"\n    ]\n   }\n  ],\n  "gdp-resili'
    b'ence-serve": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: exampl'
    b"e-command [-h] --target-id TARGET_ID [--production] [--db-host DB_HOST] [--db-name DB_NAME] -"
    b"-vintage-sha256 VINTAGE_SHA256 --sources SOURCES --handoff-dir HANDOFF_DIR --silver-receipt S"
    b"ILVER_RECEIPT [--silver-root SILVER_ROOT] --gold-receipt GOLD_RECEIPT [--gold-root GOLD_ROOT]"
    b' [--port PORT]",\n     "example-command: error: the following arguments are required: --targe'
    b't-id, --vintage-sha256, --sources, --handoff-dir, --silver-receipt, --gold-receipt"\n    ]\n '
    b'  },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-command '
    b"[-h] --target-id TARGET_ID [--production] [--db-host DB_HOST] [--db-name DB_NAME] --vintage-s"
    b"ha256 VINTAGE_SHA256 --sources SOURCES --handoff-dir HANDOFF_DIR --silver-receipt SILVER_RECE"
    b"IPT [--silver-root SILVER_ROOT] --gold-receipt GOLD_RECEIPT [--gold-root GOLD_ROOT] [--port P"
    b'ORT]",\n     "example-command: error: the following arguments are required: --target-id, --vi'
    b'ntage-sha256, --sources, --handoff-dir, --silver-receipt, --gold-receipt"\n    ]\n   }\n  ],'
    b'\n  "gdp-resilience-deploy": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n   '
    b'  "usage: example-command [-h] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root W'
    b"ORK_ROOT] [--backend {local,r2}] [--object-root OBJECT_ROOT] [--r2-bucket R2_BUCKET] [--r2-en"
    b"dpoint R2_ENDPOINT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] ["
    b"--target-id TARGET_ID] [--db-host DB_HOST] [--db-name DB_NAME] [--db-port DB_PORT] {plan,prep"
    b'are,preview,init-schema,publish,verify}",\n     "example-command: error: the following argume'
    b'nts are required: operation"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "std'
    b'err": [\n     "usage: example-command [-h] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [-'
    b"-work-root WORK_ROOT] [--backend {local,r2}] [--object-root OBJECT_ROOT] [--r2-bucket R2_BUCK"
    b"ET] [--r2-endpoint R2_ENDPOINT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTA"
    b"GE_SHA256] [--target-id TARGET_ID] [--db-host DB_HOST] [--db-name DB_NAME] [--db-port DB_PORT"
    b'] {plan,prepare,preview,init-schema,publish,verify}",\n     "example-command: error: the foll'
    b'owing arguments are required: operation"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": ['
    b'],\n    "stderr": [\n     "usage: example-command [-h] [--sources SOURCES] [--handoff-dir HAN'
    b"DOFF_DIR] [--work-root WORK_ROOT] [--backend {local,r2}] [--object-root OBJECT_ROOT] [--r2-bu"
    b"cket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-"
    b"sha256 VINTAGE_SHA256] [--target-id TARGET_ID] [--db-host DB_HOST] [--db-name DB_NAME] [--db-"
    b'port DB_PORT] {plan,prepare,preview,init-schema,publish,verify}",\n     "example-command: err'
    b"or: argument operation: invalid choice: 'publish-all' (choose from plan, prepare, preview, in"
    b'it-schema, publish, verify)"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "std'
    b'err": [\n     "usage: example-command [-h] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [-'
    b"-work-root WORK_ROOT] [--backend {local,r2}] [--object-root OBJECT_ROOT] [--r2-bucket R2_BUCK"
    b"ET] [--r2-endpoint R2_ENDPOINT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTA"
    b"GE_SHA256] [--target-id TARGET_ID] [--db-host DB_HOST] [--db-name DB_NAME] [--db-port DB_PORT"
    b'] {plan,prepare,preview,init-schema,publish,verify}",\n     "example-command: error: Select t'
    b'he source inventory, trusted handoffs and private work root."\n    ]\n   },\n   {\n    "exit"'
    b': 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-command [-h] [--sources SOURCE'
    b"S] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--backend {local,r2}] [--object-root "
    b"OBJECT_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--prepared-receipt PREPARED"
    b"_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--target-id TARGET_ID] [--db-host DB_HOST] [--db"
    b'-name DB_NAME] [--db-port DB_PORT] {plan,prepare,preview,init-schema,publish,verify}",\n     '
    b'"example-command: error: Select the explicit target, database host and database name."\n    ]'
    b'\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-comma'
    b"nd [-h] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--backend {l"
    b"ocal,r2}] [--object-root OBJECT_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--"
    b"prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--target-id TARGET_ID] "
    b"[--db-host DB_HOST] [--db-name DB_NAME] [--db-port DB_PORT] {plan,prepare,preview,init-schema"
    b',publish,verify}",\n     "example-command: error: Select --backend local or --backend r2 expl'
    b'icitly."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage'
    b": example-command [-h] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT"
    b"] [--backend {local,r2}] [--object-root OBJECT_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R"
    b"2_ENDPOINT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--target"
    b"-id TARGET_ID] [--db-host DB_HOST] [--db-name DB_NAME] [--db-port DB_PORT] {plan,prepare,prev"
    b'iew,init-schema,publish,verify}",\n     "example-command: error: Select the exact preparation'
    b' receipt and full vintage SHA-256."\n    ]\n   }\n  ],\n  "ons-pay-curate": [\n   {\n    "exi'
    b't": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: example-command [-h] --receipt RECEI'
    b'PT [--object-root OBJECT_ROOT] [--output-root OUTPUT_ROOT]",\n     "example-command: error: t'
    b'he following arguments are required: --receipt"\n    ]\n   },\n   {\n    "exit": 2,\n    "std'
    b'out": [],\n    "stderr": [\n     "usage: example-command [-h] --receipt RECEIPT [--object-roo'
    b't OBJECT_ROOT] [--output-root OUTPUT_ROOT]",\n     "example-command: error: the following arg'
    b'uments are required: --receipt"\n    ]\n   }\n  ],\n  "ons-pay-refresh": [\n   {\n    "exit":'
    b' 2,\n    "stdout": [],\n    "stderr": [\n     "Invalid or missing arguments; use data-platfor'
    b'm-lab ons-pay-refresh --help."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "s'
    b'tderr": [\n     "Invalid or missing arguments; use data-platform-lab ons-pay-refresh --help."'
    b'\n    ]\n   }\n  ],\n  "ons-pay-transform": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "'
    b'stderr": [\n     "Invalid transformation arguments or load evidence."\n    ]\n   },\n   {\n  '
    b'  "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "Invalid transformation arguments or l'
    b'oad evidence."\n    ]\n   }\n  ],\n  "ons-pay-monitor": [\n   {\n    "exit": 2,\n    "stdout"'
    b': [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-monitor [-h] [--data-root DATA'
    b"_ROOT] --registry-commit REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 [--model-version {1}] "
    b"[--max-source-age-days MAX_SOURCE_AGE_DAYS] [--max-refresh-age-hours MAX_REFRESH_AGE_HOURS] ["
    b"--workflow {refresh,transform}] [--max-transform-age-hours MAX_TRANSFORM_AGE_HOURS] [--max-mi"
    b"ssing-pay-percent MAX_MISSING_PAY_PERCENT] [--format {json,prometheus}] [--textfile TEXTFILE]"
    b'",\n     "data-platform-lab ons-pay-monitor: error: the following arguments are required: --r'
    b'egistry-commit, --source-sha256"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    '
    b'"stderr": [\n     "usage: data-platform-lab ons-pay-monitor [-h] [--data-root DATA_ROOT] --re'
    b"gistry-commit REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 [--model-version {1}] [--max-sour"
    b"ce-age-days MAX_SOURCE_AGE_DAYS] [--max-refresh-age-hours MAX_REFRESH_AGE_HOURS] [--workflow "
    b"{refresh,transform}] [--max-transform-age-hours MAX_TRANSFORM_AGE_HOURS] [--max-missing-pay-p"
    b'ercent MAX_MISSING_PAY_PERCENT] [--format {json,prometheus}] [--textfile TEXTFILE]",\n     "d'
    b"ata-platform-lab ons-pay-monitor: error: the following arguments are required: --registry-com"
    b'mit, --source-sha256"\n    ]\n   }\n  ],\n  "ons-pay-job-status": [\n   {\n    "exit": 2,\n  '
    b'  "stdout": [],\n    "stderr": [\n     "Invalid or missing arguments; use data-platform-lab o'
    b'ns-pay-job-status --help."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stder'
    b'r": [\n     "Invalid or missing arguments; use data-platform-lab ons-pay-job-status --help."'
    b'\n    ]\n   }\n  ],\n  "ons-pay-load-verify": [\n   {\n    "exit": 2,\n    "stdout": [],\n   '
    b' "stderr": [\n     "Invalid verification arguments or load evidence."\n    ]\n   },\n   {\n  '
    b'  "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "Invalid verification arguments or loa'
    b'd evidence."\n    ]\n   }\n  ],\n  "ons-pay-publish": [\n   {\n    "exit": 2,\n    "stdout": '
    b'[\n     "{",\n     "  \\"schema_version\\": 1,",\n     "  \\"operation\\": null,",\n     "  '
    b'\\"status\\": \\"failed\\",",\n     "  \\"sink\\": null,",\n     "  \\"table\\": null,",\n   '
    b'  "  \\"vintage\\": null,",\n     "  \\"counts\\": {",\n     "    \\"source\\": null,",\n    '
    b' "    \\"applied\\": null,",\n     "    \\"observed\\": null",\n     "  },",\n     "  \\"fing'
    b'erprints\\": {",\n     "    \\"source_artifact_sha256\\": null,",\n     "    \\"source_plan_s'
    b'ha256\\": null,",\n     "    \\"expected_sink_sha256\\": null,",\n     "    \\"observed_sink_'
    b'sha256\\": null",\n     "  },",\n     "  \\"reconciliation\\": null,",\n     "  \\"acceptance'
    b'\\": null,",\n     "  \\"error\\": {",\n     "    \\"code\\": \\"invalid_arguments\\",",\n   '
    b'  "    \\"message\\": \\"Invalid or missing arguments; use data-platform-lab ons-pay-publish '
    b'--help.\\"",\n     "  }",\n     "}"\n    ],\n    "stderr": []\n   },\n   {\n    "exit": 2,\n '
    b'   "stdout": [\n     "{",\n     "  \\"schema_version\\": 1,",\n     "  \\"operation\\": null,'
    b'",\n     "  \\"status\\": \\"failed\\",",\n     "  \\"sink\\": null,",\n     "  \\"table\\": '
    b'null,",\n     "  \\"vintage\\": null,",\n     "  \\"counts\\": {",\n     "    \\"source\\": n'
    b'ull,",\n     "    \\"applied\\": null,",\n     "    \\"observed\\": null",\n     "  },",\n   '
    b'  "  \\"fingerprints\\": {",\n     "    \\"source_artifact_sha256\\": null,",\n     "    \\"s'
    b'ource_plan_sha256\\": null,",\n     "    \\"expected_sink_sha256\\": null,",\n     "    \\"ob'
    b'served_sink_sha256\\": null",\n     "  },",\n     "  \\"reconciliation\\": null,",\n     "  '
    b'\\"acceptance\\": null,",\n     "  \\"error\\": {",\n     "    \\"code\\": \\"invalid_argumen'
    b'ts\\",",\n     "    \\"message\\": \\"Invalid or missing arguments; use data-platform-lab ons'
    b'-pay-publish --help.\\"",\n     "  }",\n     "}"\n    ],\n    "stderr": []\n   }\n  ],\n  "on'
    b's-pay-publish-plan": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage'
    b": data-platform-lab ons-pay-publish-plan [-h] [--data-root DATA_ROOT] [--model-version {1}] -"
    b"-registry-commit REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 --table {geography_year,local_"
    b'authority_yoy} --shape {relational,document} [--max-rows MAX_ROWS]",\n     "data-platform-lab'
    b" ons-pay-publish-plan: error: the following arguments are required: --registry-commit, --sour"
    b'ce-sha256, --table, --shape"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "std'
    b'err": [\n     "usage: data-platform-lab ons-pay-publish-plan [-h] [--data-root DATA_ROOT] [--'
    b"model-version {1}] --registry-commit REGISTRY_COMMIT --source-sha256 SOURCE_SHA256 --table {g"
    b'eography_year,local_authority_yoy} --shape {relational,document} [--max-rows MAX_ROWS]",\n   '
    b'  "data-platform-lab ons-pay-publish-plan: error: the following arguments are required: --reg'
    b'istry-commit, --source-sha256, --table, --shape"\n    ]\n   }\n  ],\n  "ons-pay-publication-h'
    b'istory": [\n   {\n    "exit": 2,\n    "stdout": [\n     "{\\"error\\": {\\"code\\": \\"invali'
    b'd_arguments\\", \\"message\\": \\"Invalid or missing arguments; use data-platform-lab ons-pay'
    b'-publication-history --help.\\"}}"\n    ],\n    "stderr": []\n   },\n   {\n    "exit": 2,\n  '
    b'  "stdout": [\n     "{\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"ta'
    b"rget ID must be 1-64 lowercase letters, digits, underscores or hyphens, starting with a lette"
    b'r\\"}}"\n    ],\n    "stderr": []\n   },\n   {\n    "exit": 2,\n    "stdout": [\n     "{\\"er'
    b'ror\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"Invalid or missing arguments;'
    b' use data-platform-lab ons-pay-publication-history --help.\\"}}"\n    ],\n    "stderr": []\n '
    b'  }\n  ],\n  "ons-pay-publication-status": [\n   {\n    "exit": 2,\n    "stdout": [\n     "{'
    b'\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"Invalid or missing argum'
    b'ents; use data-platform-lab ons-pay-publication-status --help.\\"}}"\n    ],\n    "stderr": ['
    b']\n   },\n   {\n    "exit": 2,\n    "stdout": [\n     "{\\"error\\": {\\"code\\": \\"invalid_'
    b'arguments\\", \\"message\\": \\"Invalid or missing arguments; use data-platform-lab ons-pay-p'
    b'ublication-status --help.\\"}}"\n    ],\n    "stderr": []\n   }\n  ],\n  "ons-pay-serve": [\n'
    b'   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-'
    b"pay-serve [-h] [--data-root DATA_ROOT] [--host HOST] [--port PORT] [--backend {parquet,postgr"
    b'esql}] [--target-id TARGET_ID] [--reader-env-file READER_ENV_FILE]",\n     "data-platform-lab'
    b' ons-pay-serve: error: unrecognized arguments: --no-such-option"\n    ]\n   },\n   {\n    "ex'
    b'it": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-serve [-h'
    b"] [--data-root DATA_ROOT] [--host HOST] [--port PORT] [--backend {parquet,postgresql}] [--tar"
    b'get-id TARGET_ID] [--reader-env-file READER_ENV_FILE]",\n     "data-platform-lab ons-pay-serv'
    b'e: error: --port must be between 1 and 65535"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdou'
    b't": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-serve [-h] [--data-root DATA'
    b"_ROOT] [--host HOST] [--port PORT] [--backend {parquet,postgresql}] [--target-id TARGET_ID] ["
    b'--reader-env-file READER_ENV_FILE]",\n     "data-platform-lab ons-pay-serve: error: PostgreSQ'
    b'L serving requires loopback until HTTP authentication is configured"\n    ]\n   },\n   {\n   '
    b' "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-serve'
    b" [-h] [--data-root DATA_ROOT] [--host HOST] [--port PORT] [--backend {parquet,postgresql}] [-"
    b'-target-id TARGET_ID] [--reader-env-file READER_ENV_FILE]",\n     "data-platform-lab ons-pay-'
    b'serve: error: Set --target-id for PostgreSQL"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdou'
    b't": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-serve [-h] [--data-root DATA'
    b"_ROOT] [--host HOST] [--port PORT] [--backend {parquet,postgresql}] [--target-id TARGET_ID] ["
    b'--reader-env-file READER_ENV_FILE]",\n     "data-platform-lab ons-pay-serve: error: Invalid p'
    b'ublication target ID"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": ['
    b'\n     "usage: data-platform-lab ons-pay-serve [-h] [--data-root DATA_ROOT] [--host HOST] [--'
    b"port PORT] [--backend {parquet,postgresql}] [--target-id TARGET_ID] [--reader-env-file READER"
    b'_ENV_FILE]",\n     "data-platform-lab ons-pay-serve: error: Set ONS_PAY_POSTGRES_READER_DSN o'
    b'r --reader-env-file for PostgreSQL"\n    ]\n   }\n  ],\n  "ons-pay-compare": [\n   {\n    "ex'
    b'it": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-compare ['
    b"-h] [--data-root DATA_ROOT] [--model-version {1}] --baseline-registry-commit BASELINE_REGISTR"
    b"Y_COMMIT --baseline-source-sha256 BASELINE_SOURCE_SHA256 --candidate-registry-commit CANDIDAT"
    b"E_REGISTRY_COMMIT --candidate-source-sha256 CANDIDATE_SOURCE_SHA256 [--max-added-rows MAX_ADD"
    b"ED_ROWS] [--max-removed-rows MAX_REMOVED_ROWS] [--max-revised-rows MAX_REVISED_ROWS] [--max-n"
    b"ewly-missing-pay-rows MAX_NEWLY_MISSING_PAY_ROWS] [--max-missing-pay-increase-pp MAX_MISSING_"
    b"PAY_INCREASE_PP] [--max-absolute-pay-revision-gbp MAX_ABSOLUTE_PAY_REVISION_GBP] [--examples-"
    b'per-change EXAMPLES_PER_CHANGE]",\n     "data-platform-lab ons-pay-compare: error: the follow'
    b"ing arguments are required: --baseline-registry-commit, --baseline-source-sha256, --candidate"
    b'-registry-commit, --candidate-source-sha256"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout'
    b'": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-compare [-h] [--data-root DAT'
    b"A_ROOT] [--model-version {1}] --baseline-registry-commit BASELINE_REGISTRY_COMMIT --baseline-"
    b"source-sha256 BASELINE_SOURCE_SHA256 --candidate-registry-commit CANDIDATE_REGISTRY_COMMIT --"
    b"candidate-source-sha256 CANDIDATE_SOURCE_SHA256 [--max-added-rows MAX_ADDED_ROWS] [--max-remo"
    b"ved-rows MAX_REMOVED_ROWS] [--max-revised-rows MAX_REVISED_ROWS] [--max-newly-missing-pay-row"
    b"s MAX_NEWLY_MISSING_PAY_ROWS] [--max-missing-pay-increase-pp MAX_MISSING_PAY_INCREASE_PP] [--"
    b"max-absolute-pay-revision-gbp MAX_ABSOLUTE_PAY_REVISION_GBP] [--examples-per-change EXAMPLES_"
    b'PER_CHANGE]",\n     "data-platform-lab ons-pay-compare: error: the following arguments are re'
    b"quired: --baseline-registry-commit, --baseline-source-sha256, --candidate-registry-commit, --"
    b'candidate-source-sha256"\n    ]\n   }\n  ],\n  "research-refresh": [\n   {\n    "exit": 2,\n '
    b'   "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab research-refresh [-h] --job'
    b" JOB [--archive-backend {local,r2}] [--archive-root ARCHIVE_ROOT] [--work-root WORK_ROOT] [--"
    b'raw-backend {offline,r2}] [--cache-root CACHE_ROOT] {plan,apply,verify}",\n     "data-platfor'
    b'm-lab research-refresh: error: the following arguments are required: operation, --job"\n    ]'
    b'\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform'
    b"-lab research-refresh [-h] --job JOB [--archive-backend {local,r2}] [--archive-root ARCHIVE_R"
    b"OOT] [--work-root WORK_ROOT] [--raw-backend {offline,r2}] [--cache-root CACHE_ROOT] {plan,app"
    b'ly,verify}",\n     "data-platform-lab research-refresh: error: the following arguments are re'
    b'quired: operation, --job"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr'
    b'": [\n     "usage: data-platform-lab research-refresh [-h] --job JOB [--archive-backend {loca'
    b"l,r2}] [--archive-root ARCHIVE_ROOT] [--work-root WORK_ROOT] [--raw-backend {offline,r2}] [--"
    b'cache-root CACHE_ROOT] {plan,apply,verify}",\n     "data-platform-lab research-refresh: error'
    b": argument operation: invalid choice: 'publish' (choose from plan, apply, verify)\"\n    ]\n"
    b'   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-l'
    b"ab research-refresh [-h] --job JOB [--archive-backend {local,r2}] [--archive-root ARCHIVE_ROO"
    b"T] [--work-root WORK_ROOT] [--raw-backend {offline,r2}] [--cache-root CACHE_ROOT] {plan,apply"
    b',verify}",\n     "data-platform-lab research-refresh: error: Select an explicit archive backe'
    b'nd."\n    ]\n   }\n  ],\n  "ons-pay-release": [\n   {\n    "exit": 2,\n    "stdout": [],\n   '
    b' "stderr": [\n     "usage: data-platform-lab ons-pay-release [-h] [--data-root DATA_ROOT] {st'
    b"atus,assess,trends,alerts,replay-alerts,compare-alert-policies,validate-alert-policy,validate"
    b'-alert-comparison-gate,activate,rollback} ...",\n     "data-platform-lab ons-pay-release: err'
    b'or: the following arguments are required: action"\n    ]\n   },\n   {\n    "exit": 2,\n    "s'
    b'tdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-release [-h] [--data-roo'
    b"t DATA_ROOT] {status,assess,trends,alerts,replay-alerts,compare-alert-policies,validate-alert"
    b'-policy,validate-alert-comparison-gate,activate,rollback} ...",\n     "data-platform-lab ons-'
    b'pay-release: error: the following arguments are required: action"\n    ]\n   },\n   {\n    "e'
    b'xit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-release '
    b"[-h] [--data-root DATA_ROOT] {status,assess,trends,alerts,replay-alerts,compare-alert-policie"
    b's,validate-alert-policy,validate-alert-comparison-gate,activate,rollback} ...",\n     "data-p'
    b"latform-lab ons-pay-release: error: argument action: invalid choice: 'promote' (choose from s"
    b"tatus, assess, trends, alerts, replay-alerts, compare-alert-policies, validate-alert-policy, "
    b'validate-alert-comparison-gate, activate, rollback)"\n    ]\n   },\n   {\n    "exit": 2,\n   '
    b' "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-release [-h] [--data-'
    b"root DATA_ROOT] {status,assess,trends,alerts,replay-alerts,compare-alert-policies,validate-al"
    b'ert-policy,validate-alert-comparison-gate,activate,rollback} ...",\n     "data-platform-lab o'
    b"ns-pay-release: error: argument action: invalid choice: 'compare-policies' (choose from statu"
    b"s, assess, trends, alerts, replay-alerts, compare-alert-policies, validate-alert-policy, vali"
    b'date-alert-comparison-gate, activate, rollback)"\n    ]\n   },\n   {\n    "exit": 2,\n    "st'
    b'dout": [],\n    "stderr": [\n     "usage: data-platform-lab ons-pay-release activate [-h] --c'
    b"andidate-registry-commit CANDIDATE_REGISTRY_COMMIT --candidate-source-sha256 CANDIDATE_SOURCE"
    b"_SHA256 [--model-version {1}] --expected-generation EXPECTED_GENERATION --reason REASON [--bo"
    b"otstrap] [--max-added-rows MAX_ADDED_ROWS] [--max-removed-rows MAX_REMOVED_ROWS] [--max-revis"
    b"ed-rows MAX_REVISED_ROWS] [--max-newly-missing-pay-rows MAX_NEWLY_MISSING_PAY_ROWS] [--max-mi"
    b"ssing-pay-increase-pp MAX_MISSING_PAY_INCREASE_PP] [--max-absolute-pay-revision-gbp MAX_ABSOL"
    b'UTE_PAY_REVISION_GBP] [--apply]",\n     "data-platform-lab ons-pay-release activate: error: t'
    b"he following arguments are required: --candidate-registry-commit, --candidate-source-sha256, "
    b'--expected-generation, --reason"\n    ]\n   }\n  ],\n  "neon-production": [\n   {\n    "exit"'
    b': 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab neon-production [-h]'
    b" --db-host DB_HOST --db-name DB_NAME [--confirm-host CONFIRM_HOST] [--sources SOURCES] [--han"
    b"doff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintag"
    b"e-sha256 VINTAGE_SHA256] [--data-root DATA_ROOT] [--registry-commit REGISTRY_COMMIT] [--sourc"
    b"e-sha256 SOURCE_SHA256] [--attempt-id ATTEMPT_ID] {plan,status,init-schema,preview-gdp,publis"
    b'h-gdp,verify-gdp,preview-ons,publish-ons,verify-ons}",\n     "data-platform-lab neon-producti'
    b'on: error: the following arguments are required: operation, --db-host, --db-name"\n    ]\n   '
    b'},\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab '
    b"neon-production [-h] --db-host DB_HOST --db-name DB_NAME [--confirm-host CONFIRM_HOST] [--sou"
    b"rces SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prepared-receipt PREPARE"
    b"D_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--data-root DATA_ROOT] [--registry-commit REGIS"
    b"TRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--attempt-id ATTEMPT_ID] {plan,status,init-schem"
    b'a,preview-gdp,publish-gdp,verify-gdp,preview-ons,publish-ons,verify-ons}",\n     "data-platfo'
    b"rm-lab neon-production: error: the following arguments are required: operation, --db-host, --"
    b'db-name"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage'
    b": data-platform-lab neon-production [-h] --db-host DB_HOST --db-name DB_NAME [--confirm-host "
    b"CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prep"
    b"ared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--data-root DATA_ROOT] [--r"
    b"egistry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--attempt-id ATTEMPT_ID] {pl"
    b'an,status,init-schema,preview-gdp,publish-gdp,verify-gdp,preview-ons,publish-ons,verify-ons}"'
    b',\n     "data-platform-lab neon-production: error: the following arguments are required: --db'
    b'-host, --db-name"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n  '
    b'   "usage: data-platform-lab neon-production [-h] --db-host DB_HOST --db-name DB_NAME [--conf'
    b"irm-host CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT"
    b"] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--data-root DATA_R"
    b"OOT] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--attempt-id ATTEMP"
    b"T_ID] {plan,status,init-schema,preview-gdp,publish-gdp,verify-gdp,preview-ons,publish-ons,ver"
    b'ify-ons}",\n     "data-platform-lab neon-production: error: Production writes require --confi'
    b'rm-host matching the reviewed --db-host."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": '
    b'[],\n    "stderr": [\n     "usage: data-platform-lab neon-production [-h] --db-host DB_HOST -'
    b"-db-name DB_NAME [--confirm-host CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR"
    b"] [--work-root WORK_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA"
    b"256] [--data-root DATA_ROOT] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA2"
    b"56] [--attempt-id ATTEMPT_ID] {plan,status,init-schema,preview-gdp,publish-gdp,verify-gdp,pre"
    b'view-ons,publish-ons,verify-ons}",\n     "data-platform-lab neon-production: error: --confirm'
    b'-host applies only to explicit production write operations."\n    ]\n   },\n   {\n    "exit":'
    b' 1,\n    "stdout": [],\n    "stderr": [\n     "Production stage incomplete. Inspect private s'
    b'ettings and evidence; verify the exact vintage before retrying possible committed writes."\n '
    b'   ]\n   },\n   {\n    "exit": 1,\n    "stdout": [],\n    "stderr": [\n     "Production stage'
    b" incomplete. Inspect private settings and evidence; verify the exact vintage before retrying "
    b'possible committed writes."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stde'
    b'rr": [\n     "usage: data-platform-lab neon-production [-h] --db-host DB_HOST --db-name DB_NA'
    b"ME [--confirm-host CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root"
    b" WORK_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--data-r"
    b"oot DATA_ROOT] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--attempt"
    b"-id ATTEMPT_ID] {plan,status,init-schema,preview-gdp,publish-gdp,verify-gdp,preview-ons,publi"
    b'sh-ons,verify-ons}",\n     "data-platform-lab neon-production: error: Select the existing ONS'
    b' curated root and full source pins."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n'
    b'    "stderr": [\n     "usage: data-platform-lab neon-production [-h] --db-host DB_HOST --db-n'
    b"ame DB_NAME [--confirm-host CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--"
    b"work-root WORK_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] "
    b"[--data-root DATA_ROOT] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] ["
    b"--attempt-id ATTEMPT_ID] {plan,status,init-schema,preview-gdp,publish-gdp,verify-gdp,preview-"
    b'ons,publish-ons,verify-ons}",\n     "data-platform-lab neon-production: error: Select the ful'
    b'l ONS source SHA-256."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": '
    b'[\n     "usage: data-platform-lab neon-production [-h] --db-host DB_HOST --db-name DB_NAME [-'
    b"-confirm-host CONFIRM_HOST] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK"
    b"_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--data-root D"
    b"ATA_ROOT] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--attempt-id A"
    b"TTEMPT_ID] {plan,status,init-schema,preview-gdp,publish-gdp,verify-gdp,preview-ons,publish-on"
    b's,verify-ons}",\n     "data-platform-lab neon-production: error: Select the exact verified GD'
    b'P preparation and local artifacts."\n    ]\n   }\n  ],\n  "ons-pay-postgres": [\n   {\n    "e'
    b'xit": 2,\n    "stdout": [\n     "{",\n     "  \\"schema_version\\": 1,",\n     "  \\"status\\'
    b'": \\"failed\\",",\n     "  \\"publications\\": [],",\n     "  \\"error\\": \\"Preflight or e'
    b'xecution failed; inspect configuration and durable receipts.\\"",\n     "}"\n    ],\n    "std'
    b'err": []\n   },\n   {\n    "exit": 2,\n    "stdout": [\n     "{",\n     "  \\"schema_version'
    b'\\": 1,",\n     "  \\"status\\": \\"failed\\",",\n     "  \\"publications\\": [],",\n     "  '
    b'\\"error\\": \\"Preflight or execution failed; inspect configuration and durable receipts.\\"'
    b'",\n     "}"\n    ],\n    "stderr": []\n   }\n  ]\n },\n "registry": {\n  "defaults": {\n   "'
    b'manifest": "m.json",\n   "registry_root": null,\n   "fetch": true,\n   "registry_repository":'
    b' null,\n   "registry_commit": null,\n   "dataset_id": null,\n   "timeout_seconds": null,\n   '
    b'"max_attempts": null,\n   "retry_delay_seconds": null,\n   "max_object_bytes": null,\n   "max'
    b'_total_bytes": null,\n   "reuse_verified": null,\n   "dry_run": false,\n   "backend": "local"'
    b',\n   "root": "../data/object-store",\n   "receipt_dir": "../data/manifests",\n   "bucket": "'
    b'data-platform-lab",\n   "endpoint_url": null,\n   "region": null,\n   "key_prefix": ""\n  },'
    b'\n  "dry_run": {\n   "status": 0,\n   "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operat'
    b'ion\\": \\"registry_fetch_plan\\",\\n  \\"dataset_id\\": \\"example-events\\",\\n  \\"registr'
    b'y\\": {\\n    \\"repository\\": \\"example-owner/example-registry\\",\\n    \\"commit\\": \\"'
    b'f0e4f3d585e61499a7ac93c54b3553130b3e3c3b\\"\\n  },\\n  \\"objects\\": 1,\\n  \\"known_source_'
    b'bytes\\": 25,\\n  \\"unknown_sizes\\": 0,\\n  \\"timeout_seconds\\": 30,\\n  \\"max_attempts'
    b'\\": 1,\\n  \\"retry_delay_seconds\\": 1,\\n  \\"max_object_bytes\\": 16777216,\\n  \\"max_to'
    b'tal_bytes\\": 67108864\\n}\\n",\n   "stderr": ""\n  },\n  "dry_run_limits": {\n   "status": 0'
    b',\n   "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\": \\"registry_fetch_plan\\'
    b'",\\n  \\"dataset_id\\": \\"example-events\\",\\n  \\"registry\\": {\\n    \\"repository\\": '
    b'\\"example-owner/example-registry\\",\\n    \\"commit\\": \\"f0e4f3d585e61499a7ac93c54b355313'
    b'0b3e3c3b\\"\\n  },\\n  \\"objects\\": 1,\\n  \\"known_source_bytes\\": 25,\\n  \\"unknown_siz'
    b'es\\": 0,\\n  \\"timeout_seconds\\": 12.5,\\n  \\"max_attempts\\": 3,\\n  \\"retry_delay_seco'
    b'nds\\": 2.0,\\n  \\"max_object_bytes\\": 100,\\n  \\"max_total_bytes\\": 200,\\n  \\"reuse_ve'
    b'rified\\": true\\n}\\n",\n   "stderr": ""\n  },\n  "refusals": [\n   {\n    "status": 2,\n   '
    b' "stdout": "{\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"Fetch selec'
    b'tion, limits and --dry-run require --fetch.\\"}}\\n",\n    "stderr": ""\n   },\n   {\n    "st'
    b'atus": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": '
    b'\\"Fetch selection, limits and --dry-run require --fetch.\\"}}\\n",\n    "stderr": ""\n   },'
    b'\n   {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"invalid_arguments\\", '
    b'\\"message\\": \\"Invalid or missing arguments; use example-command --help.\\"}}\\n",\n    "s'
    b'tderr": ""\n   },\n   {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"inval'
    b'id_arguments\\", \\"message\\": \\"Invalid or missing arguments; use example-command --help.'
    b'\\"}}\\n",\n    "stderr": ""\n   },\n   {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\'
    b'"code\\": \\"invalid_arguments\\", \\"message\\": \\"Fetch requires a valid repository, full '
    b'commit and dataset ID.\\"}}\\n",\n    "stderr": ""\n   },\n   {\n    "status": 1,\n    "stdou'
    b't": "{\\"error\\": {\\"code\\": \\"ingestion_error\\", \\"message\\": \\"Registry ingestion d'
    b'id not complete.\\"}}\\n",\n    "stderr": ""\n   }\n  ],\n  "ingest": {\n   "status": 0,\n   '
    b'"stdout": "{\\n  \\"dataset_id\\": \\"example-events\\",\\n  \\"run_id\\": \\"000000000000000'
    b'00000000000000001\\",\\n  \\"files_published\\": 1,\\n  \\"files_reused\\": 0,\\n  \\"bytes_v'
    b'erified\\": 25,\\n  \\"receipt_path\\": \\"<tmp>/registry/receipts/registry_handoff_ingestion'
    b'_00000000000000000000000000000001.json\\"\\n}\\n",\n   "stderr": ""\n  },\n  "reingest": {\n '
    b'  "status": 0,\n   "stdout": "{\\n  \\"dataset_id\\": \\"example-events\\",\\n  \\"run_id\\":'
    b' \\"00000000000000000000000000000002\\",\\n  \\"files_published\\": 0,\\n  \\"files_reused\\"'
    b': 1,\\n  \\"bytes_verified\\": 25,\\n  \\"receipt_path\\": \\"<tmp>/registry/receipts/registr'
    b'y_handoff_ingestion_00000000000000000000000000000002.json\\"\\n}\\n",\n   "stderr": ""\n  },'
    b'\n  "receipts": {\n   "registry_handoff_ingestion_00000000000000000000000000000001.json": "{'
    b'\\n  \\"bytes_verified\\": 25,\\n  \\"citation\\": \\"Example publisher, Example events (2026'
    b')\\",\\n  \\"created_at\\": \\"2026-12-07T12:00:02+00:00\\",\\n  \\"dataset_id\\": \\"example'
    b'-events\\",\\n  \\"duration_seconds\\": 1.0,\\n  \\"files_published\\": 1,\\n  \\"files_reuse'
    b'd\\": 0,\\n  \\"license_name\\": \\"CC0-1.0\\",\\n  \\"license_url\\": \\"https://creativecom'
    b'mons.org/publicdomain/zero/1.0/\\",\\n  \\"lifecycle_status\\": \\"active\\",\\n  \\"manifest'
    b'_sha256\\": \\"c741d3c3f197fb6e539a1d2c966e45a095c9724b2aef1cb3e34905ddd027c6c2\\",\\n  \\"ma'
    b'nifest_version\\": 1,\\n  \\"objects\\": [\\n    {\\n      \\"destination_uri\\": \\"file:///'
    b"<tmp>/registry/objects/canonical/example-events/fbfef6f2c5815725e484994dd5ca09efc633f7f5ca9f4"
    b'4b57749f189797b0e8e/raw/events.csv\\",\\n      \\"format\\": \\"csv\\",\\n      \\"role\\": '
    b'\\"raw\\",\\n      \\"sha256\\": \\"fbfef6f2c5815725e484994dd5ca09efc633f7f5ca9f44b57749f1897'
    b'97b0e8e\\",\\n      \\"size_bytes\\": 25,\\n      \\"source_path\\": \\"datasets/example-even'
    b'ts/raw/events.csv\\",\\n      \\"source_uri\\": \\"https://raw.githubusercontent.com/example-'
    b"owner/example-registry/f0e4f3d585e61499a7ac93c54b3553130b3e3c3b/datasets/example-events/raw/e"
    b'vents.csv\\",\\n      \\"status\\": \\"published\\",\\n      \\"storage_key\\": \\"canonical/'
    b"example-events/fbfef6f2c5815725e484994dd5ca09efc633f7f5ca9f44b57749f189797b0e8e/raw/events.cs"
    b'v\\"\\n    }\\n  ],\\n  \\"pipeline_name\\": \\"registry_handoff_ingestion\\",\\n  \\"plan_lo'
    b'cally_verified\\": true,\\n  \\"registry\\": {\\n    \\"commit\\": \\"f0e4f3d585e61499a7ac93c'
    b'54b3553130b3e3c3b\\",\\n    \\"repository\\": \\"example-owner/example-registry\\"\\n  },\\n '
    b' \\"run_id\\": \\"00000000000000000000000000000001\\",\\n  \\"source\\": {\\n    \\"publisher'
    b'\\": \\"Example publisher\\",\\n    \\"retrieved_at\\": \\"2026-11-30\\",\\n    \\"snapshot\\'
    b'": \\"2026-11\\",\\n    \\"url\\": \\"https://example.org/events\\"\\n  },\\n  \\"started_at'
    b'\\": \\"2026-12-07T12:00:01+00:00\\",\\n  \\"status\\": \\"success\\",\\n  \\"title\\": \\"Ex'
    b'ample events\\"\\n}\\n",\n   "registry_handoff_ingestion_00000000000000000000000000000002.jso'
    b'n": "{\\n  \\"bytes_verified\\": 25,\\n  \\"citation\\": \\"Example publisher, Example events'
    b' (2026)\\",\\n  \\"created_at\\": \\"2026-12-07T12:00:04+00:00\\",\\n  \\"dataset_id\\": \\"e'
    b'xample-events\\",\\n  \\"duration_seconds\\": 1.0,\\n  \\"files_published\\": 0,\\n  \\"files'
    b'_reused\\": 1,\\n  \\"license_name\\": \\"CC0-1.0\\",\\n  \\"license_url\\": \\"https://creat'
    b'ivecommons.org/publicdomain/zero/1.0/\\",\\n  \\"lifecycle_status\\": \\"active\\",\\n  \\"ma'
    b'nifest_sha256\\": \\"c741d3c3f197fb6e539a1d2c966e45a095c9724b2aef1cb3e34905ddd027c6c2\\",\\n '
    b' \\"manifest_version\\": 1,\\n  \\"objects\\": [\\n    {\\n      \\"destination_uri\\": \\"fi'
    b"le:///<tmp>/registry/objects/canonical/example-events/fbfef6f2c5815725e484994dd5ca09efc633f7f"
    b'5ca9f44b57749f189797b0e8e/raw/events.csv\\",\\n      \\"format\\": \\"csv\\",\\n      \\"role'
    b'\\": \\"raw\\",\\n      \\"sha256\\": \\"fbfef6f2c5815725e484994dd5ca09efc633f7f5ca9f44b57749'
    b'f189797b0e8e\\",\\n      \\"size_bytes\\": 25,\\n      \\"source_path\\": \\"datasets/example'
    b'-events/raw/events.csv\\",\\n      \\"source_uri\\": \\"https://raw.githubusercontent.com/exa'
    b"mple-owner/example-registry/f0e4f3d585e61499a7ac93c54b3553130b3e3c3b/datasets/example-events/"
    b'raw/events.csv\\",\\n      \\"status\\": \\"reused\\",\\n      \\"storage_key\\": \\"canonica'
    b"l/example-events/fbfef6f2c5815725e484994dd5ca09efc633f7f5ca9f44b57749f189797b0e8e/raw/events."
    b'csv\\"\\n    }\\n  ],\\n  \\"pipeline_name\\": \\"registry_handoff_ingestion\\",\\n  \\"plan_'
    b'locally_verified\\": true,\\n  \\"registry\\": {\\n    \\"commit\\": \\"f0e4f3d585e61499a7ac9'
    b'3c54b3553130b3e3c3b\\",\\n    \\"repository\\": \\"example-owner/example-registry\\"\\n  },\\'
    b'n  \\"run_id\\": \\"00000000000000000000000000000002\\",\\n  \\"source\\": {\\n    \\"publish'
    b'er\\": \\"Example publisher\\",\\n    \\"retrieved_at\\": \\"2026-11-30\\",\\n    \\"snapshot'
    b'\\": \\"2026-11\\",\\n    \\"url\\": \\"https://example.org/events\\"\\n  },\\n  \\"started_a'
    b't\\": \\"2026-12-07T12:00:03+00:00\\",\\n  \\"status\\": \\"success\\",\\n  \\"title\\": \\"E'
    b'xample events\\"\\n}\\n"\n  },\n  "objects": {\n   "canonical/example-events/fbfef6f2c5815725'
    b'e484994dd5ca09efc633f7f5ca9f44b57749f189797b0e8e/raw/events.csv": "fbfef6f2c5815725e484994dd5'
    b'ca09efc633f7f5ca9f44b57749f189797b0e8e"\n  }\n },\n "postgres_service": {\n  "migrations": ['
    b'\n   [\n    1,\n    "0001_curated_dataset_service.sql",\n    "b213ecc11c071baaae68a97b4f8da4b'
    b'2deacfb047af20dcf25364e31f1ae1889",\n    "5a874c2adc61c1da466ddc018cadd2349577c9644cb08d2fa74'
    b'3862b88010804",\n    3841\n   ]\n  ],\n  "bootstrap_sha256": "fbeb245463397fabb7512e73da554fc'
    b'63ee075d76f9650f7f55431fe83f09354",\n  "preview": {\n   "operation": "preview",\n   "writes":'
    b' false,\n   "migrations": [\n    {\n     "version": 1,\n     "name": "0001_curated_dataset_se'
    b'rvice.sql",\n     "sha256": "b213ecc11c071baaae68a97b4f8da4b2deacfb047af20dcf25364e31f1ae1889'
    b'"\n    }\n   ],\n   "roles": [\n    "dpl_curated_reader",\n    "dpl_curated_writer"\n   ],\n '
    b'  "relations": [\n    "public.ons_pay_geography_year",\n    "public.ons_pay_local_authority_y'
    b'oy",\n    "dpl_curated.publications",\n    "dpl_curated.schema_migrations"\n   ]\n  },\n  "ma'
    b"naged_tables\": \"mappingproxy: {'public.ons_pay_geography_year': (ColumnDefinition(name='re"
    b"cord_id', sql_type='CHAR(64)', nullable=False), ColumnDefinition(name='model_version', sql_ty"
    b"pe='INTEGER', nullable=False), ColumnDefinition(name='geography', sql_type='TEXT', nullable=F"
    b"alse), ColumnDefinition(name='pay_year', sql_type='INTEGER', nullable=False), ColumnDefinitio"
    b"n(name='areas_total', sql_type='INTEGER', nullable=False), ColumnDefinition(name='areas_with_"
    b"pay', sql_type='INTEGER', nullable=False), ColumnDefinition(name='areas_without_pay', sql_typ"
    b"e='INTEGER', nullable=False), ColumnDefinition(name='min_area_weekly_pay_gbp', sql_type='DOUB"
    b"LE PRECISION', nullable=True), ColumnDefinition(name='median_area_weekly_pay_gbp', sql_type='"
    b"DOUBLE PRECISION', nullable=True), ColumnDefinition(name='max_area_weekly_pay_gbp', sql_type="
    b"'DOUBLE PRECISION', nullable=True), ColumnDefinition(name='source_sha256', sql_type='CHAR(64)"
    b"', nullable=False), ColumnDefinition(name='registry_commit', sql_type='CHAR(40)', nullable=Fa"
    b"lse)), 'public.ons_pay_local_authority_yoy': (ColumnDefinition(name='record_id', sql_type='CH"
    b"AR(64)', nullable=False), ColumnDefinition(name='model_version', sql_type='INTEGER', nullable"
    b"=False), ColumnDefinition(name='area_code', sql_type='TEXT', nullable=False), ColumnDefinitio"
    b"n(name='area_name', sql_type='TEXT', nullable=False), ColumnDefinition(name='reference_date',"
    b" sql_type='DATE', nullable=False), ColumnDefinition(name='pay_year', sql_type='INTEGER', null"
    b"able=False), ColumnDefinition(name='weekly_pay_gbp', sql_type='DOUBLE PRECISION', nullable=Tr"
    b"ue), ColumnDefinition(name='status_code', sql_type='TEXT', nullable=True), ColumnDefinition(n"
    b"ame='previous_year', sql_type='INTEGER', nullable=True), ColumnDefinition(name='previous_week"
    b"ly_pay_gbp', sql_type='DOUBLE PRECISION', nullable=True), ColumnDefinition(name='yoy_nominal_"
    b"pct', sql_type='DOUBLE PRECISION', nullable=True), ColumnDefinition(name='source_sha256', sql"
    b"_type='CHAR(64)', nullable=False), ColumnDefinition(name='registry_commit', sql_type='CHAR(40"
    b')\', nullable=False))}",\n  "runs": [\n   [\n    {\n     "operation": "verify",\n     "writes'
    b'": false,\n     "status": "not_ready",\n     "checks": {\n      "relations_present": false,\n'
    b'      "roles_safe": true,\n      "migration_history_matches": false,\n      "table_contracts_'
    b'match": false,\n      "privileges_match": false\n     }\n    },\n    7,\n    "04dc243a1d3a633'
    b'db2641bd92885e8a409995919252d031ff2d75277a3257104"\n   ],\n   [\n    {\n     "operation": "ap'
    b'ply",\n     "writes": true,\n     "status": "ready",\n     "applied": [\n      1\n     ],\n  '
    b'   "checks": {\n      "relations_present": true,\n      "roles_safe": true,\n      "migration'
    b'_history_matches": true,\n      "table_contracts_match": true,\n      "privileges_match": tru'
    b'e\n     }\n    },\n    37,\n    "668299688aafcffe1fcf4aa16efd764fac6f47a39d4bd4c3b27febf6999c'
    b'b2b6"\n   ],\n   [\n    {\n     "operation": "apply",\n     "writes": false,\n     "status": '
    b'"ready",\n     "applied": [],\n     "checks": {\n      "relations_present": true,\n      "rol'
    b'es_safe": true,\n      "migration_history_matches": true,\n      "table_contracts_match": tru'
    b'e,\n      "privileges_match": true\n     }\n    },\n    72,\n    "fdf4a459577cd55a55052d2b02d'
    b'27e78e40c5723cbc050c30c649a03f1e91283"\n   ],\n   [\n    {\n     "operation": "verify",\n    '
    b' "writes": false,\n     "status": "ready",\n     "checks": {\n      "relations_present": true'
    b',\n      "roles_safe": true,\n      "migration_history_matches": true,\n      "table_contract'
    b's_match": true,\n      "privileges_match": true\n     }\n    },\n    104,\n    "9c59c4b3961b9'
    b'99f34c92cfa1d5a83c851b8c49b90faad9af076211b82051087"\n   ],\n   [\n    "PostgresServiceError:'
    b' Migration history is unknown or has changed.",\n    8,\n    "e09d184c46a94a2006eeb7d844a0390'
    b'5aaea94801e66695b23549bc8dc5a0c38"\n   ],\n   [\n    {\n     "operation": "verify",\n     "wr'
    b'ites": false,\n     "status": "not_ready",\n     "checks": {\n      "relations_present": true'
    b',\n      "roles_safe": true,\n      "migration_history_matches": false,\n      "table_contrac'
    b'ts_match": true,\n      "privileges_match": true\n     }\n    },\n    40,\n    "52f91475ede66'
    b'ffd450ad3ca351d942980d5fded1164f69ba47e9571769d8349"\n   ],\n   [\n    "PostgresServiceError:'
    b' Another dataset migration is running.",\n    6,\n    "4e1d15bcab93dae1424c8bb981676dbd4352ba'
    b'2326f5b53db9b75ba1722b605e"\n   ],\n   [\n    "PostgresServiceError: An idle connection with '
    b'autocommit=False is required.",\n    0,\n    "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba8'
    b'73c2f11161202b945"\n   ]\n  ],\n  "command": [\n   {\n    "status": 0,\n    "stdout": "{\\n  '
    b'\\"operation\\": \\"preview\\",\\n  \\"writes\\": false,\\n  \\"migrations\\": [\\n    {\\n  '
    b'    \\"version\\": 1,\\n      \\"name\\": \\"0001_curated_dataset_service.sql\\",\\n      \\"'
    b'sha256\\": \\"b213ecc11c071baaae68a97b4f8da4b2deacfb047af20dcf25364e31f1ae1889\\"\\n    }\\n '
    b' ],\\n  \\"roles\\": [\\n    \\"dpl_curated_reader\\",\\n    \\"dpl_curated_writer\\"\\n  ],'
    b'\\n  \\"relations\\": [\\n    \\"public.ons_pay_geography_year\\",\\n    \\"public.ons_pay_lo'
    b'cal_authority_yoy\\",\\n    \\"dpl_curated.publications\\",\\n    \\"dpl_curated.schema_migra'
    b'tions\\"\\n  ]\\n}\\n",\n    "stderr": ""\n   },\n   {\n    "status": 2,\n    "stdout": "",\n'
    b'    "stderr": "Set DPL_POSTGRES_SERVICE_DSN or provide an unpooled Neon URL with --env-file."'
    b'\n   },\n   {\n    "status": 2,\n    "stdout": "",\n    "stderr": "Set DPL_POSTGRES_SERVICE_D'
    b'SN or provide an unpooled Neon URL with --env-file."\n   },\n   {\n    "status": 0,\n    "std'
    b'out": "{\\n  \\"operation\\": \\"verify\\",\\n  \\"writes\\": false,\\n  \\"status\\": \\"rea'
    b'dy\\",\\n  \\"checks\\": {\\n    \\"relations_present\\": true,\\n    \\"roles_safe\\": true,'
    b'\\n    \\"migration_history_matches\\": true,\\n    \\"table_contracts_match\\": true,\\n    '
    b'\\"privileges_match\\": true\\n  }\\n}\\n",\n    "stderr": ""\n   },\n   {\n    "status": 0,'
    b'\n    "stdout": "{\\n  \\"operation\\": \\"apply\\",\\n  \\"writes\\": false,\\n  \\"status\\'
    b'": \\"ready\\",\\n  \\"applied\\": [],\\n  \\"checks\\": {\\n    \\"relations_present\\": tru'
    b'e,\\n    \\"roles_safe\\": true,\\n    \\"migration_history_matches\\": true,\\n    \\"table_'
    b'contracts_match\\": true,\\n    \\"privileges_match\\": true\\n  }\\n}\\n",\n    "stderr": ""'
    b'\n   }\n  ],\n  "connections": [\n   [\n    "postgresql://example@localhost/example",\n    ['
    b'\n     [\n      "autocommit",\n      false\n     ],\n     [\n      "connect_timeout",\n      '
    b'10\n     ]\n    ]\n   ],\n   [\n    "postgresql://example@localhost/example",\n    [\n     ['
    b'\n      "autocommit",\n      false\n     ],\n     [\n      "connect_timeout",\n      10\n    '
    b' ]\n    ]\n   ]\n  ]\n },\n "gdp": {\n  "constants": {\n   "bronze": [\n    "DiogoRibeiro7/da'
    b'ta",\n    1048576,\n    16777216,\n    67108864\n   ],\n   "decode": [\n    "world-bank-wdi-g'
    b'dp-resilience-2026-11-26",\n    "world-bank-cwon-2024-gdp-resilience-2026-11-26",\n    "euros'
    b'tat-services-energy-time",\n    "eurostat-services-relative-prices",\n    {\n     "eurostat-s'
    b'ervices-energy-time": [\n      "nama_10_a10",\n      "nama_10_a10_e"\n     ],\n     "eurostat'
    b'-services-relative-prices": [\n      "nama_10_a64",\n      "nama_10_a64_e"\n     ]\n    },\n '
    b'   {\n     "NY.GDP.MKTP.CD": "current_usd",\n     "NY.GDP.MKTP.PP.CD": "current_international'
    b'_dollar_ppp",\n     "NY.GDP.MKTP.KD": "constant_2015_usd",\n     "SP.POP.TOTL": "persons",\n '
    b'    "NV.AGR.TOTL.ZS": "percent_gdp",\n     "NV.IND.TOTL.ZS": "percent_gdp",\n     "NV.IND.MAN'
    b'F.ZS": "percent_gdp",\n     "NV.SRV.TOTL.ZS": "percent_gdp"\n    },\n    {\n     "NW.HCA.PC":'
    b' "real_chained_2019_usd_per_capita",\n     "NW.NCA.SSOI.PC": "real_chained_2019_usd_per_capit'
    b'a",\n     "NW.NCA.TOTL.PC": "real_chained_2019_usd_per_capita",\n     "NW.NFA.PC": "real_chai'
    b'ned_2019_usd_per_capita",\n     "NW.NFL.PC": "real_chained_2019_usd_per_capita",\n     "NW.PC'
    b'A.PC": "real_chained_2019_usd_per_capita",\n     "NW.TOW.PC": "real_chained_2019_usd_per_capi'
    b'ta"\n    },\n    [\n     "AUT",\n     "BEL",\n     "BGR",\n     "CHE",\n     "CHN",\n     "CY'
    b'P",\n     "CZE",\n     "DEU",\n     "DNK",\n     "ESP",\n     "EST",\n     "FIN",\n     "FRA"'
    b',\n     "GBR",\n     "GRC",\n     "HRV",\n     "HUN",\n     "IND",\n     "IRL",\n     "ITA",'
    b'\n     "JPN",\n     "LTU",\n     "LUX",\n     "LVA",\n     "MLT",\n     "NLD",\n     "POL",\n'
    b'     "PRT",\n     "ROU",\n     "SVK",\n     "SVN",\n     "SWE",\n     "USA"\n    ],\n    [\n '
    b'    "freq",\n     "unit",\n     "na_item",\n     "nace_r2",\n     "geo",\n     "time"\n    ],'
    b'\n    1000000\n   ],\n   "silver": [\n    1,\n    "__DPL_SILVER_NULL__",\n    [\n     [\n    '
    b'  "dataset_id",\n      "VARCHAR"\n     ],\n     [\n      "registry_commit",\n      "VARCHAR"'
    b'\n     ],\n     [\n      "source_id",\n      "VARCHAR"\n     ],\n     [\n      "indicator",\n'
    b'      "VARCHAR"\n     ],\n     [\n      "indicator_name",\n      "VARCHAR"\n     ],\n     [\n'
    b'      "country_iso3",\n      "VARCHAR"\n     ],\n     [\n      "year",\n      "INTEGER"\n    '
    b' ],\n     [\n      "unit_code",\n      "VARCHAR"\n     ],\n     [\n      "source_unit",\n    '
    b'  "VARCHAR"\n     ],\n     [\n      "status_flag",\n      "VARCHAR"\n     ],\n     [\n      "'
    b'source_decimals",\n      "INTEGER"\n     ],\n     [\n      "presence",\n      "VARCHAR"\n    '
    b' ],\n     [\n      "value",\n      "DOUBLE"\n     ],\n     [\n      "source_path",\n      "VA'
    b'RCHAR"\n     ],\n     [\n      "source_sha256",\n      "VARCHAR"\n     ],\n     [\n      "sou'
    b'rce_position",\n      "BIGINT"\n     ]\n    ],\n    [\n     [\n      "dataset_id",\n      "VA'
    b'RCHAR"\n     ],\n     [\n      "registry_commit",\n      "VARCHAR"\n     ],\n     [\n      "s'
    b'ource_table",\n      "VARCHAR"\n     ],\n     [\n      "frequency",\n      "VARCHAR"\n     ],'
    b'\n     [\n      "unit_code",\n      "VARCHAR"\n     ],\n     [\n      "na_item",\n      "VARC'
    b'HAR"\n     ],\n     [\n      "nace_r2",\n      "VARCHAR"\n     ],\n     [\n      "geo",\n    '
    b'  "VARCHAR"\n     ],\n     [\n      "year",\n      "INTEGER"\n     ],\n     [\n      "presenc'
    b'e",\n      "VARCHAR"\n     ],\n     [\n      "value",\n      "DOUBLE"\n     ],\n     [\n     '
    b' "status_flag",\n      "VARCHAR"\n     ],\n     [\n      "source_path",\n      "VARCHAR"\n   '
    b'  ],\n     [\n      "source_sha256",\n      "VARCHAR"\n     ],\n     [\n      "source_positio'
    b'n",\n      "BIGINT"\n     ]\n    ],\n    "indicator, country_iso3, year",\n    "frequency, un'
    b'it_code, na_item, nace_r2, geo, year"\n   ],\n   "gold": [\n    1,\n    1,\n    "[0-9a-f]{64}'
    b'",\n    {\n     "wdi_observations": "world-bank-wdi-gdp-resilience-2026-11-26",\n     "cwon_o'
    b'bservations": "world-bank-cwon-2024-gdp-resilience-2026-11-26",\n     "nama_10_a10": "eurosta'
    b't-services-energy-time",\n     "nama_10_a10_e": "eurostat-services-energy-time",\n     "nama_'
    b'10_a64": "eurostat-services-relative-prices",\n     "nama_10_a64_e": "eurostat-services-relat'
    b'ive-prices"\n    },\n    {\n     "country_economy_year": [\n      "gdp_gold_country_economy.s'
    b'ql",\n      "country_iso3, year",\n      1023\n     ],\n     "country_wealth_year": [\n      '
    b'"gdp_gold_country_wealth.sql",\n      "country_iso3, year",\n      858\n     ],\n     "eurost'
    b'at_sector_year": [\n      "gdp_gold_eurostat_sector.sql",\n      "level, geo, sector, year",'
    b'\n      31248\n     ],\n     "eurostat_concentration_year": [\n      "gdp_gold_eurostat_conce'
    b'ntration.sql",\n      "level, geo, year",\n      1736\n     ]\n    },\n    {\n     "wdi_obser'
    b'vations": 8184,\n     "cwon_observations": 6006,\n     "nama_10_a10": 34224,\n     "nama_10_a'
    b'10_e": 32736,\n     "nama_10_a64": 208320,\n     "nama_10_a64_e": 41664\n    }\n   ]\n  },\n '
    b' "example": [\n   [\n    "eurostat-services-energy-time",\n    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaa",\n    "nama_10_a10",\n    "A",\n    "CP_MEUR",\n    "B1G",\n    "C",\n    "PT",'
    b'\n    2000,\n    "observed",\n    0.0,\n    null,\n    "raw/nama_10_a10.json",\n    "277077f9'
    b'66fd392693f054c0ecdbc8e00333d8a3bdcb6d2a5e903a683f82667e",\n    0\n   ],\n   [\n    "eurostat'
    b'-services-energy-time",\n    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",\n    "nama_10_a10",'
    b'\n    "A",\n    "CP_MEUR",\n    "B1G",\n    "C",\n    "PT",\n    2001,\n    "explicit_null",'
    b'\n    null,\n    "u",\n    "raw/nama_10_a10.json",\n    "277077f966fd392693f054c0ecdbc8e00333'
    b'd8a3bdcb6d2a5e903a683f82667e",\n    1\n   ],\n   [\n    "eurostat-services-energy-time",\n   '
    b' "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",\n    "nama_10_a10",\n    "A",\n    "CLV20_MEUR",'
    b'\n    "B1G",\n    "C",\n    "PT",\n    2000,\n    "observed",\n    1.25,\n    null,\n    "raw'
    b'/nama_10_a10.json",\n    "277077f966fd392693f054c0ecdbc8e00333d8a3bdcb6d2a5e903a683f82667e",'
    b'\n    2\n   ],\n   [\n    "eurostat-services-energy-time",\n    "aaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaa",\n    "nama_10_a10",\n    "A",\n    "CLV20_MEUR",\n    "B1G",\n    "C",\n    "P'
    b'T",\n    2001,\n    "absent",\n    null,\n    "p",\n    "raw/nama_10_a10.json",\n    "277077f'
    b'966fd392693f054c0ecdbc8e00333d8a3bdcb6d2a5e903a683f82667e",\n    3\n   ]\n  ],\n  "refusals":'
    b' [\n   "SilverError: Unsupported Eurostat table.",\n   "SilverError: Unsupported Eurostat tab'
    b'le.",\n   "SilverError: Unexpected JSON-stat dimensions.",\n   "SilverError: Unexpected JSON-'
    b'stat dimensions.",\n   "SilverError: Unexpected JSON-stat dimensions.",\n   "SilverError: JSO'
    b'N-stat dense array size differs from dimensions.",\n   "SilverError: Observation must be fini'
    b'te numeric or null.",\n   "SilverError: Invalid text: status",\n   "SilverError: Unexpected n'
    b'ational-accounts frequency or year.",\n   "SilverError: Unsupported JSON-stat category index.'
    b'",\n   "SilverError: Invalid JSON-stat category position."\n  ]\n },\n "neon_production": {\n'
    b'  "exit": 0,\n  "stdout": [\n   "{",\n   "  \\"status\\": \\"previewed\\",",\n   "  \\"writes'
    b'\\": false,",\n   "  \\"database_connected\\": false,",\n   "  \\"ons\\": {",\n   "    \\"ope'
    b'ration\\": \\"preview\\",",\n   "    \\"writes\\": false,",\n   "    \\"migrations\\": [",\n '
    b'  "      {",\n   "        \\"version\\": 1,",\n   "        \\"name\\": \\"0001_curated_datase'
    b't_service.sql\\",",\n   "        \\"sha256\\": \\"b213ecc11c071baaae68a97b4f8da4b2deacfb047af'
    b'20dcf25364e31f1ae1889\\"",\n   "      }",\n   "    ],",\n   "    \\"roles\\": [",\n   "      '
    b'\\"dpl_curated_reader\\",",\n   "      \\"dpl_curated_writer\\"",\n   "    ],",\n   "    \\"r'
    b'elations\\": [",\n   "      \\"public.ons_pay_geography_year\\",",\n   "      \\"public.ons_p'
    b'ay_local_authority_yoy\\",",\n   "      \\"dpl_curated.publications\\",",\n   "      \\"dpl_c'
    b'urated.schema_migrations\\"",\n   "    ]",\n   "  },",\n   "  \\"gdp_schema_sha256\\": \\"f3b'
    b'7195396b4d25d48e35917d3fab490ef4cf8bd227654888bbb338c483c07fa\\",",\n   "  \\"gdp_tables\\": '
    b'{",\n   "    \\"country_economy_year\\": 1023,",\n   "    \\"country_wealth_year\\": 858,",\n'
    b'   "    \\"eurostat_sector_year\\": 31248,",\n   "    \\"eurostat_concentration_year\\": 1736'
    b'",\n   "  }",\n   "}"\n  ],\n  "stderr": []\n }\n}'
)

DUCKDB_REPORT = (
    b'{\n "refresh": {\n  "save_job": {\n   "status": 0,\n   "stdout": "{\\n  \\"status\\": \\"save'
    b'd\\",\\n  \\"writes\\": true,\\n  \\"job_path\\": \\"<tmp>/refresh/jobs/refresh.json\\",\\n  '
    b'\\"job_sha256\\": \\"9b667e0e0dec4c76bf680f5e73c33c2de367dce6aa597a648e9bde92e8044391\\",\\n '
    b' \\"job\\": {\\n    \\"load_only\\": false,\\n    \\"max_source_age_days\\": 60,\\n    \\"obj'
    b'ect_root\\": \\"../objects\\",\\n    \\"output_root\\": \\"../data\\",\\n    \\"schema_versio'
    b'n\\": 1,\\n    \\"sources\\": [\\n      {\\n        \\"manifest_path\\": \\"../handoff-first.'
    b'json\\",\\n        \\"manifest_sha256\\": \\"486133e98a16fa0c9f7f8d8f80951494a568e17c79eaaa5b'
    b'5c0c4aae947a5b09\\",\\n        \\"registry_root\\": \\"../registry-first\\",\\n        \\"tra'
    b'nsport\\": \\"checkout\\"\\n      },\\n      {\\n        \\"manifest_path\\": \\"../handoff-s'
    b'econd.json\\",\\n        \\"manifest_sha256\\": \\"54ff2c1e1fb70761a4e9b778019bda45885d954309'
    b'e1902621a724a126f73641\\",\\n        \\"registry_root\\": \\"../registry-second\\",\\n       '
    b' \\"transport\\": \\"checkout\\"\\n      }\\n    ]\\n  }\\n}\\n",\n   "stderr": ""\n  },\n  "'
    b'saved_job": "{\\n  \\"load_only\\": false,\\n  \\"max_source_age_days\\": 60,\\n  \\"object_r'
    b'oot\\": \\"../objects\\",\\n  \\"output_root\\": \\"../data\\",\\n  \\"schema_version\\": 1,'
    b'\\n  \\"sources\\": [\\n    {\\n      \\"manifest_path\\": \\"../handoff-first.json\\",\\n   '
    b'   \\"manifest_sha256\\": \\"486133e98a16fa0c9f7f8d8f80951494a568e17c79eaaa5b5c0c4aae947a5b09'
    b'\\",\\n      \\"registry_root\\": \\"../registry-first\\",\\n      \\"transport\\": \\"checko'
    b'ut\\"\\n    },\\n    {\\n      \\"manifest_path\\": \\"../handoff-second.json\\",\\n      \\"'
    b'manifest_sha256\\": \\"54ff2c1e1fb70761a4e9b778019bda45885d954309e1902621a724a126f73641\\",\\'
    b'n      \\"registry_root\\": \\"../registry-second\\",\\n      \\"transport\\": \\"checkout\\"'
    b'\\n    }\\n  ]\\n}\\n",\n  "preview_job": {\n   "status": 0,\n   "stdout": "{\\n  \\"status\\'
    b'": \\"planned\\",\\n  \\"writes\\": false,\\n  \\"max_source_age_days\\": 60,\\n  \\"job_sha2'
    b'56\\": \\"9b667e0e0dec4c76bf680f5e73c33c2de367dce6aa597a648e9bde92e8044391\\",\\n  \\"object_'
    b'root\\": \\"<tmp>/refresh/objects\\",\\n  \\"output_root\\": \\"<tmp>/refresh/data\\",\\n  \\'
    b'"vintages\\": [\\n    {\\n      \\"registry_commit\\": \\"bb0edaa08c9f7569c721c5b36cfd79fa852'
    b'0ef4b\\",\\n      \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e'
    b'107a957df90fc\\",\\n      \\"retrieved_at\\": \\"2026-11-30\\",\\n      \\"source_age_days\\"'
    b': 7,\\n      \\"manifest_path\\": \\"<tmp>/refresh/handoff-first.json\\",\\n      \\"manifest'
    b'_sha256\\": \\"486133e98a16fa0c9f7f8d8f80951494a568e17c79eaaa5b5c0c4aae947a5b09\\",\\n      '
    b'\\"source_transport\\": \\"checkout\\"\\n    },\\n    {\\n      \\"registry_commit\\": \\"1f0'
    b'3b672178c89c79889781eba96440e8fa6f2ea\\",\\n      \\"source_sha256\\": \\"95be84881235cafff85'
    b'07517be21a5f37268dac993de9f9e0ae515a84c6d7e57\\",\\n      \\"retrieved_at\\": \\"2026-10-20\\'
    b'",\\n      \\"source_age_days\\": 48,\\n      \\"manifest_path\\": \\"<tmp>/refresh/handoff-s'
    b'econd.json\\",\\n      \\"manifest_sha256\\": \\"54ff2c1e1fb70761a4e9b778019bda45885d954309e1'
    b'902621a724a126f73641\\",\\n      \\"source_transport\\": \\"checkout\\"\\n    }\\n  ]\\n}\\n"'
    b',\n   "stderr": ""\n  },\n  "run_job": {\n   "status": 0,\n   "stdout": "{\\n  \\"status\\": '
    b'\\"success\\",\\n  \\"run_id\\": \\"00000000000000000000000000000001\\",\\n  \\"vintages_comp'
    b'leted\\": 2,\\n  \\"objects_published\\": 2,\\n  \\"objects_reused\\": 0,\\n  \\"parquet_publ'
    b'ished\\": 6,\\n  \\"parquet_reused\\": 0,\\n  \\"receipt_path\\": \\"<tmp>/refresh/data/manif'
    b'ests/ons_pay_refresh_00000000000000000000000000000001.json\\",\\n  \\"job_sha256\\": \\"9b667'
    b'e0e0dec4c76bf680f5e73c33c2de367dce6aa597a648e9bde92e8044391\\"\\n}\\n",\n   "stderr": ""\n  }'
    b',\n  "job_status": {\n   "status": 0,\n   "stdout": "{\\n  \\"job_sha256\\": \\"9b667e0e0dec4'
    b'c76bf680f5e73c33c2de367dce6aa597a648e9bde92e8044391\\",\\n  \\"pipeline_name\\": \\"ons_pay_r'
    b'efresh\\",\\n  \\"checked_at_utc\\": \\"2026-12-07T12:00:17+00:00\\",\\n  \\"status\\": \\"su'
    b'ccess\\",\\n  \\"matching_runs\\": 1,\\n  \\"latest_run\\": {\\n    \\"run_id\\": \\"00000000'
    b'000000000000000000000001\\",\\n    \\"receipt_path\\": \\"<tmp>/refresh/data/manifests/ons_pa'
    b'y_refresh_00000000000000000000000000000001.json\\",\\n    \\"status\\": \\"success\\",\\n    '
    b'\\"started_at\\": \\"2026-12-07T12:00:02+00:00\\",\\n    \\"completed_at\\": \\"2026-12-07T12'
    b':00:13+00:00\\",\\n    \\"duration_seconds\\": 11.0,\\n    \\"completed_sources\\": 2,\\n    '
    b'\\"total_sources\\": 2,\\n    \\"failure_phase\\": null,\\n    \\"failure_source_index\\": nu'
    b'll\\n  },\\n  \\"latest_success\\": {\\n    \\"run_id\\": \\"00000000000000000000000000000001'
    b'\\",\\n    \\"receipt_path\\": \\"<tmp>/refresh/data/manifests/ons_pay_refresh_00000000000000'
    b'000000000000000001.json\\",\\n    \\"status\\": \\"success\\",\\n    \\"started_at\\": \\"202'
    b'6-12-07T12:00:02+00:00\\",\\n    \\"completed_at\\": \\"2026-12-07T12:00:13+00:00\\",\\n    '
    b'\\"duration_seconds\\": 11.0,\\n    \\"completed_sources\\": 2,\\n    \\"total_sources\\": 2,'
    b'\\n    \\"failure_phase\\": null,\\n    \\"failure_source_index\\": null\\n  },\\n  \\"last_s'
    b'uccess_age_hours\\": 0.0011111111111111111,\\n  \\"max_success_age_hours\\": 24.0,\\n  \\"sch'
    b'ema_version\\": 1\\n}\\n",\n   "stderr": ""\n  },\n  "monitor_textfile": {\n   "status": 0,\n'
    b'   "stdout": "# HELP dpl_ons_pay_monitor_healthy All configured health checks passed (1=yes).'
    b'\\n# TYPE dpl_ons_pay_monitor_healthy gauge\\ndpl_ons_pay_monitor_healthy{model_version=\\"1'
    b'\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb8'
    b'25bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 1\\n# HELP dpl_ons_pay_monitor_ch'
    b"ecked_at_seconds UTC Unix time of the last completed monitoring evaluation.\\n# TYPE dpl_ons_"
    b"pay_monitor_checked_at_seconds gauge\\ndpl_ons_pay_monitor_checked_at_seconds{model_version="
    b'\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f'
    b'4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 1796644818\\n# HELP dpl_ons_p'
    b"ay_monitor_checks_failed Number of failed monitoring checks.\\n# TYPE dpl_ons_pay_monitor_che"
    b'cks_failed gauge\\ndpl_ons_pay_monitor_checks_failed{model_version=\\"1\\",registry_commit=\\'
    b'"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095'
    b'c2e9dccd1b29bf00009e107a957df90fc\\"} 0\\n# HELP dpl_ons_pay_monitor_checks_skipped Number of'
    b" skipped monitoring checks, including unconfigured SLAs.\\n# TYPE dpl_ons_pay_monitor_checks_"
    b'skipped gauge\\ndpl_ons_pay_monitor_checks_skipped{model_version=\\"1\\",registry_commit=\\"b'
    b'b0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2'
    b'e9dccd1b29bf00009e107a957df90fc\\"} 1\\n# HELP dpl_ons_pay_curation_integrity Pinned curation'
    b" receipt and content hashes verified (1=yes).\\n# TYPE dpl_ons_pay_curation_integrity gauge\\"
    b'ndpl_ons_pay_curation_integrity{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721'
    b'c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e1'
    b'07a957df90fc\\"} 1\\n# HELP dpl_ons_pay_table_integrity All three curated table schemas, rows'
    b" and lineage verified (1=yes).\\n# TYPE dpl_ons_pay_table_integrity gauge\\ndpl_ons_pay_table"
    b'_integrity{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b'
    b'\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 1\\'
    b"n# HELP dpl_ons_pay_source_age_days Age of upstream source retrieval in UTC calendar days.\\n"
    b'# TYPE dpl_ons_pay_source_age_days gauge\\ndpl_ons_pay_source_age_days{model_version=\\"1\\",'
    b'registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc'
    b'24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 7\\n# HELP dpl_ons_pay_source_rows Nu'
    b"mber of pinned source observations.\\n# TYPE dpl_ons_pay_source_rows gauge\\ndpl_ons_pay_sour"
    b'ce_rows{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",'
    b'source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 7\\n# H'
    b"ELP dpl_ons_pay_rows_without_pay Number of source observations lacking numeric pay.\\n# TYPE "
    b'dpl_ons_pay_rows_without_pay gauge\\ndpl_ons_pay_rows_without_pay{model_version=\\"1\\",regis'
    b'try_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57'
    b'd9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 1\\n# HELP dpl_ons_pay_missing_pay_percent'
    b" Percentage of source observations without reported pay.\\n# TYPE dpl_ons_pay_missing_pay_per"
    b'cent gauge\\ndpl_ons_pay_missing_pay_percent{model_version=\\"1\\",registry_commit=\\"bb0edaa'
    b'08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd'
    b'1b29bf00009e107a957df90fc\\"} 14.285714285714286\\n# HELP dpl_ons_pay_geography_year_rows Num'
    b"ber of Gold geography-year summary rows.\\n# TYPE dpl_ons_pay_geography_year_rows gauge\\ndpl"
    b'_ons_pay_geography_year_rows{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b'
    b'36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a'
    b'957df90fc\\"} 5\\n# HELP dpl_ons_pay_local_authority_yoy_rows Number of Gold local-authority '
    b"trend rows.\\n# TYPE dpl_ons_pay_local_authority_yoy_rows gauge\\ndpl_ons_pay_local_authority"
    b'_yoy_rows{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\'
    b'",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 6\\n#'
    b" HELP dpl_ons_pay_refresh_audit_integrity Refresh audit log is present and valid (1=yes).\\n#"
    b" TYPE dpl_ons_pay_refresh_audit_integrity gauge\\ndpl_ons_pay_refresh_audit_integrity{model_v"
    b'ersion=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256='
    b'\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 1\\n# HELP dpl_ons_pa'
    b"y_last_batch_success Latest ONS pay refresh batch succeeded (1=yes).\\n# TYPE dpl_ons_pay_las"
    b't_batch_success gauge\\ndpl_ons_pay_last_batch_success{model_version=\\"1\\",registry_commit='
    b'\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad5705520'
    b'95c2e9dccd1b29bf00009e107a957df90fc\\"} 1\\n# HELP dpl_ons_pay_last_vintage_refresh_age_hours'
    b" Hours since last successful refresh of this pinned vintage.\\n# TYPE dpl_ons_pay_last_vintag"
    b'e_refresh_age_hours gauge\\ndpl_ons_pay_last_vintage_refresh_age_hours{model_version=\\"1\\",'
    b'registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc'
    b'24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"} 0.001388888888888889\\n",\n   "stderr'
    b'": ""\n  },\n  "textfile_is_stdout": true,\n  "monitor_json": {\n   "status": 1,\n   "stdout"'
    b': "{\\n  \\"checked_at_utc\\": \\"2026-12-07T12:00:19+00:00\\",\\n  \\"vintage\\": {\\n    \\'
    b'"model_version\\": 1,\\n    \\"registry_commit\\": \\"1f03b672178c89c79889781eba96440e8fa6f2e'
    b'a\\",\\n    \\"source_sha256\\": \\"95be84881235cafff8507517be21a5f37268dac993de9f9e0ae515a84'
    b'c6d7e57\\"\\n  },\\n  \\"status\\": \\"unhealthy\\",\\n  \\"checks\\": [\\n    {\\n      \\"n'
    b'ame\\": \\"curation_integrity\\",\\n      \\"state\\": \\"pass\\",\\n      \\"observed\\": 1,'
    b'\\n      \\"threshold\\": 1,\\n      \\"detail\\": \\"Pinned receipts/hashes match\\"\\n    }'
    b',\\n    {\\n      \\"name\\": \\"table_contract\\",\\n      \\"state\\": \\"pass\\",\\n      '
    b'\\"observed\\": 1,\\n      \\"threshold\\": 1,\\n      \\"detail\\": \\"Silver/Gold row, sche'
    b'ma, and lineage checks passed\\"\\n    },\\n    {\\n      \\"name\\": \\"source_freshness\\",'
    b'\\n      \\"state\\": \\"fail\\",\\n      \\"observed\\": 48,\\n      \\"threshold\\": 30,\\n'
    b'      \\"detail\\": \\"Source retrieval age breached SLA\\"\\n    },\\n    {\\n      \\"name'
    b'\\": \\"missing_pay_rate\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 12.5'
    b',\\n      \\"threshold\\": null,\\n      \\"detail\\": \\"No suppression-rate SLA configured'
    b'\\"\\n    },\\n    {\\n      \\"name\\": \\"refresh_audit_integrity\\",\\n      \\"state\\": '
    b'\\"pass\\",\\n      \\"observed\\": 1,\\n      \\"threshold\\": null,\\n      \\"detail\\": '
    b'\\"Refresh audit log passed schema/identity checks\\"\\n    },\\n    {\\n      \\"name\\": \\'
    b'"last_batch\\",\\n      \\"state\\": \\"pass\\",\\n      \\"observed\\": 1,\\n      \\"thresh'
    b'old\\": 1,\\n      \\"detail\\": \\"Latest refresh batch succeeded\\"\\n    },\\n    {\\n    '
    b'  \\"name\\": \\"vintage_refresh_success\\",\\n      \\"state\\": \\"pass\\",\\n      \\"obse'
    b'rved\\": 1,\\n      \\"threshold\\": 1,\\n      \\"detail\\": \\"Selected vintage has a succe'
    b'ssful refresh audit\\"\\n    },\\n    {\\n      \\"name\\": \\"refresh_recency\\",\\n      \\'
    b'"state\\": \\"skipped\\",\\n      \\"observed\\": 0.0016666666666666668,\\n      \\"threshold'
    b'\\": null,\\n      \\"detail\\": \\"No refresh-age SLA configured\\"\\n    }\\n  ],\\n  \\"me'
    b'trics\\": {\\n    \\"curation_integrity\\": 1,\\n    \\"table_integrity\\": 1,\\n    \\"sourc'
    b'e_age_days\\": 48,\\n    \\"source_rows\\": 8,\\n    \\"rows_without_pay\\": 1,\\n    \\"miss'
    b'ing_pay_percent\\": 12.5,\\n    \\"geography_year_rows\\": 5,\\n    \\"local_authority_yoy_ro'
    b'ws\\": 7,\\n    \\"refresh_audit_integrity\\": 1,\\n    \\"last_batch_success\\": 1,\\n    \\'
    b'"last_vintage_refresh_age_hours\\": 0.0016666666666666668\\n  },\\n  \\"latest_batch_run_id\\'
    b'": \\"00000000000000000000000000000001\\",\\n  \\"latest_vintage_success_run_id\\": \\"000000'
    b'00000000000000000000000001\\"\\n}\\n",\n   "stderr": ""\n  },\n  "load": {\n   "status": 0,\n'
    b'   "stdout": "{\\n  \\"status\\": \\"success\\",\\n  \\"run_id\\": \\"00000000000000000000000'
    b'000000006\\",\\n  \\"vintages_completed\\": 2,\\n  \\"objects_published\\": 2,\\n  \\"objects'
    b'_reused\\": 0,\\n  \\"load_only\\": true,\\n  \\"receipt_path\\": \\"<tmp>/refresh/loads/mani'
    b'fests/ons_pay_load_00000000000000000000000000000006.json\\"\\n}\\n",\n   "stderr": ""\n  },\n'
    b'  "save_load_job": {\n   "status": 0,\n   "stdout": "{\\n  \\"status\\": \\"saved\\",\\n  \\"'
    b'writes\\": true,\\n  \\"job_path\\": \\"<tmp>/refresh/jobs/load.json\\",\\n  \\"job_sha256\\"'
    b': \\"28f4f7182b5a6b4bdbdc647edf964c5b1ef009a456afa5d4d85baea6daf1355d\\",\\n  \\"job\\": {\\n'
    b'    \\"load_only\\": true,\\n    \\"max_source_age_days\\": null,\\n    \\"object_root\\": \\'
    b'"../raw\\",\\n    \\"output_root\\": \\"../loads\\",\\n    \\"schema_version\\": 1,\\n    \\"'
    b'sources\\": [\\n      {\\n        \\"manifest_path\\": \\"../handoff-first.json\\",\\n       '
    b' \\"manifest_sha256\\": \\"486133e98a16fa0c9f7f8d8f80951494a568e17c79eaaa5b5c0c4aae947a5b09\\'
    b'",\\n        \\"registry_root\\": \\"../registry-first\\",\\n        \\"transport\\": \\"chec'
    b'kout\\"\\n      }\\n    ]\\n  }\\n}\\n",\n   "stderr": ""\n  },\n  "run_load_job": {\n   "sta'
    b'tus": 0,\n   "stdout": "{\\n  \\"status\\": \\"success\\",\\n  \\"run_id\\": \\"0000000000000'
    b'0000000000000000009\\",\\n  \\"vintages_completed\\": 1,\\n  \\"objects_published\\": 0,\\n  '
    b'\\"objects_reused\\": 1,\\n  \\"load_only\\": true,\\n  \\"receipt_path\\": \\"<tmp>/refresh/'
    b'loads/manifests/ons_pay_load_00000000000000000000000000000009.json\\",\\n  \\"job_sha256\\": '
    b'\\"28f4f7182b5a6b4bdbdc647edf964c5b1ef009a456afa5d4d85baea6daf1355d\\"\\n}\\n",\n   "stderr":'
    b' ""\n  },\n  "load_verify": {\n   "status": 0,\n   "stdout": "{\\n  \\"schema_version\\": 1,'
    b'\\n  \\"status\\": \\"healthy\\",\\n  \\"writes\\": false,\\n  \\"checked_at_utc\\": \\"2026-'
    b'12-07T12:00:35+00:00\\",\\n  \\"load_audit_path\\": \\"<tmp>/refresh/loads/manifests/ons_pay_'
    b'load_00000000000000000000000000000006.json\\",\\n  \\"load_audit_sha256\\": \\"<sha256 of ref'
    b'resh/loads/manifests/ons_pay_load_00000000000000000000000000000006.json>\\",\\n  \\"load_run_'
    b'id\\": \\"00000000000000000000000000000006\\",\\n  \\"load_job_sha256\\": null,\\n  \\"object'
    b'_root\\": \\"<tmp>/refresh/raw\\",\\n  \\"max_source_age_days\\": 60,\\n  \\"max_object_bytes'
    b'\\": 16777216,\\n  \\"max_total_bytes\\": 67108864,\\n  \\"objects_expected\\": 2,\\n  \\"obj'
    b'ects_verified\\": 2,\\n  \\"bytes_verified\\": 1542,\\n  \\"sources\\": [\\n    {\\n      \\"'
    b'registry_commit\\": \\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",\\n      \\"source_sha256'
    b'\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n      \\"stora'
    b'ge_key\\": \\"canonical/ons-gross-median-weekly-pay/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b'
    b'29bf00009e107a957df90fc/raw/gross-median-weekly-pay.csv\\",\\n      \\"ingestion_receipt_path'
    b'\\": \\"<tmp>/refresh/loads/manifests/registry_handoff_ingestion_0000000000000000000000000000'
    b'0007.json\\",\\n      \\"ingestion_receipt_sha256\\": \\"<sha256 of refresh/loads/manifests/r'
    b'egistry_handoff_ingestion_00000000000000000000000000000007.json>\\",\\n      \\"retrieved_at'
    b'\\": \\"2026-11-30\\",\\n      \\"source_age_days\\": 7,\\n      \\"freshness_passed\\": true'
    b',\\n      \\"expected_size_bytes\\": 725,\\n      \\"stored_size_bytes\\": 725,\\n      \\"by'
    b'tes_read\\": 725,\\n      \\"observed_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b'
    b'29bf00009e107a957df90fc\\",\\n      \\"integrity\\": \\"verified\\"\\n    },\\n    {\\n      '
    b'\\"registry_commit\\": \\"1f03b672178c89c79889781eba96440e8fa6f2ea\\",\\n      \\"source_sha2'
    b'56\\": \\"95be84881235cafff8507517be21a5f37268dac993de9f9e0ae515a84c6d7e57\\",\\n      \\"sto'
    b'rage_key\\": \\"canonical/ons-gross-median-weekly-pay/95be84881235cafff8507517be21a5f37268dac'
    b'993de9f9e0ae515a84c6d7e57/raw/gross-median-weekly-pay.csv\\",\\n      \\"ingestion_receipt_pa'
    b'th\\": \\"<tmp>/refresh/loads/manifests/registry_handoff_ingestion_00000000000000000000000000'
    b'000008.json\\",\\n      \\"ingestion_receipt_sha256\\": \\"<sha256 of refresh/loads/manifests'
    b'/registry_handoff_ingestion_00000000000000000000000000000008.json>\\",\\n      \\"retrieved_a'
    b't\\": \\"2026-10-20\\",\\n      \\"source_age_days\\": 48,\\n      \\"freshness_passed\\": tr'
    b'ue,\\n      \\"expected_size_bytes\\": 817,\\n      \\"stored_size_bytes\\": 817,\\n      \\"'
    b'bytes_read\\": 817,\\n      \\"observed_sha256\\": \\"95be84881235cafff8507517be21a5f37268dac'
    b'993de9f9e0ae515a84c6d7e57\\",\\n      \\"integrity\\": \\"verified\\"\\n    }\\n  ]\\n}\\n",'
    b'\n   "stderr": ""\n  },\n  "transform_preview": {\n   "status": 0,\n   "stdout": "{\\n  \\"st'
    b'atus\\": \\"planned\\",\\n  \\"writes\\": false,\\n  \\"model_version\\": 1,\\n  \\"load_audi'
    b't_sha256\\": \\"<sha256 of refresh/loads/manifests/ons_pay_load_00000000000000000000000000000'
    b'006.json>\\",\\n  \\"load_run_id\\": \\"00000000000000000000000000000006\\",\\n  \\"load_job_'
    b'sha256\\": null,\\n  \\"object_root\\": \\"<tmp>/refresh/raw\\",\\n  \\"output_root\\": \\"<t'
    b'mp>/refresh/loads\\",\\n  \\"sources\\": [\\n    {\\n      \\"registry_commit\\": \\"bb0edaa0'
    b'8c9f7569c721c5b36cfd79fa8520ef4b\\",\\n      \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad57'
    b'0552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n      \\"ingestion_receipt_path\\": \\"<tmp>/r'
    b'efresh/loads/manifests/registry_handoff_ingestion_00000000000000000000000000000007.json\\",\\'
    b'n      \\"ingestion_receipt_sha256\\": \\"<sha256 of refresh/loads/manifests/registry_handoff'
    b'_ingestion_00000000000000000000000000000007.json>\\"\\n    },\\n    {\\n      \\"registry_com'
    b'mit\\": \\"1f03b672178c89c79889781eba96440e8fa6f2ea\\",\\n      \\"source_sha256\\": \\"95be8'
    b'4881235cafff8507517be21a5f37268dac993de9f9e0ae515a84c6d7e57\\",\\n      \\"ingestion_receipt_'
    b'path\\": \\"<tmp>/refresh/loads/manifests/registry_handoff_ingestion_000000000000000000000000'
    b'00000008.json\\",\\n      \\"ingestion_receipt_sha256\\": \\"<sha256 of refresh/loads/manifes'
    b'ts/registry_handoff_ingestion_00000000000000000000000000000008.json>\\"\\n    }\\n  ]\\n}\\n"'
    b',\n   "stderr": ""\n  },\n  "transform": {\n   "status": 0,\n   "stdout": "{\\n  \\"status\\"'
    b': \\"success\\",\\n  \\"run_id\\": \\"0000000000000000000000000000000b\\",\\n  \\"receipt_pat'
    b'h\\": \\"<tmp>/refresh/loads/manifests/ons_pay_transform_0000000000000000000000000000000b.jso'
    b'n\\",\\n  \\"load_audit_sha256\\": \\"<sha256 of refresh/loads/manifests/ons_pay_load_0000000'
    b'0000000000000000000000006.json>\\",\\n  \\"vintages_completed\\": 2,\\n  \\"source_rows\\": 1'
    b'5,\\n  \\"parquet_published\\": 6,\\n  \\"parquet_reused\\": 0\\n}\\n",\n   "stderr": ""\n  }'
    b',\n  "monitor_transform": {\n   "status": 0,\n   "stdout": "# HELP dpl_ons_pay_monitor_health'
    b"y All configured health checks passed (1=yes).\\n# TYPE dpl_ons_pay_monitor_healthy gauge\\nd"
    b'pl_ons_pay_monitor_healthy{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36'
    b'cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a95'
    b'7df90fc\\",workflow=\\"transform\\"} 1\\n# HELP dpl_ons_pay_monitor_checked_at_seconds UTC Un'
    b"ix time of the last completed monitoring evaluation.\\n# TYPE dpl_ons_pay_monitor_checked_at_"
    b'seconds gauge\\ndpl_ons_pay_monitor_checked_at_seconds{model_version=\\"1\\",registry_commit='
    b'\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad5705520'
    b'95c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 1796644846\\n# HELP dpl_ons_'
    b"pay_monitor_checks_failed Number of failed monitoring checks.\\n# TYPE dpl_ons_pay_monitor_ch"
    b'ecks_failed gauge\\ndpl_ons_pay_monitor_checks_failed{model_version=\\"1\\",registry_commit='
    b'\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad5705520'
    b'95c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 0\\n# HELP dpl_ons_pay_monit'
    b"or_checks_skipped Number of skipped monitoring checks, including unconfigured SLAs.\\n# TYPE "
    b"dpl_ons_pay_monitor_checks_skipped gauge\\ndpl_ons_pay_monitor_checks_skipped{model_version="
    b'\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f'
    b'4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 2\\n'
    b"# HELP dpl_ons_pay_curation_integrity Pinned curation receipt and content hashes verified (1="
    b"yes).\\n# TYPE dpl_ons_pay_curation_integrity gauge\\ndpl_ons_pay_curation_integrity{model_ve"
    b'rsion=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\'
    b'"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"'
    b"} 1\\n# HELP dpl_ons_pay_table_integrity All three curated table schemas, rows and lineage ve"
    b"rified (1=yes).\\n# TYPE dpl_ons_pay_table_integrity gauge\\ndpl_ons_pay_table_integrity{mode"
    b'l_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha25'
    b'6=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transfor'
    b'm\\"} 1\\n# HELP dpl_ons_pay_source_age_days Age of upstream source retrieval in UTC calendar'
    b" days.\\n# TYPE dpl_ons_pay_source_age_days gauge\\ndpl_ons_pay_source_age_days{model_version"
    b'=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9'
    b'f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 7\\'
    b"n# HELP dpl_ons_pay_source_rows Number of pinned source observations.\\n# TYPE dpl_ons_pay_so"
    b'urce_rows gauge\\ndpl_ons_pay_source_rows{model_version=\\"1\\",registry_commit=\\"bb0edaa08c'
    b'9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b2'
    b'9bf00009e107a957df90fc\\",workflow=\\"transform\\"} 7\\n# HELP dpl_ons_pay_rows_without_pay N'
    b"umber of source observations lacking numeric pay.\\n# TYPE dpl_ons_pay_rows_without_pay gauge"
    b'\\ndpl_ons_pay_rows_without_pay{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721'
    b'c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e1'
    b'07a957df90fc\\",workflow=\\"transform\\"} 1\\n# HELP dpl_ons_pay_missing_pay_percent Percenta'
    b"ge of source observations without reported pay.\\n# TYPE dpl_ons_pay_missing_pay_percent gaug"
    b'e\\ndpl_ons_pay_missing_pay_percent{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569'
    b'c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf000'
    b'09e107a957df90fc\\",workflow=\\"transform\\"} 14.285714285714286\\n# HELP dpl_ons_pay_geograp'
    b"hy_year_rows Number of Gold geography-year summary rows.\\n# TYPE dpl_ons_pay_geography_year_"
    b'rows gauge\\ndpl_ons_pay_geography_year_rows{model_version=\\"1\\",registry_commit=\\"bb0edaa'
    b'08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd'
    b'1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 5\\n# HELP dpl_ons_pay_local_authority'
    b"_yoy_rows Number of Gold local-authority trend rows.\\n# TYPE dpl_ons_pay_local_authority_yoy"
    b'_rows gauge\\ndpl_ons_pay_local_authority_yoy_rows{model_version=\\"1\\",registry_commit=\\"b'
    b'b0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2'
    b'e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 6\\n# HELP dpl_ons_pay_last_tran'
    b"sform_batch_success Latest ONS pay transformation batch succeeded (1=yes).\\n# TYPE dpl_ons_p"
    b"ay_last_transform_batch_success gauge\\ndpl_ons_pay_last_transform_batch_success{model_versio"
    b'n=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf'
    b'9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"} 1'
    b"\\n# HELP dpl_ons_pay_transform_audit_integrity Transformation audit log and linked evidence "
    b"are present and valid (1=yes).\\n# TYPE dpl_ons_pay_transform_audit_integrity gauge\\ndpl_ons"
    b'_pay_transform_audit_integrity{model_version=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c'
    b'5b36cfd79fa8520ef4b\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e10'
    b'7a957df90fc\\",workflow=\\"transform\\"} 1\\n# HELP dpl_ons_pay_last_vintage_transform_age_ho'
    b"urs Hours since last successful transformation of this pinned vintage.\\n# TYPE dpl_ons_pay_l"
    b"ast_vintage_transform_age_hours gauge\\ndpl_ons_pay_last_vintage_transform_age_hours{model_ve"
    b'rsion=\\"1\\",registry_commit=\\"bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b\\",source_sha256=\\'
    b'"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",workflow=\\"transform\\"'
    b'} 0.0005555555555555556\\n",\n   "stderr": ""\n  },\n  "curate": {\n   "status": 0,\n   "stdo'
    b'ut": "{\\n  \\"run_id\\": \\"0000000000000000000000000000000e\\",\\n  \\"source_rows\\": 7,\\'
    b'n  \\"rows_with_pay\\": 6,\\n  \\"rows_without_pay\\": 1,\\n  \\"outputs\\": [\\n    {\\n    '
    b'  \\"layer\\": \\"silver\\",\\n      \\"path\\": \\"<tmp>/refresh/curated/silver/ons-gross-me'
    b"dian-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2"
    b'e9dccd1b29bf00009e107a957df90fc/observations.parquet\\",\\n      \\"rows\\": 7,\\n      \\"st'
    b'atus\\": \\"published\\"\\n    },\\n    {\\n      \\"layer\\": \\"gold\\",\\n      \\"path\\"'
    b': \\"<tmp>/refresh/curated/gold/ons-gross-median-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79'
    b"fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc/geography_year.pa"
    b'rquet\\",\\n      \\"rows\\": 5,\\n      \\"status\\": \\"published\\"\\n    },\\n    {\\n   '
    b'   \\"layer\\": \\"gold\\",\\n      \\"path\\": \\"<tmp>/refresh/curated/gold/ons-gross-media'
    b"n-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e9d"
    b'ccd1b29bf00009e107a957df90fc/local_authority_yoy.parquet\\",\\n      \\"rows\\": 6,\\n      '
    b'\\"status\\": \\"published\\"\\n    }\\n  ],\\n  \\"receipt_path\\": \\"<tmp>/refresh/curated'
    b'/manifests/ons_pay_curation_0000000000000000000000000000000e.json\\"\\n}\\n",\n   "stderr": "'
    b'"\n  },\n  "refusals": {\n   "job_status_without_job": {\n    "status": 2,\n    "stdout": "",'
    b'\n    "stderr": "Invalid or missing arguments; use data-platform-lab ons-pay-job-status --hel'
    b'p."\n   },\n   "job_with_settings": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "Sa'
    b'ved job settings cannot be overridden; edit the job file."\n   },\n   "transform_without_stor'
    b'e": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "Invalid transformation arguments o'
    b'r load evidence."\n   },\n   "load_verify_missing_audit": {\n    "status": 2,\n    "stdout": '
    b'"",\n    "stderr": "Invalid verification arguments or load evidence."\n   }\n  },\n  "files":'
    b' {\n   "data": [\n    "gold/ons-gross-median-weekly-pay/v1/1f03b672178c89c79889781eba96440e8f'
    b"a6f2ea/95be84881235cafff8507517be21a5f37268dac993de9f9e0ae515a84c6d7e57/geography_year.parque"
    b't",\n    "gold/ons-gross-median-weekly-pay/v1/1f03b672178c89c79889781eba96440e8fa6f2ea/95be84'
    b'881235cafff8507517be21a5f37268dac993de9f9e0ae515a84c6d7e57/local_authority_yoy.parquet",\n   '
    b' "gold/ons-gross-median-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc2'
    b'4a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc/geography_year.parquet",\n    "gold/ons-gr'
    b"oss-median-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad57055"
    b'2095c2e9dccd1b29bf00009e107a957df90fc/local_authority_yoy.parquet",\n    "manifests/ons_pay_c'
    b'uration_00000000000000000000000000000003.json",\n    "manifests/ons_pay_curation_000000000000'
    b'00000000000000000005.json",\n    "manifests/ons_pay_refresh_00000000000000000000000000000001.'
    b'json",\n    "manifests/registry_handoff_ingestion_00000000000000000000000000000002.json",\n  '
    b'  "manifests/registry_handoff_ingestion_00000000000000000000000000000004.json",\n    "silver/'
    b"ons-gross-median-weekly-pay/v1/1f03b672178c89c79889781eba96440e8fa6f2ea/95be84881235cafff8507"
    b'517be21a5f37268dac993de9f9e0ae515a84c6d7e57/observations.parquet",\n    "silver/ons-gross-med'
    b"ian-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e"
    b'9dccd1b29bf00009e107a957df90fc/observations.parquet"\n   ],\n   "loads": [\n    "gold/ons-gro'
    b"ss-median-weekly-pay/v1/1f03b672178c89c79889781eba96440e8fa6f2ea/95be84881235cafff8507517be21"
    b'a5f37268dac993de9f9e0ae515a84c6d7e57/geography_year.parquet",\n    "gold/ons-gross-median-wee'
    b"kly-pay/v1/1f03b672178c89c79889781eba96440e8fa6f2ea/95be84881235cafff8507517be21a5f37268dac99"
    b'3de9f9e0ae515a84c6d7e57/local_authority_yoy.parquet",\n    "gold/ons-gross-median-weekly-pay/'
    b"v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf0000"
    b'9e107a957df90fc/geography_year.parquet",\n    "gold/ons-gross-median-weekly-pay/v1/bb0edaa08c'
    b"9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90"
    b'fc/local_authority_yoy.parquet",\n    "manifests/ons_pay_curation_000000000000000000000000000'
    b'0000c.json",\n    "manifests/ons_pay_curation_0000000000000000000000000000000d.json",\n    "m'
    b'anifests/ons_pay_load_00000000000000000000000000000006.json",\n    "manifests/ons_pay_load_00'
    b'000000000000000000000000000009.json",\n    "manifests/ons_pay_transform_000000000000000000000'
    b'0000000000b.json",\n    "manifests/registry_handoff_ingestion_0000000000000000000000000000000'
    b'7.json",\n    "manifests/registry_handoff_ingestion_00000000000000000000000000000008.json",\n'
    b'    "manifests/registry_handoff_ingestion_0000000000000000000000000000000a.json",\n    "silve'
    b"r/ons-gross-median-weekly-pay/v1/1f03b672178c89c79889781eba96440e8fa6f2ea/95be84881235cafff85"
    b'07517be21a5f37268dac993de9f9e0ae515a84c6d7e57/observations.parquet",\n    "silver/ons-gross-m'
    b"edian-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c"
    b'2e9dccd1b29bf00009e107a957df90fc/observations.parquet"\n   ],\n   "curated": [\n    "gold/ons'
    b"-gross-median-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad57"
    b'0552095c2e9dccd1b29bf00009e107a957df90fc/geography_year.parquet",\n    "gold/ons-gross-median'
    b"-weekly-pay/v1/bb0edaa08c9f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e9dc"
    b'cd1b29bf00009e107a957df90fc/local_authority_yoy.parquet",\n    "manifests/ons_pay_curation_00'
    b'00000000000000000000000000000e.json",\n    "silver/ons-gross-median-weekly-pay/v1/bb0edaa08c9'
    b"f7569c721c5b36cfd79fa8520ef4b/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90f"
    b'c/observations.parquet"\n   ]\n  }\n },\n "publication": {\n  "plan": {\n   "geography_year_r'
    b'elational": {\n    "status": 0,\n    "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"dataset'
    b'_id\\": \\"ons-gross-median-weekly-pay\\",\\n  \\"table\\": \\"geography_year\\",\\n  \\"shap'
    b'e\\": \\"relational\\",\\n  \\"vintage\\": {\\n    \\"model_version\\": 1,\\n    \\"registry_'
    b'commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9'
    b'f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  },\\n  \\"source_artifact'
    b'_sha256\\": \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay/v1/aaaaaaaaaaa'
    b"aaaaaaaaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90f"
    b'c/geography_year.parquet>\\",\\n  \\"source_rows\\": 5,\\n  \\"records_sha256\\": \\"f6e3e36a'
    b'bbde56f19b8d1ade21968063004d3adc1d9ade37423bb3f557407d53\\",\\n  \\"records\\": [\\n    {\\n '
    b'     \\"record_id\\": \\"05a1985e0982fffea7019326340bbdbb4c1c5d8c1ee70aa11e8b3739de39dd4f\\",'
    b'\\n      \\"model_version\\": 1,\\n      \\"geography\\": \\"Local Authority District\\",\\n '
    b'     \\"pay_year\\": 2022,\\n      \\"areas_total\\": 2,\\n      \\"areas_with_pay\\": 2,\\n '
    b'     \\"areas_without_pay\\": 0,\\n      \\"min_area_weekly_pay_gbp\\": 100.0,\\n      \\"med'
    b'ian_area_weekly_pay_gbp\\": 150.0,\\n      \\"max_area_weekly_pay_gbp\\": 200.0,\\n      \\"s'
    b'ource_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n  '
    b'    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n    },\\n    {\\n'
    b'      \\"record_id\\": \\"0fac81e26b30e230f6c0ab0ea63c9827219162085fc82e740c36f2733efd3477\\"'
    b',\\n      \\"model_version\\": 1,\\n      \\"geography\\": \\"Local Authority District\\",\\n'
    b'      \\"pay_year\\": 2023,\\n      \\"areas_total\\": 1,\\n      \\"areas_with_pay\\": 1,\\n'
    b'      \\"areas_without_pay\\": 0,\\n      \\"min_area_weekly_pay_gbp\\": 110.0,\\n      \\"me'
    b'dian_area_weekly_pay_gbp\\": 110.0,\\n      \\"max_area_weekly_pay_gbp\\": 110.0,\\n      \\"'
    b'source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n '
    b'     \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n    },\\n    {\\'
    b'n      \\"record_id\\": \\"34590cbcf1e4c205b807d455b1fc91f72a50f115e7b1ffbdc2906ab350c650ff\\'
    b'",\\n      \\"model_version\\": 1,\\n      \\"geography\\": \\"Local Authority District\\",\\'
    b'n      \\"pay_year\\": 2024,\\n      \\"areas_total\\": 2,\\n      \\"areas_with_pay\\": 1,\\'
    b'n      \\"areas_without_pay\\": 1,\\n      \\"min_area_weekly_pay_gbp\\": 220.0,\\n      \\"m'
    b'edian_area_weekly_pay_gbp\\": 220.0,\\n      \\"max_area_weekly_pay_gbp\\": 220.0,\\n      \\'
    b'"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n'
    b'      \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n    },\\n    {'
    b'\\n      \\"record_id\\": \\"0c51c1a47c6ef3428b19acd2daec7ce6b96c534caab0f0cfda8bc93a900f2051'
    b'\\",\\n      \\"model_version\\": 1,\\n      \\"geography\\": \\"Local Authority District\\",'
    b'\\n      \\"pay_year\\": 2025,\\n      \\"areas_total\\": 1,\\n      \\"areas_with_pay\\": 1,'
    b'\\n      \\"areas_without_pay\\": 0,\\n      \\"min_area_weekly_pay_gbp\\": 130.0,\\n      \\'
    b'"median_area_weekly_pay_gbp\\": 130.0,\\n      \\"max_area_weekly_pay_gbp\\": 130.0,\\n      '
    b'\\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",'
    b'\\n      \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n    },\\n   '
    b' {\\n      \\"record_id\\": \\"e22f4cf53b839f36a7c3efe150810a5a2f06c1606e9b8e4d5afb0a37136a5d'
    b'24\\",\\n      \\"model_version\\": 1,\\n      \\"geography\\": \\"Region\\",\\n      \\"pay_'
    b'year\\": 2023,\\n      \\"areas_total\\": 1,\\n      \\"areas_with_pay\\": 1,\\n      \\"area'
    b's_without_pay\\": 0,\\n      \\"min_area_weekly_pay_gbp\\": 500.0,\\n      \\"median_area_wee'
    b'kly_pay_gbp\\": 500.0,\\n      \\"max_area_weekly_pay_gbp\\": 500.0,\\n      \\"source_sha256'
    b'\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n      \\"regis'
    b'try_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n    }\\n  ]\\n}\\n",\n    "st'
    b'derr": ""\n   },\n   "local_authority_yoy_document": {\n    "status": 0,\n    "stdout": "{\\n'
    b'  \\"schema_version\\": 1,\\n  \\"dataset_id\\": \\"ons-gross-median-weekly-pay\\",\\n  \\"ta'
    b'ble\\": \\"local_authority_yoy\\",\\n  \\"shape\\": \\"document\\",\\n  \\"vintage\\": {\\n  '
    b'  \\"model_version\\": 1,\\n    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e10'
    b'7a957df90fc\\"\\n  },\\n  \\"source_artifact_sha256\\": \\"<sha256 of publication/curated/gol'
    b"d/ons-gross-median-weekly-pay/v1/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d"
    b'9ad570552095c2e9dccd1b29bf00009e107a957df90fc/local_authority_yoy.parquet>\\",\\n  \\"source_'
    b'rows\\": 6,\\n  \\"records_sha256\\": \\"8ce21f7a68eb9dcede86fb2e38b28869fd4d9c0e8293c37fd656'
    b'98b0ddbfb9c9\\",\\n  \\"records\\": [\\n    {\\n      \\"_id\\": \\"1759a17e3ec1fda6fa2bc0496'
    b'e2142e58ee101e372027a04af07ff1dbae4b57f\\",\\n      \\"schema_version\\": 1,\\n      \\"datas'
    b'et_id\\": \\"ons-gross-median-weekly-pay\\",\\n      \\"table\\": \\"local_authority_yoy\\",'
    b'\\n      \\"vintage\\": {\\n        \\"model_version\\": 1,\\n        \\"registry_commit\\": '
    b'\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n        \\"source_sha256\\": \\"2cf9f4fb825'
    b'bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n      },\\n      \\"data\\": {\\n '
    b'       \\"area_code\\": \\"A001\\",\\n        \\"area_name\\": \\"Area A\\",\\n        \\"ref'
    b'erence_date\\": \\"2022-04-01\\",\\n        \\"pay_year\\": 2022,\\n        \\"weekly_pay_gbp'
    b'\\": 100.0,\\n        \\"status_code\\": null,\\n        \\"previous_year\\": null,\\n       '
    b' \\"previous_weekly_pay_gbp\\": null,\\n        \\"yoy_nominal_pct\\": null,\\n        \\"sou'
    b'rce_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n    '
    b'    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n      }\\n    },'
    b'\\n    {\\n      \\"_id\\": \\"c4a13a5743a122b5a94d94ed79687db651fee41a8e46d5207b97cffef5a987'
    b'6e\\",\\n      \\"schema_version\\": 1,\\n      \\"dataset_id\\": \\"ons-gross-median-weekly-'
    b'pay\\",\\n      \\"table\\": \\"local_authority_yoy\\",\\n      \\"vintage\\": {\\n        \\'
    b'"model_version\\": 1,\\n        \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaa\\",\\n        \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf0000'
    b'9e107a957df90fc\\"\\n      },\\n      \\"data\\": {\\n        \\"area_code\\": \\"A001\\",\\n'
    b'        \\"area_name\\": \\"Area A\\",\\n        \\"reference_date\\": \\"2023-04-01\\",\\n  '
    b'      \\"pay_year\\": 2023,\\n        \\"weekly_pay_gbp\\": 110.0,\\n        \\"status_code\\'
    b'": null,\\n        \\"previous_year\\": 2022,\\n        \\"previous_weekly_pay_gbp\\": 100.0,'
    b'\\n        \\"yoy_nominal_pct\\": 10.000000000000009,\\n        \\"source_sha256\\": \\"2cf9f'
    b'4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n        \\"registry_commit'
    b'\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n      }\\n    },\\n    {\\n      \\"_id'
    b'\\": \\"b9b6b7abacbab5d0507c496c11ff9dc4c347f7e9cb49e68d50ba06a6a88882c0\\",\\n      \\"schem'
    b'a_version\\": 1,\\n      \\"dataset_id\\": \\"ons-gross-median-weekly-pay\\",\\n      \\"tabl'
    b'e\\": \\"local_authority_yoy\\",\\n      \\"vintage\\": {\\n        \\"model_version\\": 1,\\'
    b'n        \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n        \\"'
    b'source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  '
    b'    },\\n      \\"data\\": {\\n        \\"area_code\\": \\"A001\\",\\n        \\"area_name\\"'
    b': \\"Area A\\",\\n        \\"reference_date\\": \\"2024-04-01\\",\\n        \\"pay_year\\": 2'
    b'024,\\n        \\"weekly_pay_gbp\\": null,\\n        \\"status_code\\": \\"x\\",\\n        \\'
    b'"previous_year\\": 2023,\\n        \\"previous_weekly_pay_gbp\\": 110.0,\\n        \\"yoy_nom'
    b'inal_pct\\": null,\\n        \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1'
    b'b29bf00009e107a957df90fc\\",\\n        \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaa\\"\\n      }\\n    },\\n    {\\n      \\"_id\\": \\"13f86b1ddeb6347cd59b11ad88ea'
    b'3991050652bd62c823e5b3794f5d65372667\\",\\n      \\"schema_version\\": 1,\\n      \\"dataset_'
    b'id\\": \\"ons-gross-median-weekly-pay\\",\\n      \\"table\\": \\"local_authority_yoy\\",\\n '
    b'     \\"vintage\\": {\\n        \\"model_version\\": 1,\\n        \\"registry_commit\\": \\"a'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n        \\"source_sha256\\": \\"2cf9f4fb825bc24'
    b'a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n      },\\n      \\"data\\": {\\n     '
    b'   \\"area_code\\": \\"A001\\",\\n        \\"area_name\\": \\"Area A\\",\\n        \\"referen'
    b'ce_date\\": \\"2025-04-01\\",\\n        \\"pay_year\\": 2025,\\n        \\"weekly_pay_gbp\\":'
    b' 130.0,\\n        \\"status_code\\": null,\\n        \\"previous_year\\": 2024,\\n        \\"'
    b'previous_weekly_pay_gbp\\": null,\\n        \\"yoy_nominal_pct\\": null,\\n        \\"source_'
    b'sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n        '
    b'\\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n      }\\n    },\\n  '
    b'  {\\n      \\"_id\\": \\"8200709d45889860c52fa9c92e20f75af75f858a84daf4094b5b65e1b50a2d58\\"'
    b',\\n      \\"schema_version\\": 1,\\n      \\"dataset_id\\": \\"ons-gross-median-weekly-pay\\'
    b'",\\n      \\"table\\": \\"local_authority_yoy\\",\\n      \\"vintage\\": {\\n        \\"mode'
    b'l_version\\": 1,\\n        \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'\\",\\n        \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107'
    b'a957df90fc\\"\\n      },\\n      \\"data\\": {\\n        \\"area_code\\": \\"B001\\",\\n     '
    b'   \\"area_name\\": \\"Area B\\",\\n        \\"reference_date\\": \\"2022-04-01\\",\\n       '
    b' \\"pay_year\\": 2022,\\n        \\"weekly_pay_gbp\\": 200.0,\\n        \\"status_code\\": nu'
    b'll,\\n        \\"previous_year\\": null,\\n        \\"previous_weekly_pay_gbp\\": null,\\n   '
    b'     \\"yoy_nominal_pct\\": null,\\n        \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570'
    b'552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n        \\"registry_commit\\": \\"aaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n      }\\n    },\\n    {\\n      \\"_id\\": \\"ad1087525db91'
    b'ec0d2856c6d29b8feb6c3ee61c234398ae83471a82a684de32d\\",\\n      \\"schema_version\\": 1,\\n  '
    b'    \\"dataset_id\\": \\"ons-gross-median-weekly-pay\\",\\n      \\"table\\": \\"local_author'
    b'ity_yoy\\",\\n      \\"vintage\\": {\\n        \\"model_version\\": 1,\\n        \\"registry_'
    b'commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n        \\"source_sha256\\": \\"'
    b'2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n      },\\n      \\"dat'
    b'a\\": {\\n        \\"area_code\\": \\"B001\\",\\n        \\"area_name\\": \\"Area B\\",\\n   '
    b'     \\"reference_date\\": \\"2024-04-01\\",\\n        \\"pay_year\\": 2024,\\n        \\"wee'
    b'kly_pay_gbp\\": 220.0,\\n        \\"status_code\\": null,\\n        \\"previous_year\\": 2022'
    b',\\n        \\"previous_weekly_pay_gbp\\": 200.0,\\n        \\"yoy_nominal_pct\\": null,\\n  '
    b'      \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90f'
    b'c\\",\\n        \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"\\n     '
    b' }\\n    }\\n  ]\\n}\\n",\n    "stderr": ""\n   },\n   "max_rows_below_rows": {\n    "status"'
    b': 2,\n    "stdout": "",\n    "stderr": "data-platform-lab ons-pay-publish-plan: error: curate'
    b'd Gold table exceeds the explicit max_rows budget"\n   },\n   "max_rows_0": {\n    "status": '
    b'2,\n    "stdout": "",\n    "stderr": "data-platform-lab ons-pay-publish-plan: error: max_rows'
    b' must be an integer from 1 to 100000"\n   },\n   "uncurated_vintage": {\n    "status": 2,\n  '
    b'  "stdout": "",\n    "stderr": "data-platform-lab ons-pay-publish-plan: error: the requested '
    b'pinned ONS pay vintage was not curated"\n   },\n   "bad_sha256": {\n    "status": 2,\n    "st'
    b'dout": "",\n    "stderr": "data-platform-lab ons-pay-publish-plan: error: publishing requires'
    b' exact v1 registry/source pins"\n   }\n  },\n  "history": {\n   "all": {\n    "status": 0,\n '
    b'   "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\": \\"history\\",\\n  \\"recor'
    b'ds\\": [\\n    {\\n      \\"record_sha256\\": \\"8bd680b88143da4c879e3035048e40d237744f12ef5e'
    b'4c232505c90d21231445\\",\\n      \\"manifest\\": {\\n        \\"acceptance\\": null,\\n      '
    b'  \\"counts\\": {\\n          \\"applied\\": null,\\n          \\"observed\\": null,\\n      '
    b'    \\"source\\": 6\\n        },\\n        \\"created_at\\": \\"2026-12-06T12:01:00+00:00\\",'
    b'\\n        \\"duration_seconds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-06T12:01:00+00:'
    b'00\\",\\n        \\"failure_code\\": \\"database_error\\",\\n        \\"fingerprints\\": {\\n'
    b'          \\"expected_sink_sha256\\": \\"432f8a32506f5651c4973407b6fb3a368973e227246b5ad558f7'
    b'f95ad52d6662\\",\\n          \\"observed_sink_sha256\\": null,\\n          \\"source_artifact'
    b'_sha256\\": \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay/v1/aaaaaaaaaaa'
    b"aaaaaaaaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90f"
    b'c/local_authority_yoy.parquet>\\",\\n          \\"source_plan_sha256\\": \\"8a7496f0e860a96b0'
    b'da96c88cbb773bbed7ea9765ad227340d3e0bd8202e20f4\\"\\n        },\\n        \\"outcome\\": \\"f'
    b'ailed\\",\\n        \\"output\\": \\"postgresql:ons_pay_local_authority_yoy\\",\\n        \\"'
    b'pipeline_name\\": \\"ons_pay_publication\\",\\n        \\"receipt\\": null,\\n        \\"reco'
    b'nciliation\\": null,\\n        \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000000-0000-0'
    b'000-0000-000000000001\\",\\n        \\"schema_version\\": 1,\\n        \\"sink\\": \\"postgre'
    b'sql\\",\\n        \\"source\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e'
    b'107a957df90fc\\",\\n        \\"started_at\\": \\"2026-12-06T12:00:30+00:00\\",\\n        \\"s'
    b'tatus\\": \\"failed\\",\\n        \\"table\\": \\"local_authority_yoy\\",\\n        \\"vintag'
    b'e\\": {\\n          \\"model_version\\": 1,\\n          \\"registry_commit\\": \\"aaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n          \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad5'
    b'70552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n        }\\n      }\\n    },\\n    {\\n      '
    b'\\"record_sha256\\": \\"59d519ae6ee629c49f22d1719cd3afd332de44e9af652941b66493b46563e0e2\\",'
    b'\\n      \\"manifest\\": {\\n        \\"acceptance\\": null,\\n        \\"counts\\": {\\n    '
    b'      \\"applied\\": null,\\n          \\"observed\\": null,\\n          \\"source\\": 6\\n  '
    b'      },\\n        \\"created_at\\": \\"2026-12-06T12:02:00+00:00\\",\\n        \\"duration_s'
    b'econds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-06T12:02:00+00:00\\",\\n        \\"fail'
    b'ure_code\\": \\"database_error\\",\\n        \\"fingerprints\\": {\\n          \\"expected_si'
    b'nk_sha256\\": \\"432f8a32506f5651c4973407b6fb3a368973e227246b5ad558f7f95ad52d6662\\",\\n     '
    b'     \\"observed_sink_sha256\\": null,\\n          \\"source_artifact_sha256\\": \\"<sha256 o'
    b"f publication/curated/gold/ons-gross-median-weekly-pay/v1/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    b"aaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc/local_authority_yoy.pa"
    b'rquet>\\",\\n          \\"source_plan_sha256\\": \\"8a7496f0e860a96b0da96c88cbb773bbed7ea9765'
    b'ad227340d3e0bd8202e20f4\\"\\n        },\\n        \\"outcome\\": \\"failed\\",\\n        \\"o'
    b'utput\\": \\"postgresql:ons_pay_local_authority_yoy\\",\\n        \\"pipeline_name\\": \\"ons'
    b'_pay_publication\\",\\n        \\"receipt\\": null,\\n        \\"reconciliation\\": null,\\n '
    b'       \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000000-0000-0000-0000-000000000002\\"'
    b',\\n        \\"schema_version\\": 2,\\n        \\"sink\\": \\"postgresql\\",\\n        \\"sou'
    b'rce\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n    '
    b'    \\"started_at\\": \\"2026-12-06T12:01:30+00:00\\",\\n        \\"status\\": \\"failed\\",'
    b'\\n        \\"table\\": \\"local_authority_yoy\\",\\n        \\"target_id\\": \\"example-targ'
    b'et\\",\\n        \\"vintage\\": {\\n          \\"model_version\\": 1,\\n          \\"registry'
    b'_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n          \\"source_sha256\\": '
    b'\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n        }\\n      }'
    b'\\n    },\\n    {\\n      \\"record_sha256\\": \\"2a9aa419689ca4313e0c91d355568efe2023f85c01e'
    b'503e3908c5dfe48bc303b\\",\\n      \\"manifest\\": {\\n        \\"acceptance\\": null,\\n     '
    b'   \\"counts\\": {\\n          \\"applied\\": null,\\n          \\"observed\\": null,\\n     '
    b'     \\"source\\": 5\\n        },\\n        \\"created_at\\": \\"2026-12-06T12:03:00+00:00\\"'
    b',\\n        \\"duration_seconds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-06T12:03:00+00'
    b':00\\",\\n        \\"failure_code\\": \\"database_error\\",\\n        \\"fingerprints\\": {\\'
    b'n          \\"expected_sink_sha256\\": \\"c89c15a13804b65693a1100b7a91bf60f792c51038ca40b54c9'
    b'08d8b3e0c134f\\",\\n          \\"observed_sink_sha256\\": null,\\n          \\"source_artifac'
    b't_sha256\\": \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay/v1/aaaaaaaaaa'
    b"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90"
    b'fc/geography_year.parquet>\\",\\n          \\"source_plan_sha256\\": \\"feab91630d5fdb6d0a656'
    b'8728f790953fa789e1e88da54b50fe73622546ef01d\\"\\n        },\\n        \\"outcome\\": \\"faile'
    b'd\\",\\n        \\"output\\": \\"mongodb:ons_pay_geography_year\\",\\n        \\"pipeline_nam'
    b'e\\": \\"ons_pay_publication\\",\\n        \\"receipt\\": null,\\n        \\"reconciliation\\'
    b'": null,\\n        \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000000-0000-0000-0000-000'
    b'000000003\\",\\n        \\"schema_version\\": 2,\\n        \\"sink\\": \\"mongodb\\",\\n     '
    b'   \\"source\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\'
    b'",\\n        \\"started_at\\": \\"2026-12-06T12:02:30+00:00\\",\\n        \\"status\\": \\"fa'
    b'iled\\",\\n        \\"table\\": \\"geography_year\\",\\n        \\"target_id\\": \\"example-t'
    b'arget\\",\\n        \\"vintage\\": {\\n          \\"model_version\\": 1,\\n          \\"regis'
    b'try_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n          \\"source_sha256\\'
    b'": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n        }\\n     '
    b' }\\n    }\\n  ]\\n}\\n",\n    "stderr": ""\n   },\n   "last_1": {\n    "status": 0,\n    "st'
    b'dout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\": \\"history\\",\\n  \\"records\\":'
    b' [\\n    {\\n      \\"record_sha256\\": \\"2a9aa419689ca4313e0c91d355568efe2023f85c01e503e390'
    b'8c5dfe48bc303b\\",\\n      \\"manifest\\": {\\n        \\"acceptance\\": null,\\n        \\"c'
    b'ounts\\": {\\n          \\"applied\\": null,\\n          \\"observed\\": null,\\n          \\'
    b'"source\\": 5\\n        },\\n        \\"created_at\\": \\"2026-12-06T12:03:00+00:00\\",\\n   '
    b'     \\"duration_seconds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-06T12:03:00+00:00\\",'
    b'\\n        \\"failure_code\\": \\"database_error\\",\\n        \\"fingerprints\\": {\\n      '
    b'    \\"expected_sink_sha256\\": \\"c89c15a13804b65693a1100b7a91bf60f792c51038ca40b54c908d8b3e'
    b'0c134f\\",\\n          \\"observed_sink_sha256\\": null,\\n          \\"source_artifact_sha25'
    b'6\\": \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay/v1/aaaaaaaaaaaaaaaaa'
    b"aaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc/geog"
    b'raphy_year.parquet>\\",\\n          \\"source_plan_sha256\\": \\"feab91630d5fdb6d0a6568728f79'
    b'0953fa789e1e88da54b50fe73622546ef01d\\"\\n        },\\n        \\"outcome\\": \\"failed\\",\\'
    b'n        \\"output\\": \\"mongodb:ons_pay_geography_year\\",\\n        \\"pipeline_name\\": '
    b'\\"ons_pay_publication\\",\\n        \\"receipt\\": null,\\n        \\"reconciliation\\": nul'
    b'l,\\n        \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000000-0000-0000-0000-000000000'
    b'003\\",\\n        \\"schema_version\\": 2,\\n        \\"sink\\": \\"mongodb\\",\\n        \\"'
    b'source\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",\\n '
    b'       \\"started_at\\": \\"2026-12-06T12:02:30+00:00\\",\\n        \\"status\\": \\"failed\\'
    b'",\\n        \\"table\\": \\"geography_year\\",\\n        \\"target_id\\": \\"example-target'
    b'\\",\\n        \\"vintage\\": {\\n          \\"model_version\\": 1,\\n          \\"registry_c'
    b'ommit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n          \\"source_sha256\\": \\'
    b'"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n        }\\n      }\\n'
    b'    }\\n  ]\\n}\\n",\n    "stderr": ""\n   },\n   "target": {\n    "status": 0,\n    "stdout"'
    b': "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\": \\"history\\",\\n  \\"records\\": [\\n'
    b'    {\\n      \\"record_sha256\\": \\"59d519ae6ee629c49f22d1719cd3afd332de44e9af652941b66493b'
    b'46563e0e2\\",\\n      \\"manifest\\": {\\n        \\"acceptance\\": null,\\n        \\"counts'
    b'\\": {\\n          \\"applied\\": null,\\n          \\"observed\\": null,\\n          \\"sour'
    b'ce\\": 6\\n        },\\n        \\"created_at\\": \\"2026-12-06T12:02:00+00:00\\",\\n        '
    b'\\"duration_seconds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-06T12:02:00+00:00\\",\\n  '
    b'      \\"failure_code\\": \\"database_error\\",\\n        \\"fingerprints\\": {\\n          '
    b'\\"expected_sink_sha256\\": \\"432f8a32506f5651c4973407b6fb3a368973e227246b5ad558f7f95ad52d66'
    b'62\\",\\n          \\"observed_sink_sha256\\": null,\\n          \\"source_artifact_sha256\\"'
    b': \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay/v1/aaaaaaaaaaaaaaaaaaaaa'
    b"aaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc/local_au"
    b'thority_yoy.parquet>\\",\\n          \\"source_plan_sha256\\": \\"8a7496f0e860a96b0da96c88cbb'
    b'773bbed7ea9765ad227340d3e0bd8202e20f4\\"\\n        },\\n        \\"outcome\\": \\"failed\\",'
    b'\\n        \\"output\\": \\"postgresql:ons_pay_local_authority_yoy\\",\\n        \\"pipeline_'
    b'name\\": \\"ons_pay_publication\\",\\n        \\"receipt\\": null,\\n        \\"reconciliatio'
    b'n\\": null,\\n        \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000000-0000-0000-0000-'
    b'000000000002\\",\\n        \\"schema_version\\": 2,\\n        \\"sink\\": \\"postgresql\\",\\'
    b'n        \\"source\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df'
    b'90fc\\",\\n        \\"started_at\\": \\"2026-12-06T12:01:30+00:00\\",\\n        \\"status\\":'
    b' \\"failed\\",\\n        \\"table\\": \\"local_authority_yoy\\",\\n        \\"target_id\\": '
    b'\\"example-target\\",\\n        \\"vintage\\": {\\n          \\"model_version\\": 1,\\n      '
    b'    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n          \\"sou'
    b'rce_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n     '
    b'   }\\n      }\\n    },\\n    {\\n      \\"record_sha256\\": \\"2a9aa419689ca4313e0c91d355568'
    b'efe2023f85c01e503e3908c5dfe48bc303b\\",\\n      \\"manifest\\": {\\n        \\"acceptance\\":'
    b' null,\\n        \\"counts\\": {\\n          \\"applied\\": null,\\n          \\"observed\\":'
    b' null,\\n          \\"source\\": 5\\n        },\\n        \\"created_at\\": \\"2026-12-06T12:'
    b'03:00+00:00\\",\\n        \\"duration_seconds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-'
    b'06T12:03:00+00:00\\",\\n        \\"failure_code\\": \\"database_error\\",\\n        \\"finger'
    b'prints\\": {\\n          \\"expected_sink_sha256\\": \\"c89c15a13804b65693a1100b7a91bf60f792c'
    b'51038ca40b54c908d8b3e0c134f\\",\\n          \\"observed_sink_sha256\\": null,\\n          \\"'
    b'source_artifact_sha256\\": \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay'
    b"/v1/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf000"
    b'09e107a957df90fc/geography_year.parquet>\\",\\n          \\"source_plan_sha256\\": \\"feab916'
    b'30d5fdb6d0a6568728f790953fa789e1e88da54b50fe73622546ef01d\\"\\n        },\\n        \\"outcom'
    b'e\\": \\"failed\\",\\n        \\"output\\": \\"mongodb:ons_pay_geography_year\\",\\n        '
    b'\\"pipeline_name\\": \\"ons_pay_publication\\",\\n        \\"receipt\\": null,\\n        \\"r'
    b'econciliation\\": null,\\n        \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000000-000'
    b'0-0000-0000-000000000003\\",\\n        \\"schema_version\\": 2,\\n        \\"sink\\": \\"mong'
    b'odb\\",\\n        \\"source\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e'
    b'107a957df90fc\\",\\n        \\"started_at\\": \\"2026-12-06T12:02:30+00:00\\",\\n        \\"s'
    b'tatus\\": \\"failed\\",\\n        \\"table\\": \\"geography_year\\",\\n        \\"target_id\\'
    b'": \\"example-target\\",\\n        \\"vintage\\": {\\n          \\"model_version\\": 1,\\n   '
    b'       \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n          \\"'
    b'source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  '
    b'      }\\n      }\\n    }\\n  ]\\n}\\n",\n    "stderr": ""\n   },\n   "attempt": {\n    "stat'
    b'us": 0,\n    "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\": \\"history\\",\\n'
    b'  \\"records\\": [\\n    {\\n      \\"record_sha256\\": \\"59d519ae6ee629c49f22d1719cd3afd332'
    b'de44e9af652941b66493b46563e0e2\\",\\n      \\"manifest\\": {\\n        \\"acceptance\\": null'
    b',\\n        \\"counts\\": {\\n          \\"applied\\": null,\\n          \\"observed\\": null'
    b',\\n          \\"source\\": 6\\n        },\\n        \\"created_at\\": \\"2026-12-06T12:02:00'
    b'+00:00\\",\\n        \\"duration_seconds\\": 30.0,\\n        \\"ended_at\\": \\"2026-12-06T12'
    b':02:00+00:00\\",\\n        \\"failure_code\\": \\"database_error\\",\\n        \\"fingerprint'
    b's\\": {\\n          \\"expected_sink_sha256\\": \\"432f8a32506f5651c4973407b6fb3a368973e22724'
    b'6b5ad558f7f95ad52d6662\\",\\n          \\"observed_sink_sha256\\": null,\\n          \\"sourc'
    b'e_artifact_sha256\\": \\"<sha256 of publication/curated/gold/ons-gross-median-weekly-pay/v1/a'
    b"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e10"
    b'7a957df90fc/local_authority_yoy.parquet>\\",\\n          \\"source_plan_sha256\\": \\"8a7496f'
    b'0e860a96b0da96c88cbb773bbed7ea9765ad227340d3e0bd8202e20f4\\"\\n        },\\n        \\"outcom'
    b'e\\": \\"failed\\",\\n        \\"output\\": \\"postgresql:ons_pay_local_authority_yoy\\",\\n '
    b'       \\"pipeline_name\\": \\"ons_pay_publication\\",\\n        \\"receipt\\": null,\\n     '
    b'   \\"reconciliation\\": null,\\n        \\"row_count\\": 0,\\n        \\"run_id\\": \\"00000'
    b'000-0000-0000-0000-000000000002\\",\\n        \\"schema_version\\": 2,\\n        \\"sink\\": '
    b'\\"postgresql\\",\\n        \\"source\\": \\"sha256:2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b'
    b'29bf00009e107a957df90fc\\",\\n        \\"started_at\\": \\"2026-12-06T12:01:30+00:00\\",\\n  '
    b'      \\"status\\": \\"failed\\",\\n        \\"table\\": \\"local_authority_yoy\\",\\n       '
    b' \\"target_id\\": \\"example-target\\",\\n        \\"vintage\\": {\\n          \\"model_versi'
    b'on\\": 1,\\n          \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",'
    b'\\n          \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a9'
    b'57df90fc\\"\\n        }\\n      }\\n    }\\n  ]\\n}\\n",\n    "stderr": ""\n   },\n   "unknow'
    b'n_attempt": {\n    "status": 0,\n    "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operati'
    b'on\\": \\"history\\",\\n  \\"records\\": []\\n}\\n",\n    "stderr": ""\n   },\n   "missing_ar'
    b'chive": {\n    "status": 0,\n    "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\'
    b'": \\"history\\",\\n  \\"records\\": []\\n}\\n",\n    "stderr": ""\n   },\n   "bad_attempt": '
    b'{\n    "status": 5,\n    "stdout": "{\\"error\\": {\\"code\\": \\"evidence_error\\", \\"messa'
    b'ge\\": \\"Cannot inspect valid publication evidence.\\"}}\\n",\n    "stderr": ""\n   },\n   "'
    b'last_0": {\n    "status": 5,\n    "stdout": "{\\"error\\": {\\"code\\": \\"evidence_error\\",'
    b' \\"message\\": \\"Cannot inspect valid publication evidence.\\"}}\\n",\n    "stderr": ""\n  '
    b' },\n   "last_text": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"invali'
    b'd_arguments\\", \\"message\\": \\"Invalid or missing arguments; use data-platform-lab ons-pay'
    b'-publication-history --help.\\"}}\\n",\n    "stderr": ""\n   },\n   "corrupt_archive": {\n   '
    b' "status": 5,\n    "stdout": "{\\"error\\": {\\"code\\": \\"evidence_error\\", \\"message\\":'
    b' \\"Cannot inspect valid publication evidence.\\"}}\\n",\n    "stderr": ""\n   }\n  },\n  "st'
    b'atus": {\n   "json": {\n    "status": 1,\n    "stdout": "{\\n  \\"schema_version\\": 1,\\n  '
    b'\\"operation\\": \\"publication_status\\",\\n  \\"checked_at_utc\\": \\"2026-12-07T12:00:52+0'
    b'0:00\\",\\n  \\"status\\": \\"alert\\",\\n  \\"reason\\": \\"latest_attempt_failed\\",\\n  \\'
    b'"sink\\": \\"postgresql\\",\\n  \\"table\\": \\"local_authority_yoy\\",\\n  \\"vintage\\": {'
    b'\\n    \\"model_version\\": 1,\\n    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf000'
    b'09e107a957df90fc\\"\\n  },\\n  \\"target_id\\": null,\\n  \\"max_age_hours\\": null,\\n  \\"c'
    b'ounts\\": {\\n    \\"accepted\\": 0,\\n    \\"rejected\\": 0,\\n    \\"failed\\": 1\\n  },\\n'
    b'  \\"latest_attempt_count\\": 1,\\n  \\"latest_attempt\\": {\\n    \\"attempt_id\\": \\"00000'
    b'000-0000-0000-0000-000000000001\\",\\n    \\"record_sha256\\": \\"8bd680b88143da4c879e3035048'
    b'e40d237744f12ef5e4c232505c90d21231445\\",\\n    \\"outcome\\": \\"failed\\",\\n    \\"ended_a'
    b't_utc\\": \\"2026-12-06T12:01:00+00:00\\",\\n    \\"age_hours\\": 23.997777777777777,\\n    '
    b'\\"failure_code\\": \\"database_error\\"\\n  }\\n}\\n",\n    "stderr": ""\n   },\n   "json_ta'
    b'rget": {\n    "status": 1,\n    "stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\"'
    b': \\"publication_status\\",\\n  \\"checked_at_utc\\": \\"2026-12-07T12:00:53+00:00\\",\\n  \\'
    b'"status\\": \\"alert\\",\\n  \\"reason\\": \\"latest_attempt_failed\\",\\n  \\"sink\\": \\"po'
    b'stgresql\\",\\n  \\"table\\": \\"local_authority_yoy\\",\\n  \\"vintage\\": {\\n    \\"model_'
    b'version\\": 1,\\n    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\'
    b'n    \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc'
    b'\\"\\n  },\\n  \\"target_id\\": \\"example-target\\",\\n  \\"max_age_hours\\": null,\\n  \\"c'
    b'ounts\\": {\\n    \\"accepted\\": 0,\\n    \\"rejected\\": 0,\\n    \\"failed\\": 1\\n  },\\n'
    b'  \\"latest_attempt_count\\": 1,\\n  \\"latest_attempt\\": {\\n    \\"attempt_id\\": \\"00000'
    b'000-0000-0000-0000-000000000002\\",\\n    \\"record_sha256\\": \\"59d519ae6ee629c49f22d1719cd'
    b'3afd332de44e9af652941b66493b46563e0e2\\",\\n    \\"outcome\\": \\"failed\\",\\n    \\"ended_a'
    b't_utc\\": \\"2026-12-06T12:02:00+00:00\\",\\n    \\"age_hours\\": 23.98138888888889,\\n    \\'
    b'"failure_code\\": \\"database_error\\"\\n  }\\n}\\n",\n    "stderr": ""\n   },\n   "prometheu'
    b's": {\n    "status": 1,\n    "stdout": "# HELP dpl_ons_pay_publication_healthy Latest archive'
    b"d outcome passes the configured checks (1=yes).\\n# TYPE dpl_ons_pay_publication_healthy gaug"
    b'e\\ndpl_ons_pay_publication_healthy{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf000'
    b'09e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\"} 0'
    b"\\n# HELP dpl_ons_pay_publication_checked_at_seconds UTC Unix time of the completed archive s"
    b"tatus check.\\n# TYPE dpl_ons_pay_publication_checked_at_seconds gauge\\ndpl_ons_pay_publicat"
    b'ion_checked_at_seconds{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df9'
    b'0fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\"} 1796644854.0\\'
    b"n# HELP dpl_ons_pay_publication_latest_attempts Number of selected attempts sharing the lates"
    b"t end time.\\n# TYPE dpl_ons_pay_publication_latest_attempts gauge\\ndpl_ons_pay_publication_"
    b'latest_attempts{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",'
    b'sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\"} 1\\n# HELP dpl_ons_pa'
    b"y_publication_latest_attempt_ended_at_seconds UTC Unix end time of the unique latest selected"
    b" attempt, when known.\\n# TYPE dpl_ons_pay_publication_latest_attempt_ended_at_seconds gauge"
    b'\\ndpl_ons_pay_publication_latest_attempt_ended_at_seconds{model_version=\\"1\\",registry_com'
    b'mit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570'
    b'552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy'
    b'\\",target_id=\\"\\"} 1796558460.0\\n# HELP dpl_ons_pay_publication_latest_attempt_age_second'
    b"s Seconds since the unique latest attempt ended; negative means future-dated.\\n# TYPE dpl_on"
    b"s_pay_publication_latest_attempt_age_seconds gauge\\ndpl_ons_pay_publication_latest_attempt_a"
    b'ge_seconds{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink'
    b'=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\"} 86394.0\\n# HELP dpl_ons_'
    b"pay_publication_max_age_seconds Configured maximum accepted attempt age in seconds, when set."
    b"\\n# TYPE dpl_ons_pay_publication_max_age_seconds gauge\\ndpl_ons_pay_publication_max_age_sec"
    b'onds{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",sou'
    b'rce_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"pos'
    b'tgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\"} 172800.0\\n# HELP dpl_ons_pay_pu'
    b"blication_status Current archive status (1=selected, 0=other state).\\n# TYPE dpl_ons_pay_pub"
    b'lication_status gauge\\ndpl_ons_pay_publication_status{model_version=\\"1\\",registry_commit='
    b'\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad5705520'
    b'95c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",'
    b'target_id=\\"\\",state=\\"ok\\"} 0\\ndpl_ons_pay_publication_status{model_version=\\"1\\",reg'
    b'istry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a'
    b'57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_auth'
    b'ority_yoy\\",target_id=\\"\\",state=\\"alert\\"} 1\\ndpl_ons_pay_publication_status{model_ver'
    b'sion=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"'
    b'2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",tab'
    b'le=\\"local_authority_yoy\\",target_id=\\"\\",state=\\"unavailable\\"} 0\\n# HELP dpl_ons_pay'
    b"_publication_reason Reason for the current archive status (1=selected).\\n# TYPE dpl_ons_pay_"
    b'publication_reason gauge\\ndpl_ons_pay_publication_reason{model_version=\\"1\\",registry_comm'
    b'it=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad5705'
    b'52095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy'
    b'\\",target_id=\\"\\",reason=\\"latest_attempt_failed\\"} 1\\n# HELP dpl_ons_pay_publication_a'
    b"ttempts Number of selected archived attempts by outcome.\\n# TYPE dpl_ons_pay_publication_att"
    b'empts gauge\\ndpl_ons_pay_publication_attempts{model_version=\\"1\\",registry_commit=\\"aaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dc'
    b'cd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_i'
    b'd=\\"\\",outcome=\\"accepted\\"} 0\\ndpl_ons_pay_publication_attempts{model_version=\\"1\\",r'
    b'egistry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc2'
    b'4a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_au'
    b'thority_yoy\\",target_id=\\"\\",outcome=\\"rejected\\"} 0\\ndpl_ons_pay_publication_attempts{'
    b'model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_s'
    b'ha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgres'
    b'ql\\",table=\\"local_authority_yoy\\",target_id=\\"\\",outcome=\\"failed\\"} 1\\n",\n    "std'
    b'err": ""\n   },\n   "textfile": {\n    "status": 1,\n    "stdout": "# HELP dpl_ons_pay_public'
    b"ation_healthy Latest archived outcome passes the configured checks (1=yes).\\n# TYPE dpl_ons_"
    b'pay_publication_healthy gauge\\ndpl_ons_pay_publication_healthy{model_version=\\"1\\",registr'
    b'y_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9'
    b'ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authorit'
    b'y_yoy\\",target_id=\\"\\"} 0\\n# HELP dpl_ons_pay_publication_checked_at_seconds UTC Unix tim'
    b"e of the completed archive status check.\\n# TYPE dpl_ons_pay_publication_checked_at_seconds "
    b'gauge\\ndpl_ons_pay_publication_checked_at_seconds{model_version=\\"1\\",registry_commit=\\"a'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2'
    b'e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",targ'
    b'et_id=\\"\\"} 1796644855.0\\n# HELP dpl_ons_pay_publication_latest_attempts Number of selecte'
    b"d attempts sharing the latest end time.\\n# TYPE dpl_ons_pay_publication_latest_attempts gaug"
    b'e\\ndpl_ons_pay_publication_latest_attempts{model_version=\\"1\\",registry_commit=\\"aaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1'
    b'b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id='
    b'\\"\\"} 1\\n# HELP dpl_ons_pay_publication_latest_attempt_ended_at_seconds UTC Unix end time '
    b"of the unique latest selected attempt, when known.\\n# TYPE dpl_ons_pay_publication_latest_at"
    b"tempt_ended_at_seconds gauge\\ndpl_ons_pay_publication_latest_attempt_ended_at_seconds{model_"
    b'version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256='
    b'\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",'
    b'table=\\"local_authority_yoy\\",target_id=\\"\\"} 1796558460.0\\n# HELP dpl_ons_pay_publicati'
    b"on_latest_attempt_age_seconds Seconds since the unique latest attempt ended; negative means f"
    b"uture-dated.\\n# TYPE dpl_ons_pay_publication_latest_attempt_age_seconds gauge\\ndpl_ons_pay_"
    b'publication_latest_attempt_age_seconds{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf'
    b'00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\"'
    b"} 86395.0\\n# HELP dpl_ons_pay_publication_status Current archive status (1=selected, 0=other"
    b" state).\\n# TYPE dpl_ons_pay_publication_status gauge\\ndpl_ons_pay_publication_status{model"
    b'_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256'
    b'=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\"'
    b',table=\\"local_authority_yoy\\",target_id=\\"\\",state=\\"ok\\"} 0\\ndpl_ons_pay_publication'
    b'_status{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",'
    b'source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"'
    b'postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\",state=\\"alert\\"} 1\\ndpl_ons'
    b'_pay_publication_status{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df'
    b'90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\",state=\\"unava'
    b'ilable\\"} 0\\n# HELP dpl_ons_pay_publication_reason Reason for the current archive status (1'
    b"=selected).\\n# TYPE dpl_ons_pay_publication_reason gauge\\ndpl_ons_pay_publication_reason{mo"
    b'del_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha'
    b'256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql'
    b'\\",table=\\"local_authority_yoy\\",target_id=\\"\\",reason=\\"latest_attempt_failed\\"} 1\\n'
    b"# HELP dpl_ons_pay_publication_attempts Number of selected archived attempts by outcome.\\n# "
    b"TYPE dpl_ons_pay_publication_attempts gauge\\ndpl_ons_pay_publication_attempts{model_version="
    b'\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f'
    b'4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\"postgresql\\",table=\\'
    b'"local_authority_yoy\\",target_id=\\"\\",outcome=\\"accepted\\"} 0\\ndpl_ons_pay_publication_'
    b'attempts{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\"'
    b',source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\",sink=\\'
    b'"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\",outcome=\\"rejected\\"} 0\\nd'
    b'pl_ons_pay_publication_attempts{model_version=\\"1\\",registry_commit=\\"aaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaa\\",source_sha256=\\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e1'
    b'07a957df90fc\\",sink=\\"postgresql\\",table=\\"local_authority_yoy\\",target_id=\\"\\",outcom'
    b'e=\\"failed\\"} 1\\n",\n    "stderr": ""\n   },\n   "no_attempts": {\n    "status": 1,\n    "'
    b'stdout": "{\\n  \\"schema_version\\": 1,\\n  \\"operation\\": \\"publication_status\\",\\n  '
    b'\\"checked_at_utc\\": \\"2026-12-07T12:00:56+00:00\\",\\n  \\"status\\": \\"unavailable\\",\\'
    b'n  \\"reason\\": \\"no_attempts\\",\\n  \\"sink\\": \\"postgresql\\",\\n  \\"table\\": \\"loc'
    b'al_authority_yoy\\",\\n  \\"vintage\\": {\\n    \\"model_version\\": 1,\\n    \\"registry_com'
    b'mit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4f'
    b'b825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  },\\n  \\"target_id\\": null'
    b',\\n  \\"max_age_hours\\": null,\\n  \\"counts\\": {\\n    \\"accepted\\": 0,\\n    \\"reject'
    b'ed\\": 0,\\n    \\"failed\\": 0\\n  },\\n  \\"latest_attempt_count\\": 0,\\n  \\"latest_attem'
    b'pt\\": null\\n}\\n",\n    "stderr": ""\n   },\n   "textfile_without_prometheus": {\n    "stat'
    b'us": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\'
    b'"--textfile requires --format prometheus.\\"}}\\n",\n    "stderr": ""\n   },\n   "textfile_na'
    b'me": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"textfile_error\\", \\"'
    b'message\\": \\"Cannot publish publication status metrics.\\"}}\\n",\n    "stderr": ""\n   },'
    b'\n   "bad_sha256": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"invalid_'
    b'arguments\\", \\"message\\": \\"Invalid publication selection.\\"}}\\n",\n    "stderr": ""\n '
    b'  },\n   "bad_target": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"inva'
    b'lid_arguments\\", \\"message\\": \\"Invalid publication selection.\\"}}\\n",\n    "stderr": "'
    b'"\n   },\n   "age_0": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": \\"inval'
    b'id_arguments\\", \\"message\\": \\"Maximum age must be positive finite hours.\\"}}\\n",\n    '
    b'"stderr": ""\n   },\n   "age_nan": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code'
    b'\\": \\"invalid_arguments\\", \\"message\\": \\"Maximum age must be positive finite hours.\\"'
    b'}}\\n",\n    "stderr": ""\n   },\n   "unknown_format": {\n    "status": 2,\n    "stdout": "{'
    b'\\"error\\": {\\"code\\": \\"invalid_arguments\\", \\"message\\": \\"Invalid or missing argum'
    b'ents; use data-platform-lab ons-pay-publication-status --help.\\"}}\\n",\n    "stderr": ""\n '
    b'  },\n   "abbreviated_flag": {\n    "status": 2,\n    "stdout": "{\\"error\\": {\\"code\\": '
    b'\\"invalid_arguments\\", \\"message\\": \\"Invalid or missing arguments; use data-platform-la'
    b'b ons-pay-publication-status --help.\\"}}\\n",\n    "stderr": ""\n   },\n   "corrupt_archive"'
    b': {\n    "status": 5,\n    "stdout": "{\\"error\\": {\\"code\\": \\"evidence_error\\", \\"mes'
    b'sage\\": \\"Cannot inspect valid publication evidence.\\"}}\\n",\n    "stderr": ""\n   }\n  }'
    b',\n  "textfiles": {\n   "publication.prom": "6f64311c2bf80629bc0d0961e4d74dbf540fadd60fdf5faf'
    b'8db6a8444caaa549"\n  }\n },\n "compare": {\n  "defaults": {\n   "status": 0,\n   "stdout": "{'
    b'\\n  \\"baseline\\": {\\n    \\"model_version\\": 1,\\n    \\"registry_commit\\": \\"aaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad5705'
    b'52095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  },\\n  \\"candidate\\": {\\n    \\"model_versio'
    b'n\\": 1,\\n    \\"registry_commit\\": \\"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\\",\\n    '
    b'\\"source_sha256\\": \\"777d3cb7e887fa9899bc35911beef894a91ef957018d91b4b5c54d5356862d34\\"\\'
    b'n  },\\n  \\"status\\": \\"pass\\",\\n  \\"counts\\": {\\n    \\"baseline_rows\\": 7,\\n    '
    b'\\"candidate_rows\\": 7,\\n    \\"added\\": 1,\\n    \\"removed\\": 1,\\n    \\"revised\\": 4'
    b',\\n    \\"unchanged\\": 2,\\n    \\"newly_missing_pay\\": 1,\\n    \\"newly_reported_pay\\":'
    b' 1,\\n    \\"numeric_pay_revisions\\": 1,\\n    \\"max_absolute_pay_revision_gbp\\": 5.0,\\n '
    b'   \\"baseline_missing_pay_percent\\": 14.285714285714286,\\n    \\"candidate_missing_pay_per'
    b'cent\\": 14.285714285714286,\\n    \\"missing_pay_increase_pp\\": 0.0\\n  },\\n  \\"changed_f'
    b'ields\\": {\\n    \\"area_name\\": 1,\\n    \\"geography\\": 0,\\n    \\"pay_year\\": 0,\\n  '
    b'  \\"weekly_pay_gbp\\": 3,\\n    \\"lci_95_gbp\\": 0,\\n    \\"uci_95_gbp\\": 0,\\n    \\"sta'
    b'tus_code\\": 2,\\n    \\"notes\\": 0\\n  },\\n  \\"policy_checks\\": [\\n    {\\n      \\"nam'
    b'e\\": \\"added_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 1,\\n    '
    b'  \\"maximum\\": null\\n    },\\n    {\\n      \\"name\\": \\"removed_rows\\",\\n      \\"sta'
    b'te\\": \\"skipped\\",\\n      \\"observed\\": 1,\\n      \\"maximum\\": null\\n    },\\n    {'
    b'\\n      \\"name\\": \\"revised_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"obser'
    b'ved\\": 4,\\n      \\"maximum\\": null\\n    },\\n    {\\n      \\"name\\": \\"newly_missing_'
    b'pay_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 1,\\n      \\"maximu'
    b'm\\": null\\n    },\\n    {\\n      \\"name\\": \\"missing_pay_increase_pp\\",\\n      \\"sta'
    b'te\\": \\"skipped\\",\\n      \\"observed\\": 0.0,\\n      \\"maximum\\": null\\n    },\\n   '
    b' {\\n      \\"name\\": \\"absolute_pay_revision_gbp\\",\\n      \\"state\\": \\"skipped\\",\\'
    b'n      \\"observed\\": 5.0,\\n      \\"maximum\\": null\\n    }\\n  ],\\n  \\"examples\\": {'
    b'\\n    \\"added\\": [\\n      {\\n        \\"area_code\\": \\"C001\\",\\n        \\"reference'
    b'_date\\": \\"2025-04-01\\",\\n        \\"change_type\\": \\"added\\",\\n        \\"changed_fi'
    b'elds\\": [],\\n        \\"baseline\\": null,\\n        \\"candidate\\": {\\n          \\"area'
    b'_name\\": \\"Area C\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n      '
    b'    \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 330.0,\\n          \\"lci_95_gbp'
    b'\\": null,\\n          \\"uci_95_gbp\\": null,\\n          \\"status_code\\": null,\\n       '
    b'   \\"notes\\": null\\n        }\\n      }\\n    ],\\n    \\"removed\\": [\\n      {\\n      '
    b'  \\"area_code\\": \\"B001\\",\\n        \\"reference_date\\": \\"2024-04-01\\",\\n        \\'
    b'"change_type\\": \\"removed\\",\\n        \\"changed_fields\\": [],\\n        \\"baseline\\":'
    b' {\\n          \\"area_name\\": \\"Area B\\",\\n          \\"geography\\": \\"Local Authority'
    b' District\\",\\n          \\"pay_year\\": 2024,\\n          \\"weekly_pay_gbp\\": 220.0,\\n  '
    b'        \\"lci_95_gbp\\": null,\\n          \\"uci_95_gbp\\": null,\\n          \\"status_cod'
    b'e\\": null,\\n          \\"notes\\": null\\n        },\\n        \\"candidate\\": null\\n    '
    b'  }\\n    ],\\n    \\"revised\\": [\\n      {\\n        \\"area_code\\": \\"A001\\",\\n      '
    b'  \\"reference_date\\": \\"2022-04-01\\",\\n        \\"change_type\\": \\"revised\\",\\n     '
    b'   \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\"\\n        ],\\n        \\"baselin'
    b'e\\": {\\n          \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local Auth'
    b'ority District\\",\\n          \\"pay_year\\": 2022,\\n          \\"weekly_pay_gbp\\": 100.0,'
    b'\\n          \\"lci_95_gbp\\": 90.0,\\n          \\"uci_95_gbp\\": 110.0,\\n          \\"stat'
    b'us_code\\": null,\\n          \\"notes\\": null\\n        },\\n        \\"candidate\\": {\\n '
    b'         \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local Authority Distr'
    b'ict\\",\\n          \\"pay_year\\": 2022,\\n          \\"weekly_pay_gbp\\": 105.0,\\n        '
    b'  \\"lci_95_gbp\\": 90.0,\\n          \\"uci_95_gbp\\": 110.0,\\n          \\"status_code\\":'
    b' null,\\n          \\"notes\\": null\\n        }\\n      },\\n      {\\n        \\"area_code'
    b'\\": \\"A001\\",\\n        \\"reference_date\\": \\"2024-04-01\\",\\n        \\"change_type\\'
    b'": \\"revised\\",\\n        \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\",\\n     '
    b'     \\"status_code\\"\\n        ],\\n        \\"baseline\\": {\\n          \\"area_name\\": '
    b'\\"Area A\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n          \\"pay'
    b'_year\\": 2024,\\n          \\"weekly_pay_gbp\\": null,\\n          \\"lci_95_gbp\\": null,\\'
    b'n          \\"uci_95_gbp\\": null,\\n          \\"status_code\\": \\"x\\",\\n          \\"not'
    b'es\\": null\\n        },\\n        \\"candidate\\": {\\n          \\"area_name\\": \\"Area A'
    b'\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n          \\"pay_year\\":'
    b' 2024,\\n          \\"weekly_pay_gbp\\": 140.0,\\n          \\"lci_95_gbp\\": null,\\n       '
    b'   \\"uci_95_gbp\\": null,\\n          \\"status_code\\": null,\\n          \\"notes\\": null'
    b'\\n        }\\n      },\\n      {\\n        \\"area_code\\": \\"A001\\",\\n        \\"referen'
    b'ce_date\\": \\"2025-04-01\\",\\n        \\"change_type\\": \\"revised\\",\\n        \\"change'
    b'd_fields\\": [\\n          \\"area_name\\"\\n        ],\\n        \\"baseline\\": {\\n       '
    b'   \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local Authority District\\"'
    b',\\n          \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 130.0,\\n          \\"l'
    b'ci_95_gbp\\": 120.0,\\n          \\"uci_95_gbp\\": 140.0,\\n          \\"status_code\\": null'
    b',\\n          \\"notes\\": null\\n        },\\n        \\"candidate\\": {\\n          \\"area'
    b'_name\\": \\"Area Alpha\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n  '
    b'        \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 130.0,\\n          \\"lci_95_'
    b'gbp\\": 120.0,\\n          \\"uci_95_gbp\\": 140.0,\\n          \\"status_code\\": null,\\n  '
    b'        \\"notes\\": null\\n        }\\n      },\\n      {\\n        \\"area_code\\": \\"B001'
    b'\\",\\n        \\"reference_date\\": \\"2022-04-01\\",\\n        \\"change_type\\": \\"revise'
    b'd\\",\\n        \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\",\\n          \\"stat'
    b'us_code\\"\\n        ],\\n        \\"baseline\\": {\\n          \\"area_name\\": \\"Area B\\"'
    b',\\n          \\"geography\\": \\"Local Authority District\\",\\n          \\"pay_year\\": 20'
    b'22,\\n          \\"weekly_pay_gbp\\": 200.0,\\n          \\"lci_95_gbp\\": null,\\n          '
    b'\\"uci_95_gbp\\": null,\\n          \\"status_code\\": null,\\n          \\"notes\\": null\\n'
    b'        },\\n        \\"candidate\\": {\\n          \\"area_name\\": \\"Area B\\",\\n        '
    b'  \\"geography\\": \\"Local Authority District\\",\\n          \\"pay_year\\": 2022,\\n      '
    b'    \\"weekly_pay_gbp\\": null,\\n          \\"lci_95_gbp\\": null,\\n          \\"uci_95_gbp'
    b'\\": null,\\n          \\"status_code\\": \\"x\\",\\n          \\"notes\\": null\\n        }'
    b'\\n      }\\n    ]\\n  }\\n}\\n",\n   "stderr": ""\n  },\n  "strict": {\n   "status": 1,\n   '
    b'"stdout": "{\\n  \\"baseline\\": {\\n    \\"model_version\\": 1,\\n    \\"registry_commit\\":'
    b' \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825bc2'
    b'4a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  },\\n  \\"candidate\\": {\\n    \\"'
    b'model_version\\": 1,\\n    \\"registry_commit\\": \\"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'
    b'\\",\\n    \\"source_sha256\\": \\"777d3cb7e887fa9899bc35911beef894a91ef957018d91b4b5c54d5356'
    b'862d34\\"\\n  },\\n  \\"status\\": \\"breach\\",\\n  \\"counts\\": {\\n    \\"baseline_rows\\'
    b'": 7,\\n    \\"candidate_rows\\": 7,\\n    \\"added\\": 1,\\n    \\"removed\\": 1,\\n    \\"r'
    b'evised\\": 4,\\n    \\"unchanged\\": 2,\\n    \\"newly_missing_pay\\": 1,\\n    \\"newly_repo'
    b'rted_pay\\": 1,\\n    \\"numeric_pay_revisions\\": 1,\\n    \\"max_absolute_pay_revision_gbp'
    b'\\": 5.0,\\n    \\"baseline_missing_pay_percent\\": 14.285714285714286,\\n    \\"candidate_mi'
    b'ssing_pay_percent\\": 14.285714285714286,\\n    \\"missing_pay_increase_pp\\": 0.0\\n  },\\n '
    b' \\"changed_fields\\": {\\n    \\"area_name\\": 1,\\n    \\"geography\\": 0,\\n    \\"pay_yea'
    b'r\\": 0,\\n    \\"weekly_pay_gbp\\": 3,\\n    \\"lci_95_gbp\\": 0,\\n    \\"uci_95_gbp\\": 0,'
    b'\\n    \\"status_code\\": 2,\\n    \\"notes\\": 0\\n  },\\n  \\"policy_checks\\": [\\n    {\\'
    b'n      \\"name\\": \\"added_rows\\",\\n      \\"state\\": \\"breach\\",\\n      \\"observed\\'
    b'": 1,\\n      \\"maximum\\": 0\\n    },\\n    {\\n      \\"name\\": \\"removed_rows\\",\\n   '
    b'   \\"state\\": \\"breach\\",\\n      \\"observed\\": 1,\\n      \\"maximum\\": 0\\n    },\\n'
    b'    {\\n      \\"name\\": \\"revised_rows\\",\\n      \\"state\\": \\"breach\\",\\n      \\"o'
    b'bserved\\": 4,\\n      \\"maximum\\": 0\\n    },\\n    {\\n      \\"name\\": \\"newly_missing'
    b'_pay_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 1,\\n      \\"maxim'
    b'um\\": null\\n    },\\n    {\\n      \\"name\\": \\"missing_pay_increase_pp\\",\\n      \\"st'
    b'ate\\": \\"skipped\\",\\n      \\"observed\\": 0.0,\\n      \\"maximum\\": null\\n    },\\n  '
    b'  {\\n      \\"name\\": \\"absolute_pay_revision_gbp\\",\\n      \\"state\\": \\"skipped\\",'
    b'\\n      \\"observed\\": 5.0,\\n      \\"maximum\\": null\\n    }\\n  ],\\n  \\"examples\\": '
    b'{\\n    \\"added\\": [\\n      {\\n        \\"area_code\\": \\"C001\\",\\n        \\"referenc'
    b'e_date\\": \\"2025-04-01\\",\\n        \\"change_type\\": \\"added\\",\\n        \\"changed_f'
    b'ields\\": [],\\n        \\"baseline\\": null,\\n        \\"candidate\\": {\\n          \\"are'
    b'a_name\\": \\"Area C\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n     '
    b'     \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 330.0,\\n          \\"lci_95_gbp'
    b'\\": null,\\n          \\"uci_95_gbp\\": null,\\n          \\"status_code\\": null,\\n       '
    b'   \\"notes\\": null\\n        }\\n      }\\n    ],\\n    \\"removed\\": [\\n      {\\n      '
    b'  \\"area_code\\": \\"B001\\",\\n        \\"reference_date\\": \\"2024-04-01\\",\\n        \\'
    b'"change_type\\": \\"removed\\",\\n        \\"changed_fields\\": [],\\n        \\"baseline\\":'
    b' {\\n          \\"area_name\\": \\"Area B\\",\\n          \\"geography\\": \\"Local Authority'
    b' District\\",\\n          \\"pay_year\\": 2024,\\n          \\"weekly_pay_gbp\\": 220.0,\\n  '
    b'        \\"lci_95_gbp\\": null,\\n          \\"uci_95_gbp\\": null,\\n          \\"status_cod'
    b'e\\": null,\\n          \\"notes\\": null\\n        },\\n        \\"candidate\\": null\\n    '
    b'  }\\n    ],\\n    \\"revised\\": [\\n      {\\n        \\"area_code\\": \\"A001\\",\\n      '
    b'  \\"reference_date\\": \\"2022-04-01\\",\\n        \\"change_type\\": \\"revised\\",\\n     '
    b'   \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\"\\n        ],\\n        \\"baselin'
    b'e\\": {\\n          \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local Auth'
    b'ority District\\",\\n          \\"pay_year\\": 2022,\\n          \\"weekly_pay_gbp\\": 100.0,'
    b'\\n          \\"lci_95_gbp\\": 90.0,\\n          \\"uci_95_gbp\\": 110.0,\\n          \\"stat'
    b'us_code\\": null,\\n          \\"notes\\": null\\n        },\\n        \\"candidate\\": {\\n '
    b'         \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local Authority Distr'
    b'ict\\",\\n          \\"pay_year\\": 2022,\\n          \\"weekly_pay_gbp\\": 105.0,\\n        '
    b'  \\"lci_95_gbp\\": 90.0,\\n          \\"uci_95_gbp\\": 110.0,\\n          \\"status_code\\":'
    b' null,\\n          \\"notes\\": null\\n        }\\n      },\\n      {\\n        \\"area_code'
    b'\\": \\"A001\\",\\n        \\"reference_date\\": \\"2024-04-01\\",\\n        \\"change_type\\'
    b'": \\"revised\\",\\n        \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\",\\n     '
    b'     \\"status_code\\"\\n        ],\\n        \\"baseline\\": {\\n          \\"area_name\\": '
    b'\\"Area A\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n          \\"pay'
    b'_year\\": 2024,\\n          \\"weekly_pay_gbp\\": null,\\n          \\"lci_95_gbp\\": null,\\'
    b'n          \\"uci_95_gbp\\": null,\\n          \\"status_code\\": \\"x\\",\\n          \\"not'
    b'es\\": null\\n        },\\n        \\"candidate\\": {\\n          \\"area_name\\": \\"Area A'
    b'\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n          \\"pay_year\\":'
    b' 2024,\\n          \\"weekly_pay_gbp\\": 140.0,\\n          \\"lci_95_gbp\\": null,\\n       '
    b'   \\"uci_95_gbp\\": null,\\n          \\"status_code\\": null,\\n          \\"notes\\": null'
    b'\\n        }\\n      },\\n      {\\n        \\"area_code\\": \\"A001\\",\\n        \\"referen'
    b'ce_date\\": \\"2025-04-01\\",\\n        \\"change_type\\": \\"revised\\",\\n        \\"change'
    b'd_fields\\": [\\n          \\"area_name\\"\\n        ],\\n        \\"baseline\\": {\\n       '
    b'   \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local Authority District\\"'
    b',\\n          \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 130.0,\\n          \\"l'
    b'ci_95_gbp\\": 120.0,\\n          \\"uci_95_gbp\\": 140.0,\\n          \\"status_code\\": null'
    b',\\n          \\"notes\\": null\\n        },\\n        \\"candidate\\": {\\n          \\"area'
    b'_name\\": \\"Area Alpha\\",\\n          \\"geography\\": \\"Local Authority District\\",\\n  '
    b'        \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 130.0,\\n          \\"lci_95_'
    b'gbp\\": 120.0,\\n          \\"uci_95_gbp\\": 140.0,\\n          \\"status_code\\": null,\\n  '
    b'        \\"notes\\": null\\n        }\\n      },\\n      {\\n        \\"area_code\\": \\"B001'
    b'\\",\\n        \\"reference_date\\": \\"2022-04-01\\",\\n        \\"change_type\\": \\"revise'
    b'd\\",\\n        \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\",\\n          \\"stat'
    b'us_code\\"\\n        ],\\n        \\"baseline\\": {\\n          \\"area_name\\": \\"Area B\\"'
    b',\\n          \\"geography\\": \\"Local Authority District\\",\\n          \\"pay_year\\": 20'
    b'22,\\n          \\"weekly_pay_gbp\\": 200.0,\\n          \\"lci_95_gbp\\": null,\\n          '
    b'\\"uci_95_gbp\\": null,\\n          \\"status_code\\": null,\\n          \\"notes\\": null\\n'
    b'        },\\n        \\"candidate\\": {\\n          \\"area_name\\": \\"Area B\\",\\n        '
    b'  \\"geography\\": \\"Local Authority District\\",\\n          \\"pay_year\\": 2022,\\n      '
    b'    \\"weekly_pay_gbp\\": null,\\n          \\"lci_95_gbp\\": null,\\n          \\"uci_95_gbp'
    b'\\": null,\\n          \\"status_code\\": \\"x\\",\\n          \\"notes\\": null\\n        }'
    b'\\n      }\\n    ]\\n  }\\n}\\n",\n   "stderr": ""\n  },\n  "examples": {\n   "status": 0,\n '
    b'  "stdout": "{\\n  \\"baseline\\": {\\n    \\"model_version\\": 1,\\n    \\"registry_commit\\'
    b'": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825b'
    b'c24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  },\\n  \\"candidate\\": {\\n    '
    b'\\"model_version\\": 1,\\n    \\"registry_commit\\": \\"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'
    b'bbb\\",\\n    \\"source_sha256\\": \\"777d3cb7e887fa9899bc35911beef894a91ef957018d91b4b5c54d5'
    b'356862d34\\"\\n  },\\n  \\"status\\": \\"pass\\",\\n  \\"counts\\": {\\n    \\"baseline_rows'
    b'\\": 7,\\n    \\"candidate_rows\\": 7,\\n    \\"added\\": 1,\\n    \\"removed\\": 1,\\n    \\'
    b'"revised\\": 4,\\n    \\"unchanged\\": 2,\\n    \\"newly_missing_pay\\": 1,\\n    \\"newly_re'
    b'ported_pay\\": 1,\\n    \\"numeric_pay_revisions\\": 1,\\n    \\"max_absolute_pay_revision_gb'
    b'p\\": 5.0,\\n    \\"baseline_missing_pay_percent\\": 14.285714285714286,\\n    \\"candidate_m'
    b'issing_pay_percent\\": 14.285714285714286,\\n    \\"missing_pay_increase_pp\\": 0.0\\n  },\\n'
    b'  \\"changed_fields\\": {\\n    \\"area_name\\": 1,\\n    \\"geography\\": 0,\\n    \\"pay_ye'
    b'ar\\": 0,\\n    \\"weekly_pay_gbp\\": 3,\\n    \\"lci_95_gbp\\": 0,\\n    \\"uci_95_gbp\\": 0'
    b',\\n    \\"status_code\\": 2,\\n    \\"notes\\": 0\\n  },\\n  \\"policy_checks\\": [\\n    {'
    b'\\n      \\"name\\": \\"added_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observe'
    b'd\\": 1,\\n      \\"maximum\\": null\\n    },\\n    {\\n      \\"name\\": \\"removed_rows\\",'
    b'\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 1,\\n      \\"maximum\\": null\\'
    b'n    },\\n    {\\n      \\"name\\": \\"revised_rows\\",\\n      \\"state\\": \\"skipped\\",\\'
    b'n      \\"observed\\": 4,\\n      \\"maximum\\": null\\n    },\\n    {\\n      \\"name\\": \\'
    b'"newly_missing_pay_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 1,\\n'
    b'      \\"maximum\\": null\\n    },\\n    {\\n      \\"name\\": \\"missing_pay_increase_pp\\",'
    b'\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 0.0,\\n      \\"maximum\\": null'
    b'\\n    },\\n    {\\n      \\"name\\": \\"absolute_pay_revision_gbp\\",\\n      \\"state\\": '
    b'\\"skipped\\",\\n      \\"observed\\": 5.0,\\n      \\"maximum\\": null\\n    }\\n  ],\\n  \\'
    b'"examples\\": {\\n    \\"added\\": [\\n      {\\n        \\"area_code\\": \\"C001\\",\\n     '
    b'   \\"reference_date\\": \\"2025-04-01\\",\\n        \\"change_type\\": \\"added\\",\\n      '
    b'  \\"changed_fields\\": [],\\n        \\"baseline\\": null,\\n        \\"candidate\\": {\\n  '
    b'        \\"area_name\\": \\"Area C\\",\\n          \\"geography\\": \\"Local Authority Distri'
    b'ct\\",\\n          \\"pay_year\\": 2025,\\n          \\"weekly_pay_gbp\\": 330.0,\\n         '
    b' \\"lci_95_gbp\\": null,\\n          \\"uci_95_gbp\\": null,\\n          \\"status_code\\": n'
    b'ull,\\n          \\"notes\\": null\\n        }\\n      }\\n    ],\\n    \\"removed\\": [\\n  '
    b'    {\\n        \\"area_code\\": \\"B001\\",\\n        \\"reference_date\\": \\"2024-04-01\\"'
    b',\\n        \\"change_type\\": \\"removed\\",\\n        \\"changed_fields\\": [],\\n        '
    b'\\"baseline\\": {\\n          \\"area_name\\": \\"Area B\\",\\n          \\"geography\\": \\"'
    b'Local Authority District\\",\\n          \\"pay_year\\": 2024,\\n          \\"weekly_pay_gbp'
    b'\\": 220.0,\\n          \\"lci_95_gbp\\": null,\\n          \\"uci_95_gbp\\": null,\\n       '
    b'   \\"status_code\\": null,\\n          \\"notes\\": null\\n        },\\n        \\"candidate'
    b'\\": null\\n      }\\n    ],\\n    \\"revised\\": [\\n      {\\n        \\"area_code\\": \\"A'
    b'001\\",\\n        \\"reference_date\\": \\"2022-04-01\\",\\n        \\"change_type\\": \\"rev'
    b'ised\\",\\n        \\"changed_fields\\": [\\n          \\"weekly_pay_gbp\\"\\n        ],\\n  '
    b'      \\"baseline\\": {\\n          \\"area_name\\": \\"Area A\\",\\n          \\"geography\\'
    b'": \\"Local Authority District\\",\\n          \\"pay_year\\": 2022,\\n          \\"weekly_pa'
    b'y_gbp\\": 100.0,\\n          \\"lci_95_gbp\\": 90.0,\\n          \\"uci_95_gbp\\": 110.0,\\n '
    b'         \\"status_code\\": null,\\n          \\"notes\\": null\\n        },\\n        \\"can'
    b'didate\\": {\\n          \\"area_name\\": \\"Area A\\",\\n          \\"geography\\": \\"Local'
    b' Authority District\\",\\n          \\"pay_year\\": 2022,\\n          \\"weekly_pay_gbp\\": 1'
    b'05.0,\\n          \\"lci_95_gbp\\": 90.0,\\n          \\"uci_95_gbp\\": 110.0,\\n          \\'
    b'"status_code\\": null,\\n          \\"notes\\": null\\n        }\\n      }\\n    ]\\n  }\\n}'
    b'\\n",\n   "stderr": ""\n  },\n  "same_vintage": {\n   "status": 0,\n   "stdout": "{\\n  \\"ba'
    b'seline\\": {\\n    \\"model_version\\": 1,\\n    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9d'
    b'ccd1b29bf00009e107a957df90fc\\"\\n  },\\n  \\"candidate\\": {\\n    \\"model_version\\": 1,\\'
    b'n    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\n    \\"source_s'
    b'ha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e107a957df90fc\\"\\n  },\\n  '
    b'\\"status\\": \\"pass\\",\\n  \\"counts\\": {\\n    \\"baseline_rows\\": 7,\\n    \\"candidat'
    b'e_rows\\": 7,\\n    \\"added\\": 0,\\n    \\"removed\\": 0,\\n    \\"revised\\": 0,\\n    \\"'
    b'unchanged\\": 7,\\n    \\"newly_missing_pay\\": 0,\\n    \\"newly_reported_pay\\": 0,\\n    '
    b'\\"numeric_pay_revisions\\": 0,\\n    \\"max_absolute_pay_revision_gbp\\": 0.0,\\n    \\"base'
    b'line_missing_pay_percent\\": 14.285714285714286,\\n    \\"candidate_missing_pay_percent\\": 1'
    b'4.285714285714286,\\n    \\"missing_pay_increase_pp\\": 0.0\\n  },\\n  \\"changed_fields\\": '
    b'{\\n    \\"area_name\\": 0,\\n    \\"geography\\": 0,\\n    \\"pay_year\\": 0,\\n    \\"weekl'
    b'y_pay_gbp\\": 0,\\n    \\"lci_95_gbp\\": 0,\\n    \\"uci_95_gbp\\": 0,\\n    \\"status_code\\'
    b'": 0,\\n    \\"notes\\": 0\\n  },\\n  \\"policy_checks\\": [\\n    {\\n      \\"name\\": \\"a'
    b'dded_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 0,\\n      \\"maxim'
    b'um\\": null\\n    },\\n    {\\n      \\"name\\": \\"removed_rows\\",\\n      \\"state\\": \\"'
    b'skipped\\",\\n      \\"observed\\": 0,\\n      \\"maximum\\": null\\n    },\\n    {\\n      '
    b'\\"name\\": \\"revised_rows\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 0'
    b',\\n      \\"maximum\\": null\\n    },\\n    {\\n      \\"name\\": \\"newly_missing_pay_rows'
    b'\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": 0,\\n      \\"maximum\\": nu'
    b'll\\n    },\\n    {\\n      \\"name\\": \\"missing_pay_increase_pp\\",\\n      \\"state\\": '
    b'\\"skipped\\",\\n      \\"observed\\": 0.0,\\n      \\"maximum\\": null\\n    },\\n    {\\n  '
    b'    \\"name\\": \\"absolute_pay_revision_gbp\\",\\n      \\"state\\": \\"skipped\\",\\n      '
    b'\\"observed\\": 0.0,\\n      \\"maximum\\": null\\n    }\\n  ],\\n  \\"examples\\": {\\n    '
    b'\\"added\\": [],\\n    \\"removed\\": [],\\n    \\"revised\\": []\\n  }\\n}\\n",\n   "stderr"'
    b': ""\n  },\n  "refusals": {\n   "no_pins": {\n    "status": 2,\n    "stdout": "",\n    "stder'
    b'r": "data-platform-lab ons-pay-compare: error: the following arguments are required: --baseli'
    b"ne-registry-commit, --baseline-source-sha256, --candidate-registry-commit, --candidate-source"
    b'-sha256"\n   },\n   "unknown": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "data-pl'
    b'atform-lab ons-pay-compare: error: both baseline and candidate must be curated exact pins"\n '
    b'  },\n   "bad_commit": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "data-platform-l'
    b'ab ons-pay-compare: error: candidate requires exact v1 registry/source pins"\n   },\n   "nega'
    b'tive": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "data-platform-lab ons-pay-compa'
    b're: error: max_added_rows must be a non-negative finite number"\n   },\n   "percent": {\n    '
    b'"status": 2,\n    "stdout": "",\n    "stderr": "data-platform-lab ons-pay-compare: error: max'
    b'_missing_pay_increase_pp cannot exceed 100.0"\n   },\n   "nan": {\n    "status": 2,\n    "std'
    b'out": "",\n    "stderr": "data-platform-lab ons-pay-compare: error: max_absolute_pay_revision'
    b'_gbp must be a non-negative finite number"\n   },\n   "examples": {\n    "status": 2,\n    "s'
    b'tdout": "",\n    "stderr": "data-platform-lab ons-pay-compare: error: examples_per_change mus'
    b't be an integer between 0 and 100"\n   },\n   "not_a_number": {\n    "status": 2,\n    "stdou'
    b't": "",\n    "stderr": "data-platform-lab ons-pay-compare: error: argument --max-revised-rows'
    b': invalid int value: \'three\'"\n   }\n  }\n },\n "research_refresh": {\n  "plan": {\n   "sta'
    b'tus": 0,\n   "stdout": "{\\"inventory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d46192'
    b'01ee71d57f4ee045f43edf\\",\\"job_sha256\\":\\"c4f1d055385edba0756e7a78664f0acbab36cfed12dd4bd'
    b'dc1e769a864270b43\\",\\"recipe_sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa489fee940830'
    b'482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880ebf0cf24da40'
    b'112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"4444444444444444444444444444444444444444'
    b'\\",\\"selected_bytes\\":191,\\"selected_objects\\":3,\\"status\\":\\"planned\\",\\"tables\\"'
    b':[\\"example-prices.regional_price\\",\\"example-population.annual\\"],\\"writes\\":false}\\n'
    b'",\n   "stderr": ""\n  },\n  "apply": {\n   "status": 0,\n   "stdout": "{\\"acceptance_key\\"'
    b':\\"refresh/v1/c4f1d055385edba0756e7a78664f0acbab36cfed12dd4bddc1e769a864270b43.json\\",\\"ca'
    b'talog_sha256\\":\\"6bbbcc65e996549e3ae52749692bd52789e32852d251366439b24695cd9cdfe4\\",\\"inv'
    b'entory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d4619201ee71d57f4ee045f43edf\\",\\"jo'
    b'b_sha256\\":\\"c4f1d055385edba0756e7a78664f0acbab36cfed12dd4bddc1e769a864270b43\\",\\"recipe_'
    b'sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa489fee940830482962bc2a80879\\",\\"registry_'
    b'catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880ebf0cf24da40112126cfe78dd048dfa79ba\\",\\"r'
    b'egistry_commit\\":\\"4444444444444444444444444444444444444444\\",\\"selected_bytes\\":191,\\"'
    b'selected_objects\\":3,\\"status\\":\\"published\\",\\"tables\\":[{\\"catalog_sha256\\":\\"6bb'
    b'bcc65e996549e3ae52749692bd52789e32852d251366439b24695cd9cdfe4\\",\\"columns\\":[{\\"name\\":'
    b'\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"popu'
    b'lation\\",\\"nullable\\":false,\\"type\\":\\"BIGINT\\",\\"unit\\":null}],\\"curation_manifest'
    b'_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff\\",\\"dataset_'
    b'id\\":\\"example-population.annual\\",\\"description\\":\\"Example population\\",\\"engine_ve'
    b'rsion\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,'
    b'\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d46192'
    b'01ee71d57f4ee045f43edf\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\'
    b'":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"425d15c092d83a50beabef319b1cb0f634f25517'
    b'264d417a982894556eb14f14\\",\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"405e6f821402a'
    b'a3ab0327ff2da0449b8da4fa489fee940830482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad'
    b'710d41b656fddfb9ff0a5880ebf0cf24da40112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"44444'
    b'44444444444444444444444444444444444\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"'
    b'rows\\":3,\\"size_bytes\\":374,\\"source_inputs\\":[{\\"dataset_id\\":\\"example-population\\'
    b'",\\"path\\":\\"datasets/example-population/raw/population.csv\\",\\"sha256\\":\\"67795a3a146'
    b'47e726c3e9070bae994c878033ce1950c997cc4da4328e930bbe5\\",\\"size_bytes\\":46}],\\"sources\\":'
    b'[{\\"dataset_id\\":\\"example-population\\",\\"description\\":\\"Example population, syntheti'
    b'c values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.o'
    b'rg/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/44444'
    b'44444444444444444444444444444444444/datasets/example-population/metadata.yaml\\",\\"objects\\'
    b'":[{\\"dataset_id\\":\\"example-population\\",\\"path\\":\\"datasets/example-population/raw/p'
    b'opulation.csv\\",\\"sha256\\":\\"67795a3a14647e726c3e9070bae994c878033ce1950c997cc4da4328e930'
    b'bbe5\\",\\"size_bytes\\":46}],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"444'
    b'4444444444444444444444444444444444444\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\'
    b'",\\"snapshot\\":\\"2024\\",\\"url\\":\\"https://example.org/example-population\\"},\\"title'
    b'\\":\\"Example population\\"}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"e77'
    b'90ef5872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff\\",\\"year_column\\":null},{\\"'
    b'catalog_sha256\\":\\"6bbbcc65e996549e3ae52749692bd52789e32852d251366439b24695cd9cdfe4\\",\\"c'
    b'olumns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":nu'
    b'll},{\\"name\\":\\"region\\",\\"nullable\\":false,\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{'
    b'\\"name\\":\\"price\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null},{\\"name'
    b'\\":\\"provisional\\",\\"nullable\\":false,\\"type\\":\\"BOOLEAN\\",\\"unit\\":null}],\\"cura'
    b'tion_manifest_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff\\'
    b'",\\"dataset_id\\":\\"example-prices.regional_price\\",\\"description\\":\\"Example regional '
    b'prices\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geo'
    b'graphy_column\\":null,\\"grain\\":[\\"year\\",\\"region\\"],\\"inventory_sha256\\":\\"7e39eda'
    b'2181d0c6829e113d4f0be0b612fa2d4619201ee71d57f4ee045f43edf\\",\\"last_year\\":null,\\"layer\\"'
    b':\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"a70c8'
    b'8f75da01869654f07b370ca8f63a197ee8db6a122f22b11fd2addd1cc1b\\",\\"postgres_relation\\":null,'
    b'\\"recipe_sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa489fee940830482962bc2a80879\\",\\'
    b'"registry_catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880ebf0cf24da40112126cfe78dd048dfa79'
    b'ba\\",\\"registry_commit\\":\\"4444444444444444444444444444444444444444\\",\\"registry_reposi'
    b'tory\\":\\"DiogoRibeiro7/data\\",\\"rows\\":4,\\"size_bytes\\":627,\\"source_inputs\\":[{\\"d'
    b'ataset_id\\":\\"example-prices\\",\\"path\\":\\"datasets/example-prices/raw/2023.csv\\",\\"sh'
    b'a256\\":\\"e843285d7eaf34cd6a7e38e056d09f3e3d0a56b3780a1dfd36773501948a25d4\\",\\"size_bytes'
    b'\\":76},{\\"dataset_id\\":\\"example-prices\\",\\"path\\":\\"datasets/example-prices/raw/2024'
    b'.csv\\",\\"sha256\\":\\"c0ebd4ff92d5205c11a11ad8b09699fc986605acb14b1ed521e39a56d3734a35\\",'
    b'\\"size_bytes\\":69}],\\"sources\\":[{\\"dataset_id\\":\\"example-prices\\",\\"description\\"'
    b':\\"Example regional prices, synthetic values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"licens'
    b'e_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://git'
    b"hub.com/DiogoRibeiro7/data/blob/4444444444444444444444444444444444444444/datasets/example-pri"
    b'ces/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example-prices\\",\\"path\\":\\"data'
    b'sets/example-prices/raw/2023.csv\\",\\"sha256\\":\\"e843285d7eaf34cd6a7e38e056d09f3e3d0a56b37'
    b'80a1dfd36773501948a25d4\\",\\"size_bytes\\":76},{\\"dataset_id\\":\\"example-prices\\",\\"pat'
    b'h\\":\\"datasets/example-prices/raw/2024.csv\\",\\"sha256\\":\\"c0ebd4ff92d5205c11a11ad8b0969'
    b'9fc986605acb14b1ed521e39a56d3734a35\\",\\"size_bytes\\":69}],\\"redistribution\\":\\"allowed'
    b'\\",\\"registry_commit\\":\\"4444444444444444444444444444444444444444\\",\\"source\\":{\\"pub'
    b'lisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2024\\",\\"url\\":\\"https://example.org/'
    b'example-prices\\"},\\"title\\":\\"Example regional prices\\"}],\\"state\\":\\"archived_parque'
    b't\\",\\"vintage_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff'
    b'\\",\\"year_column\\":null}]}\\n",\n   "stderr": ""\n  },\n  "archive": {\n   "catalog/v2/6bb'
    b'bcc65e996549e3ae52749692bd52789e32852d251366439b24695cd9cdfe4.json": "6bbbcc65e996549e3ae5274'
    b'9692bd52789e32852d251366439b24695cd9cdfe4",\n   "parquet/v1/425d15c092d83a50beabef319b1cb0f63'
    b'4f25517264d417a982894556eb14f14.parquet": "425d15c092d83a50beabef319b1cb0f634f25517264d417a98'
    b'2894556eb14f14",\n   "parquet/v1/a70c88f75da01869654f07b370ca8f63a197ee8db6a122f22b11fd2addd1'
    b'cc1b.parquet": "a70c88f75da01869654f07b370ca8f63a197ee8db6a122f22b11fd2addd1cc1b",\n   "refre'
    b'sh/v1/c4f1d055385edba0756e7a78664f0acbab36cfed12dd4bddc1e769a864270b43.json": "319c435717ef98'
    b'1545a2db46d792fde8fa6d98888e23e143c7da3f019c3ad288"\n  },\n  "verify": {\n   "status": 0,\n  '
    b' "stdout": "{\\"acceptance_key\\":\\"refresh/v1/c4f1d055385edba0756e7a78664f0acbab36cfed12dd4'
    b'bddc1e769a864270b43.json\\",\\"catalog_sha256\\":\\"6bbbcc65e996549e3ae52749692bd52789e32852d'
    b'251366439b24695cd9cdfe4\\",\\"inventory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d461'
    b'9201ee71d57f4ee045f43edf\\",\\"job_sha256\\":\\"c4f1d055385edba0756e7a78664f0acbab36cfed12dd4'
    b'bddc1e769a864270b43\\",\\"recipe_sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa489fee9408'
    b'30482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880ebf0cf24da'
    b'40112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"444444444444444444444444444444444444444'
    b'4\\",\\"selected_bytes\\":191,\\"selected_objects\\":3,\\"status\\":\\"verified\\",\\"tables'
    b'\\":[{\\"catalog_sha256\\":\\"6bbbcc65e996549e3ae52749692bd52789e32852d251366439b24695cd9cdfe'
    b'4\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"u'
    b'nit\\":null},{\\"name\\":\\"population\\",\\"nullable\\":false,\\"type\\":\\"BIGINT\\",\\"uni'
    b't\\":null}],\\"curation_manifest_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c55782cacadc1545'
    b'c89d8fcba8eb08fff\\",\\"dataset_id\\":\\"example-population.annual\\",\\"description\\":\\"Ex'
    b'ample population\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\"'
    b':[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"7e39eda218'
    b'1d0c6829e113d4f0be0b612fa2d4619201ee71d57f4ee045f43edf\\",\\"last_year\\":null,\\"layer\\":\\'
    b'"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"425d15c0'
    b'92d83a50beabef319b1cb0f634f25517264d417a982894556eb14f14\\",\\"postgres_relation\\":null,\\"r'
    b'ecipe_sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa489fee940830482962bc2a80879\\",\\"reg'
    b'istry_catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880ebf0cf24da40112126cfe78dd048dfa79ba\\'
    b'",\\"registry_commit\\":\\"4444444444444444444444444444444444444444\\",\\"registry_repository'
    b'\\":\\"DiogoRibeiro7/data\\",\\"rows\\":3,\\"size_bytes\\":374,\\"source_inputs\\":[{\\"datas'
    b'et_id\\":\\"example-population\\",\\"path\\":\\"datasets/example-population/raw/population.cs'
    b'v\\",\\"sha256\\":\\"67795a3a14647e726c3e9070bae994c878033ce1950c997cc4da4328e930bbe5\\",\\"s'
    b'ize_bytes\\":46}],\\"sources\\":[{\\"dataset_id\\":\\"example-population\\",\\"description\\"'
    b':\\"Example population, synthetic values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url'
    b'\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.c'
    b"om/DiogoRibeiro7/data/blob/4444444444444444444444444444444444444444/datasets/example-populati"
    b'on/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example-population\\",\\"path\\":\\"d'
    b'atasets/example-population/raw/population.csv\\",\\"sha256\\":\\"67795a3a14647e726c3e9070bae9'
    b'94c878033ce1950c997cc4da4328e930bbe5\\",\\"size_bytes\\":46}],\\"redistribution\\":\\"allowed'
    b'\\",\\"registry_commit\\":\\"4444444444444444444444444444444444444444\\",\\"source\\":{\\"pub'
    b'lisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2024\\",\\"url\\":\\"https://example.org/'
    b'example-population\\"},\\"title\\":\\"Example population\\"}],\\"state\\":\\"archived_parquet'
    b'\\",\\"vintage_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff'
    b'\\",\\"year_column\\":null},{\\"catalog_sha256\\":\\"6bbbcc65e996549e3ae52749692bd52789e32852'
    b'd251366439b24695cd9cdfe4\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"typ'
    b'e\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"region\\",\\"nullable\\":false,\\"type\\":'
    b'\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"price\\",\\"nullable\\":true,\\"type\\":\\"DOUB'
    b'LE\\",\\"unit\\":null},{\\"name\\":\\"provisional\\",\\"nullable\\":false,\\"type\\":\\"BOOLE'
    b'AN\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c557'
    b'82cacadc1545c89d8fcba8eb08fff\\",\\"dataset_id\\":\\"example-prices.regional_price\\",\\"desc'
    b'ription\\":\\"Example regional prices\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":n'
    b'ull,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"year\\",\\"region\\"],\\'
    b'"inventory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d4619201ee71d57f4ee045f43edf\\",'
    b'\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\"'
    b':1,\\"parquet_sha256\\":\\"a70c88f75da01869654f07b370ca8f63a197ee8db6a122f22b11fd2addd1cc1b\\'
    b'",\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa48'
    b'9fee940830482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880eb'
    b'f0cf24da40112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"4444444444444444444444444444444'
    b'444444444\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":4,\\"size_bytes\\"'
    b':627,\\"source_inputs\\":[{\\"dataset_id\\":\\"example-prices\\",\\"path\\":\\"datasets/examp'
    b'le-prices/raw/2023.csv\\",\\"sha256\\":\\"e843285d7eaf34cd6a7e38e056d09f3e3d0a56b3780a1dfd367'
    b'73501948a25d4\\",\\"size_bytes\\":76},{\\"dataset_id\\":\\"example-prices\\",\\"path\\":\\"da'
    b'tasets/example-prices/raw/2024.csv\\",\\"sha256\\":\\"c0ebd4ff92d5205c11a11ad8b09699fc986605a'
    b'cb14b1ed521e39a56d3734a35\\",\\"size_bytes\\":69}],\\"sources\\":[{\\"dataset_id\\":\\"exampl'
    b'e-prices\\",\\"description\\":\\"Example regional prices, synthetic values\\",\\"license_name'
    b'\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"m'
    b'etadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/44444444444444444444444444444444'
    b'44444444/datasets/example-prices/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example'
    b'-prices\\",\\"path\\":\\"datasets/example-prices/raw/2023.csv\\",\\"sha256\\":\\"e843285d7eaf'
    b'34cd6a7e38e056d09f3e3d0a56b3780a1dfd36773501948a25d4\\",\\"size_bytes\\":76},{\\"dataset_id\\'
    b'":\\"example-prices\\",\\"path\\":\\"datasets/example-prices/raw/2024.csv\\",\\"sha256\\":\\"'
    b'c0ebd4ff92d5205c11a11ad8b09699fc986605acb14b1ed521e39a56d3734a35\\",\\"size_bytes\\":69}],\\"'
    b'redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"444444444444444444444444444444444444'
    b'4444\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2024\\",\\"ur'
    b'l\\":\\"https://example.org/example-prices\\"},\\"title\\":\\"Example regional prices\\"}],\\'
    b'"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c5578'
    b'2cacadc1545c89d8fcba8eb08fff\\",\\"year_column\\":null}]}\\n",\n   "stderr": ""\n  },\n  "rea'
    b'pply": {\n   "status": 0,\n   "stdout": "{\\"acceptance_key\\":\\"refresh/v1/c4f1d055385edba0'
    b'756e7a78664f0acbab36cfed12dd4bddc1e769a864270b43.json\\",\\"catalog_sha256\\":\\"6bbbcc65e996'
    b'549e3ae52749692bd52789e32852d251366439b24695cd9cdfe4\\",\\"inventory_sha256\\":\\"7e39eda2181'
    b'd0c6829e113d4f0be0b612fa2d4619201ee71d57f4ee045f43edf\\",\\"job_sha256\\":\\"c4f1d055385edba0'
    b'756e7a78664f0acbab36cfed12dd4bddc1e769a864270b43\\",\\"recipe_sha256\\":\\"405e6f821402aa3ab0'
    b'327ff2da0449b8da4fa489fee940830482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad710d4'
    b'1b656fddfb9ff0a5880ebf0cf24da40112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"4444444444'
    b'444444444444444444444444444444\\",\\"selected_bytes\\":191,\\"selected_objects\\":3,\\"status'
    b'\\":\\"reused\\",\\"tables\\":[{\\"catalog_sha256\\":\\"6bbbcc65e996549e3ae52749692bd52789e32'
    b'852d251366439b24695cd9cdfe4\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"'
    b'type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"population\\",\\"nullable\\":false,\\"t'
    b'ype\\":\\"BIGINT\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"e7790ef5872ced53b4670'
    b'cc159dd378c55782cacadc1545c89d8fcba8eb08fff\\",\\"dataset_id\\":\\"example-population.annual'
    b'\\",\\"description\\":\\"Example population\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_yea'
    b'r\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"invent'
    b'ory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d4619201ee71d57f4ee045f43edf\\",\\"last_'
    b'year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"pa'
    b'rquet_sha256\\":\\"425d15c092d83a50beabef319b1cb0f634f25517264d417a982894556eb14f14\\",\\"pos'
    b'tgres_relation\\":null,\\"recipe_sha256\\":\\"405e6f821402aa3ab0327ff2da0449b8da4fa489fee9408'
    b'30482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad710d41b656fddfb9ff0a5880ebf0cf24da'
    b'40112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"444444444444444444444444444444444444444'
    b'4\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":3,\\"size_bytes\\":374,\\"'
    b'source_inputs\\":[{\\"dataset_id\\":\\"example-population\\",\\"path\\":\\"datasets/example-p'
    b'opulation/raw/population.csv\\",\\"sha256\\":\\"67795a3a14647e726c3e9070bae994c878033ce1950c9'
    b'97cc4da4328e930bbe5\\",\\"size_bytes\\":46}],\\"sources\\":[{\\"dataset_id\\":\\"example-popu'
    b'lation\\",\\"description\\":\\"Example population, synthetic values\\",\\"license_name\\":\\"'
    b'CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata'
    b'_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/444444444444444444444444444444444444444'
    b'4/datasets/example-population/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example-po'
    b'pulation\\",\\"path\\":\\"datasets/example-population/raw/population.csv\\",\\"sha256\\":\\"6'
    b'7795a3a14647e726c3e9070bae994c878033ce1950c997cc4da4328e930bbe5\\",\\"size_bytes\\":46}],\\"r'
    b'edistribution\\":\\"allowed\\",\\"registry_commit\\":\\"4444444444444444444444444444444444444'
    b'444\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2024\\",\\"url'
    b'\\":\\"https://example.org/example-population\\"},\\"title\\":\\"Example population\\"}],\\"s'
    b'tate\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"e7790ef5872ced53b4670cc159dd378c55782c'
    b'acadc1545c89d8fcba8eb08fff\\",\\"year_column\\":null},{\\"catalog_sha256\\":\\"6bbbcc65e99654'
    b'9e3ae52749692bd52789e32852d251366439b24695cd9cdfe4\\",\\"columns\\":[{\\"name\\":\\"year\\",'
    b'\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"region\\",\\"nu'
    b'llable\\":false,\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"price\\",\\"nullable'
    b'\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null},{\\"name\\":\\"provisional\\",\\"nullable\\'
    b'":false,\\"type\\":\\"BOOLEAN\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"e7790ef5'
    b'872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff\\",\\"dataset_id\\":\\"example-price'
    b's.regional_price\\",\\"description\\":\\"Example regional prices\\",\\"engine_version\\":\\"v'
    b'2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":['
    b'\\"year\\",\\"region\\"],\\"inventory_sha256\\":\\"7e39eda2181d0c6829e113d4f0be0b612fa2d46192'
    b'01ee71d57f4ee045f43edf\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\'
    b'":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"a70c88f75da01869654f07b370ca8f63a197ee8d'
    b'b6a122f22b11fd2addd1cc1b\\",\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"405e6f821402a'
    b'a3ab0327ff2da0449b8da4fa489fee940830482962bc2a80879\\",\\"registry_catalog_sha256\\":\\"c45ad'
    b'710d41b656fddfb9ff0a5880ebf0cf24da40112126cfe78dd048dfa79ba\\",\\"registry_commit\\":\\"44444'
    b'44444444444444444444444444444444444\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"'
    b'rows\\":4,\\"size_bytes\\":627,\\"source_inputs\\":[{\\"dataset_id\\":\\"example-prices\\",\\'
    b'"path\\":\\"datasets/example-prices/raw/2023.csv\\",\\"sha256\\":\\"e843285d7eaf34cd6a7e38e05'
    b'6d09f3e3d0a56b3780a1dfd36773501948a25d4\\",\\"size_bytes\\":76},{\\"dataset_id\\":\\"example-'
    b'prices\\",\\"path\\":\\"datasets/example-prices/raw/2024.csv\\",\\"sha256\\":\\"c0ebd4ff92d52'
    b'05c11a11ad8b09699fc986605acb14b1ed521e39a56d3734a35\\",\\"size_bytes\\":69}],\\"sources\\":[{'
    b'\\"dataset_id\\":\\"example-prices\\",\\"description\\":\\"Example regional prices, synthetic'
    b' values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.or'
    b'g/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/444444'
    b'4444444444444444444444444444444444/datasets/example-prices/metadata.yaml\\",\\"objects\\":[{'
    b'\\"dataset_id\\":\\"example-prices\\",\\"path\\":\\"datasets/example-prices/raw/2023.csv\\",'
    b'\\"sha256\\":\\"e843285d7eaf34cd6a7e38e056d09f3e3d0a56b3780a1dfd36773501948a25d4\\",\\"size_b'
    b'ytes\\":76},{\\"dataset_id\\":\\"example-prices\\",\\"path\\":\\"datasets/example-prices/raw/'
    b'2024.csv\\",\\"sha256\\":\\"c0ebd4ff92d5205c11a11ad8b09699fc986605acb14b1ed521e39a56d3734a35'
    b'\\",\\"size_bytes\\":69}],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"4444444'
    b'444444444444444444444444444444444\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\'
    b'"snapshot\\":\\"2024\\",\\"url\\":\\"https://example.org/example-prices\\"},\\"title\\":\\"Ex'
    b'ample regional prices\\"}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"e7790ef'
    b'5872ced53b4670cc159dd378c55782cacadc1545c89d8fcba8eb08fff\\",\\"year_column\\":null}]}\\n",\n'
    b'   "stderr": ""\n  },\n  "refusals": {\n   "no_job": {\n    "status": 2,\n    "stdout": "",\n'
    b'    "stderr": "data-platform-lab research-refresh: error: the following arguments are require'
    b'd: --job"\n   },\n   "abbreviated": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "da'
    b'ta-platform-lab research-refresh: error: the following arguments are required: --job"\n   },'
    b'\n   "backend": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "data-platform-lab rese'
    b"arch-refresh: error: argument --archive-backend: invalid choice: 's3' (choose from local, r2)"
    b'"\n   },\n   "no_work_root": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "data-plat'
    b'form-lab research-refresh: error: Select a private refresh scratch directory."\n   },\n   "no'
    b'_archive_root": {\n    "status": 2,\n    "stdout": "",\n    "stderr": "data-platform-lab rese'
    b'arch-refresh: error: Select a local archive root."\n   },\n   "root_for_r2": {\n    "status":'
    b' 2,\n    "stdout": "",\n    "stderr": "data-platform-lab research-refresh: error: --archive-r'
    b'oot requires the local archive backend."\n   },\n   "missing_archive": {\n    "status": 1,\n '
    b'   "stdout": "",\n    "stderr": "Research refresh failed; inspect reviewed inputs, archive an'
    b'd mirror access."\n   },\n   "archive_in_cache": {\n    "status": 1,\n    "stdout": "",\n    '
    b'"stderr": "Research refresh failed; inspect reviewed inputs, archive and mirror access."\n   '
    b'},\n   "work_in_cache": {\n    "status": 1,\n    "stdout": "",\n    "stderr": "Research refre'
    b'sh failed; inspect reviewed inputs, archive and mirror access."\n   },\n   "offline_miss": {'
    b'\n    "status": 1,\n    "stdout": "",\n    "stderr": "Research refresh failed; inspect review'
    b'ed inputs, archive and mirror access."\n   }\n  }\n },\n "release": {\n  "status": {\n   "sta'
    b'tus": 0,\n   "stdout": "{\\n  \\"active\\": null\\n}\\n",\n   "stderr": ""\n  },\n  "assess":'
    b' {\n   "status": 2,\n   "stdout": "",\n   "stderr": "data-platform-lab ons-pay-release: error'
    b': no active release; bootstrap a pinned vintage first"\n  },\n  "trends": {\n   "status": 0,'
    b'\n   "stdout": "{\\n  \\"total_records\\": 0,\\n  \\"summary\\": {\\n    \\"assessments\\": 0'
    b',\\n    \\"generations\\": 0,\\n    \\"healthy_assessments\\": 0,\\n    \\"unhealthy_assessme'
    b'nts\\": 0,\\n    \\"healthy_to_unhealthy\\": 0,\\n    \\"unhealthy_to_healthy\\": 0,\\n    \\'
    b'"rollback_reviews\\": 0,\\n    \\"first_checked_at_utc\\": null,\\n    \\"last_checked_at_utc'
    b'\\": null,\\n    \\"missing_pay_change_pp\\": null\\n  },\\n  \\"by_generation\\": [],\\n  \\'
    b'"samples\\": []\\n}\\n",\n   "stderr": ""\n  },\n  "alerts": {\n   "status": 1,\n   "stdout":'
    b' "{\\n  \\"checked_at_utc\\": \\"2026-12-07T12:01:05+00:00\\",\\n  \\"status\\": \\"alert\\",'
    b'\\n  \\"active_generation\\": null,\\n  \\"active_event_sha256\\": null,\\n  \\"active_vintag'
    b'e\\": null,\\n  \\"window_assessments\\": 0,\\n  \\"window_generations\\": 0,\\n  \\"policy\\'
    b'": {\\n    \\"schema_version\\": 1,\\n    \\"name\\": \\"cli\\",\\n    \\"last\\": 50,\\n    '
    b'\\"max_assessment_age_hours\\": null,\\n    \\"alert_after_unhealthy\\": null,\\n    \\"max_u'
    b'nhealthy_share_percent\\": null,\\n    \\"max_missing_pay_increase_pp\\": null,\\n    \\"max_'
    b'cumulative_missing_pay_drift_pp\\": null\\n  },\\n  \\"policy_sha256\\": \\"d00e4f71b9774c5b7'
    b'5f21b1443f9a008ce811e4b10ba01de69b351a157f68644\\",\\n  \\"checks\\": [\\n    {\\n      \\"na'
    b'me\\": \\"active_assessment\\",\\n      \\"state\\": \\"alert\\",\\n      \\"observed\\": 0,'
    b'\\n      \\"threshold\\": 1,\\n      \\"detail\\": \\"No verified assessment belongs to the c'
    b'urrent active release generation\\"\\n    },\\n    {\\n      \\"name\\": \\"assessment_age_ho'
    b'urs\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": null,\\n      \\"threshol'
    b'd\\": null,\\n      \\"detail\\": \\"Policy not configured\\"\\n    },\\n    {\\n      \\"nam'
    b'e\\": \\"consecutive_unhealthy\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\"'
    b': null,\\n      \\"threshold\\": null,\\n      \\"detail\\": \\"Policy not configured\\"\\n  '
    b'  },\\n    {\\n      \\"name\\": \\"unhealthy_share_percent\\",\\n      \\"state\\": \\"skipp'
    b'ed\\",\\n      \\"observed\\": null,\\n      \\"threshold\\": null,\\n      \\"detail\\": \\"'
    b'Policy not configured\\"\\n    },\\n    {\\n      \\"name\\": \\"missing_pay_increase_pp\\",'
    b'\\n      \\"state\\": \\"skipped\\",\\n      \\"observed\\": null,\\n      \\"threshold\\": n'
    b'ull,\\n      \\"detail\\": \\"Policy not configured\\"\\n    },\\n    {\\n      \\"name\\": '
    b'\\"cumulative_missing_pay_drift_pp\\",\\n      \\"state\\": \\"skipped\\",\\n      \\"observe'
    b'd\\": null,\\n      \\"threshold\\": null,\\n      \\"detail\\": \\"Policy not configured\\"'
    b'\\n    }\\n  ]\\n}\\n",\n   "stderr": ""\n  },\n  "replay": {\n   "status": 1,\n   "stdout": '
    b'"{\\n  \\"total_records\\": 0,\\n  \\"replay_last\\": 50,\\n  \\"policy\\": {\\n    \\"schema'
    b'_version\\": 1,\\n    \\"name\\": \\"cli\\",\\n    \\"last\\": 50,\\n    \\"max_assessment_ag'
    b'e_hours\\": null,\\n    \\"alert_after_unhealthy\\": null,\\n    \\"max_unhealthy_share_perce'
    b'nt\\": null,\\n    \\"max_missing_pay_increase_pp\\": null,\\n    \\"max_cumulative_missing_p'
    b'ay_drift_pp\\": null\\n  },\\n  \\"policy_sha256\\": \\"d00e4f71b9774c5b75f21b1443f9a008ce811'
    b'e4b10ba01de69b351a157f68644\\",\\n  \\"summary\\": {\\n    \\"evaluated\\": 0,\\n    \\"ok\\"'
    b': 0,\\n    \\"alert\\": 0,\\n    \\"unavailable\\": 0,\\n    \\"first_checked_at_utc\\": null'
    b',\\n    \\"last_checked_at_utc\\": null\\n  },\\n  \\"points\\": []\\n}\\n",\n   "stderr": ""'
    b'\n  },\n  "activate_preview": {\n   "status": 0,\n   "stdout": "{\\n  \\"action\\": \\"bootst'
    b'rap\\",\\n  \\"expected_generation\\": 0,\\n  \\"baseline\\": null,\\n  \\"candidate\\": {\\n'
    b'    \\"model_version\\": 1,\\n    \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaa\\",\\n    \\"source_sha256\\": \\"2cf9f4fb825bc24a57d9ad570552095c2e9dccd1b29bf00009e'
    b'107a957df90fc\\"\\n  },\\n  \\"eligible\\": true,\\n  \\"applied\\": false,\\n  \\"comparison'
    b'\\": null\\n}\\n",\n   "stderr": ""\n  },\n  "activate_without_bootstrap": {\n   "status": 2,'
    b'\n   "stdout": "",\n   "stderr": "data-platform-lab ons-pay-release: error: first activation '
    b'requires explicit --bootstrap"\n  },\n  "policy_missing": {\n   "status": 2,\n   "stdout": ""'
    b',\n   "stderr": "data-platform-lab ons-pay-release: error: cannot read alert policy file: <tm'
    b'p>/release/no.json"\n  },\n  "policy_empty": {\n   "status": 2,\n   "stdout": "",\n   "stderr'
    b'": "data-platform-lab ons-pay-release: error: missing alert policy fields: name, schema_versi'
    b'on"\n  },\n  "gate_empty": {\n   "status": 2,\n   "stdout": "",\n   "stderr": "data-platform-'
    b'lab ons-pay-release: error: missing comparison gate fields: name, schema_version"\n  },\n  "m'
    b'issing_root": {\n   "status": 0,\n   "stdout": "{\\n  \\"active\\": null\\n}\\n",\n   "stderr'
    b'": ""\n  },\n  "neon_preview_ons": {\n   "status": 0,\n   "stdout": "{\\n  \\"status\\": \\"p'
    b'reviewed\\",\\n  \\"writes\\": false,\\n  \\"tables\\": {\\n    \\"geography_year\\": {\\n   '
    b'   \\"rows\\": 5,\\n      \\"source_plan_sha256\\": \\"f6e3e36abbde56f19b8d1ade21968063004d3a'
    b'dc1d9ade37423bb3f557407d53\\",\\n      \\"expected_sink_sha256\\": \\"1f0a35ee6d687bd4d652a8f'
    b'eb435a1c3be333e94fc83e3e5194d8a4c1a043112\\"\\n    },\\n    \\"local_authority_yoy\\": {\\n  '
    b'    \\"rows\\": 6,\\n      \\"source_plan_sha256\\": \\"8a7496f0e860a96b0da96c88cbb773bbed7ea'
    b'9765ad227340d3e0bd8202e20f4\\",\\n      \\"expected_sink_sha256\\": \\"432f8a32506f5651c49734'
    b'07b6fb3a368973e227246b5ad558f7f95ad52d6662\\"\\n    }\\n  }\\n}\\n",\n   "stderr": ""\n  }\n '
    b"}\n}"
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("lab", "pipelines"), sorted(ALIASED.items()))
def test_copied_module_is_the_pipelines_module(lab: str, pipelines: str) -> None:
    module = _lab(lab)
    assert module is _pipelines(pipelines)
    assert sys.modules[f"data_platform_lab.{lab}"] is module
    parent, _, name = f"data_platform_lab.{lab}".rpartition(".")
    assert getattr(importlib.import_module(parent), name) is module


@pytest.mark.parametrize(("lab", "pipelines"), sorted(DEFERRED.items()))
def test_deferred_module_stays_lab_code(lab: str, pipelines: tuple[str, str]) -> None:
    module = _lab(lab)
    assert module.__name__ == f"data_platform_lab.{lab}"
    assert module is not _pipelines(pipelines[0])
    assert Path(module.__file__ or "").parent.parent == Path(_lab("cli").__file__ or "").parents[1]


def test_lab_definitions_hand_out_the_objects_pipelines_registers() -> None:
    definitions = _lab("research.definitions")
    copied = _pipelines("archive.definitions")
    models_v1 = importlib.import_module("data_platform_lakehouse.archive.models_v1")
    assert definitions.register is models_v1.register
    assert definitions.DEFINITIONS is copied.DEFINITIONS is models_v1.DEFINITIONS
    assert definitions.unit is copied.unit is models_v1.unit
    assert definitions.Definition is copied.Definition
    assert definitions.ONS == copied.ONS
    assert definitions.describe_models() == copied.describe_models()


def test_lab_commands_run_the_pipelines_mains() -> None:
    table = _lab("cli.main")._COMMANDS
    for command, lab in COMMANDS.items():
        assert table[command] is _pipelines(ALIASED[lab]).main


@pytest.mark.parametrize(("lab", "name"), PATCHED)
def test_patching_through_the_lab_path_reaches_the_pipelines_code(lab: str, name: str) -> None:
    pipelines = _pipelines(ALIASED[lab])
    original = getattr(pipelines, name)
    marker = object()
    with patch(f"data_platform_lab.{lab}.{name}", marker):
        assert getattr(pipelines, name) is marker
    assert getattr(pipelines, name) is original


def test_classes_the_lab_tests_patch_are_the_ones_the_pipelines_modules_use() -> None:
    assert _lab("storage.config").S3Storage is _pipelines("ons_pay.postgres_cli").S3Storage
    release_store = _pipelines("ons_pay.release_store")
    assert _lab("serving.release_store").ReleaseStore is release_store.ReleaseStore
    assert _lab("observability.ons_pay_release_history").os is os
    assert _lab("orchestration.neon_production").ons_workflow is _lab(
        "orchestration.ons_pay_postgres_cli"
    )


def test_a_helper_patched_through_the_lab_path_changes_the_pipelines_command() -> None:
    def refuse(*args: object) -> None:
        raise ValueError("example refusal")

    argv = ["--sources", "s.json", "--handoff-dir", "h", "--silver-receipt", "r.json"]
    with patch("data_platform_lab.curation.gdp_gold_cli.prepare_gold", refuse):
        status, out, _ = _output(partial(_pipelines("gdp_resilience.gold_cli").main, argv))
    assert status == 2
    assert json.loads(out) == {
        "error": {"code": "invalid_gold_inputs", "message": "example refusal"}
    }


def test_public_names_cover_every_copied_module() -> None:
    assert set(PUBLIC_NAMES) == set(ALIASED)
    assert set(DROPPED_NAMES) | set(PRIVATE_NAMES) <= set(ALIASED)
    assert not set(DEFERRED) & set(ALIASED)
    assert {lab for lab, _ in PATCHED} <= set(ALIASED)
    assert set(COMMANDS.values()) <= set(ALIASED)


@pytest.mark.parametrize("lab", sorted(ALIASED))
def test_every_public_name_from_before_the_change_is_still_exposed(lab: str) -> None:
    module = _lab(lab)
    missing = {name for name in PUBLIC_NAMES[lab] if not hasattr(module, name)}
    assert missing == DROPPED_NAMES.get(lab, frozenset())
    assert [name for name in PRIVATE_NAMES.get(lab, ()) if not hasattr(module, name)] == []


def test_sql_the_pipelines_load_is_the_sql_the_lab_loaded() -> None:
    source = Path(_lab("cli").__file__ or "").parents[1]
    for lab, (package, prefix) in SQL.items():
        copies = sorted((source / lab.strip() / "sql").glob(f"{prefix}*.sql"))
        loaded = Path(_pipelines(package).__file__ or "").parent / "sql"
        assert copies
        for path in copies:
            text = path.read_bytes().replace(b"\r\n", b"\n")
            assert (loaded / path.name).read_bytes() == text, path.name
    service = _lab("serving.postgres_service")
    for item in service.migrations():
        assert item.sql == (loaded / item.name).read_text(encoding="utf-8")


def test_lab_registrations_hold() -> None:
    adapters_cli = _lab("research.adapters_cli")
    contracts_cli = _lab("research.contracts_cli")
    cli = importlib.import_module("data_platform_lakehouse.archive.cli")
    registry = importlib.import_module("data_platform_lakehouse.archive.registry")
    registry.COMMANDS.load()
    assert adapters_cli is _pipelines("archive.adapters_cli")
    reports, sources, queries = cli._REPORTS, cli._ARCHIVE_SOURCES, cli._CATALOG_QUERIES
    assert reports == {"models": adapters_cli.models}
    assert sources == {
        "archive-gdp": adapters_cli.archive_gdp,
        "archive-ons": adapters_cli.archive_ons,
    }
    assert queries == {"resolve": contracts_cli.resolve}
    models_v1 = importlib.import_module("data_platform_lakehouse.archive.models_v1")
    found = registry.definitions()
    assert list(found) == list(models_v1.DEFINITIONS)
    assert all(registry._units[key] is models_v1.unit for key in models_v1.DEFINITIONS)


_REGISTRATIONS = """
import importlib
import json
import sys

for name in sys.argv[1:]:
    importlib.import_module(name)
registry = importlib.import_module("data_platform_lakehouse.archive.registry")
models_v1 = importlib.import_module("data_platform_lakehouse.archive.models_v1")
cli = importlib.import_module("data_platform_lakehouse.archive.cli")
adapters_cli = importlib.import_module("data_platform_lab.research.adapters_cli")
commands = importlib.import_module("data_platform_lab.cli.main")._COMMANDS
found = registry.definitions()
registry.COMMANDS.load()
print(json.dumps({
    "definitions": all(found[key] is value for key, value in models_v1.DEFINITIONS.items())
    and len(found) == len(models_v1.DEFINITIONS),
    "units": all(registry._units[key] is models_v1.unit for key in models_v1.DEFINITIONS),
    "operations": {
        name: {key: f"{value.__module__}.{value.__name__}" for key, value in table.items()}
        for name, table in (
            ("reports", cli._REPORTS),
            ("sources", cli._ARCHIVE_SOURCES),
            ("queries", cli._CATALOG_QUERIES),
        )
    },
    "adapters": cli._REPORTS["models"] is adapters_cli.models,
    "commands": {
        name: main.__module__ for name, main in commands.items()
        if main.__module__.startswith("data_platform_pipelines.")
    },
}))
"""


@pytest.mark.parametrize(
    "imports",
    [
        ["data_platform_lab"],
        ["data_platform_pipelines.archive.cli", "data_platform_lab"],
        ["data_platform_pipelines.archive.definitions", "data_platform_lab.research.definitions"],
        ["data_platform_lab.research.adapters_cli"],
        ["data_platform_lab.orchestration.research_refresh_cli"],
        ["data_platform_lab.cli.main"],
    ],
)
def test_registrations_hold_whichever_module_a_process_imports_first(
    imports: list[str], tmp_path: Path
) -> None:
    result = _subprocess(["-c", _REGISTRATIONS, *imports], tmp_path)
    assert result.returncode == 0, result.stderr
    adapters = "data_platform_pipelines.archive.adapters_cli"
    assert json.loads(result.stdout) == {
        "definitions": True,
        "units": True,
        "operations": {
            "reports": {"models": f"{adapters}.models"},
            "sources": {
                "archive-gdp": f"{adapters}.archive_gdp",
                "archive-ons": f"{adapters}.archive_ons",
            },
            "queries": {"resolve": "data_platform_lab.research.contracts_cli.resolve"},
        },
        "adapters": True,
        "commands": {
            command: f"data_platform_pipelines.{ALIASED[lab]}" for command, lab in COMMANDS.items()
        },
    }


def _subprocess(argv: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    source = Path(__file__).resolve().parents[1] / "src"
    environment = {**os.environ, "PYTHONPATH": str(source), "COLUMNS": "1000"}
    environment |= {"PYTHON_COLORS": "0", "NO_COLOR": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    environment.pop("FORCE_COLOR", None)
    return subprocess.run(
        [sys.executable, *argv],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )


_USAGE = re.compile(r"^usage: .*? \[-h\]")


@pytest.mark.parametrize("command", SCRIPTS)
def test_lab_paths_still_run_as_scripts(command: str, tmp_path: Path) -> None:
    result = _subprocess(["-m", f"data_platform_lab.{COMMANDS[command]}", "--help"], tmp_path)
    assert result.returncode == 0, result.stderr
    with _report_environment() as root:
        neutral = _Neutral(root)
        expected = _run(command, ["--help"], neutral)["stdout"]
    actual = _lines(neutral.text(result.stdout))
    # Run as a script, a parser without a program name names the file (or the module).
    assert _USAGE.sub("usage: <prog> [-h]", actual[0]) == _USAGE.sub(
        "usage: <prog> [-h]", expected[0]
    )
    assert actual[1:] == expected[1:]


@pytest.mark.parametrize(
    "argv",
    [
        ["-c", "import data_platform_lab"],
        ["-c", "from data_platform_lab.cli.main import main"],
        ["-m", "data_platform_lab.cli.main", "--help"],
        *(["-c", f"import data_platform_lab.{name}"] for name in sorted(ALIASED)),
        *(["-c", f"import data_platform_lab.{name}"] for name in sorted(DEFERRED)),
        *(
            ["-c", f"import data_platform_pipelines.{ALIASED[lab]}; import data_platform_lab.{lab}"]
            for lab in sorted(ALIASED)
            if lab.endswith("cli")
        ),
    ],
)
def test_lab_paths_import_without_cycles(argv: list[str], tmp_path: Path) -> None:
    result = _subprocess(argv, tmp_path)
    assert result.returncode == 0, result.stderr


def _sections(report: bytes) -> dict[str, Any]:
    value = json.loads(report)
    assert isinstance(value, dict)
    return value


def test_reports_match_the_pre_shim_code() -> None:
    report = pipelines_report()
    frozen = _sections(REPORT)
    actual = _sections(report)
    for section in frozen:
        assert actual[section] == frozen[section], section
    assert report == REPORT


def test_duckdb_reports_match_the_pre_shim_code() -> None:
    for name, version in DUCKDB_VERSIONS.items():
        pytest.importorskip(name)
        if importlib.metadata.version(name) != version:
            pytest.skip(f"The frozen Parquet bytes are {name} {version}'s.")
    report = duckdb_report()
    frozen = _sections(DUCKDB_REPORT)
    actual = _sections(report)
    for section in frozen:
        assert actual[section] == frozen[section], section
    assert report == DUCKDB_REPORT
