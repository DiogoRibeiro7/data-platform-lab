"""The lab's aliases of data-platform-lakehouse v0.2.0 keep their behaviour (ADR 0004).

The lab modules listed under data-platform-lakehouse v0.2.0 in
``docs/architecture/deprecations.md`` are now the lakehouse modules. These tests show that:

* every module lakehouse 0.2.0 copied is, at runtime, the lakehouse module itself, so classes,
  exceptions, module globals and the state the archive keeps (its registries and extension
  points, the CLI operation tables, the registered contract resolver) agree whichever path a
  caller imports, and an attribute patched through the lab path reaches the lakehouse code;
* every public name each of those modules exposed before the change is still exposed;
* the lab and the lakehouse register the same v1 model definitions and manifest parser, the lab's
  package root still registers its research-data operations and raw contract resolver, and the
  lab's definition builders still build exactly the lakehouse's frozen v1 table;
* the help texts and JSON output of the raw-data, raw-inventory, generic-curate, research-data and
  partitioned-data commands over a temporary local cache and archive, catalogue identities and
  ``describe()`` outputs from synthetic fixtures, and the arguments the Iceberg catalogue passes to
  PyIceberg are the bytes the pre-shim code produced.

The frozen names and bytes below were derived from the pre-shim code at ``f3e6bb3`` (the lab's
connectors 0.2.0 branch, before this change) by running the helpers in this file against it, in
its own environment, not written by hand. Public names are the names without a leading
underscore that a module has when imported alone in a fresh interpreter, less the names its
source binds by importing from the standard library. The part of the report whose bytes depend
on the Parquet writers (DuckDB 2.0.1 and pyarrow 26.0.1, the lock's) is compared only under
those versions. Every fixture is synthetic; no settings file is read.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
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
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, BinaryIO
from unittest.mock import patch

import pytest

# This module checks the deprecated lab paths themselves, so it imports them on purpose.
pytestmark = pytest.mark.filterwarnings(
    "ignore::data_platform_lab._deprecation.LabAliasDeprecationWarning"
)

# Lab module -> the lakehouse module that is now its code.
ALIASED = {
    "research.raw": "raw.mirror",
    "research.raw_extensions": "raw.extensions",
    "research.raw_cli": "raw.cli",
    "research.inventory": "raw.inventory",
    "research.inventory_cli": "raw.inventory_cli",
    "research.registry": "archive.registry",
    "research.catalog": "archive.catalogue",
    "curation.generic": "curation.generic",
    "curation.generic_cli": "curation.cli",
    "research.generic_archive": "archive.generic",
    "research.cli": "archive.cli",
    "research.partitioned": "archive.partitioned",
    "research.partitioned_cli": "archive.partitioned_cli",
    "iceberg.catalog": "iceberg.catalog",
    "iceberg.store": "iceberg.store",
    "analytical.export": "parquet.export",
    "publishing.source": "archive.source",
}
# Module globals the lab's tests patch through a lab path, and the registry state they replace.
PATCHED = (
    ("research.raw_cli", "S3BlobStore"),
    ("research.inventory_cli", "open_registry_mirror"),
    ("curation.generic_cli", "open_registry_mirror"),
    ("curation.generic_cli", "RawResolver"),
    ("research.cli", "_store"),
    ("research.partitioned_cli", "_store"),
    ("research.partitioned_cli", "tempfile"),
    ("research.catalog", "_read"),
    ("research.catalog", "_MANIFEST_PARSERS"),
    ("research.registry", "MODELS"),
    ("research.registry", "_definitions"),
    ("research.registry", "_units"),
    ("research.raw_extensions", "_resolvers"),
    ("curation.generic", "import_module"),
    ("research.generic_archive", "import_module"),
    ("research.partitioned", "import_module"),
    ("iceberg.catalog", "import_module"),
    ("analytical.export", "import_module"),
    ("publishing.source", "DataCatalog"),
    ("publishing.source", "read_parquet_rows"),
    ("publishing.source", "resolve_object_store"),
)
# The lab's command names -> the module whose ``main`` each one runs.
COMMANDS = {
    "raw-data": "research.raw_cli",
    "raw-inventory": "research.inventory_cli",
    "generic-curate": "curation.generic_cli",
    "research-data": "research.cli",
    "partitioned-data": "research.partitioned_cli",
}


def _lab(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lab.{name}")


def _lakehouse(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lakehouse.{name}")


# ---------------------------------------------------------------------------
# The helpers that produced the frozen reports from the pre-shim code
# ---------------------------------------------------------------------------

CLI_ENVIRONMENT = {"COLUMNS": "1000", "PYTHON_COLORS": "0", "NO_COLOR": "1", "FORCE_COLOR": None}
"""Process settings while a command runs: argparse never wraps and never uses colour."""
PROG = "research-data"
"""The research-data parser takes its program name from the process; the report fixes it."""
COMMIT = "a" * 40
_CHOICES = re.compile(r"\(choose from (?P<choices>.*)\)$")
_TEMPORARY = re.compile(r'<tmp>[^"\s]*')
_ROOTS: list[str] = []


def _clean(text: str) -> str:
    """``text`` with the report's temporary root as ``<tmp>`` and ``/`` after it."""
    for root in _ROOTS:
        text = text.replace(json.dumps(root)[1:-1], "<tmp>").replace(root, "<tmp>")
    return _TEMPORARY.sub(lambda match: match[0].replace("\\\\", "/").replace("\\", "/"), text)


def _lines(text: str) -> list[str]:
    """``text`` as lines, with each argparse usage on one line and invalid choices unquoted.

    Python versions wrap a long usage differently, and Python 3.12 stopped quoting the choices
    of an invalid-choice error. Neither comes from the commands, so neither is frozen; every
    other character is.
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


def _value(value: object) -> Any:
    """``value`` as JSON data, in its own key order, with temporary paths cleaned."""
    return _cleaned(json.loads(json.dumps(value, default=str)))


def _cleaned(data: Any) -> Any:
    if isinstance(data, str):
        return _clean(data)
    if isinstance(data, list):
        return [_cleaned(item) for item in data]
    if isinstance(data, dict):
        return {_clean(key): _cleaned(item) for key, item in data.items()}
    return data


def _outcome(call: Callable[[], object]) -> Any:
    try:
        value = call()
    except Exception as error:
        return f"{type(error).__name__}: {_clean(str(error))}"
    return _value(value)


@contextlib.contextmanager
def _report_environment() -> Iterator[Path]:
    """A temporary root, fixed CLI settings and program name, restored afterwards."""
    saved = {name: os.environ.get(name) for name in CLI_ENVIRONMENT}
    argv0 = sys.argv[0]
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        _ROOTS[:] = sorted({directory, str(root)}, key=len, reverse=True)
        try:
            for name, value in CLI_ENVIRONMENT.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            sys.argv[0] = PROG
            yield root
        finally:
            sys.argv[0] = argv0
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            _ROOTS.clear()


def _run(command: str, argv: list[str], environ: Mapping[str, str] | None = None) -> Any:
    """Exit code, standard output and standard error of one command, as lines."""
    main = _lab(COMMANDS[command]).main
    out, err = io.StringIO(), io.StringIO()
    code: object = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            main(argv, environ={} if environ is None else dict(environ))
        except SystemExit as exit:
            code = exit.code
        except Exception as error:
            code = f"{type(error).__name__}: {_clean(str(error))}"
    stdout, stderr = _clean(out.getvalue()), _clean(err.getvalue())
    if command == "research-data":
        # Its parser names the running program; Python 3.14 names a module run with -m (as
        # pytest is) after the interpreter, whatever argv[0] is. The report fixes the name.
        prog = argparse.ArgumentParser().prog
        if prog != PROG:
            stdout = stdout.replace(f"usage: {prog} ", f"usage: {PROG} ")
            stderr = stderr.replace(f"usage: {prog} ", f"usage: {PROG} ")
            stderr = stderr.replace(f"{prog}: error: ", f"{PROG}: error: ")
    return {"exit": code, "stdout": _lines(stdout), "stderr": _lines(stderr)}


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _cache_object(cache: Path, payload: bytes, stored: bytes | None = None) -> tuple[str, int]:
    """Put ``stored`` (``payload`` by default) in a raw cache under ``payload``'s key."""
    digest = _sha(payload)
    target = cache / "sha256" / digest
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload if stored is None else stored)
    return digest, len(payload)


def _write_json(path: Path, value: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, sort_keys=True).encode("utf-8"))
    return path


def _registry_documents(
    root: Path, files: list[tuple[str, str, bytes]], datasets: tuple[str, ...]
) -> tuple[Path, Path]:
    """A pinned inventory manifest and registry catalogue for ``files`` in ``datasets``."""
    entries = []
    for dataset, name, payload in files:
        digest = _sha(payload)
        entries.append(
            {
                "dataset_id": dataset,
                "path": f"datasets/{dataset}/raw/{name}",
                "sha256": digest,
                "bytes": len(payload),
                "key": f"sha256/{digest}",
            }
        )
    manifest = _write_json(
        root / "inventory.json",
        {"commit": COMMIT, "key_format": "sha256/<sha256 of the file bytes>", "files": entries},
    )
    catalog = _write_json(
        root / "registry-catalog.json",
        {
            "schema_version": 1,
            "datasets": [
                {
                    "id": dataset,
                    "path": f"datasets/{dataset}",
                    "title": f"Example {dataset} observations",
                    "description": "Reviewed example values",
                    "snapshot": "2021",
                    "source": {"publisher": "Example publisher", "url": "https://example.org/data"},
                    "license": {
                        "name": "CC BY 4.0",
                        "url": "https://creativecommons.org/licenses/by/4.0/",
                        "redistribution": "allowed",
                    },
                }
                for dataset in datasets
            ],
        },
    )
    return manifest, catalog


class _Mirror:
    """A read-only stand-in mirror that records listings and reads."""

    def __init__(self, objects: dict[str, bytes], listed: dict[str, int] | None = None) -> None:
        self.objects = objects
        self.listed = listed if listed is not None else {k: len(v) for k, v in objects.items()}
        self.calls: list[str] = []

    def list_objects(self, prefix: str = "") -> list[Any]:
        self.calls.append(f"list {prefix}")
        stored = importlib.import_module("data_platform_core.storage.store").StoredObject
        return [stored(key, size) for key, size in self.listed.items() if key.startswith(prefix)]

    @contextlib.contextmanager
    def open_reader(self, key: str) -> Iterator[tuple[int, BinaryIO]]:
        self.calls.append(f"read {key}")
        if key not in self.objects:
            raise FileNotFoundError(key)
        with io.BytesIO(self.objects[key]) as stream:
            yield len(self.objects[key]), stream


def _recipe(root: Path, sources: list[str]) -> Path:
    return _write_json(
        root / "recipe.json",
        {
            "schema_version": 1,
            "tables": [
                {
                    "dataset_id": "example.observations",
                    "sources": sources,
                    "format": "csv",
                    "columns": [
                        {"name": "year", "type": "INTEGER", "nullable": False},
                        {"name": "value", "type": "DOUBLE", "nullable": True},
                    ],
                    "grain": ["year"],
                    "expected_rows": 2,
                }
            ],
        },
    )


def _ons_catalogue(root: Path) -> tuple[dict[str, Any], tuple[Any, ...]]:
    """A synthetic v1 ``ons-pay`` catalogue manifest and its candidate files."""
    catalog, registry = _lab("research.catalog"), _lab("research.registry")
    tables, candidates = [], []
    shapes = (
        ("geography_year", 4, 2022, 2025, ["Local Authority District", "Region"]),
        ("local_authority_yoy", 3, 2023, 2025, ["E06000001"]),
        ("observations", 6, 2022, 2025, ["E06000001", "E12000001"]),
    )
    for name, rows, first, last, geographies in shapes:
        definition = registry.definitions()[f"ons-pay.{name}"]
        payload = f"synthetic stand-in for {name}\n".encode()
        path = root / f"{name}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        metadata = {
            "dataset_id": definition.dataset_id,
            "parquet_sha256": _sha(payload),
            "size_bytes": len(payload),
            "rows": rows,
            "first_year": first,
            "last_year": last,
            "geographies": geographies,
            "columns": registry.columns(definition),
            "grain": list(definition.grain),
        }
        tables.append(metadata)
        candidates.append(catalog.Candidate(metadata, path))
    source = {
        "dataset_id": "ons-gross-median-weekly-pay",
        "registry_commit": COMMIT,
        "manifest_sha256": _sha(b"synthetic registry manifest"),
        "source": {
            "publisher": "Example publisher",
            "url": "https://example.org/pay",
            "snapshot": "2025",
            "retrieved_at": "2025-11-01T00:00:00Z",
        },
        "citation": "Example citation",
        "license_name": "Example licence",
        "license_url": "https://example.org/licence",
        "objects": [
            {
                "path": "datasets/ons-gross-median-weekly-pay/raw/example.csv",
                "sha256": _sha(b"synthetic raw object"),
            }
        ],
    }
    manifest = {
        "schema_version": 1,
        "family": "ons-pay",
        "vintage_sha256": _sha(b"synthetic vintage"),
        "sources": [source],
        "sql_sha256": {},
        "tables": tables,
    }
    return manifest, tuple(candidates)


def _digested(run: dict[str, Any]) -> dict[str, Any]:
    """``run`` with its standard output as a SHA-256, for long outputs shown elsewhere."""
    stdout = "\n".join(run["stdout"])
    return {"exit": run["exit"], "stdout_sha256": _sha(stdout.encode()), "stderr": run["stderr"]}


def _summary(result: dict[str, Any]) -> dict[str, Any]:
    """A publication result with its table descriptions (shown elsewhere) as a SHA-256."""
    tables = _sha(json.dumps(result["tables"], sort_keys=True, default=str).encode())
    return {**{key: value for key, value in result.items() if key != "tables"}, "tables": tables}


def _usage(run: dict[str, Any]) -> dict[str, Any]:
    """A usage error, with the usage line (its parser's help shows it) as a SHA-256."""
    usage = [line for line in run["stderr"] if line.startswith("usage: ")]
    rest = [line for line in run["stderr"] if not line.startswith("usage: ")]
    return {**run, "stderr": rest, "usage_sha256": [_sha(line.encode()) for line in usage]}


def _keys(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())


def _raw_report(root: Path) -> dict[str, Any]:
    raw = _lab("research.raw")
    cache = root / "raw-cache"
    payload = b"year,value\n2020,1.5\n"
    digest, size = _cache_object(cache, payload)
    corrupt, corrupt_size = _cache_object(cache, b"corrupt me\n", b"corrupt it\n")
    missing = _sha(b"never cached")
    base = ["--cache-root", str(cache)]
    pin = raw.RawPin(digest, size)
    mirror = _Mirror({pin.key: payload})
    remote = raw.RawResolver(root / "remote-cache", mirror_factory=lambda: mirror)
    short = raw.RawResolver(root / "short-cache", mirror_factory=lambda: _Mirror({pin.key: b"x"}))
    staged: list[bytes] = []
    return {
        "resolve": _run("raw-data", ["--sha256", digest, "--size-bytes", str(size), *base]),
        "replay": _run("raw-data", ["--sha256", digest, "--size-bytes", str(size), *base]),
        "wrong_size": _run("raw-data", ["--sha256", digest, "--size-bytes", "3", *base]),
        "corrupt": _run(
            "raw-data", ["--sha256", corrupt, "--size-bytes", str(corrupt_size), *base]
        ),
        "missing": _run("raw-data", ["--sha256", missing, "--size-bytes", "1", *base]),
        "latest": _run("raw-data", ["--sha256", "latest", "--size-bytes", "1", *base]),
        "r2_without_settings": _run(
            "raw-data", ["--sha256", missing, "--size-bytes", "1", "--backend", "r2", *base]
        ),
        "contract_missing": _run(
            "raw-data",
            ["--contract", str(root / "absent.json"), "--workspace", str(root), *base],
        ),
        "pins": [
            _outcome(lambda: raw.RawPin("A" * 64, 1)),
            _outcome(lambda: raw.RawPin(digest, -1)),
            _outcome(lambda: raw.RawPin(digest, True)),
            _outcome(lambda: raw.RawPin(digest, size).key),
        ],
        "remote": _outcome(lambda: remote.resolve(pin).describe()),
        "remote_replay": _outcome(lambda: remote.resolve(pin).describe()),
        "remote_calls": mirror.calls,
        "remote_short": _outcome(lambda: short.resolve(pin).describe()),
        "offline_miss": _outcome(lambda: raw.RawResolver(root / "empty").resolve(pin)),
        "verify": [
            _outcome(lambda: raw.verify_raw_stream(io.BytesIO(payload), pin, staged.append)),
            _outcome(lambda: raw.verify_raw_stream(io.BytesIO(payload + b"!"), pin)),
            _outcome(lambda: raw.verify_raw_stream(io.BytesIO(payload[:-1]), pin)),
            _outcome(lambda: raw.verify_raw_stream(io.BytesIO(b"x" * size), pin)),
        ],
        "staged": [chunk.decode() for chunk in staged],
        "open_registry_mirror": _outcome(
            lambda: _lab("research.raw_cli").open_registry_mirror(None, None, {}, root=root)
        ),
    }


def _inventory_report(root: Path) -> dict[str, Any]:
    inventory = _lab("research.inventory")
    files = [
        ("example", "2020.csv", b"year,value\n2020,1.5\n"),
        ("example", "2021.csv", b"year,value\n2021,\n"),
        ("other", "values.json", b'[{"year":2020}]'),
    ]
    manifest, catalog = _registry_documents(root / "inventory", files, ("example", "other"))
    objects = {f"sha256/{_sha(payload)}": payload for _, _, payload in files}
    keys = sorted(objects)
    complete = _Mirror(objects)
    partial = _Mirror({key: objects[key] for key in keys[1:]})
    damaged = _Mirror({**objects, keys[0]: b"x" * len(objects[keys[0]])})
    argv = ["--manifest", str(manifest), "--catalog", str(catalog), "--commit", COMMIT]
    runs: dict[str, Any] = {}
    target = "data_platform_lab.research.inventory_cli.open_registry_mirror"
    for name, mirror, extra in (
        ("complete", complete, []),
        ("complete_bytes", complete, ["--verify-bytes"]),
        ("incomplete", partial, []),
        ("damaged_bytes", damaged, ["--verify-bytes"]),
    ):
        with patch(target, return_value=mirror) as opened:
            runs[name] = _run("raw-inventory", [*argv, *extra, "--r2-bucket", "example"])
            runs[f"{name}_open"] = _value(
                [[list(call.args[:2]), sorted(call.kwargs)] for call in opened.call_args_list]
            )
        runs[f"{name}_calls"] = mirror.calls
    wrong = ["--manifest", str(manifest), "--catalog", str(catalog), "--commit", "b" * 40]
    trusted = inventory.read_inventory(manifest, catalog, expected_commit=COMMIT)
    return {
        **runs,
        "settings_missing": _run("raw-inventory", argv),
        "wrong_commit": _run("raw-inventory", wrong),
        "inventory": _value(dataclasses.asdict(trusted)),
        "reconcile": _outcome(lambda: inventory.reconcile(trusted, _Mirror(objects))),
        "reconcile_bytes": _outcome(
            lambda: inventory.reconcile(trusted, damaged, verify_bytes=True)
        ),
        "short_commit": _outcome(
            lambda: inventory.read_inventory(manifest, catalog, expected_commit="a" * 7)
        ),
    }


def _curation_report(root: Path) -> dict[str, Any]:
    generic = _lab("curation.generic")
    inventory = _lab("research.inventory")
    files = [("example", "observations.csv", b"year,value\n2020,1.5\n2021,\n")]
    folder = root / "curation"
    manifest, catalog = _registry_documents(folder, files, ("example",))
    recipe = _recipe(folder, ["datasets/example/raw/observations.csv"])
    trusted = inventory.read_inventory(manifest, catalog, expected_commit=COMMIT)
    argv = ["--recipe", str(recipe), "--manifest", str(manifest), "--catalog", str(catalog)]
    target = "data_platform_lab.curation.generic_cli.open_registry_mirror"
    with patch(target) as opened:
        plan = _run("generic-curate", [*argv, "--commit", COMMIT, "--backend", "r2", "--plan"])
        opened_calls = len(opened.call_args_list)
    bad = _write_json(folder / "bad-recipe.json", {"schema_version": 1, "tables": []})
    read_plan = dataclasses.asdict(generic.read_plan(recipe, trusted))
    # Lakehouse v0.3.0 adds worksheet selection. Verify the default for CSV before
    # comparing the pre-extraction report, which did not contain this field.
    for table in read_plan["tables"]:
        assert table.pop("sheet") is None
    return {
        "plan": plan,
        "plan_opened_mirror": opened_calls,
        "plan_wrong_commit": _run("generic-curate", [*argv, "--commit", "b" * 40, "--plan"]),
        "bad_recipe": _run(
            "generic-curate",
            ["--recipe", str(bad), *argv[2:], "--commit", COMMIT, "--plan"],
        ),
        "no_output_root": _run("generic-curate", [*argv, "--commit", COMMIT]),
        "offline_with_bucket": _run(
            "generic-curate", [*argv, "--commit", COMMIT, "--plan", "--r2-bucket", "example"]
        ),
        "read_plan": _value(read_plan),
        "unknown_source": _outcome(
            lambda: generic.read_plan(_recipe(folder / "unknown", ["datasets/x/raw/y"]), trusted)
        ),
    }


def _catalogue_report(root: Path) -> dict[str, Any]:
    catalog = _lab("research.catalog")
    manifest, candidates = _ons_catalogue(root / "ons-candidates")
    raw = catalog.canonical(manifest)
    identity = catalog.sha256(raw)
    archive_root = root / "archive"
    archive = catalog.LocalBlobStore(archive_root)
    published = catalog.publish_catalogue(archive, manifest, candidates)
    replayed = catalog.publish_catalogue(archive, manifest, candidates)
    entries = catalog.parse_manifest(raw, identity)
    cache = root / "research-cache"
    local = ["--backend", "local", "--archive-root", str(archive_root), "--cache-root", str(cache)]
    (entry,) = [item for item in entries if item.definition.name == "geography_year"]
    pin = [
        "--dataset-id",
        entry.definition.dataset_id,
        "--catalog-sha256",
        identity,
        "--parquet-sha256",
        entry.parquet_sha256,
    ]
    contract = _write_json(
        root / "article-data.json",
        {
            "schema_version": 1,
            "article_id": "example-article",
            "datasets": [
                {
                    "name": "pay",
                    "dataset_id": entry.definition.dataset_id,
                    "catalog_sha256": identity,
                    "parquet_sha256": entry.parquet_sha256,
                    "columns": ["pay_year", "median_area_weekly_pay_gbp"],
                }
            ],
        },
    )
    models = _run("research-data", ["models"])
    stdout = "\n".join(models["stdout"])
    renamed = raw.replace(b'"ons-pay"', b'"ons-pax"')
    unknown = b'{"schema_version":9}\n'
    ons = "ons-pay.observations"
    report: dict[str, Any] = {
        "identity": identity,
        "manifest_bytes": len(raw),
        "describe": [item.describe() for item in entries],
        "published": _summary(published),
        "replayed": _summary(replayed),
        "archive_keys": _keys(archive_root),
        "models": {
            "exit": models["exit"],
            "stderr": models["stderr"],
            "stdout_sha256": _sha(stdout.encode()),
            "dataset_ids": [item["dataset_id"] for item in json.loads(stdout)["models"]],
        },
        "list": _digested(_run("research-data", ["list", *local])),
        "search": _run("research-data", ["search", "--query", "unweighted", *local]),
        "search_none": _run("research-data", ["search", "--query", "absent words", *local]),
        "load": _run("research-data", ["load", *pin, "--column", "pay_year", *local]),
        "cache_keys": _keys(cache),
        "offline_list": _digested(_run("research-data", ["list", "--cache-root", str(cache)])),
        "offline_load": _run("research-data", ["load", *pin, "--cache-root", str(cache)]),
        "resolve": _run("research-data", ["resolve", "--contract", str(contract), *local]),
        "wrong_pin": _run("research-data", ["load", *pin[:-1], "f" * 64, *local]),
        "bad_column": _run("research-data", ["load", *pin, "--column", "nope", *local]),
        "unknown_static": _run(
            "research-data", ["load", "--dataset-id", "ons-pay.unknown", *pin[2:], *local]
        ),
        "include_partitioned": _digested(
            _run("research-data", ["list", "--include-partitioned", *local])
        ),
        "absent_archive": _run(
            "research-data", ["list", "--backend", "local", "--archive-root", str(root / "no")]
        ),
        "r2_without_settings": _run("research-data", ["list", "--backend", "r2"]),
        "offline_apply": _run("research-data", ["archive-ons", "--apply"]),
        "pins": [
            _outcome(lambda: catalog.DatasetPin("Bad", identity, identity).validate()),
            _outcome(lambda: catalog.DatasetPin(ons, "latest", identity).validate()),
            _outcome(lambda: catalog.DatasetPin("ons-pay.unknown", identity, identity).validate()),
            _outcome(lambda: catalog.DatasetPin(ons, identity, identity, ("x",)).validate()),
            _outcome(
                lambda: catalog.DatasetPin(
                    "example.table", identity, identity, ("a",) * 2
                ).validate()
            ),
            _outcome(lambda: entry.pin(("pay_year", "geography"))),
        ],
        "parse_errors": [
            _outcome(lambda: catalog.parse_manifest(raw, "f" * 64)),
            _outcome(lambda: catalog.parse_manifest(renamed, catalog.sha256(renamed))),
            _outcome(lambda: catalog.parse_manifest(unknown, catalog.sha256(unknown))),
        ],
        "offline_catalog": _outcome(lambda: catalog.DataCatalog(root / "empty-cache").list()),
        "keys": [
            catalog._catalog_key(identity),
            catalog._catalog_key(identity, generic=True),
            catalog._artifact_key(entry.parquet_sha256),
        ],
    }
    return report


def _registry_report() -> dict[str, Any]:
    registry = _lab("research.registry")
    definitions = _lab("research.definitions")
    described = definitions.describe_models()
    found = registry.definitions()
    return {
        "dataset_ids": list(found),
        "describe_models_sha256": _sha(json.dumps(described, sort_keys=True).encode()),
        "columns": registry.columns(found["gdp-resilience.country_economy_year"]),
        "definition_columns": definitions.columns(found["ons-pay.observations"]),
        "units": {
            name: definitions.unit(name)
            for name in ("weekly_pay_gbp", "gdp_current_usd", "year", "pay_year", "unknown")
        },
        "names": {key: [item.name, item.layer] for key, item in found.items()},
        "relations": {key: item.postgres_relation for key, item in found.items()},
    }


def _iceberg_report() -> dict[str, Any]:
    catalog, store = _lab("iceberg.catalog"), _lab("iceberg.store")
    calls: list[Any] = []

    def load_catalog(name: str, **properties: str) -> str:
        calls.append([name, properties])
        return "catalog"

    config = catalog.IcebergCatalogConfig(
        "example",
        "postgresql://example@db.example:5432/example",
        "s3://example-warehouse/",
        "http://storage.example:3900",
        "example-key",
        "example",
    )
    target = "data_platform_lab.iceberg.catalog.import_module"
    with patch(target, return_value=SimpleNamespace(load_catalog=load_catalog)):
        built = catalog.build_catalog(config)
    with patch(target, side_effect=ModuleNotFoundError("pyiceberg")):
        missing = _outcome(lambda: catalog.build_catalog(config))
    with patch(target, return_value=SimpleNamespace()):
        incomplete = _outcome(lambda: catalog.build_catalog(config))
    recorded: list[Any] = []

    class _Table:
        def append(self, data: object) -> None:
            recorded.append(["append", data])

    class _Catalog:
        def create_namespace_if_not_exists(self, namespace: tuple[str, ...]) -> None:
            recorded.append(["namespace", list(namespace)])

        def create_table_if_not_exists(self, identifier: str, schema: object) -> str:
            recorded.append(["table", identifier, schema])
            return "created"

        def load_table(self, identifier: str) -> _Table:
            recorded.append(["load", identifier])
            return _Table()

    tables = store.IcebergTableStore(_Catalog())
    return {
        "built": built,
        "calls": calls,
        "missing": missing,
        "incomplete": incomplete,
        "config": dataclasses.asdict(config),
        "dsn": [
            catalog._sqlalchemy_dsn(value)
            for value in ("postgresql://h/d", "postgresql+psycopg://h/d", "sqlite:///x")
        ],
        "ensure": tables.ensure_table("lake.events.daily", "schema"),
        "append": _outcome(lambda: tables.append("lake.events", "rows")),
        "recorded": recorded,
        "namespaces": [
            _outcome(lambda value=value: store.IcebergTableStore._namespace(value))
            for value in ("lake.events", "events", "lake. events", "lake..events", 3)
        ],
        "field": _outcome(lambda: tables.contains_value("lake.events", " ", 1)),
    }


def _source_report(root: Path) -> dict[str, Any]:
    source = _lab("publishing.source")
    pin = ("ons-pay.observations", "f" * 64, "e" * 64)
    return {
        "backend": _outcome(
            lambda: source.source_from_catalog(*pin, backend="s3", cache_root=root)
        ),
        "latest": _outcome(
            lambda: source.source_from_catalog(
                "ons-pay.observations", "latest", "e" * 64, backend="cache", cache_root=root
            )
        ),
        "offline": _outcome(
            lambda: source.source_from_catalog(*pin, backend="cache", cache_root=root)
        ),
        "resolver": _outcome(
            lambda: source.resolve_pinned_source(*pin, backend="cache", cache_root=root)
        ),
        "resolver_cause": _cause(
            lambda: source.resolve_pinned_source(*pin, backend="cache", cache_root=root)
        ),
        "canonical": source.canonical_sha256(("a", "b"), [(1, "x"), (2, None)]),
    }


def _cause(call: Callable[[], object]) -> list[str]:
    try:
        call()
    except Exception as error:
        return [type(error).__name__, type(error.__cause__).__name__]
    return []


def _usage_report(root: Path) -> dict[str, Any]:
    pin = ["--sha256", "f" * 64]
    files = ["--manifest", "m.json", "--catalog", "c.json", "--commit", COMMIT]
    return {
        "raw-data": [
            _usage(_run("raw-data", [])),
            _usage(_run("raw-data", pin)),
            _usage(_run("raw-data", [*pin, "--size-bytes", "1", "--workspace", str(root)])),
            _usage(_run("raw-data", ["--contract", "c.json"])),
            _usage(_run("raw-data", [*pin, "--size-bytes", "1", "--r2-bucket", "example"])),
            _usage(_run("raw-data", [*pin, "--size-bytes", "1", "--backend", "s3"])),
        ],
        "raw-inventory": [
            _usage(_run("raw-inventory", [])),
            _usage(_run("raw-inventory", files[:2])),
        ],
        "generic-curate": [
            _usage(_run("generic-curate", [])),
            _usage(_run("generic-curate", ["--recipe", "r.json", *files, "--backend", "s3"])),
        ],
        "research-data": [
            _usage(_run("research-data", [])),
            _usage(_run("research-data", ["latest"])),
            _usage(_run("research-data", ["load"])),
            _usage(_run("research-data", ["search"])),
            _usage(_run("research-data", ["models", "--apply"])),
            _usage(_run("research-data", ["load", "--include-partitioned"])),
            _usage(_run("research-data", ["archive-generic"])),
            _usage(_run("research-data", ["resolve"])),
            _usage(_run("research-data", ["archive-ons"])),
            _usage(_run("research-data", ["list", "--backend", "s3"])),
            _usage(_run("research-data", ["list", "--back", "local"])),
        ],
        "partitioned-data": [
            _usage(_run("partitioned-data", [])),
            _usage(_run("partitioned-data", ["archive", "--apply"])),
            _usage(_run("partitioned-data", ["archive", "--apply", "--backend", "local"])),
            _usage(_run("partitioned-data", ["archive", "--backend", "local"])),
            _usage(_run("partitioned-data", ["load"])),
            _usage(_run("partitioned-data", ["search"])),
        ],
    }


def lakehouse_report() -> bytes:
    """The driver-free report: help texts, CLI output over temporary data, and values."""
    with _report_environment() as root:
        report = {
            "help": {name: _run(name, ["--help"]) for name in COMMANDS},
            "usage": _usage_report(root),
            "raw": _raw_report(root),
            "inventory": _inventory_report(root),
            "curation": _curation_report(root),
            "catalogue": _catalogue_report(root),
            "registry": _registry_report(),
            "iceberg": _iceberg_report(),
            "source": _source_report(root / "source-cache"),
        }
        return json.dumps(_value(report), indent=1, ensure_ascii=False).encode("utf-8")


def _parquet_files(root: Path) -> dict[str, str]:
    return {key: _sha((root / key).read_bytes()) for key in _keys(root)}


def parquet_report() -> bytes:
    """Curation, generic and partitioned archives and Parquet export, through DuckDB."""
    with _report_environment() as root:
        files = [("example", "observations.csv", b"year,value\n2020,1.5\n2021,\n")]
        manifest, catalog = _registry_documents(root / "registry", files, ("example",))
        recipe = _recipe(root / "registry", ["datasets/example/raw/observations.csv"])
        cache = root / "raw-cache"
        _cache_object(cache, files[0][2])
        silver = root / "silver"
        curate = [
            "--recipe",
            str(recipe),
            "--manifest",
            str(manifest),
            "--catalog",
            str(catalog),
            "--commit",
            COMMIT,
            "--cache-root",
            str(cache),
            "--output-root",
            str(silver),
        ]
        curated = _run("generic-curate", curate)
        replayed = _run("generic-curate", curate)
        digest = json.loads(curated["stdout"][0])["manifest_sha256"]
        batch = [
            "--work-root",
            str(silver),
            "--curation-manifest-sha256",
            digest,
            "--recipe",
            str(recipe),
            "--inventory-manifest",
            str(manifest),
            "--registry-catalog",
            str(catalog),
            "--registry-commit",
            COMMIT,
        ]
        archive = root / "archive"
        research = root / "research-cache"
        local = ["--backend", "local", "--archive-root", str(archive)]
        report: dict[str, Any] = {
            "curate": curated,
            "curate_replay": replayed,
            "silver": _parquet_files(silver),
            "archive_plan": _run("research-data", ["archive-generic", *batch]),
            "archive_apply": _run("research-data", ["archive-generic", *batch, "--apply", *local]),
            "archive_replay": _run("research-data", ["archive-generic", *batch, "--apply", *local]),
        }
        listed = _run("research-data", ["list", *local, "--cache-root", str(research)])
        (table,) = json.loads(listed["stdout"][0])["datasets"]
        pin = [
            "--dataset-id",
            table["dataset_id"],
            "--catalog-sha256",
            table["catalog_sha256"],
            "--parquet-sha256",
            table["parquet_sha256"],
        ]
        partition = [*batch, "--partition", "example.observations=year", "--rows-per-shard", "1"]
        report |= {
            "list": listed,
            "search": _run(
                "research-data",
                ["search", "--query", "example", *local, "--cache-root", str(research)],
            ),
            "load": _run("research-data", ["load", *pin, *local, "--cache-root", str(research)]),
            "partition_plan": _run("partitioned-data", ["archive", *partition]),
            "partition_apply": _run("partitioned-data", ["archive", *partition, "--apply", *local]),
            "partition_replay": _run(
                "partitioned-data", ["archive", *partition, "--apply", *local]
            ),
        }
        partitions = _run(
            "partitioned-data", ["list", *local, "--cache-root", str(root / "partition-cache")]
        )
        (entry,) = json.loads(partitions["stdout"][0])["datasets"]
        selection = [
            "--dataset-id",
            entry["dataset_id"],
            "--catalog-sha256",
            entry["catalog_sha256"],
            "--partition-set-sha256",
            entry["partition_set_sha256"],
        ]
        partition_cache = ["--cache-root", str(root / "partition-cache")]
        source = _lab("publishing.source")
        export = _lab("analytical.export")
        engine = export.AnalyticalEngine.local()
        target = root / "export" / "values.parquet"
        sql = "SELECT 2020::INTEGER AS year, 1.5::DOUBLE AS value UNION ALL SELECT 2021, NULL"
        report |= {
            "partition_list": partitions,
            "partition_search": _run(
                "partitioned-data", ["search", "--query", "year", *local, *partition_cache]
            ),
            "partition_load": _run(
                "partitioned-data",
                ["load", *selection, "--partition-value", "2021", *local, *partition_cache],
            ),
            "partition_offline": _run(
                "partitioned-data",
                ["load", *selection, "--partition-value", "2020", *partition_cache],
            ),
            "combined_list": _run(
                "research-data",
                ["list", "--include-partitioned", *local, "--cache-root", str(research)],
            ),
            "archive": _keys(archive),
            "export": _outcome(lambda: export.export_parquet(engine, sql, (), target).describe()),
            "export_again": _outcome(lambda: export.export_parquet(engine, sql, (), target)),
            "export_file": _sha(target.read_bytes()),
            "source": _outcome(
                lambda: _describe_source(
                    source.source_from_catalog(
                        table["dataset_id"],
                        table["catalog_sha256"],
                        table["parquet_sha256"],
                        backend="cache",
                        cache_root=research,
                    )
                )
            ),
        }
        return json.dumps(_value(report), indent=1, ensure_ascii=False).encode("utf-8")


def _describe_source(result: tuple[Any, int]) -> dict[str, object]:
    table, size = result
    return {
        "dataset_id": table.dataset_id,
        "name": table.name,
        "columns": table.columns,
        "keys": table.keys,
        "catalog_sha256": table.catalog_sha256,
        "parquet_sha256": table.parquet_sha256,
        "rows": [list(row) for row in table.rows],
        "size_bytes": size,
    }


def _lab_builders() -> tuple[dict[str, Any], Callable[[str], str | None]]:
    """The v1 definitions and unit resolver as ``research.definitions`` built them before.

    The body is the module's code at ``f3e6bb3``, indented, from ``ONS`` to ``unit``.
    """
    from data_platform_lab.curation.gdp_silver import (
        EUROSTAT_COLUMNS,
        EUROSTAT_KEY,
        WORLD_BANK_COLUMNS,
        WORLD_BANK_KEY,
    )
    from data_platform_lab.curation.gdp_silver_decode import A10, A64, CWON, WDI
    from data_platform_lab.research.registry import Definition
    from data_platform_lab.serving.gdp_postgres import TABLES

    ONS = "ons-gross-median-weekly-pay"

    def _gdp_gold(
        name: str, description: str, geography: str, sources: tuple[str, ...]
    ) -> Definition:
        spec = TABLES[name]
        return Definition(
            f"gdp-resilience.{name}",
            "gold",
            description,
            spec.columns,
            spec.keys,
            "year",
            geography,
            sources,
            f"dpl_gdp_v1.{name}",
        )

    def _gdp_silver(name: str, source: str, description: str, *, wb: bool) -> Definition:
        return Definition(
            f"gdp-resilience.{name}",
            "silver",
            description,
            WORLD_BANK_COLUMNS if wb else EUROSTAT_COLUMNS,
            tuple((WORLD_BANK_KEY if wb else EUROSTAT_KEY).split(", ")),
            "year",
            "country_iso3" if wb else "geo",
            (source,),
        )

    def _ons(
        name: str,
        fields: str,
        grain: tuple[str, ...],
        geography: str,
        description: str,
        *,
        gold: bool,
    ) -> Definition:
        columns = tuple((item.split(":")[0], item.split(":")[1]) for item in fields.split())
        return Definition(
            f"ons-pay.{name}",
            "gold" if gold else "silver",
            description,
            columns,
            grain,
            "pay_year",
            geography,
            (ONS,),
            f"public.ons_pay_{name}" if gold else None,
        )

    DEFINITIONS = {
        item.dataset_id: item
        for item in (
            _gdp_gold(
                "country_economy_year",
                "GDP, population, real GDP per capita, growth, sector shares and concentration",
                "country_iso3",
                (WDI,),
            ),
            _gdp_gold(
                "country_wealth_year",
                "Real chained wealth per capita, capital components and GDP growth comparison",
                "country_iso3",
                (CWON, WDI),
            ),
            _gdp_gold(
                "eurostat_sector_year",
                "European industry gross value added, hours worked, sector shares and productivity",
                "geo",
                (A10, A64),
            ),
            _gdp_gold(
                "eurostat_concentration_year",
                "European industry concentration HHI, effective sectors and reconciliation residuals",  # noqa: E501
                "geo",
                (A10, A64),
            ),
            _gdp_silver(
                "wdi_observations", WDI, "World Bank WDI GDP and population indicators", wb=True
            ),
            _gdp_silver(
                "cwon_observations", CWON, "World Bank comprehensive wealth indicators", wb=True
            ),
            _gdp_silver(
                "nama_10_a10", A10, "Eurostat A10 gross value added observations", wb=False
            ),
            _gdp_silver("nama_10_a10_e", A10, "Eurostat A10 employment and hours", wb=False),
            _gdp_silver("nama_10_a64", A64, "Eurostat A64 industry national accounts", wb=False),
            _gdp_silver("nama_10_a64_e", A64, "Eurostat A64 employment and hours", wb=False),
            _ons(
                "observations",
                """area_code:VARCHAR area_name:VARCHAR geography:VARCHAR reference_date:DATE
                pay_year:INTEGER weekly_pay_gbp:DOUBLE lci_95_gbp:DOUBLE uci_95_gbp:DOUBLE
                status_code:VARCHAR notes:VARCHAR source_sha256:VARCHAR registry_commit:VARCHAR""",
                ("area_code", "reference_date"),
                "area_code",
                "ONS nominal gross median weekly pay, confidence intervals and suppression flags",
                gold=False,
            ),
            _ons(
                "geography_year",
                """geography:VARCHAR pay_year:INTEGER areas_total:BIGINT areas_with_pay:BIGINT
                areas_without_pay:BIGINT min_area_weekly_pay_gbp:DOUBLE
                median_area_weekly_pay_gbp:DOUBLE max_area_weekly_pay_gbp:DOUBLE
                source_sha256:VARCHAR registry_commit:VARCHAR""",
                ("geography", "pay_year"),
                "geography",
                "Unweighted distributions of area-level weekly pay by geography type; not national pay",  # noqa: E501
                gold=True,
            ),
            _ons(
                "local_authority_yoy",
                """area_code:VARCHAR area_name:VARCHAR reference_date:DATE pay_year:INTEGER
                weekly_pay_gbp:DOUBLE status_code:VARCHAR previous_year:INTEGER
                previous_weekly_pay_gbp:DOUBLE yoy_nominal_pct:DOUBLE
                source_sha256:VARCHAR registry_commit:VARCHAR""",
                ("area_code", "pay_year"),
                "area_code",
                "Local authority nominal weekly pay and adjacent-year percentage changes",
                gold=True,
            ),
        )
    }

    _UNITS = {
        "nominal_gdp_usd": "current_usd",
        "gdp_ppp_intl_dollars": "current_international_dollar_ppp",
        "real_gdp_2015_usd": "constant_2015_usd",
        "population": "persons",
        "nominal_gdp_per_capita_usd": "current_usd_per_capita",
        "gdp_ppp_per_capita_intl_dollars": "current_international_dollar_ppp_per_capita",
        "real_gdp_per_capita_2015_usd": "constant_2015_usd_per_capita",
        "unallocated_pct_gdp": "percentage_points_of_gdp",
        "residual_pct_total": "percentage_points_of_total_gva",
        "gva_share_pct": "percent_of_nominal_gva",
        "nominal_gva_million_eur": "current_million_eur",
        "total_nominal_gva_million_eur": "current_million_eur",
        "reported_total_gva": "current_million_eur",
        "observed_sector_sum": "current_million_eur",
        "real_gva_clv2020_million_eur": "chain_linked_2020_million_eur",
        "hours_thousand": "thousand_hours",
        "real_gva_per_hour_eur": "chain_linked_2020_eur_per_hour",
        "source_decimals": "decimal_places",
        "source_position": "zero_based_index",
        "value": "see_unit_code",
        "lci_95_gbp": "nominal_gbp_per_week",
        "uci_95_gbp": "nominal_gbp_per_week",
        "expected_sectors": "count",
        "partition_rows": "count",
        "observed_sectors": "count",
    }

    def unit(name: str) -> str | None:
        """Describe units conservatively, without guessing currency or price bases."""
        if name in _UNITS:
            return _UNITS[name]
        if name in ("year", "pay_year", "previous_year"):
            return "calendar_year"
        if name.endswith("_pct_gdp"):
            return "percent_gdp"
        if name.endswith("_yoy_pct") or name == "yoy_nominal_pct":
            return "percent_change"
        if name.startswith("hhi"):
            return "dimensionless"
        if name.startswith("effective_"):
            return "effective_sector_count"
        if name.endswith("_pc") or name == "real_wealth_pc_chained_2019_usd":
            return "real_chained_2019_usd_per_capita"
        if name.endswith("weekly_pay_gbp") or name.endswith("area_weekly_pay_gbp"):
            return "nominal_gbp_per_week"
        if name.startswith(("indicators_", "areas_")):
            return "count"
        return None

    return DEFINITIONS, unit


# ---------------------------------------------------------------------------
# Frozen from the pre-shim code
# ---------------------------------------------------------------------------

PUBLIC_NAMES = {
    "research.raw": (
        "RawDataError",
        "RawMirror",
        "RawPin",
        "RawResolver",
        "ResolvedRaw",
        "verify_raw_stream",
    ),
    "research.raw_extensions": (
        "CONTRACT_RESOLVERS",
        "ContractResolver",
        "ExtensionPoint",
        "RawResolver",
        "RegistryError",
        "contract_resolver",
        "register_contract_resolver",
    ),
    "research.raw_cli": (
        "RawMirror",
        "RawPin",
        "RawResolver",
        "S3BlobStore",
        "StorageRole",
        "contract_resolver",
        "default_root",
        "main",
        "open_registry_mirror",
        "resolve_object_store",
    ),
    "research.inventory": (
        "Inventory",
        "InventoryFile",
        "InventoryMirror",
        "RawDataError",
        "RawMirror",
        "RawPin",
        "StorageError",
        "StoredObject",
        "read_inventory",
        "reconcile",
        "verify_raw_stream",
    ),
    "research.inventory_cli": (
        "ConfigurationError",
        "default_root",
        "main",
        "open_registry_mirror",
        "read_inventory",
        "reconcile",
    ),
    "research.registry": (
        "COMMANDS",
        "Definition",
        "ExtensionPoint",
        "MANIFEST_PARSERS",
        "MODELS",
        "RegistryError",
        "UnitResolver",
        "columns",
        "definitions",
        "register_definitions",
    ),
    "research.catalog": (
        "ARTIFACT_PREFIX",
        "BlobStore",
        "CATALOG_PREFIX",
        "COLUMN_NAME",
        "COMMIT",
        "Candidate",
        "DATASET_ID",
        "DataCatalog",
        "DatasetPin",
        "Definition",
        "GENERIC_CATALOG_PREFIX",
        "HASH",
        "LocalBlobStore",
        "MAX_ARTIFACT",
        "MAX_CATALOGUES",
        "MAX_MANIFEST",
        "ManifestParser",
        "RegistryError",
        "ResearchDataError",
        "ResolvedDataset",
        "S3BlobStore",
        "TableEntry",
        "canonical",
        "columns",
        "hash_value",
        "parse_manifest",
        "publish_catalogue",
        "read_file",
        "register_manifest_parser",
        "registry",
        "sha256",
    ),
    "curation.generic": (
        "ADAPTED_FORMATS",
        "Column",
        "Connection",
        "CurationError",
        "Inventory",
        "InventoryFile",
        "Plan",
        "RawResolver",
        "Table",
        "curate",
        "read_plan",
        "validate_silver_rows",
    ),
    "curation.generic_cli": (
        "ConfigurationError",
        "RawMirror",
        "RawResolver",
        "curate",
        "default_root",
        "main",
        "open_registry_mirror",
        "read_inventory",
        "read_plan",
    ),
    "research.generic_archive": (
        "COLUMN_NAME",
        "COMMIT",
        "Candidate",
        "Connection",
        "DATASET_ID",
        "Definition",
        "MAX_ARTIFACT",
        "MAX_MANIFEST",
        "Plan",
        "ResearchDataError",
        "TableEntry",
        "canonical",
        "from_generic",
        "hash_value",
        "parse_generic_manifest",
        "prepare_generic_manifest",
        "read_file",
        "read_inventory",
        "read_plan",
        "register",
        "register_manifest_parser",
        "sha256",
        "validate_silver_rows",
    ),
    "research.cli": (
        "ArchiveSource",
        "BlobStore",
        "CURATED_PREFIX",
        "Candidate",
        "CatalogQuery",
        "ConfigurationError",
        "DataCatalog",
        "DatasetPin",
        "LocalBlobStore",
        "Report",
        "ResearchDataError",
        "StorageRole",
        "canonical",
        "default_root",
        "from_generic",
        "main",
        "parse_manifest",
        "publish_catalogue",
        "register_archive_source",
        "register_catalog_query",
        "register_report",
        "registry",
        "resolve_object_store",
        "sha256",
    ),
    "research.partitioned": (
        "BlobStore",
        "Connection",
        "DEFAULT_ROWS",
        "DataCatalog",
        "MAX_ARTIFACT",
        "MAX_CATALOGUES",
        "MAX_MANIFEST",
        "MAX_SHARDS",
        "MAX_SOURCE_BYTES",
        "PARTITION_PREFIX",
        "PartitionCatalog",
        "PartitionedEntry",
        "Plan",
        "RawPin",
        "ResearchDataError",
        "Shard",
        "Table",
        "TableEntry",
        "canonical",
        "hash_value",
        "parse_generic_manifest",
        "parse_partitioned",
        "prepare_partitioned",
        "publish_partitioned",
        "read_file",
        "sha256",
        "validate_silver_rows",
        "verify_raw_stream",
    ),
    "research.partitioned_cli": (
        "ConfigurationError",
        "DEFAULT_ROWS",
        "MAX_ARTIFACT",
        "MAX_SOURCE_BYTES",
        "PartitionCatalog",
        "canonical",
        "default_root",
        "main",
        "parse_partitioned",
        "prepare_generic_manifest",
        "prepare_partitioned",
        "publish_partitioned",
        "sha256",
    ),
    "iceberg.catalog": (
        "IcebergCatalogConfig",
        "build_catalog",
    ),
    "iceberg.store": (
        "Catalog",
        "IcebergTableStore",
        "Namespace",
    ),
    "analytical.export": (
        "AnalyticalEngine",
        "ExportError",
        "ParquetExport",
        "PublicationError",
        "canonical_sha256",
        "export_parquet",
    ),
    "publishing.source": (
        "DataCatalog",
        "DatasetPin",
        "PublicationError",
        "ResearchDataError",
        "Row",
        "SourceTable",
        "StorageRole",
        "canonical_sha256",
        "canonical_value",
        "read_parquet_rows",
        "resolve_object_store",
        "resolve_pinned_source",
        "source_from_catalog",
    ),
    "research.definitions": (
        "A10",
        "A64",
        "CWON",
        "DEFINITIONS",
        "Definition",
        "EUROSTAT_COLUMNS",
        "EUROSTAT_KEY",
        "ONS",
        "TABLES",
        "WDI",
        "WORLD_BANK_COLUMNS",
        "WORLD_BANK_KEY",
        "columns",
        "describe_models",
        "register",
        "register_definitions",
        "unit",
    ),
}

DROPPED_DEFINITION_NAMES = frozenset(
    {
        "A10",
        "A64",
        "CWON",
        "WDI",
        "EUROSTAT_COLUMNS",
        "EUROSTAT_KEY",
        "WORLD_BANK_COLUMNS",
        "WORLD_BANK_KEY",
        "TABLES",
    }
)
"""Names ``research.definitions`` bound only to build its table; nothing imported them there."""
PRIVATE_NAMES = {
    "research.catalog": ("_artifact_key", "_catalog_key", "_immutable_put", "_read"),
    "research.cli": ("_store",),
    "research.generic_archive": ("_catalog_attribution",),
}
"""Private helpers that lab code outside the copied modules imports through a lab path."""
PARQUET_VERSIONS = {"duckdb": "2.0.1", "pyarrow": "26.0.1"}
"""The Parquet writers (the lock's versions) whose bytes the second report froze."""

REPORT = (
    b'{\n "help": {\n  "raw-data": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab '
    b"raw-data [-h] (--sha256 SHA256 | --contract CONTRACT) [--size-bytes SIZE_BYTES] [--workspace "
    b"WORKSPACE] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-e"
    b'ndpoint R2_ENDPOINT]",\n    "",\n    "options:",\n    "  -h, --help            show this help'
    b' message and exit",\n    "  --sha256 SHA256",\n    "  --contract CONTRACT",\n    "  --size-by'
    b'tes SIZE_BYTES",\n    "  --workspace WORKSPACE",\n    "  --backend {offline,r2}",\n    "  --c'
    b'ache-root CACHE_ROOT",\n    "  --r2-bucket R2_BUCKET",\n    "  --r2-endpoint R2_ENDPOINT"\n  '
    b' ],\n   "stderr": []\n  },\n  "raw-inventory": {\n   "exit": 0,\n   "stdout": [\n    "usage: '
    b"data-platform-lab raw-inventory [-h] --manifest MANIFEST --catalog CATALOG --commit COMMIT [-"
    b'-r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--verify-bytes]",\n    "",\n    "options:"'
    b',\n    "  -h, --help            show this help message and exit",\n    "  --manifest MANIFEST'
    b'",\n    "  --catalog CATALOG",\n    "  --commit COMMIT",\n    "  --r2-bucket R2_BUCKET",\n   '
    b' "  --r2-endpoint R2_ENDPOINT",\n    "  --verify-bytes"\n   ],\n   "stderr": []\n  },\n  "gen'
    b'eric-curate": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab generic-curate '
    b"[-h] --recipe RECIPE --manifest MANIFEST --catalog CATALOG --commit COMMIT [--output-root OUT"
    b"PUT_ROOT] [--plan] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET]"
    b' [--r2-endpoint R2_ENDPOINT]",\n    "",\n    "options:",\n    "  -h, --help            show t'
    b'his help message and exit",\n    "  --recipe RECIPE",\n    "  --manifest MANIFEST",\n    "  -'
    b'-catalog CATALOG",\n    "  --commit COMMIT",\n    "  --output-root OUTPUT_ROOT",\n    "  --pl'
    b'an",\n    "  --backend {offline,r2}",\n    "  --cache-root CACHE_ROOT",\n    "  --r2-bucket R'
    b'2_BUCKET",\n    "  --r2-endpoint R2_ENDPOINT"\n   ],\n   "stderr": []\n  },\n  "research-data'
    b'": {\n   "exit": 0,\n   "stdout": [\n    "usage: research-data [-h] [--backend {offline,local'
    b",r2}] [--archive-root ARCHIVE_ROOT] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-e"
    b"ndpoint R2_ENDPOINT] [--query QUERY] [--include-partitioned] [--dataset-id DATASET_ID] [--cat"
    b"alog-sha256 CATALOG_SHA256] [--parquet-sha256 PARQUET_SHA256] [--column COLUMN] [--contract C"
    b"ONTRACT] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prepared-"
    b"receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--registry-commit REGISTRY_COMMI"
    b"T] [--source-sha256 SOURCE_SHA256] [--curation-manifest-sha256 CURATION_MANIFEST_SHA256] [--r"
    b"ecipe RECIPE] [--inventory-manifest INVENTORY_MANIFEST] [--registry-catalog REGISTRY_CATALOG]"
    b' [--apply] {models,list,search,archive-gdp,archive-ons,archive-generic,load,resolve}",\n    "'
    b'",\n    "Discover, archive and reuse immutable analytical data across articles.",\n    "",\n '
    b'   "positional arguments:",\n    "  {models,list,search,archive-gdp,archive-ons,archive-gener'
    b'ic,load,resolve}",\n    "",\n    "options:",\n    "  -h, --help            show this help mes'
    b'sage and exit",\n    "  --backend {offline,local,r2}",\n    "  --archive-root ARCHIVE_ROOT",'
    b'\n    "  --cache-root CACHE_ROOT",\n    "  --r2-bucket R2_BUCKET",\n    "  --r2-endpoint R2_E'
    b'NDPOINT",\n    "  --query QUERY",\n    "  --include-partitioned",\n    "  --dataset-id DATASE'
    b'T_ID",\n    "  --catalog-sha256 CATALOG_SHA256",\n    "  --parquet-sha256 PARQUET_SHA256",\n '
    b'   "  --column COLUMN",\n    "  --contract CONTRACT",\n    "  --sources SOURCES",\n    "  --h'
    b'andoff-dir HANDOFF_DIR",\n    "  --work-root WORK_ROOT",\n    "  --prepared-receipt PREPARED_'
    b'RECEIPT",\n    "  --vintage-sha256 VINTAGE_SHA256",\n    "  --registry-commit REGISTRY_COMMIT'
    b'",\n    "  --source-sha256 SOURCE_SHA256",\n    "  --curation-manifest-sha256 CURATION_MANIFE'
    b'ST_SHA256",\n    "  --recipe RECIPE",\n    "  --inventory-manifest INVENTORY_MANIFEST",\n    '
    b'"  --registry-catalog REGISTRY_CATALOG",\n    "  --apply"\n   ],\n   "stderr": []\n  },\n  "p'
    b'artitioned-data": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab partitioned'
    b"-data [-h] [--backend {offline,local,r2}] [--archive-root ARCHIVE_ROOT] [--cache-root CACHE_R"
    b"OOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--work-root WORK_ROOT] [--curation-"
    b"manifest-sha256 CURATION_MANIFEST_SHA256] [--recipe RECIPE] [--inventory-manifest INVENTORY_M"
    b"ANIFEST] [--registry-catalog REGISTRY_CATALOG] [--registry-commit REGISTRY_COMMIT] [--partiti"
    b"on TABLE=COLUMN] [--rows-per-shard ROWS_PER_SHARD] [--max-shard-bytes MAX_SHARD_BYTES] [--scr"
    b"atch-root SCRATCH_ROOT] [--query QUERY] [--dataset-id DATASET_ID] [--catalog-sha256 CATALOG_S"
    b"HA256] [--partition-set-sha256 PARTITION_SET_SHA256] [--partition-value PARTITION_VALUE] [--a"
    b'pply] {archive,list,search,load}",\n    "",\n    "positional arguments:",\n    "  {archive,li'
    b'st,search,load}",\n    "",\n    "options:",\n    "  -h, --help            show this help mess'
    b'age and exit",\n    "  --backend {offline,local,r2}",\n    "  --archive-root ARCHIVE_ROOT",\n'
    b'    "  --cache-root CACHE_ROOT",\n    "  --r2-bucket R2_BUCKET",\n    "  --r2-endpoint R2_END'
    b'POINT",\n    "  --work-root WORK_ROOT",\n    "  --curation-manifest-sha256 CURATION_MANIFEST_'
    b'SHA256",\n    "  --recipe RECIPE",\n    "  --inventory-manifest INVENTORY_MANIFEST",\n    "  '
    b'--registry-catalog REGISTRY_CATALOG",\n    "  --registry-commit REGISTRY_COMMIT",\n    "  --p'
    b'artition TABLE=COLUMN",\n    "  --rows-per-shard ROWS_PER_SHARD",\n    "  --max-shard-bytes M'
    b'AX_SHARD_BYTES",\n    "  --scratch-root SCRATCH_ROOT",\n    "  --query QUERY",\n    "  --data'
    b'set-id DATASET_ID",\n    "  --catalog-sha256 CATALOG_SHA256",\n    "  --partition-set-sha256 '
    b'PARTITION_SET_SHA256",\n    "  --partition-value PARTITION_VALUE",\n    "  --apply"\n   ],\n '
    b'  "stderr": []\n  }\n },\n "usage": {\n  "raw-data": [\n   {\n    "exit": 2,\n    "stdout": ['
    b'],\n    "stderr": [\n     "data-platform-lab raw-data: error: one of the arguments --sha256 -'
    b'-contract is required"\n    ],\n    "usage_sha256": [\n     "ddbc979e87aa1325f2fa053ce66e9dc5'
    b'da1c7b5a436965b2d206a8ab52325af1"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n   '
    b' "stderr": [\n     "data-platform-lab raw-data: error: --sha256 requires --size-bytes and exc'
    b'ludes --workspace."\n    ],\n    "usage_sha256": [\n     "ddbc979e87aa1325f2fa053ce66e9dc5da1'
    b'c7b5a436965b2d206a8ab52325af1"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "s'
    b'tderr": [\n     "data-platform-lab raw-data: error: --sha256 requires --size-bytes and exclud'
    b'es --workspace."\n    ],\n    "usage_sha256": [\n     "ddbc979e87aa1325f2fa053ce66e9dc5da1c7b'
    b'5a436965b2d206a8ab52325af1"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stde'
    b'rr": [\n     "data-platform-lab raw-data: error: --contract requires --workspace and excludes'
    b' --size-bytes."\n    ],\n    "usage_sha256": [\n     "ddbc979e87aa1325f2fa053ce66e9dc5da1c7b5'
    b'a436965b2d206a8ab52325af1"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stder'
    b'r": [\n     "data-platform-lab raw-data: error: R2 location settings require --backend r2."\n'
    b'    ],\n    "usage_sha256": [\n     "ddbc979e87aa1325f2fa053ce66e9dc5da1c7b5a436965b2d206a8ab'
    b'52325af1"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "data'
    b"-platform-lab raw-data: error: argument --backend: invalid choice: 's3' (choose from offline,"
    b' r2)"\n    ],\n    "usage_sha256": [\n     "ddbc979e87aa1325f2fa053ce66e9dc5da1c7b5a436965b2d'
    b'206a8ab52325af1"\n    ]\n   }\n  ],\n  "raw-inventory": [\n   {\n    "exit": 2,\n    "stdout"'
    b': [],\n    "stderr": [\n     "data-platform-lab raw-inventory: error: the following arguments'
    b' are required: --manifest, --catalog, --commit"\n    ],\n    "usage_sha256": [\n     "6e38ba3'
    b'ea56cefff53ee298c033ff881e16cd4c9c3de512d6d43cea37a945483"\n    ]\n   },\n   {\n    "exit": 2'
    b',\n    "stdout": [],\n    "stderr": [\n     "data-platform-lab raw-inventory: error: the foll'
    b'owing arguments are required: --catalog, --commit"\n    ],\n    "usage_sha256": [\n     "6e38'
    b'ba3ea56cefff53ee298c033ff881e16cd4c9c3de512d6d43cea37a945483"\n    ]\n   }\n  ],\n  "generic-'
    b'curate": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "data-platform-lab'
    b" generic-curate: error: the following arguments are required: --recipe, --manifest, --catalog"
    b', --commit"\n    ],\n    "usage_sha256": [\n     "8c588ba9248578e8307217b859d3a17acf8cd190882'
    b'701ebfd3bfe355370a708"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": '
    b"[\n     \"data-platform-lab generic-curate: error: argument --backend: invalid choice: 's3' "
    b'(choose from offline, r2)"\n    ],\n    "usage_sha256": [\n     "8c588ba9248578e8307217b859d3'
    b'a17acf8cd190882701ebfd3bfe355370a708"\n    ]\n   }\n  ],\n  "research-data": [\n   {\n    "ex'
    b'it": 2,\n    "stdout": [],\n    "stderr": [\n     "research-data: error: the following argume'
    b'nts are required: operation"\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d819337b0a13'
    b'6165245d026385987363eeacd65970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": []'
    b',\n    "stderr": [\n     "research-data: error: argument operation: invalid choice: \'latest'
    b"' (choose from models, list, search, archive-gdp, archive-ons, archive-generic, load, resolve"
    b')"\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d819337b0a136165245d026385987363eeacd6'
    b'5970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "'
    b'research-data: error: Select the exact dataset, catalogue and artifact SHA-256."\n    ],\n   '
    b' "usage_sha256": [\n     "83df92ed965d67d819337b0a136165245d026385987363eeacd65970c13646ab"\n'
    b'    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "research-data: '
    b'error: Supply a nonempty --query."\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d81933'
    b'7b0a136165245d026385987363eeacd65970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdou'
    b't": [],\n    "stderr": [\n     "research-data: error: --apply is only for verified archival o'
    b'perations."\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d819337b0a136165245d026385987'
    b'363eeacd65970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": '
    b'[\n     "research-data: error: --include-partitioned is only for list or search."\n    ],\n  '
    b'  "usage_sha256": [\n     "83df92ed965d67d819337b0a136165245d026385987363eeacd65970c13646ab"'
    b'\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "research-data'
    b': error: Select the generic curation manifest and exact trusted inputs."\n    ],\n    "usage_'
    b'sha256": [\n     "83df92ed965d67d819337b0a136165245d026385987363eeacd65970c13646ab"\n    ]\n '
    b'  },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "research-data: error: S'
    b'elect an article --contract."\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d819337b0a1'
    b'36165245d026385987363eeacd65970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": ['
    b'],\n    "stderr": [\n     "research-data: error: Select the exact ONS curation root and regis'
    b'try/source pins."\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d819337b0a136165245d026'
    b'385987363eeacd65970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "std'
    b"err\": [\n     \"research-data: error: argument --backend: invalid choice: 's3' (choose from "
    b'offline, local, r2)"\n    ],\n    "usage_sha256": [\n     "83df92ed965d67d819337b0a136165245d'
    b'026385987363eeacd65970c13646ab"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "'
    b'stderr": [\n     "research-data: error: unrecognized arguments: --back local"\n    ],\n    "u'
    b'sage_sha256": [\n     "83df92ed965d67d819337b0a136165245d026385987363eeacd65970c13646ab"\n   '
    b' ]\n   }\n  ],\n  "partitioned-data": [\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr'
    b'": [\n     "data-platform-lab partitioned-data: error: the following arguments are required: '
    b'operation"\n    ],\n    "usage_sha256": [\n     "2ac25d654e6b818ac58ac50a435d94a3ec00fd17b48a'
    b'df1d70d235adb09e5313"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": ['
    b'\n     "data-platform-lab partitioned-data: error: --apply requires archive and an explicit l'
    b'ocal or R2 backend."\n    ],\n    "usage_sha256": [\n     "2ac25d654e6b818ac58ac50a435d94a3ec'
    b'00fd17b48adf1d70d235adb09e5313"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "'
    b'stderr": [\n     "data-platform-lab partitioned-data: error: Select the exact verified Silver'
    b' batch and partition columns."\n    ],\n    "usage_sha256": [\n     "2ac25d654e6b818ac58ac50a'
    b'435d94a3ec00fd17b48adf1d70d235adb09e5313"\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": '
    b'[],\n    "stderr": [\n     "data-platform-lab partitioned-data: error: Select the exact verif'
    b'ied Silver batch and partition columns."\n    ],\n    "usage_sha256": [\n     "2ac25d654e6b81'
    b'8ac58ac50a435d94a3ec00fd17b48adf1d70d235adb09e5313"\n    ]\n   },\n   {\n    "exit": 2,\n    '
    b'"stdout": [],\n    "stderr": [\n     "data-platform-lab partitioned-data: error: Select the e'
    b'xact dataset, catalogue and partition-set hashes."\n    ],\n    "usage_sha256": [\n     "2ac2'
    b'5d654e6b818ac58ac50a435d94a3ec00fd17b48adf1d70d235adb09e5313"\n    ]\n   },\n   {\n    "exit"'
    b': 2,\n    "stdout": [],\n    "stderr": [\n     "data-platform-lab partitioned-data: error: Su'
    b'pply a nonempty --query."\n    ],\n    "usage_sha256": [\n     "2ac25d654e6b818ac58ac50a435d9'
    b'4a3ec00fd17b48adf1d70d235adb09e5313"\n    ]\n   }\n  ]\n },\n "raw": {\n  "resolve": {\n   "e'
    b'xit": 0,\n   "stdout": [\n    "{\\"mirror_key\\": \\"sha256/c83cf7a2b0d524685c59b66df806dbe27'
    b'fdb19bdaccb70a3db28de8460475c8a\\", \\"path\\": \\"<tmp>/raw-cache/sha256/c83cf7a2b0d524685c5'
    b'9b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"sha256\\": \\"c83cf7a2b0d524685c59b66df8'
    b'06dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"size_bytes\\": 20, \\"transport\\": \\"cache\\"'
    b'}"\n   ],\n   "stderr": []\n  },\n  "replay": {\n   "exit": 0,\n   "stdout": [\n    "{\\"mirr'
    b'or_key\\": \\"sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"'
    b'path\\": \\"<tmp>/raw-cache/sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460'
    b'475c8a\\", \\"sha256\\": \\"c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a'
    b'\\", \\"size_bytes\\": 20, \\"transport\\": \\"cache\\"}"\n   ],\n   "stderr": []\n  },\n  "w'
    b'rong_size": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "Raw resolution failed; c'
    b'heck the trusted pin, cache and mirror access."\n   ]\n  },\n  "corrupt": {\n   "exit": 1,\n '
    b'  "stdout": [],\n   "stderr": [\n    "Raw resolution failed; check the trusted pin, cache and'
    b' mirror access."\n   ]\n  },\n  "missing": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": ['
    b'\n    "Raw resolution failed; check the trusted pin, cache and mirror access."\n   ]\n  },\n '
    b' "latest": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "Raw resolution failed; ch'
    b'eck the trusted pin, cache and mirror access."\n   ]\n  },\n  "r2_without_settings": {\n   "e'
    b'xit": 1,\n   "stdout": [],\n   "stderr": [\n    "Raw resolution failed; check the trusted pin'
    b', cache and mirror access."\n   ]\n  },\n  "contract_missing": {\n   "exit": 1,\n   "stdout":'
    b' [],\n   "stderr": [\n    "Raw resolution failed; check the trusted pin, cache and mirror acc'
    b'ess."\n   ]\n  },\n  "pins": [\n   "RawDataError: Expected a lowercase SHA-256 digest.",\n   '
    b'"RawDataError: Expected a nonnegative integer file size.",\n   "RawDataError: Expected a nonn'
    b'egative integer file size.",\n   "sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28'
    b'de8460475c8a"\n  ],\n  "remote": {\n   "sha256": "c83cf7a2b0d524685c59b66df806dbe27fdb19bdacc'
    b'b70a3db28de8460475c8a",\n   "size_bytes": 20,\n   "mirror_key": "sha256/c83cf7a2b0d524685c59b'
    b'66df806dbe27fdb19bdaccb70a3db28de8460475c8a",\n   "path": "<tmp>/remote-cache/sha256/c83cf7a2'
    b'b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a",\n   "transport": "r2"\n  },\n  "re'
    b'mote_replay": {\n   "sha256": "c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c'
    b'8a",\n   "size_bytes": 20,\n   "mirror_key": "sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bd'
    b'accb70a3db28de8460475c8a",\n   "path": "<tmp>/remote-cache/sha256/c83cf7a2b0d524685c59b66df80'
    b'6dbe27fdb19bdaccb70a3db28de8460475c8a",\n   "transport": "cache"\n  },\n  "remote_calls": [\n'
    b'   "read sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a"\n  ],\n  "r'
    b'emote_short": "RawDataError: Mirror length does not match the trusted pin.",\n  "offline_miss'
    b'": "RawDataError: Raw object is not in the offline cache.",\n  "verify": [\n   "RawDataError:'
    b' Incomplete write while staging a raw object.",\n   "RawDataError: Raw object length or SHA-2'
    b'56 does not match the trusted pin.",\n   "RawDataError: Raw object length does not match the '
    b'trusted pin.",\n   "RawDataError: Raw object length or SHA-256 does not match the trusted pin'
    b'."\n  ],\n  "staged": [\n   "year,value\\n2020,1.5\\n"\n  ],\n  "open_registry_mirror": "Conf'
    b'igurationError: Object storage role raw-mirror-read is not usable."\n },\n "inventory": {\n  '
    b'"complete": {\n   "exit": 0,\n   "stdout": [\n    "{\\"all_bytes_verified\\": false, \\"compl'
    b'ete\\": true, \\"complete_dataset_count\\": 2, \\"dataset_count\\": 2, \\"datasets\\": [{\\"a'
    b'll_bytes_verified\\": false, \\"bytes\\": 37, \\"complete\\": true, \\"dataset_id\\": \\"exam'
    b'ple\\", \\"files\\": 2, \\"inputs\\": [{\\"path\\": \\"datasets/example/raw/2020.csv\\", \\"s'
    b'ha256\\": \\"c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"size_byt'
    b'es\\": 20, \\"status\\": \\"size_matched\\"}, {\\"path\\": \\"datasets/example/raw/2021.csv\\'
    b'", \\"sha256\\": \\"9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"s'
    b'ize_bytes\\": 17, \\"status\\": \\"size_matched\\"}], \\"status_counts\\": {\\"size_matched\\'
    b'": 2}}, {\\"all_bytes_verified\\": false, \\"bytes\\": 15, \\"complete\\": true, \\"dataset_i'
    b'd\\": \\"other\\", \\"files\\": 1, \\"inputs\\": [{\\"path\\": \\"datasets/other/raw/values.j'
    b'son\\", \\"sha256\\": \\"42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90\\",'
    b' \\"size_bytes\\": 15, \\"status\\": \\"size_matched\\"}], \\"status_counts\\": {\\"size_matc'
    b'hed\\": 1}}], \\"expected_catalog_sha256\\": \\"d8c0df1276bab2e9db6d3069701db081fb14849bdada6'
    b'eedfb6bb06a7c1f84c7\\", \\"expected_manifest_sha256\\": \\"c40c1bca1bd00df2ceed465985be6b1d05'
    b'46e1ab15a1d2254fa1718fb329e705\\", \\"expected_unique_bytes\\": 52, \\"file_count\\": 3, \\"o'
    b'bject_status_counts\\": {\\"size_matched\\": 3}, \\"objects\\": [{\\"expected_bytes\\": 15, '
    b'\\"key\\": \\"sha256/42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90\\", \\"'
    b'listed_bytes\\": 15, \\"status\\": \\"size_matched\\"}, {\\"expected_bytes\\": 17, \\"key\\":'
    b' \\"sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"listed_byt'
    b'es\\": 17, \\"status\\": \\"size_matched\\"}, {\\"expected_bytes\\": 20, \\"key\\": \\"sha256'
    b'/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"listed_bytes\\": 20,'
    b' \\"status\\": \\"size_matched\\"}], \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaa\\", \\"schema_version\\": 1, \\"unique_object_count\\": 3, \\"unreferenced_mirror_'
    b'objects\\": 0, \\"verification_mode\\": \\"listing_size\\"}"\n   ],\n   "stderr": []\n  },\n '
    b' "complete_open": [\n   [\n    [\n     "example",\n     null\n    ],\n    [\n     "root"\n   '
    b' ]\n   ]\n  ],\n  "complete_calls": [\n   "list sha256",\n   "list sha256",\n   "read sha256/'
    b'42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90",\n   "read sha256/9731ea5c3'
    b'198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268",\n   "read sha256/c83cf7a2b0d524685c'
    b'59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a"\n  ],\n  "complete_bytes": {\n   "exit": 0,\n'
    b'   "stdout": [\n    "{\\"all_bytes_verified\\": true, \\"complete\\": true, \\"complete_datas'
    b'et_count\\": 2, \\"dataset_count\\": 2, \\"datasets\\": [{\\"all_bytes_verified\\": true, \\"'
    b'bytes\\": 37, \\"complete\\": true, \\"dataset_id\\": \\"example\\", \\"files\\": 2, \\"input'
    b's\\": [{\\"path\\": \\"datasets/example/raw/2020.csv\\", \\"sha256\\": \\"c83cf7a2b0d524685c5'
    b'9b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"size_bytes\\": 20, \\"status\\": \\"veri'
    b'fied\\"}, {\\"path\\": \\"datasets/example/raw/2021.csv\\", \\"sha256\\": \\"9731ea5c3198aafd'
    b'ac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"size_bytes\\": 17, \\"status\\": \\"v'
    b'erified\\"}], \\"status_counts\\": {\\"verified\\": 2}}, {\\"all_bytes_verified\\": true, \\"'
    b'bytes\\": 15, \\"complete\\": true, \\"dataset_id\\": \\"other\\", \\"files\\": 1, \\"inputs'
    b'\\": [{\\"path\\": \\"datasets/other/raw/values.json\\", \\"sha256\\": \\"42c9fbc249344066332'
    b'33845265f7d557c6e0d25864ef5251428f933da830c90\\", \\"size_bytes\\": 15, \\"status\\": \\"veri'
    b'fied\\"}], \\"status_counts\\": {\\"verified\\": 1}}], \\"expected_catalog_sha256\\": \\"d8c0'
    b'df1276bab2e9db6d3069701db081fb14849bdada6eedfb6bb06a7c1f84c7\\", \\"expected_manifest_sha256'
    b'\\": \\"c40c1bca1bd00df2ceed465985be6b1d0546e1ab15a1d2254fa1718fb329e705\\", \\"expected_uniq'
    b'ue_bytes\\": 52, \\"file_count\\": 3, \\"object_status_counts\\": {\\"verified\\": 3}, \\"obj'
    b'ects\\": [{\\"expected_bytes\\": 15, \\"key\\": \\"sha256/42c9fbc24934406633233845265f7d557c6'
    b'e0d25864ef5251428f933da830c90\\", \\"listed_bytes\\": 15, \\"status\\": \\"verified\\"}, {\\"'
    b'expected_bytes\\": 17, \\"key\\": \\"sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b'
    b'678e82338a92268\\", \\"listed_bytes\\": 17, \\"status\\": \\"verified\\"}, {\\"expected_bytes'
    b'\\": 20, \\"key\\": \\"sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8'
    b'a\\", \\"listed_bytes\\": 20, \\"status\\": \\"verified\\"}], \\"registry_commit\\": \\"aaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\", \\"schema_version\\": 1, \\"unique_object_count\\": 3'
    b', \\"unreferenced_mirror_objects\\": 0, \\"verification_mode\\": \\"sha256\\"}"\n   ],\n   "s'
    b'tderr": []\n  },\n  "complete_bytes_open": [\n   [\n    [\n     "example",\n     null\n    ],'
    b'\n    [\n     "root"\n    ]\n   ]\n  ],\n  "complete_bytes_calls": [\n   "list sha256",\n   "'
    b'list sha256",\n   "read sha256/42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c'
    b'90",\n   "read sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268",\n   '
    b'"read sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a"\n  ],\n  "inco'
    b'mplete": {\n   "exit": 2,\n   "stdout": [\n    "{\\"all_bytes_verified\\": false, \\"complete'
    b'\\": false, \\"complete_dataset_count\\": 1, \\"dataset_count\\": 2, \\"datasets\\": [{\\"all'
    b'_bytes_verified\\": false, \\"bytes\\": 37, \\"complete\\": true, \\"dataset_id\\": \\"exampl'
    b'e\\", \\"files\\": 2, \\"inputs\\": [{\\"path\\": \\"datasets/example/raw/2020.csv\\", \\"sha'
    b'256\\": \\"c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"size_bytes'
    b'\\": 20, \\"status\\": \\"size_matched\\"}, {\\"path\\": \\"datasets/example/raw/2021.csv\\",'
    b' \\"sha256\\": \\"9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"siz'
    b'e_bytes\\": 17, \\"status\\": \\"size_matched\\"}], \\"status_counts\\": {\\"size_matched\\":'
    b' 2}}, {\\"all_bytes_verified\\": false, \\"bytes\\": 15, \\"complete\\": false, \\"dataset_id'
    b'\\": \\"other\\", \\"files\\": 1, \\"inputs\\": [{\\"path\\": \\"datasets/other/raw/values.js'
    b'on\\", \\"sha256\\": \\"42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90\\", '
    b'\\"size_bytes\\": 15, \\"status\\": \\"missing\\"}], \\"status_counts\\": {\\"missing\\": 1}}'
    b'], \\"expected_catalog_sha256\\": \\"d8c0df1276bab2e9db6d3069701db081fb14849bdada6eedfb6bb06a'
    b'7c1f84c7\\", \\"expected_manifest_sha256\\": \\"c40c1bca1bd00df2ceed465985be6b1d0546e1ab15a1d'
    b'2254fa1718fb329e705\\", \\"expected_unique_bytes\\": 52, \\"file_count\\": 3, \\"object_statu'
    b's_counts\\": {\\"missing\\": 1, \\"size_matched\\": 2}, \\"objects\\": [{\\"expected_bytes\\"'
    b': 15, \\"key\\": \\"sha256/42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90\\'
    b'", \\"listed_bytes\\": null, \\"status\\": \\"missing\\"}, {\\"expected_bytes\\": 17, \\"key'
    b'\\": \\"sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"listed'
    b'_bytes\\": 17, \\"status\\": \\"size_matched\\"}, {\\"expected_bytes\\": 20, \\"key\\": \\"sh'
    b'a256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"listed_bytes\\":'
    b' 20, \\"status\\": \\"size_matched\\"}], \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaa\\", \\"schema_version\\": 1, \\"unique_object_count\\": 3, \\"unreferenced_mir'
    b'ror_objects\\": 0, \\"verification_mode\\": \\"listing_size\\"}"\n   ],\n   "stderr": [\n    '
    b'"Registry mirror coverage is incomplete; inspect the JSON report."\n   ]\n  },\n  "incomplete'
    b'_open": [\n   [\n    [\n     "example",\n     null\n    ],\n    [\n     "root"\n    ]\n   ]\n'
    b'  ],\n  "incomplete_calls": [\n   "list sha256"\n  ],\n  "damaged_bytes": {\n   "exit": 2,\n '
    b'  "stdout": [\n    "{\\"all_bytes_verified\\": false, \\"complete\\": false, \\"complete_data'
    b'set_count\\": 1, \\"dataset_count\\": 2, \\"datasets\\": [{\\"all_bytes_verified\\": true, \\'
    b'"bytes\\": 37, \\"complete\\": true, \\"dataset_id\\": \\"example\\", \\"files\\": 2, \\"inpu'
    b'ts\\": [{\\"path\\": \\"datasets/example/raw/2020.csv\\", \\"sha256\\": \\"c83cf7a2b0d524685c'
    b'59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"size_bytes\\": 20, \\"status\\": \\"ver'
    b'ified\\"}, {\\"path\\": \\"datasets/example/raw/2021.csv\\", \\"sha256\\": \\"9731ea5c3198aaf'
    b'dac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"size_bytes\\": 17, \\"status\\": \\"'
    b'verified\\"}], \\"status_counts\\": {\\"verified\\": 2}}, {\\"all_bytes_verified\\": false, '
    b'\\"bytes\\": 15, \\"complete\\": false, \\"dataset_id\\": \\"other\\", \\"files\\": 1, \\"inp'
    b'uts\\": [{\\"path\\": \\"datasets/other/raw/values.json\\", \\"sha256\\": \\"42c9fbc249344066'
    b'33233845265f7d557c6e0d25864ef5251428f933da830c90\\", \\"size_bytes\\": 15, \\"status\\": \\"c'
    b'hecksum_mismatch\\"}], \\"status_counts\\": {\\"checksum_mismatch\\": 1}}], \\"expected_catal'
    b'og_sha256\\": \\"d8c0df1276bab2e9db6d3069701db081fb14849bdada6eedfb6bb06a7c1f84c7\\", \\"expe'
    b'cted_manifest_sha256\\": \\"c40c1bca1bd00df2ceed465985be6b1d0546e1ab15a1d2254fa1718fb329e705'
    b'\\", \\"expected_unique_bytes\\": 52, \\"file_count\\": 3, \\"object_status_counts\\": {\\"ch'
    b'ecksum_mismatch\\": 1, \\"verified\\": 2}, \\"objects\\": [{\\"expected_bytes\\": 15, \\"key'
    b'\\": \\"sha256/42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90\\", \\"listed'
    b'_bytes\\": 15, \\"status\\": \\"checksum_mismatch\\"}, {\\"expected_bytes\\": 17, \\"key\\": '
    b'\\"sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268\\", \\"listed_byte'
    b's\\": 17, \\"status\\": \\"verified\\"}, {\\"expected_bytes\\": 20, \\"key\\": \\"sha256/c83c'
    b'f7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a\\", \\"listed_bytes\\": 20, \\"s'
    b'tatus\\": \\"verified\\"}], \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'a\\", \\"schema_version\\": 1, \\"unique_object_count\\": 3, \\"unreferenced_mirror_objects\\'
    b'": 0, \\"verification_mode\\": \\"sha256\\"}"\n   ],\n   "stderr": [\n    "Registry mirror co'
    b'verage is incomplete; inspect the JSON report."\n   ]\n  },\n  "damaged_bytes_open": [\n   ['
    b'\n    [\n     "example",\n     null\n    ],\n    [\n     "root"\n    ]\n   ]\n  ],\n  "damage'
    b'd_bytes_calls": [\n   "list sha256",\n   "read sha256/42c9fbc24934406633233845265f7d557c6e0d2'
    b'5864ef5251428f933da830c90",\n   "read sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4'
    b'b678e82338a92268",\n   "read sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de846'
    b'0475c8a",\n   "list sha256",\n   "read sha256/42c9fbc24934406633233845265f7d557c6e0d25864ef52'
    b'51428f933da830c90",\n   "read sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e823'
    b'38a92268",\n   "read sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a"'
    b'\n  ],\n  "settings_missing": {\n   "exit": 3,\n   "stdout": [],\n   "stderr": [\n    "Object'
    b" storage role raw-mirror-read is not usable.; missing: DPL_MIRROR_BUCKET, DPL_MIRROR_ENDPOINT"
    b', DPL_MIRROR_ACCESS_KEY_ID, DPL_MIRROR_SECRET_ACCESS_KEY"\n   ]\n  },\n  "wrong_commit": {\n '
    b'  "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "Inventory audit failed; check pinned inp'
    b'uts and private mirror access."\n   ]\n  },\n  "inventory": {\n   "commit": "aaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaa",\n   "manifest_sha256": "c40c1bca1bd00df2ceed465985be6b1d0546e1ab15'
    b'a1d2254fa1718fb329e705",\n   "catalog_sha256": "d8c0df1276bab2e9db6d3069701db081fb14849bdada6'
    b'eedfb6bb06a7c1f84c7",\n   "files": [\n    {\n     "dataset_id": "example",\n     "path": "dat'
    b'asets/example/raw/2020.csv",\n     "pin": {\n      "sha256": "c83cf7a2b0d524685c59b66df806dbe'
    b'27fdb19bdaccb70a3db28de8460475c8a",\n      "size_bytes": 20\n     }\n    },\n    {\n     "dat'
    b'aset_id": "example",\n     "path": "datasets/example/raw/2021.csv",\n     "pin": {\n      "sh'
    b'a256": "9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268",\n      "size_bytes'
    b'": 17\n     }\n    },\n    {\n     "dataset_id": "other",\n     "path": "datasets/other/raw/v'
    b'alues.json",\n     "pin": {\n      "sha256": "42c9fbc24934406633233845265f7d557c6e0d25864ef52'
    b'51428f933da830c90",\n      "size_bytes": 15\n     }\n    }\n   ]\n  },\n  "reconcile": {\n   '
    b'"schema_version": 1,\n   "registry_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",\n   "'
    b'expected_manifest_sha256": "c40c1bca1bd00df2ceed465985be6b1d0546e1ab15a1d2254fa1718fb329e705"'
    b',\n   "expected_catalog_sha256": "d8c0df1276bab2e9db6d3069701db081fb14849bdada6eedfb6bb06a7c1'
    b'f84c7",\n   "verification_mode": "listing_size",\n   "complete": true,\n   "all_bytes_verifie'
    b'd": false,\n   "dataset_count": 2,\n   "complete_dataset_count": 2,\n   "file_count": 3,\n   '
    b'"unique_object_count": 3,\n   "expected_unique_bytes": 52,\n   "object_status_counts": {\n   '
    b' "size_matched": 3\n   },\n   "unreferenced_mirror_objects": 0,\n   "objects": [\n    {\n    '
    b' "key": "sha256/42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90",\n     "exp'
    b'ected_bytes": 15,\n     "listed_bytes": 15,\n     "status": "size_matched"\n    },\n    {\n  '
    b'   "key": "sha256/9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268",\n     "e'
    b'xpected_bytes": 17,\n     "listed_bytes": 17,\n     "status": "size_matched"\n    },\n    {\n'
    b'     "key": "sha256/c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a",\n     '
    b'"expected_bytes": 20,\n     "listed_bytes": 20,\n     "status": "size_matched"\n    }\n   ],'
    b'\n   "datasets": [\n    {\n     "dataset_id": "example",\n     "files": 2,\n     "bytes": 37,'
    b'\n     "complete": true,\n     "all_bytes_verified": false,\n     "status_counts": {\n      "'
    b'size_matched": 2\n     },\n     "inputs": [\n      {\n       "path": "datasets/example/raw/20'
    b'20.csv",\n       "sha256": "c83cf7a2b0d524685c59b66df806dbe27fdb19bdaccb70a3db28de8460475c8a"'
    b',\n       "size_bytes": 20,\n       "status": "size_matched"\n      },\n      {\n       "path'
    b'": "datasets/example/raw/2021.csv",\n       "sha256": "9731ea5c3198aafdac7f528d786d43dcf03cfc'
    b'7972163ba4b678e82338a92268",\n       "size_bytes": 17,\n       "status": "size_matched"\n    '
    b'  }\n     ]\n    },\n    {\n     "dataset_id": "other",\n     "files": 1,\n     "bytes": 15,'
    b'\n     "complete": true,\n     "all_bytes_verified": false,\n     "status_counts": {\n      "'
    b'size_matched": 1\n     },\n     "inputs": [\n      {\n       "path": "datasets/other/raw/valu'
    b'es.json",\n       "sha256": "42c9fbc24934406633233845265f7d557c6e0d25864ef5251428f933da830c90'
    b'",\n       "size_bytes": 15,\n       "status": "size_matched"\n      }\n     ]\n    }\n   ]\n'
    b'  },\n  "reconcile_bytes": {\n   "schema_version": 1,\n   "registry_commit": "aaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaa",\n   "expected_manifest_sha256": "c40c1bca1bd00df2ceed465985be6b1d'
    b'0546e1ab15a1d2254fa1718fb329e705",\n   "expected_catalog_sha256": "d8c0df1276bab2e9db6d306970'
    b'1db081fb14849bdada6eedfb6bb06a7c1f84c7",\n   "verification_mode": "sha256",\n   "complete": f'
    b'alse,\n   "all_bytes_verified": false,\n   "dataset_count": 2,\n   "complete_dataset_count": '
    b'1,\n   "file_count": 3,\n   "unique_object_count": 3,\n   "expected_unique_bytes": 52,\n   "o'
    b'bject_status_counts": {\n    "checksum_mismatch": 1,\n    "verified": 2\n   },\n   "unreferen'
    b'ced_mirror_objects": 0,\n   "objects": [\n    {\n     "key": "sha256/42c9fbc24934406633233845'
    b'265f7d557c6e0d25864ef5251428f933da830c90",\n     "expected_bytes": 15,\n     "listed_bytes": '
    b'15,\n     "status": "checksum_mismatch"\n    },\n    {\n     "key": "sha256/9731ea5c3198aafda'
    b'c7f528d786d43dcf03cfc7972163ba4b678e82338a92268",\n     "expected_bytes": 17,\n     "listed_b'
    b'ytes": 17,\n     "status": "verified"\n    },\n    {\n     "key": "sha256/c83cf7a2b0d524685c5'
    b'9b66df806dbe27fdb19bdaccb70a3db28de8460475c8a",\n     "expected_bytes": 20,\n     "listed_byt'
    b'es": 20,\n     "status": "verified"\n    }\n   ],\n   "datasets": [\n    {\n     "dataset_id"'
    b': "example",\n     "files": 2,\n     "bytes": 37,\n     "complete": true,\n     "all_bytes_ve'
    b'rified": true,\n     "status_counts": {\n      "verified": 2\n     },\n     "inputs": [\n    '
    b'  {\n       "path": "datasets/example/raw/2020.csv",\n       "sha256": "c83cf7a2b0d524685c59b'
    b'66df806dbe27fdb19bdaccb70a3db28de8460475c8a",\n       "size_bytes": 20,\n       "status": "ve'
    b'rified"\n      },\n      {\n       "path": "datasets/example/raw/2021.csv",\n       "sha256":'
    b' "9731ea5c3198aafdac7f528d786d43dcf03cfc7972163ba4b678e82338a92268",\n       "size_bytes": 17'
    b',\n       "status": "verified"\n      }\n     ]\n    },\n    {\n     "dataset_id": "other",\n'
    b'     "files": 1,\n     "bytes": 15,\n     "complete": false,\n     "all_bytes_verified": fals'
    b'e,\n     "status_counts": {\n      "checksum_mismatch": 1\n     },\n     "inputs": [\n      {'
    b'\n       "path": "datasets/other/raw/values.json",\n       "sha256": "42c9fbc2493440663323384'
    b'5265f7d557c6e0d25864ef5251428f933da830c90",\n       "size_bytes": 15,\n       "status": "chec'
    b'ksum_mismatch"\n      }\n     ]\n    }\n   ]\n  },\n  "short_commit": "RawDataError: Select a'
    b'n independently trusted full registry commit."\n },\n "curation": {\n  "plan": {\n   "exit": '
    b'0,\n   "stdout": [\n    "{\\"recipe_sha256\\": \\"b31fadd9b65590e862b2850db52582968e7c599da3a'
    b'e39fb5a5a53d7931b7fa5\\", \\"registry_commit\\": \\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'\\", \\"tables\\": [\\"example.observations\\"], \\"writes\\": false}"\n   ],\n   "stderr": ['
    b']\n  },\n  "plan_opened_mirror": 0,\n  "plan_wrong_commit": {\n   "exit": 1,\n   "stdout": []'
    b',\n   "stderr": [\n    "Curation failed; check recipe, input integrity, schema and output roo'
    b't."\n   ]\n  },\n  "bad_recipe": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "Cur'
    b'ation failed; check recipe, input integrity, schema and output root."\n   ]\n  },\n  "no_outp'
    b'ut_root": {\n   "exit": 2,\n   "stdout": [],\n   "stderr": [\n    "usage: data-platform-lab g'
    b"eneric-curate [-h] --recipe RECIPE --manifest MANIFEST --catalog CATALOG --commit COMMIT [--o"
    b"utput-root OUTPUT_ROOT] [--plan] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-buc"
    b'ket R2_BUCKET] [--r2-endpoint R2_ENDPOINT]",\n    "data-platform-lab generic-curate: error: S'
    b'elect an output root for curation."\n   ]\n  },\n  "offline_with_bucket": {\n   "exit": 2,\n '
    b'  "stdout": [],\n   "stderr": [\n    "usage: data-platform-lab generic-curate [-h] --recipe R'
    b"ECIPE --manifest MANIFEST --catalog CATALOG --commit COMMIT [--output-root OUTPUT_ROOT] [--pl"
    b"an] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint"
    b' R2_ENDPOINT]",\n    "data-platform-lab generic-curate: error: R2 location settings require -'
    b'-backend r2."\n   ]\n  },\n  "read_plan": {\n   "inventory": {\n    "commit": "aaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaa",\n    "manifest_sha256": "68be041d5975a113e73b38e1ee9fbc44b0f1e51'
    b'df8f2fc3116de85fa099c0640",\n    "catalog_sha256": "b75bbf47839f41656f21d9e4db9296f71ec41705c'
    b'c38fc58fd868f45c248386e",\n    "files": [\n     {\n      "dataset_id": "example",\n      "pat'
    b'h": "datasets/example/raw/observations.csv",\n      "pin": {\n       "sha256": "c5d3be5e75e0c'
    b'fbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043",\n       "size_bytes": 26\n      }\n    '
    b' }\n    ]\n   },\n   "recipe_sha256": "b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53'
    b'd7931b7fa5",\n   "tables": [\n    {\n     "dataset_id": "example.observations",\n     "source'
    b's": [\n      {\n       "dataset_id": "example",\n       "path": "datasets/example/raw/observa'
    b'tions.csv",\n       "pin": {\n        "sha256": "c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df'
    b'8bd43ba1801e646ac043",\n        "size_bytes": 26\n       }\n      }\n     ],\n     "format": '
    b'"csv",\n     "columns": [\n      {\n       "name": "year",\n       "kind": "INTEGER",\n      '
    b' "nullable": false\n      },\n      {\n       "name": "value",\n       "kind": "DOUBLE",\n   '
    b'    "nullable": true\n      }\n     ],\n     "grain": [\n      "year"\n     ],\n     "expecte'
    b'd_rows": 2\n    }\n   ]\n  },\n  "unknown_source": "CurationError: Source paths must uniquely'
    b' identify canonical inventory files."\n },\n "catalogue": {\n  "identity": "63204e9a5aacd901f'
    b'076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce",\n  "manifest_bytes": 3534,\n  "describe": ['
    b'\n   {\n    "dataset_id": "ons-pay.geography_year",\n    "model_version": 1,\n    "layer": "g'
    b'old",\n    "description": "Unweighted distributions of area-level weekly pay by geography typ'
    b'e; not national pay",\n    "columns": [\n     {\n      "name": "geography",\n      "type": "V'
    b'ARCHAR",\n      "unit": null\n     },\n     {\n      "name": "pay_year",\n      "type": "INTE'
    b'GER",\n      "unit": "calendar_year"\n     },\n     {\n      "name": "areas_total",\n      "t'
    b'ype": "BIGINT",\n      "unit": "count"\n     },\n     {\n      "name": "areas_with_pay",\n   '
    b'   "type": "BIGINT",\n      "unit": "count"\n     },\n     {\n      "name": "areas_without_pa'
    b'y",\n      "type": "BIGINT",\n      "unit": "count"\n     },\n     {\n      "name": "min_area'
    b'_weekly_pay_gbp",\n      "type": "DOUBLE",\n      "unit": "nominal_gbp_per_week"\n     },\n  '
    b'   {\n      "name": "median_area_weekly_pay_gbp",\n      "type": "DOUBLE",\n      "unit": "no'
    b'minal_gbp_per_week"\n     },\n     {\n      "name": "max_area_weekly_pay_gbp",\n      "type":'
    b' "DOUBLE",\n      "unit": "nominal_gbp_per_week"\n     },\n     {\n      "name": "source_sha2'
    b'56",\n      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "name": "registry_'
    b'commit",\n      "type": "VARCHAR",\n      "unit": null\n     }\n    ],\n    "grain": [\n     '
    b'"geography",\n     "pay_year"\n    ],\n    "year_column": "pay_year",\n    "geography_column"'
    b': "geography",\n    "first_year": 2022,\n    "last_year": 2025,\n    "geographies": [\n     "'
    b'Local Authority District",\n     "Region"\n    ],\n    "rows": 4,\n    "size_bytes": 38,\n   '
    b' "catalog_sha256": "63204e9a5aacd901f076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce",\n    "'
    b'vintage_sha256": "9bd6c5087eeb190dae28bf94cba5721b18ae53ef867205650abdf2b16ec33194",\n    "pa'
    b'rquet_sha256": "c5f776eb63c431aea74adea5abf31c0011ead32833b65c0b9758a445463994af",\n    "sour'
    b'ces": [\n     {\n      "citation": "Example citation",\n      "dataset_id": "ons-gross-median'
    b'-weekly-pay",\n      "license_name": "Example licence",\n      "license_url": "https://exampl'
    b'e.org/licence",\n      "manifest_sha256": "fe8e6b42b3c8060aff9d326721b0118c5c705798f95e57ffc2'
    b'b2e1ddf55c8456",\n      "objects": [\n       {\n        "path": "datasets/ons-gross-median-we'
    b'ekly-pay/raw/example.csv",\n        "sha256": "f6eea805c334d2081bc63097f5d8cb35ea8f5f0650cbaa'
    b'b47e13cd49ad282b91"\n       }\n      ],\n      "registry_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaa",\n      "source": {\n       "publisher": "Example publisher",\n       "retrie'
    b'ved_at": "2025-11-01T00:00:00Z",\n       "snapshot": "2025",\n       "url": "https://example.'
    b'org/pay"\n      }\n     }\n    ],\n    "registry_repository": "DiogoRibeiro7/data",\n    "mod'
    b'el_sql_sha256": null,\n    "postgres_relation": "public.ons_pay_geography_year",\n    "state"'
    b': "archived_parquet"\n   },\n   {\n    "dataset_id": "ons-pay.local_authority_yoy",\n    "mod'
    b'el_version": 1,\n    "layer": "gold",\n    "description": "Local authority nominal weekly pay'
    b' and adjacent-year percentage changes",\n    "columns": [\n     {\n      "name": "area_code",'
    b'\n      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "name": "area_name",\n'
    b'      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "name": "reference_date"'
    b',\n      "type": "DATE",\n      "unit": null\n     },\n     {\n      "name": "pay_year",\n   '
    b'   "type": "INTEGER",\n      "unit": "calendar_year"\n     },\n     {\n      "name": "weekly_'
    b'pay_gbp",\n      "type": "DOUBLE",\n      "unit": "nominal_gbp_per_week"\n     },\n     {\n  '
    b'    "name": "status_code",\n      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n  '
    b'    "name": "previous_year",\n      "type": "INTEGER",\n      "unit": "calendar_year"\n     }'
    b',\n     {\n      "name": "previous_weekly_pay_gbp",\n      "type": "DOUBLE",\n      "unit": "'
    b'nominal_gbp_per_week"\n     },\n     {\n      "name": "yoy_nominal_pct",\n      "type": "DOUB'
    b'LE",\n      "unit": "percent_change"\n     },\n     {\n      "name": "source_sha256",\n      '
    b'"type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "name": "registry_commit",\n  '
    b'    "type": "VARCHAR",\n      "unit": null\n     }\n    ],\n    "grain": [\n     "area_code",'
    b'\n     "pay_year"\n    ],\n    "year_column": "pay_year",\n    "geography_column": "area_code'
    b'",\n    "first_year": 2023,\n    "last_year": 2025,\n    "geographies": [\n     "E06000001"\n'
    b'    ],\n    "rows": 3,\n    "size_bytes": 43,\n    "catalog_sha256": "63204e9a5aacd901f076c9c'
    b'8bab22b7c8d7d9187affa47d49d09a8e4663956ce",\n    "vintage_sha256": "9bd6c5087eeb190dae28bf94c'
    b'ba5721b18ae53ef867205650abdf2b16ec33194",\n    "parquet_sha256": "833e136d9d4ee4b8b772f0aab1b'
    b'60ece2db1f742e8351cea44cee2c307f20274",\n    "sources": [\n     {\n      "citation": "Example'
    b' citation",\n      "dataset_id": "ons-gross-median-weekly-pay",\n      "license_name": "Examp'
    b'le licence",\n      "license_url": "https://example.org/licence",\n      "manifest_sha256": "'
    b'fe8e6b42b3c8060aff9d326721b0118c5c705798f95e57ffc2b2e1ddf55c8456",\n      "objects": [\n     '
    b'  {\n        "path": "datasets/ons-gross-median-weekly-pay/raw/example.csv",\n        "sha256'
    b'": "f6eea805c334d2081bc63097f5d8cb35ea8f5f0650cbaab47e13cd49ad282b91"\n       }\n      ],\n  '
    b'    "registry_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",\n      "source": {\n      '
    b' "publisher": "Example publisher",\n       "retrieved_at": "2025-11-01T00:00:00Z",\n       "s'
    b'napshot": "2025",\n       "url": "https://example.org/pay"\n      }\n     }\n    ],\n    "reg'
    b'istry_repository": "DiogoRibeiro7/data",\n    "model_sql_sha256": null,\n    "postgres_relati'
    b'on": "public.ons_pay_local_authority_yoy",\n    "state": "archived_parquet"\n   },\n   {\n   '
    b' "dataset_id": "ons-pay.observations",\n    "model_version": 1,\n    "layer": "silver",\n    '
    b'"description": "ONS nominal gross median weekly pay, confidence intervals and suppression fla'
    b'gs",\n    "columns": [\n     {\n      "name": "area_code",\n      "type": "VARCHAR",\n      "'
    b'unit": null\n     },\n     {\n      "name": "area_name",\n      "type": "VARCHAR",\n      "un'
    b'it": null\n     },\n     {\n      "name": "geography",\n      "type": "VARCHAR",\n      "unit'
    b'": null\n     },\n     {\n      "name": "reference_date",\n      "type": "DATE",\n      "unit'
    b'": null\n     },\n     {\n      "name": "pay_year",\n      "type": "INTEGER",\n      "unit": '
    b'"calendar_year"\n     },\n     {\n      "name": "weekly_pay_gbp",\n      "type": "DOUBLE",\n '
    b'     "unit": "nominal_gbp_per_week"\n     },\n     {\n      "name": "lci_95_gbp",\n      "typ'
    b'e": "DOUBLE",\n      "unit": "nominal_gbp_per_week"\n     },\n     {\n      "name": "uci_95_g'
    b'bp",\n      "type": "DOUBLE",\n      "unit": "nominal_gbp_per_week"\n     },\n     {\n      "'
    b'name": "status_code",\n      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "'
    b'name": "notes",\n      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "name":'
    b' "source_sha256",\n      "type": "VARCHAR",\n      "unit": null\n     },\n     {\n      "name'
    b'": "registry_commit",\n      "type": "VARCHAR",\n      "unit": null\n     }\n    ],\n    "gra'
    b'in": [\n     "area_code",\n     "reference_date"\n    ],\n    "year_column": "pay_year",\n   '
    b' "geography_column": "area_code",\n    "first_year": 2022,\n    "last_year": 2025,\n    "geog'
    b'raphies": [\n     "E06000001",\n     "E12000001"\n    ],\n    "rows": 6,\n    "size_bytes": 3'
    b'6,\n    "catalog_sha256": "63204e9a5aacd901f076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce",'
    b'\n    "vintage_sha256": "9bd6c5087eeb190dae28bf94cba5721b18ae53ef867205650abdf2b16ec33194",\n'
    b'    "parquet_sha256": "b953b9251ac283c266318f47327f0e355f990e145d3b03cd39d5284e97e1efbb",\n  '
    b'  "sources": [\n     {\n      "citation": "Example citation",\n      "dataset_id": "ons-gross'
    b'-median-weekly-pay",\n      "license_name": "Example licence",\n      "license_url": "https:/'
    b'/example.org/licence",\n      "manifest_sha256": "fe8e6b42b3c8060aff9d326721b0118c5c705798f95'
    b'e57ffc2b2e1ddf55c8456",\n      "objects": [\n       {\n        "path": "datasets/ons-gross-me'
    b'dian-weekly-pay/raw/example.csv",\n        "sha256": "f6eea805c334d2081bc63097f5d8cb35ea8f5f0'
    b'650cbaab47e13cd49ad282b91"\n       }\n      ],\n      "registry_commit": "aaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaa",\n      "source": {\n       "publisher": "Example publisher",\n       '
    b'"retrieved_at": "2025-11-01T00:00:00Z",\n       "snapshot": "2025",\n       "url": "https://e'
    b'xample.org/pay"\n      }\n     }\n    ],\n    "registry_repository": "DiogoRibeiro7/data",\n '
    b'   "model_sql_sha256": null,\n    "postgres_relation": null,\n    "state": "archived_parquet"'
    b'\n   }\n  ],\n  "published": {\n   "catalog_sha256": "63204e9a5aacd901f076c9c8bab22b7c8d7d918'
    b'7affa47d49d09a8e4663956ce",\n   "vintage_sha256": "9bd6c5087eeb190dae28bf94cba5721b18ae53ef86'
    b'7205650abdf2b16ec33194",\n   "files_published": 3,\n   "files_reused": 0,\n   "catalogue_publ'
    b'ished": true,\n   "tables": "129e493d2448d6b432d15d22d6ba5ed120791ac46c7489a819f72547118da3fb'
    b'"\n  },\n  "replayed": {\n   "catalog_sha256": "63204e9a5aacd901f076c9c8bab22b7c8d7d9187affa4'
    b'7d49d09a8e4663956ce",\n   "vintage_sha256": "9bd6c5087eeb190dae28bf94cba5721b18ae53ef86720565'
    b'0abdf2b16ec33194",\n   "files_published": 0,\n   "files_reused": 3,\n   "catalogue_published"'
    b': false,\n   "tables": "129e493d2448d6b432d15d22d6ba5ed120791ac46c7489a819f72547118da3fb"\n  '
    b'},\n  "archive_keys": [\n   "catalog/v1/63204e9a5aacd901f076c9c8bab22b7c8d7d9187affa47d49d09a'
    b'8e4663956ce.json",\n   "parquet/v1/833e136d9d4ee4b8b772f0aab1b60ece2db1f742e8351cea44cee2c307'
    b'f20274.parquet",\n   "parquet/v1/b953b9251ac283c266318f47327f0e355f990e145d3b03cd39d5284e97e1'
    b'efbb.parquet",\n   "parquet/v1/c5f776eb63c431aea74adea5abf31c0011ead32833b65c0b9758a445463994'
    b'af.parquet"\n  ],\n  "models": {\n   "exit": 0,\n   "stderr": [],\n   "stdout_sha256": "46a63'
    b'bd6e768b0d091d193923ea8651146eae9aa3c9c182898a36de5b7d73385",\n   "dataset_ids": [\n    "gdp-'
    b'resilience.country_economy_year",\n    "gdp-resilience.country_wealth_year",\n    "gdp-resili'
    b'ence.cwon_observations",\n    "gdp-resilience.eurostat_concentration_year",\n    "gdp-resilie'
    b'nce.eurostat_sector_year",\n    "gdp-resilience.nama_10_a10",\n    "gdp-resilience.nama_10_a1'
    b'0_e",\n    "gdp-resilience.nama_10_a64",\n    "gdp-resilience.nama_10_a64_e",\n    "gdp-resil'
    b'ience.wdi_observations",\n    "ons-pay.geography_year",\n    "ons-pay.local_authority_yoy",\n'
    b'    "ons-pay.observations"\n   ]\n  },\n  "list": {\n   "exit": 0,\n   "stdout_sha256": "532e'
    b'f89a8d3e1c09264700c98ccd15d31ea96196ab92f571a8557a0113d6042b",\n   "stderr": []\n  },\n  "sea'
    b'rch": {\n   "exit": 0,\n   "stdout": [\n    "{\\"datasets\\":[{\\"catalog_sha256\\":\\"63204e'
    b'9a5aacd901f076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce\\",\\"columns\\":[{\\"name\\":\\"g'
    b'eography\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"pay_year\\",\\"type\\":'
    b'\\"INTEGER\\",\\"unit\\":\\"calendar_year\\"},{\\"name\\":\\"areas_total\\",\\"type\\":\\"BIG'
    b'INT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"areas_with_pay\\",\\"type\\":\\"BIGINT\\",\\"un'
    b'it\\":\\"count\\"},{\\"name\\":\\"areas_without_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"'
    b'count\\"},{\\"name\\":\\"min_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nom'
    b'inal_gbp_per_week\\"},{\\"name\\":\\"median_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\'
    b'"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"max_area_weekly_pay_gbp\\",\\"type\\":\\"'
    b'DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"source_sha256\\",\\"type\\":'
    b'\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"registry_commit\\",\\"type\\":\\"VARCHAR\\",\\"'
    b'unit\\":null}],\\"dataset_id\\":\\"ons-pay.geography_year\\",\\"description\\":\\"Unweighted '
    b'distributions of area-level weekly pay by geography type; not national pay\\",\\"first_year\\'
    b'":2022,\\"geographies\\":[\\"Local Authority District\\",\\"Region\\"],\\"geography_column\\"'
    b':\\"geography\\",\\"grain\\":[\\"geography\\",\\"pay_year\\"],\\"last_year\\":2025,\\"layer\\'
    b'":\\"gold\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"c5f776'
    b'eb63c431aea74adea5abf31c0011ead32833b65c0b9758a445463994af\\",\\"postgres_relation\\":\\"publ'
    b'ic.ons_pay_geography_year\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":4,'
    b'\\"size_bytes\\":38,\\"sources\\":[{\\"citation\\":\\"Example citation\\",\\"dataset_id\\":\\'
    b'"ons-gross-median-weekly-pay\\",\\"license_name\\":\\"Example licence\\",\\"license_url\\":\\'
    b'"https://example.org/licence\\",\\"manifest_sha256\\":\\"fe8e6b42b3c8060aff9d326721b0118c5c70'
    b'5798f95e57ffc2b2e1ddf55c8456\\",\\"objects\\":[{\\"path\\":\\"datasets/ons-gross-median-weekl'
    b'y-pay/raw/example.csv\\",\\"sha256\\":\\"f6eea805c334d2081bc63097f5d8cb35ea8f5f0650cbaab47e13'
    b'cd49ad282b91\\"}],\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"sou'
    b'rce\\":{\\"publisher\\":\\"Example publisher\\",\\"retrieved_at\\":\\"2025-11-01T00:00:00Z\\"'
    b',\\"snapshot\\":\\"2025\\",\\"url\\":\\"https://example.org/pay\\"}}],\\"state\\":\\"archived'
    b'_parquet\\",\\"vintage_sha256\\":\\"9bd6c5087eeb190dae28bf94cba5721b18ae53ef867205650abdf2b16'
    b'ec33194\\",\\"year_column\\":\\"pay_year\\"}]}"\n   ],\n   "stderr": []\n  },\n  "search_none'
    b'": {\n   "exit": 0,\n   "stdout": [\n    "{\\"datasets\\":[]}"\n   ],\n   "stderr": []\n  },'
    b'\n  "load": {\n   "exit": 0,\n   "stdout": [\n    "{\\"catalog_sha256\\":\\"63204e9a5aacd901f'
    b'076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce\\",\\"columns\\":[{\\"name\\":\\"geography\\"'
    b',\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"pay_year\\",\\"type\\":\\"INTEGER\\'
    b'",\\"unit\\":\\"calendar_year\\"},{\\"name\\":\\"areas_total\\",\\"type\\":\\"BIGINT\\",\\"un'
    b'it\\":\\"count\\"},{\\"name\\":\\"areas_with_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"cou'
    b'nt\\"},{\\"name\\":\\"areas_without_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{'
    b'\\"name\\":\\"min_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_pe'
    b'r_week\\"},{\\"name\\":\\"median_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\'
    b'"nominal_gbp_per_week\\"},{\\"name\\":\\"max_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",'
    b'\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"source_sha256\\",\\"type\\":\\"VARCHAR'
    b'\\",\\"unit\\":null},{\\"name\\":\\"registry_commit\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":nu'
    b'll}],\\"dataset_id\\":\\"ons-pay.geography_year\\",\\"description\\":\\"Unweighted distributi'
    b'ons of area-level weekly pay by geography type; not national pay\\",\\"first_year\\":2022,\\"'
    b'geographies\\":[\\"Local Authority District\\",\\"Region\\"],\\"geography_column\\":\\"geogra'
    b'phy\\",\\"grain\\":[\\"geography\\",\\"pay_year\\"],\\"last_year\\":2025,\\"layer\\":\\"gold'
    b'\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"c5f776eb63c431a'
    b'ea74adea5abf31c0011ead32833b65c0b9758a445463994af\\",\\"path\\":\\"<tmp>/research-cache/parqu'
    b'et/v1/c5f776eb63c431aea74adea5abf31c0011ead32833b65c0b9758a445463994af.parquet\\",\\"postgres'
    b'_relation\\":\\"public.ons_pay_geography_year\\",\\"registry_repository\\":\\"DiogoRibeiro7/d'
    b'ata\\",\\"rows\\":4,\\"selected_columns\\":[\\"pay_year\\"],\\"size_bytes\\":38,\\"sources\\"'
    b':[{\\"citation\\":\\"Example citation\\",\\"dataset_id\\":\\"ons-gross-median-weekly-pay\\",'
    b'\\"license_name\\":\\"Example licence\\",\\"license_url\\":\\"https://example.org/licence\\",'
    b'\\"manifest_sha256\\":\\"fe8e6b42b3c8060aff9d326721b0118c5c705798f95e57ffc2b2e1ddf55c8456\\",'
    b'\\"objects\\":[{\\"path\\":\\"datasets/ons-gross-median-weekly-pay/raw/example.csv\\",\\"sha2'
    b'56\\":\\"f6eea805c334d2081bc63097f5d8cb35ea8f5f0650cbaab47e13cd49ad282b91\\"}],\\"registry_co'
    b'mmit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Examp'
    b'le publisher\\",\\"retrieved_at\\":\\"2025-11-01T00:00:00Z\\",\\"snapshot\\":\\"2025\\",\\"ur'
    b'l\\":\\"https://example.org/pay\\"}}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha256\\"'
    b':\\"9bd6c5087eeb190dae28bf94cba5721b18ae53ef867205650abdf2b16ec33194\\",\\"year_column\\":\\"'
    b'pay_year\\"}"\n   ],\n   "stderr": []\n  },\n  "cache_keys": [\n   "catalog/v1/63204e9a5aacd9'
    b'01f076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce.json",\n   "parquet/v1/c5f776eb63c431aea74'
    b'adea5abf31c0011ead32833b65c0b9758a445463994af.parquet"\n  ],\n  "offline_list": {\n   "exit":'
    b' 0,\n   "stdout_sha256": "532ef89a8d3e1c09264700c98ccd15d31ea96196ab92f571a8557a0113d6042b",'
    b'\n   "stderr": []\n  },\n  "offline_load": {\n   "exit": 0,\n   "stdout": [\n    "{\\"catalog'
    b'_sha256\\":\\"63204e9a5aacd901f076c9c8bab22b7c8d7d9187affa47d49d09a8e4663956ce\\",\\"columns'
    b'\\":[{\\"name\\":\\"geography\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"pay'
    b'_year\\",\\"type\\":\\"INTEGER\\",\\"unit\\":\\"calendar_year\\"},{\\"name\\":\\"areas_total'
    b'\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"areas_with_pay\\",\\"type'
    b'\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"areas_without_pay\\",\\"type\\":\\"BI'
    b'GINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"min_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBL'
    b'E\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"median_area_weekly_pay_gbp\\",\\"t'
    b'ype\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"max_area_weekly_pay'
    b'_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"source_'
    b'sha256\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"registry_commit\\",\\"type'
    b'\\":\\"VARCHAR\\",\\"unit\\":null}],\\"dataset_id\\":\\"ons-pay.geography_year\\",\\"descript'
    b'ion\\":\\"Unweighted distributions of area-level weekly pay by geography type; not national p'
    b'ay\\",\\"first_year\\":2022,\\"geographies\\":[\\"Local Authority District\\",\\"Region\\"],'
    b'\\"geography_column\\":\\"geography\\",\\"grain\\":[\\"geography\\",\\"pay_year\\"],\\"last_y'
    b'ear\\":2025,\\"layer\\":\\"gold\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parqu'
    b'et_sha256\\":\\"c5f776eb63c431aea74adea5abf31c0011ead32833b65c0b9758a445463994af\\",\\"path\\'
    b'":\\"<tmp>/research-cache/parquet/v1/c5f776eb63c431aea74adea5abf31c0011ead32833b65c0b9758a445'
    b'463994af.parquet\\",\\"postgres_relation\\":\\"public.ons_pay_geography_year\\",\\"registry_r'
    b'epository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":4,\\"selected_columns\\":[\\"geography\\",\\'
    b'"pay_year\\",\\"areas_total\\",\\"areas_with_pay\\",\\"areas_without_pay\\",\\"min_area_weekl'
    b'y_pay_gbp\\",\\"median_area_weekly_pay_gbp\\",\\"max_area_weekly_pay_gbp\\",\\"source_sha256'
    b'\\",\\"registry_commit\\"],\\"size_bytes\\":38,\\"sources\\":[{\\"citation\\":\\"Example cita'
    b'tion\\",\\"dataset_id\\":\\"ons-gross-median-weekly-pay\\",\\"license_name\\":\\"Example lice'
    b'nce\\",\\"license_url\\":\\"https://example.org/licence\\",\\"manifest_sha256\\":\\"fe8e6b42b'
    b'3c8060aff9d326721b0118c5c705798f95e57ffc2b2e1ddf55c8456\\",\\"objects\\":[{\\"path\\":\\"data'
    b'sets/ons-gross-median-weekly-pay/raw/example.csv\\",\\"sha256\\":\\"f6eea805c334d2081bc63097f'
    b'5d8cb35ea8f5f0650cbaab47e13cd49ad282b91\\"}],\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"retrieved_at\\"'
    b':\\"2025-11-01T00:00:00Z\\",\\"snapshot\\":\\"2025\\",\\"url\\":\\"https://example.org/pay\\"'
    b'}}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"9bd6c5087eeb190dae28bf94cba572'
    b'1b18ae53ef867205650abdf2b16ec33194\\",\\"year_column\\":\\"pay_year\\"}"\n   ],\n   "stderr":'
    b' []\n  },\n  "resolve": {\n   "exit": 0,\n   "stdout": [\n    "{\\"article_id\\":\\"example-a'
    b'rticle\\",\\"contract_sha256\\":\\"9431b768b56e888ae898fcfdfdcaf81d908db774d5ecd2eaeecc294cb3'
    b'a1d4ee\\",\\"datasets\\":{\\"pay\\":{\\"catalog_sha256\\":\\"63204e9a5aacd901f076c9c8bab22b7c'
    b'8d7d9187affa47d49d09a8e4663956ce\\",\\"columns\\":[{\\"name\\":\\"geography\\",\\"type\\":\\"'
    b'VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"pay_year\\",\\"type\\":\\"INTEGER\\",\\"unit\\":\\'
    b'"calendar_year\\"},{\\"name\\":\\"areas_total\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count'
    b'\\"},{\\"name\\":\\"areas_with_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"nam'
    b'e\\":\\"areas_without_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"m'
    b'in_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"'
    b'name\\":\\"median_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_pe'
    b'r_week\\"},{\\"name\\":\\"max_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"no'
    b'minal_gbp_per_week\\"},{\\"name\\":\\"source_sha256\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":nu'
    b'll},{\\"name\\":\\"registry_commit\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null}],\\"dataset_i'
    b'd\\":\\"ons-pay.geography_year\\",\\"description\\":\\"Unweighted distributions of area-level'
    b' weekly pay by geography type; not national pay\\",\\"first_year\\":2022,\\"geographies\\":['
    b'\\"Local Authority District\\",\\"Region\\"],\\"geography_column\\":\\"geography\\",\\"grain'
    b'\\":[\\"geography\\",\\"pay_year\\"],\\"last_year\\":2025,\\"layer\\":\\"gold\\",\\"model_sql'
    b'_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"c5f776eb63c431aea74adea5abf31c0'
    b'011ead32833b65c0b9758a445463994af\\",\\"path\\":\\"<tmp>/research-cache/parquet/v1/c5f776eb63'
    b'c431aea74adea5abf31c0011ead32833b65c0b9758a445463994af.parquet\\",\\"postgres_relation\\":\\"'
    b'public.ons_pay_geography_year\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\'
    b'":4,\\"selected_columns\\":[\\"pay_year\\",\\"median_area_weekly_pay_gbp\\"],\\"size_bytes\\"'
    b':38,\\"sources\\":[{\\"citation\\":\\"Example citation\\",\\"dataset_id\\":\\"ons-gross-media'
    b'n-weekly-pay\\",\\"license_name\\":\\"Example licence\\",\\"license_url\\":\\"https://example'
    b'.org/licence\\",\\"manifest_sha256\\":\\"fe8e6b42b3c8060aff9d326721b0118c5c705798f95e57ffc2b2'
    b'e1ddf55c8456\\",\\"objects\\":[{\\"path\\":\\"datasets/ons-gross-median-weekly-pay/raw/exampl'
    b'e.csv\\",\\"sha256\\":\\"f6eea805c334d2081bc63097f5d8cb35ea8f5f0650cbaab47e13cd49ad282b91\\"}'
    b'],\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publi'
    b'sher\\":\\"Example publisher\\",\\"retrieved_at\\":\\"2025-11-01T00:00:00Z\\",\\"snapshot\\":'
    b'\\"2025\\",\\"url\\":\\"https://example.org/pay\\"}}],\\"state\\":\\"archived_parquet\\",\\"v'
    b'intage_sha256\\":\\"9bd6c5087eeb190dae28bf94cba5721b18ae53ef867205650abdf2b16ec33194\\",\\"ye'
    b'ar_column\\":\\"pay_year\\"}}}"\n   ],\n   "stderr": []\n  },\n  "wrong_pin": {\n   "exit": 1'
    b',\n   "stdout": [],\n   "stderr": [\n    "Research data operation failed; check exact pins, m'
    b'odel and archive access."\n   ]\n  },\n  "bad_column": {\n   "exit": 1,\n   "stdout": [],\n  '
    b' "stderr": [\n    "Research data operation failed; check exact pins, model and archive access'
    b'."\n   ]\n  },\n  "unknown_static": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "'
    b'Research data operation failed; check exact pins, model and archive access."\n   ]\n  },\n  "'
    b'include_partitioned": {\n   "exit": 0,\n   "stdout_sha256": "532ef89a8d3e1c09264700c98ccd15d3'
    b'1ea96196ab92f571a8557a0113d6042b",\n   "stderr": []\n  },\n  "absent_archive": {\n   "exit": '
    b'1,\n   "stdout": [],\n   "stderr": [\n    "Research data operation failed; check exact pins, '
    b'model and archive access."\n   ]\n  },\n  "r2_without_settings": {\n   "exit": 2,\n   "stdout'
    b'": [],\n   "stderr": [\n    "Object storage role curated-read is not usable.; missing: DPL_CU'
    b"RATED_BUCKET, DPL_CURATED_ENDPOINT, DPL_CURATED_READ_ACCESS_KEY_ID, DPL_CURATED_READ_SECRET_A"
    b'CCESS_KEY"\n   ]\n  },\n  "offline_apply": {\n   "exit": 2,\n   "stdout": [],\n   "stderr": ['
    b'\n    "usage: research-data [-h] [--backend {offline,local,r2}] [--archive-root ARCHIVE_ROOT]'
    b" [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--query QUERY"
    b"] [--include-partitioned] [--dataset-id DATASET_ID] [--catalog-sha256 CATALOG_SHA256] [--parq"
    b"uet-sha256 PARQUET_SHA256] [--column COLUMN] [--contract CONTRACT] [--sources SOURCES] [--han"
    b"doff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintag"
    b"e-sha256 VINTAGE_SHA256] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] "
    b"[--curation-manifest-sha256 CURATION_MANIFEST_SHA256] [--recipe RECIPE] [--inventory-manifest"
    b" INVENTORY_MANIFEST] [--registry-catalog REGISTRY_CATALOG] [--apply] {models,list,search,arch"
    b'ive-gdp,archive-ons,archive-generic,load,resolve}",\n    "research-data: error: Select the ex'
    b'act ONS curation root and registry/source pins."\n   ]\n  },\n  "pins": [\n   "ResearchDataEr'
    b'ror: Invalid analytical dataset ID.",\n   "ResearchDataError: Expected a complete SHA-256.",'
    b'\n   "ResearchDataError: Unknown static analytical dataset.",\n   "ResearchDataError: Invalid'
    b' column selection.",\n   "ResearchDataError: Invalid column selection.",\n   "DatasetPin(data'
    b"set_id='ons-pay.geography_year', catalog_sha256='63204e9a5aacd901f076c9c8bab22b7c8d7d9187affa"
    b"47d49d09a8e4663956ce', parquet_sha256='c5f776eb63c431aea74adea5abf31c0011ead32833b65c0b9758a4"
    b"45463994af', columns=('pay_year', 'geography'))\"\n  ],\n  \"parse_errors\": [\n   \"Researc"
    b'hDataError: Catalogue checksum or byte budget differs.",\n   "ResearchDataError: Unsupported '
    b'analytical model family.",\n   "ResearchDataError: Invalid canonical catalogue manifest."\n  '
    b'],\n  "offline_catalog": [],\n  "keys": [\n   "catalog/v1/63204e9a5aacd901f076c9c8bab22b7c8d7'
    b'd9187affa47d49d09a8e4663956ce.json",\n   "catalog/v2/63204e9a5aacd901f076c9c8bab22b7c8d7d9187'
    b'affa47d49d09a8e4663956ce.json",\n   "parquet/v1/c5f776eb63c431aea74adea5abf31c0011ead32833b65'
    b'c0b9758a445463994af.parquet"\n  ]\n },\n "registry": {\n  "dataset_ids": [\n   "gdp-resilienc'
    b'e.country_economy_year",\n   "gdp-resilience.country_wealth_year",\n   "gdp-resilience.eurost'
    b'at_sector_year",\n   "gdp-resilience.eurostat_concentration_year",\n   "gdp-resilience.wdi_ob'
    b'servations",\n   "gdp-resilience.cwon_observations",\n   "gdp-resilience.nama_10_a10",\n   "g'
    b'dp-resilience.nama_10_a10_e",\n   "gdp-resilience.nama_10_a64",\n   "gdp-resilience.nama_10_a'
    b'64_e",\n   "ons-pay.observations",\n   "ons-pay.geography_year",\n   "ons-pay.local_authority'
    b'_yoy"\n  ],\n  "describe_models_sha256": "bea2a8f4109bc581a6c9262d012f3449c7da131a7584fc53708'
    b'a7aeb07e43c15",\n  "columns": [\n   {\n    "name": "country_iso3",\n    "type": "VARCHAR",\n '
    b'   "unit": null\n   },\n   {\n    "name": "year",\n    "type": "INTEGER",\n    "unit": "calen'
    b'dar_year"\n   },\n   {\n    "name": "nominal_gdp_usd",\n    "type": "DOUBLE",\n    "unit": "c'
    b'urrent_usd"\n   },\n   {\n    "name": "gdp_ppp_intl_dollars",\n    "type": "DOUBLE",\n    "un'
    b'it": "current_international_dollar_ppp"\n   },\n   {\n    "name": "real_gdp_2015_usd",\n    "'
    b'type": "DOUBLE",\n    "unit": "constant_2015_usd"\n   },\n   {\n    "name": "population",\n  '
    b'  "type": "DOUBLE",\n    "unit": "persons"\n   },\n   {\n    "name": "agriculture_pct_gdp",\n'
    b'    "type": "DOUBLE",\n    "unit": "percent_gdp"\n   },\n   {\n    "name": "industry_pct_gdp"'
    b',\n    "type": "DOUBLE",\n    "unit": "percent_gdp"\n   },\n   {\n    "name": "manufacturing_'
    b'pct_gdp",\n    "type": "DOUBLE",\n    "unit": "percent_gdp"\n   },\n   {\n    "name": "servic'
    b'es_pct_gdp",\n    "type": "DOUBLE",\n    "unit": "percent_gdp"\n   },\n   {\n    "name": "ind'
    b'icators_observed",\n    "type": "BIGINT",\n    "unit": "count"\n   },\n   {\n    "name": "ind'
    b'icators_explicit_null",\n    "type": "BIGINT",\n    "unit": "count"\n   },\n   {\n    "name":'
    b' "indicators_absent",\n    "type": "BIGINT",\n    "unit": "count"\n   },\n   {\n    "name": "'
    b'real_gdp_presence",\n    "type": "VARCHAR",\n    "unit": null\n   },\n   {\n    "name": "popu'
    b'lation_presence",\n    "type": "VARCHAR",\n    "unit": null\n   },\n   {\n    "name": "nomina'
    b'l_gdp_per_capita_usd",\n    "type": "DOUBLE",\n    "unit": "current_usd_per_capita"\n   },\n '
    b'  {\n    "name": "gdp_ppp_per_capita_intl_dollars",\n    "type": "DOUBLE",\n    "unit": "curr'
    b'ent_international_dollar_ppp_per_capita"\n   },\n   {\n    "name": "real_gdp_per_capita_2015_'
    b'usd",\n    "type": "DOUBLE",\n    "unit": "constant_2015_usd_per_capita"\n   },\n   {\n    "n'
    b'ame": "nonmanufacturing_industry_pct_gdp",\n    "type": "DOUBLE",\n    "unit": "percent_gdp"'
    b'\n   },\n   {\n    "name": "sector_sum_pct_gdp",\n    "type": "DOUBLE",\n    "unit": "percent'
    b'_gdp"\n   },\n   {\n    "name": "unallocated_pct_gdp",\n    "type": "DOUBLE",\n    "unit": "p'
    b'ercentage_points_of_gdp"\n   },\n   {\n    "name": "hhi_three_broad_sectors",\n    "type": "D'
    b'OUBLE",\n    "unit": "dimensionless"\n   },\n   {\n    "name": "hhi_four_sectors",\n    "type'
    b'": "DOUBLE",\n    "unit": "dimensionless"\n   },\n   {\n    "name": "effective_three_sectors"'
    b',\n    "type": "DOUBLE",\n    "unit": "effective_sector_count"\n   },\n   {\n    "name": "eff'
    b'ective_four_sectors",\n    "type": "DOUBLE",\n    "unit": "effective_sector_count"\n   },\n  '
    b' {\n    "name": "real_gdp_yoy_pct",\n    "type": "DOUBLE",\n    "unit": "percent_change"\n   '
    b'},\n   {\n    "name": "real_gdp_per_capita_yoy_pct",\n    "type": "DOUBLE",\n    "unit": "per'
    b'cent_change"\n   },\n   {\n    "name": "vintage_sha256",\n    "type": "VARCHAR",\n    "unit":'
    b' null\n   }\n  ],\n  "definition_columns": [\n   {\n    "name": "area_code",\n    "type": "VA'
    b'RCHAR",\n    "unit": null\n   },\n   {\n    "name": "area_name",\n    "type": "VARCHAR",\n   '
    b' "unit": null\n   },\n   {\n    "name": "geography",\n    "type": "VARCHAR",\n    "unit": nul'
    b'l\n   },\n   {\n    "name": "reference_date",\n    "type": "DATE",\n    "unit": null\n   },\n'
    b'   {\n    "name": "pay_year",\n    "type": "INTEGER",\n    "unit": "calendar_year"\n   },\n  '
    b' {\n    "name": "weekly_pay_gbp",\n    "type": "DOUBLE",\n    "unit": "nominal_gbp_per_week"'
    b'\n   },\n   {\n    "name": "lci_95_gbp",\n    "type": "DOUBLE",\n    "unit": "nominal_gbp_per'
    b'_week"\n   },\n   {\n    "name": "uci_95_gbp",\n    "type": "DOUBLE",\n    "unit": "nominal_g'
    b'bp_per_week"\n   },\n   {\n    "name": "status_code",\n    "type": "VARCHAR",\n    "unit": nu'
    b'll\n   },\n   {\n    "name": "notes",\n    "type": "VARCHAR",\n    "unit": null\n   },\n   {'
    b'\n    "name": "source_sha256",\n    "type": "VARCHAR",\n    "unit": null\n   },\n   {\n    "n'
    b'ame": "registry_commit",\n    "type": "VARCHAR",\n    "unit": null\n   }\n  ],\n  "units": {'
    b'\n   "weekly_pay_gbp": "nominal_gbp_per_week",\n   "gdp_current_usd": null,\n   "year": "cale'
    b'ndar_year",\n   "pay_year": "calendar_year",\n   "unknown": null\n  },\n  "names": {\n   "gdp'
    b'-resilience.country_economy_year": [\n    "country_economy_year",\n    "gold"\n   ],\n   "gdp'
    b'-resilience.country_wealth_year": [\n    "country_wealth_year",\n    "gold"\n   ],\n   "gdp-r'
    b'esilience.eurostat_sector_year": [\n    "eurostat_sector_year",\n    "gold"\n   ],\n   "gdp-r'
    b'esilience.eurostat_concentration_year": [\n    "eurostat_concentration_year",\n    "gold"\n  '
    b' ],\n   "gdp-resilience.wdi_observations": [\n    "wdi_observations",\n    "silver"\n   ],\n '
    b'  "gdp-resilience.cwon_observations": [\n    "cwon_observations",\n    "silver"\n   ],\n   "g'
    b'dp-resilience.nama_10_a10": [\n    "nama_10_a10",\n    "silver"\n   ],\n   "gdp-resilience.na'
    b'ma_10_a10_e": [\n    "nama_10_a10_e",\n    "silver"\n   ],\n   "gdp-resilience.nama_10_a64": '
    b'[\n    "nama_10_a64",\n    "silver"\n   ],\n   "gdp-resilience.nama_10_a64_e": [\n    "nama_1'
    b'0_a64_e",\n    "silver"\n   ],\n   "ons-pay.observations": [\n    "observations",\n    "silve'
    b'r"\n   ],\n   "ons-pay.geography_year": [\n    "geography_year",\n    "gold"\n   ],\n   "ons-'
    b'pay.local_authority_yoy": [\n    "local_authority_yoy",\n    "gold"\n   ]\n  },\n  "relations'
    b'": {\n   "gdp-resilience.country_economy_year": "dpl_gdp_v1.country_economy_year",\n   "gdp-r'
    b'esilience.country_wealth_year": "dpl_gdp_v1.country_wealth_year",\n   "gdp-resilience.eurosta'
    b't_sector_year": "dpl_gdp_v1.eurostat_sector_year",\n   "gdp-resilience.eurostat_concentration'
    b'_year": "dpl_gdp_v1.eurostat_concentration_year",\n   "gdp-resilience.wdi_observations": null'
    b',\n   "gdp-resilience.cwon_observations": null,\n   "gdp-resilience.nama_10_a10": null,\n   "'
    b'gdp-resilience.nama_10_a10_e": null,\n   "gdp-resilience.nama_10_a64": null,\n   "gdp-resilie'
    b'nce.nama_10_a64_e": null,\n   "ons-pay.observations": null,\n   "ons-pay.geography_year": "pu'
    b'blic.ons_pay_geography_year",\n   "ons-pay.local_authority_yoy": "public.ons_pay_local_author'
    b'ity_yoy"\n  }\n },\n "iceberg": {\n  "built": "catalog",\n  "calls": [\n   [\n    "example",'
    b'\n    {\n     "type": "sql",\n     "uri": "postgresql+psycopg://example@db.example:5432/examp'
    b'le",\n     "warehouse": "s3://example-warehouse/",\n     "s3.endpoint": "http://storage.examp'
    b'le:3900",\n     "s3.access-key-id": "example-key",\n     "s3.secret-access-key": "example",\n'
    b'     "s3.region": "garage",\n     "s3.force-virtual-addressing": "false"\n    }\n   ]\n  ],\n'
    b'  "missing": "RuntimeError: PyIceberg is required for analytical table storage",\n  "incomple'
    b'te": "RuntimeError: PyIceberg installation does not expose load_catalog()",\n  "config": {\n '
    b'  "catalog_name": "example",\n   "postgres_dsn": "postgresql://example@db.example:5432/exampl'
    b'e",\n   "warehouse": "s3://example-warehouse/",\n   "s3_endpoint": "http://storage.example:39'
    b'00",\n   "s3_access_key_id": "example-key",\n   "s3_secret_access_key": "example",\n   "s3_re'
    b'gion": "garage"\n  },\n  "dsn": [\n   "postgresql+psycopg://h/d",\n   "postgresql+psycopg://h'
    b'/d",\n   "sqlite:///x"\n  ],\n  "ensure": "created",\n  "append": null,\n  "recorded": [\n   '
    b'[\n    "namespace",\n    [\n     "lake",\n     "events"\n    ]\n   ],\n   [\n    "table",\n  '
    b'  "lake.events.daily",\n    "schema"\n   ],\n   [\n    "load",\n    "lake.events"\n   ],\n   '
    b'[\n    "append",\n    "rows"\n   ]\n  ],\n  "namespaces": [\n   [\n    "lake"\n   ],\n   "Val'
    b'ueError: Iceberg identifiers must contain non-empty namespace and table components",\n   "Val'
    b'ueError: Iceberg identifiers must contain non-empty namespace and table components",\n   "Val'
    b'ueError: Iceberg identifiers must contain non-empty namespace and table components",\n   "Typ'
    b'eError: Iceberg identifier must be a string"\n  ],\n  "field": "ValueError: field_name must n'
    b'ot be empty"\n },\n "source": {\n  "backend": "PublicationError: The source backend must be c'
    b'ache or r2.",\n  "latest": "ResearchDataError: Expected a complete SHA-256.",\n  "offline": "'
    b'ResearchDataError: Pinned catalogue is not in the offline cache.",\n  "resolver": "Publicatio'
    b'nError: Pinned catalogue is not in the offline cache.",\n  "resolver_cause": [\n   "Publicati'
    b'onError",\n   "ResearchDataError"\n  ],\n  "canonical": "dfe5333d810050b3d6637fa2841bf780dd53'
    b'dc94fb4f63a8d7cb68322d55cf0f"\n }\n}'
)

PARQUET_REPORT = (
    b'{\n "curate": {\n  "exit": 0,\n  "stdout": [\n   "{\\"manifest\\": \\"manifests/08b87cf5186ee'
    b'86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9.json\\", \\"manifest_sha256\\": \\"08b87c'
    b'f5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\", \\"table_count\\": 1, \\"table'
    b's\\": [{\\"artifact\\": \\"parquet/837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6'
    b'974a95.parquet\\", \\"columns\\": [{\\"name\\": \\"year\\", \\"nullable\\": false, \\"type\\"'
    b': \\"INTEGER\\"}, {\\"name\\": \\"value\\", \\"nullable\\": true, \\"type\\": \\"DOUBLE\\"}],'
    b' \\"dataset_id\\": \\"example.observations\\", \\"format\\": \\"csv\\", \\"grain\\": [\\"year'
    b'\\"], \\"layer\\": \\"silver\\", \\"model_version\\": 1, \\"parquet_sha256\\": \\"837de8b1d4d'
    b'a1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\", \\"rows\\": 2, \\"size_bytes\\": 35'
    b'5, \\"sources\\": [{\\"dataset_id\\": \\"example\\", \\"path\\": \\"datasets/example/raw/obse'
    b'rvations.csv\\", \\"sha256\\": \\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646'
    b'ac043\\", \\"size_bytes\\": 26}]}]}"\n  ],\n  "stderr": []\n },\n "curate_replay": {\n  "exit'
    b'": 0,\n  "stdout": [\n   "{\\"manifest\\": \\"manifests/08b87cf5186ee86285c64b3400f550b5a1a40'
    b'a0c1711e24322d6a199a7ad9ac9.json\\", \\"manifest_sha256\\": \\"08b87cf5186ee86285c64b3400f550'
    b'b5a1a40a0c1711e24322d6a199a7ad9ac9\\", \\"table_count\\": 1, \\"tables\\": [{\\"artifact\\": '
    b'\\"parquet/837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95.parquet\\", \\"co'
    b'lumns\\": [{\\"name\\": \\"year\\", \\"nullable\\": false, \\"type\\": \\"INTEGER\\"}, {\\"na'
    b'me\\": \\"value\\", \\"nullable\\": true, \\"type\\": \\"DOUBLE\\"}], \\"dataset_id\\": \\"ex'
    b'ample.observations\\", \\"format\\": \\"csv\\", \\"grain\\": [\\"year\\"], \\"layer\\": \\"si'
    b'lver\\", \\"model_version\\": 1, \\"parquet_sha256\\": \\"837de8b1d4da1f4bef74112a63d20f272db'
    b'ac65c0c2f7eedbdf9389cd6974a95\\", \\"rows\\": 2, \\"size_bytes\\": 355, \\"sources\\": [{\\"d'
    b'ataset_id\\": \\"example\\", \\"path\\": \\"datasets/example/raw/observations.csv\\", \\"sha2'
    b'56\\": \\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\", \\"size_bytes'
    b'\\": 26}]}]}"\n  ],\n  "stderr": []\n },\n "silver": {\n  "manifests/08b87cf5186ee86285c64b34'
    b'00f550b5a1a40a0c1711e24322d6a199a7ad9ac9.json": "08b87cf5186ee86285c64b3400f550b5a1a40a0c1711'
    b'e24322d6a199a7ad9ac9",\n  "parquet/837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6'
    b'974a95.parquet": "837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95"\n },\n "a'
    b'rchive_plan": {\n  "exit": 0,\n  "stdout": [\n   "{\\"catalog_sha256\\":\\"58a69abaaa85b098a6'
    b'5facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"operation\\":\\"archive_plan\\",\\"table'
    b's\\":[{\\"catalog_sha256\\":\\"58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4'
    b'c3\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"'
    b'unit\\":null},{\\"name\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":'
    b'null}],\\"curation_manifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6'
    b'a199a7ad9ac9\\",\\"dataset_id\\":\\"example.observations\\",\\"description\\":\\"Example exam'
    b'ple observations\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\"'
    b':[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"68be041d59'
    b'75a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\'
    b'"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"837de8b1'
    b'd4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"postgres_relation\\":null,\\"r'
    b'ecipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\"reg'
    b'istry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd868f45c248386e\\'
    b'",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_repository'
    b'\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"size_bytes\\":355,\\"source_inputs\\":[{\\"datas'
    b'et_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\'
    b'"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\'
    b'"sources\\":[{\\"dataset_id\\":\\"example\\",\\"description\\":\\"Reviewed example values\\",'
    b'\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.org/licenses/'
    b'by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaa/datasets/example/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\'
    b'"example\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75'
    b'e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribu'
    b'tion\\":\\"allowed\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\'
    b'"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"ht'
    b'tps://example.org/data\\"},\\"title\\":\\"Example example observations\\"}],\\"state\\":\\"ar'
    b'chived_parquet\\",\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d'
    b'6a199a7ad9ac9\\",\\"year_column\\":null}],\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f'
    b'550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"writes\\":false}"\n  ],\n  "stderr": []\n },\n "a'
    b'rchive_apply": {\n  "exit": 0,\n  "stdout": [\n   "{\\"catalog_sha256\\":\\"58a69abaaa85b098a'
    b'65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"catalogue_published\\":true,\\"files_pu'
    b'blished\\":1,\\"files_reused\\":0,\\"tables\\":[{\\"catalog_sha256\\":\\"58a69abaaa85b098a65f'
    b'acb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"null'
    b'able\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullable\\'
    b'":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87cf518'
    b'6ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.observa'
    b'tions\\",\\"description\\":\\"Example example observations\\",\\"engine_version\\":\\"v2.0.1'
    b'\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"ye'
    b'ar\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099c'
    b'0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_ve'
    b'rsion\\":1,\\"parquet_sha256\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6'
    b'974a95\\",\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db525829'
    b'68e7c599da3ae39fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e'
    b'4db9296f71ec41705cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaa\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"size_'
    b'bytes\\":355,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/exam'
    b'ple/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43'
    b'ba1801e646ac043\\",\\"size_bytes\\":26}],\\"sources\\":[{\\"dataset_id\\":\\"example\\",\\"de'
    b'scription\\":\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url'
    b'\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.c'
    b"om/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/example/metadata"
    b'.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/ob'
    b'servations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646'
    b'ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"aa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example publisher'
    b'\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"title\\":\\"Exampl'
    b'e example observations\\"}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"08b87c'
    b'f5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\":null}],\\"vin'
    b'tage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\"}"\n  ],'
    b'\n  "stderr": []\n },\n "archive_replay": {\n  "exit": 0,\n  "stdout": [\n   "{\\"catalog_sha'
    b'256\\":\\"58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"catalogue_pu'
    b'blished\\":false,\\"files_published\\":0,\\"files_reused\\":1,\\"tables\\":[{\\"catalog_sha25'
    b'6\\":\\"58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"columns\\":[{'
    b'\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name'
    b'\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_man'
    b'ifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dat'
    b'aset_id\\":\\"example.observations\\",\\"description\\":\\"Example example observations\\",\\'
    b'"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_colum'
    b'n\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc44'
    b'b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sq'
    b'l_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"837de8b1d4da1f4bef74112a63d20f'
    b'272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"b31'
    b'fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\'
    b'":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd868f45c248386e\\",\\"registry_commit\\'
    b'":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_repository\\":\\"DiogoRibeiro7/d'
    b'ata\\",\\"rows\\":2,\\"size_bytes\\":355,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\"'
    b',\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77b'
    b'f11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"sources\\":[{\\"datas'
    b'et_id\\":\\"example\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"'
    b'CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata'
    b'_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'a/datasets/example/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\"'
    b':\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c8'
    b'1dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",'
    b'\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publish'
    b'er\\":\\"Example publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data'
    b'\\"},\\"title\\":\\"Example example observations\\"}],\\"state\\":\\"archived_parquet\\",\\"v'
    b'intage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"ye'
    b'ar_column\\":null}],\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e2432'
    b'2d6a199a7ad9ac9\\"}"\n  ],\n  "stderr": []\n },\n "list": {\n  "exit": 0,\n  "stdout": [\n   '
    b'"{\\"datasets\\":[{\\"catalog_sha256\\":\\"58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab0172'
    b'231c30fedef4c3\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"IN'
    b'TEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\"'
    b',\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c'
    b'1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.observations\\",\\"description\\":\\"'
    b'Example example observations\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"ge'
    b'ographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":'
    b'\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,'
    b'\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256'
    b'\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"postgres_relati'
    b'on\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931'
    b'b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd8'
    b'68f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"regi'
    b'stry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"size_bytes\\":355,\\"source_input'
    b's\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",'
    b'\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_b'
    b'ytes\\":26}],\\"sources\\":[{\\"dataset_id\\":\\"example\\",\\"description\\":\\"Reviewed exa'
    b'mple values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommon'
    b's.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/aa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/example/metadata.yaml\\",\\"objects\\":[{\\"d'
    b'ataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\'
    b'":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}'
    b'],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2021\\",'
    b'\\"url\\":\\"https://example.org/data\\"},\\"title\\":\\"Example example observations\\"}],\\'
    b'"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a4'
    b'0a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\":null}]}"\n  ],\n  "stderr": []\n },\n "sear'
    b'ch": {\n  "exit": 0,\n  "stdout": [\n   "{\\"datasets\\":[{\\"catalog_sha256\\":\\"58a69abaaa'
    b'85b098a65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"columns\\":[{\\"name\\":\\"year'
    b'\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\'
    b'"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\'
    b'"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"exam'
    b'ple.observations\\",\\"description\\":\\"Example example observations\\",\\"engine_version\\"'
    b':\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain'
    b'\\":[\\"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116'
    b'de85fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,'
    b'\\"model_version\\":1,\\"parquet_sha256\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7ee'
    b'dbdf9389cd6974a95\\",\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2'
    b'850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f'
    b'41656f21d9e4db9296f71ec41705cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\"'
    b':2,\\"size_bytes\\":355,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"da'
    b'tasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b4'
    b'2aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"sources\\":[{\\"dataset_id\\":\\"examp'
    b'le\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"l'
    b'icense_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https:'
    b"//github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/exampl"
    b'e/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/exam'
    b'ple/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43'
    b'ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_commi'
    b't\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example '
    b'publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"title\\":'
    b'\\"Example example observations\\"}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":'
    b'\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\":null'
    b'}]}"\n  ],\n  "stderr": []\n },\n "load": {\n  "exit": 0,\n  "stdout": [\n   "{\\"catalog_sha'
    b'256\\":\\"58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3\\",\\"columns\\":['
    b'{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"nam'
    b'e\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_ma'
    b'nifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"da'
    b'taset_id\\":\\"example.observations\\",\\"description\\":\\"Example example observations\\",'
    b'\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_col'
    b'umn\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc'
    b'44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_'
    b'sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"837de8b1d4da1f4bef74112a63d2'
    b'0f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"path\\":\\"<tmp>/research-cache/parquet/v1/837de8b'
    b'1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95.parquet\\",\\"postgres_relation\\":'
    b'null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5'
    b'\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd868f45'
    b'c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_'
    b'repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"selected_columns\\":[\\"year\\",\\"val'
    b'ue\\"],\\"size_bytes\\":355,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":'
    b'\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81'
    b'dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"sources\\":[{\\"dataset_id\\":\\"'
    b'example\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\"'
    b',\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"h'
    b"ttps://github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/e"
    b'xample/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets'
    b'/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df'
    b'8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_'
    b'commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Exa'
    b'mple publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"titl'
    b'e\\":\\"Example example observations\\"}],\\"state\\":\\"archived_parquet\\",\\"vintage_sha25'
    b'6\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\"'
    b':null}"\n  ],\n  "stderr": []\n },\n "partition_plan": {\n  "exit": 0,\n  "stdout": [\n   "{'
    b'\\"catalog_sha256\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",'
    b'\\"operation\\":\\"archive_plan\\",\\"tables\\":[{\\"catalog_sha256\\":\\"9d04da2040fd5dbb8bf'
    b'e0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nul'
    b'lable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullable'
    b'\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87cf5'
    b'186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.obser'
    b'vations\\",\\"description\\":\\"Example example observations\\",\\"engine_version\\":\\"v2.0.'
    b'1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"y'
    b'ear\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099'
    b'c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_v'
    b'ersion\\":1,\\"partition_column\\":\\"year\\",\\"partition_set_sha256\\":\\"6200df5b1e31e2735'
    b'e20454a54981345ed13a6cfca464ca19c750d22b6cbe755\\",\\"partition_values\\":[2020,2021],\\"post'
    b'gres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb'
    b'5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705'
    b'cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"shard_count\\":2,\\"si'
    b'ze_bytes\\":647,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/e'
    b'xample/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8b'
    b'd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"source_parquet_sha256\\":\\"837de8b1d4da1f4bef'
    b'74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"sources\\":[{\\"dataset_id\\":\\"example'
    b'\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"lic'
    b'ense_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://'
    b"github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/example/"
    b'metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/exampl'
    b'e/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba'
    b'1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_commit'
    b'\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example p'
    b'ublisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"title\\":'
    b'\\"Example example observations\\"}],\\"state\\":\\"archived_partitioned_parquet\\",\\"vintag'
    b'e_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_co'
    b'lumn\\":null}],\\"writes\\":false}"\n  ],\n  "stderr": []\n },\n "partition_apply": {\n  "exi'
    b't": 0,\n  "stdout": [\n   "{\\"catalog_sha256\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd9'
    b'9dc19dff3bf54c70212ac81\\",\\"catalogue_published\\":true,\\"shards_published\\":2,\\"shards_'
    b'reused\\":0,\\"tables\\":[{\\"catalog_sha256\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd99'
    b'dc19dff3bf54c70212ac81\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type'
    b'\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"'
    b'DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b'
    b'5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.observations\\",\\"descripti'
    b'on\\":\\"Example example observations\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":n'
    b'ull,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sh'
    b'a256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\'
    b'":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"partitio'
    b'n_column\\":\\"year\\",\\"partition_set_sha256\\":\\"6200df5b1e31e2735e20454a54981345ed13a6cf'
    b'ca464ca19c750d22b6cbe755\\",\\"partition_values\\":[2020,2021],\\"postgres_relation\\":null,'
    b'\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\'
    b'"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd868f45c24838'
    b'6e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_reposi'
    b'tory\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"shard_count\\":2,\\"size_bytes\\":647,\\"sou'
    b'rce_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observation'
    b's.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",'
    b'\\"size_bytes\\":26}],\\"source_parquet_sha256\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c'
    b'0c2f7eedbdf9389cd6974a95\\",\\"sources\\":[{\\"dataset_id\\":\\"example\\",\\"description\\":'
    b'\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https:/'
    b'/creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeir'
    b'o7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/example/metadata.yaml\\",\\"ob'
    b'jects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv'
    b'\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"si'
    b'ze_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot'
    b'\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"title\\":\\"Example example obser'
    b'vations\\"}],\\"state\\":\\"archived_partitioned_parquet\\",\\"vintage_sha256\\":\\"08b87cf51'
    b'86ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\":null}]}"\n  ],\n'
    b'  "stderr": []\n },\n "partition_replay": {\n  "exit": 0,\n  "stdout": [\n   "{\\"catalog_sha'
    b'256\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",\\"catalogue_pu'
    b'blished\\":false,\\"shards_published\\":0,\\"shards_reused\\":2,\\"tables\\":[{\\"catalog_sha'
    b'256\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",\\"columns\\":['
    b'{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"nam'
    b'e\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_ma'
    b'nifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"da'
    b'taset_id\\":\\"example.observations\\",\\"description\\":\\"Example example observations\\",'
    b'\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_col'
    b'umn\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc'
    b'44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_'
    b'sql_sha256\\":null,\\"model_version\\":1,\\"partition_column\\":\\"year\\",\\"partition_set_s'
    b'ha256\\":\\"6200df5b1e31e2735e20454a54981345ed13a6cfca464ca19c750d22b6cbe755\\",\\"partition_'
    b'values\\":[2020,2021],\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b'
    b'2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839'
    b'f41656f21d9e4db9296f71ec41705cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\'
    b'":2,\\"shard_count\\":2,\\"size_bytes\\":647,\\"source_inputs\\":[{\\"dataset_id\\":\\"exampl'
    b'e\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbb'
    b'd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"source_parquet_sh'
    b'a256\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"sources\\":'
    b'[{\\"dataset_id\\":\\"example\\",\\"description\\":\\"Reviewed example values\\",\\"license_n'
    b'ame\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",'
    b'\\"metadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaa/datasets/example/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\"'
    b',\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77b'
    b'f11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"'
    b'allowed\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":'
    b'{\\"publisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://examp'
    b'le.org/data\\"},\\"title\\":\\"Example example observations\\"}],\\"state\\":\\"archived_part'
    b'itioned_parquet\\",\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322'
    b'd6a199a7ad9ac9\\",\\"year_column\\":null}]}"\n  ],\n  "stderr": []\n },\n "partition_list": {'
    b'\n  "exit": 0,\n  "stdout": [\n   "{\\"datasets\\":[{\\"catalog_sha256\\":\\"9d04da2040fd5dbb'
    b'8bfe0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"'
    b'nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullab'
    b'le\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87c'
    b'f5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.obs'
    b'ervations\\",\\"description\\":\\"Example example observations\\",\\"engine_version\\":\\"v2.'
    b'0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\'
    b'"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa0'
    b'99c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model'
    b'_version\\":1,\\"partition_column\\":\\"year\\",\\"partition_set_sha256\\":\\"6200df5b1e31e27'
    b'35e20454a54981345ed13a6cfca464ca19c750d22b6cbe755\\",\\"partition_values\\":[2020,2021],\\"po'
    b'stgres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39'
    b'fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec417'
    b'05cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aa\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"shard_count\\":2,\\"'
    b'size_bytes\\":647,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets'
    b'/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df'
    b'8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"source_parquet_sha256\\":\\"837de8b1d4da1f4b'
    b'ef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"sources\\":[{\\"dataset_id\\":\\"examp'
    b'le\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"l'
    b'icense_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https:'
    b"//github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/exampl"
    b'e/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/exam'
    b'ple/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43'
    b'ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_commi'
    b't\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example '
    b'publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"title\\":'
    b'\\"Example example observations\\"}],\\"state\\":\\"archived_partitioned_parquet\\",\\"vintag'
    b'e_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_co'
    b'lumn\\":null}]}"\n  ],\n  "stderr": []\n },\n "partition_search": {\n  "exit": 0,\n  "stdout"'
    b': [\n   "{\\"datasets\\":[{\\"catalog_sha256\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd99'
    b'dc19dff3bf54c70212ac81\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type'
    b'\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"'
    b'DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b'
    b'5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.observations\\",\\"descripti'
    b'on\\":\\"Example example observations\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":n'
    b'ull,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sh'
    b'a256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\'
    b'":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"partitio'
    b'n_column\\":\\"year\\",\\"partition_set_sha256\\":\\"6200df5b1e31e2735e20454a54981345ed13a6cf'
    b'ca464ca19c750d22b6cbe755\\",\\"partition_values\\":[2020,2021],\\"postgres_relation\\":null,'
    b'\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\'
    b'"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd868f45c24838'
    b'6e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_reposi'
    b'tory\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"shard_count\\":2,\\"size_bytes\\":647,\\"sou'
    b'rce_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observation'
    b's.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",'
    b'\\"size_bytes\\":26}],\\"source_parquet_sha256\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c'
    b'0c2f7eedbdf9389cd6974a95\\",\\"sources\\":[{\\"dataset_id\\":\\"example\\",\\"description\\":'
    b'\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https:/'
    b'/creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeir'
    b'o7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/example/metadata.yaml\\",\\"ob'
    b'jects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv'
    b'\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"si'
    b'ze_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot'
    b'\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"title\\":\\"Example example obser'
    b'vations\\"}],\\"state\\":\\"archived_partitioned_parquet\\",\\"vintage_sha256\\":\\"08b87cf51'
    b'86ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\":null}]}"\n  ],\n'
    b'  "stderr": []\n },\n "partition_load": {\n  "exit": 0,\n  "stdout": [\n   "{\\"catalog_sha25'
    b'6\\":\\"9d04da2040fd5dbb8bfe0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",\\"columns\\":[{'
    b'\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name'
    b'\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_man'
    b'ifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dat'
    b'aset_id\\":\\"example.observations\\",\\"description\\":\\"Example example observations\\",\\'
    b'"engine_version\\":\\"v2.0.1\\",\\"files\\":[{\\"part\\":0,\\"path\\":\\"<tmp>/partition-cach'
    b'e/parquet/v1/1fb7276bf37d13a19d1b0ba4a214413eb512fdda26524ea6d7b630568255d13a.parquet\\",\\"r'
    b'ows\\":1,\\"sha256\\":\\"1fb7276bf37d13a19d1b0ba4a214413eb512fdda26524ea6d7b630568255d13a\\",'
    b'\\"size_bytes\\":298,\\"value\\":2021}],\\"first_year\\":null,\\"geographies\\":[],\\"geograp'
    b'hy_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1'
    b'ee9fbc44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"'
    b'model_sql_sha256\\":null,\\"model_version\\":1,\\"partition_column\\":\\"year\\",\\"partition'
    b'_set_sha256\\":\\"6200df5b1e31e2735e20454a54981345ed13a6cfca464ca19c750d22b6cbe755\\",\\"part'
    b'ition_values\\":[2020,2021],\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b6559'
    b'0e862b2850db52582968e7c599da3ae39fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bb'
    b'f47839f41656f21d9e4db9296f71ec41705cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"'
    b'rows\\":2,\\"selected_bytes\\":298,\\"selected_rows\\":1,\\"selected_values\\":[2021],\\"shar'
    b'd_count\\":2,\\"size_bytes\\":647,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"pat'
    b'h\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931d'
    b'b6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"source_parquet_sha256\\":\\"'
    b'837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"sources\\":[{\\"datase'
    b't_id\\":\\"example\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"C'
    b'C BY 4.0\\",\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_'
    b'url\\":\\"https://github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'/datasets/example/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":'
    b'\\"datasets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81'
    b'dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",'
    b'\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publish'
    b'er\\":\\"Example publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data'
    b'\\"},\\"title\\":\\"Example example observations\\"}],\\"state\\":\\"archived_partitioned_par'
    b'quet\\",\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9'
    b'ac9\\",\\"year_column\\":null}"\n  ],\n  "stderr": []\n },\n "partition_offline": {\n  "exit"'
    b': 1,\n  "stdout": [],\n  "stderr": [\n   "Partitioned data operation failed; check exact pins'
    b', scratch space and archive."\n  ]\n },\n "combined_list": {\n  "exit": 0,\n  "stdout": [\n  '
    b' "{\\"datasets\\":[{\\"catalog_sha256\\":\\"58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab017'
    b'2231c30fedef4c3\\",\\"columns\\":[{\\"name\\":\\"year\\",\\"nullable\\":false,\\"type\\":\\"I'
    b'NTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nullable\\":true,\\"type\\":\\"DOUBLE\\'
    b'",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0'
    b'c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example.observations\\",\\"description\\":\\'
    b'"Example example observations\\",\\"engine_version\\":\\"v2.0.1\\",\\"first_year\\":null,\\"g'
    b'eographies\\":[],\\"geography_column\\":null,\\"grain\\":[\\"year\\"],\\"inventory_sha256\\":'
    b'\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de85fa099c0640\\",\\"last_year\\":null,'
    b'\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256'
    b'\\":\\"837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"postgres_relati'
    b'on\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da3ae39fb5a5a53d7931'
    b'b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71ec41705cc38fc58fd8'
    b'68f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"regi'
    b'stry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"size_bytes\\":355,\\"source_input'
    b's\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",'
    b'\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_b'
    b'ytes\\":26}],\\"sources\\":[{\\"dataset_id\\":\\"example\\",\\"description\\":\\"Reviewed exa'
    b'mple values\\",\\"license_name\\":\\"CC BY 4.0\\",\\"license_url\\":\\"https://creativecommon'
    b's.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"https://github.com/DiogoRibeiro7/data/blob/aa'
    b'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/example/metadata.yaml\\",\\"objects\\":[{\\"d'
    b'ataset_id\\":\\"example\\",\\"path\\":\\"datasets/example/raw/observations.csv\\",\\"sha256\\'
    b'":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}'
    b'],\\"redistribution\\":\\"allowed\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Example publisher\\",\\"snapshot\\":\\"2021\\",'
    b'\\"url\\":\\"https://example.org/data\\"},\\"title\\":\\"Example example observations\\"}],\\'
    b'"state\\":\\"archived_parquet\\",\\"vintage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a4'
    b'0a0c1711e24322d6a199a7ad9ac9\\",\\"year_column\\":null},{\\"catalog_sha256\\":\\"9d04da2040fd'
    b'5dbb8bfe0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81\\",\\"columns\\":[{\\"name\\":\\"year\\"'
    b',\\"nullable\\":false,\\"type\\":\\"INTEGER\\",\\"unit\\":null},{\\"name\\":\\"value\\",\\"nu'
    b'llable\\":true,\\"type\\":\\"DOUBLE\\",\\"unit\\":null}],\\"curation_manifest_sha256\\":\\"08'
    b'b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"dataset_id\\":\\"example'
    b'.observations\\",\\"description\\":\\"Example example observations\\",\\"engine_version\\":\\'
    b'"v2.0.1\\",\\"first_year\\":null,\\"geographies\\":[],\\"geography_column\\":null,\\"grain\\"'
    b':[\\"year\\"],\\"inventory_sha256\\":\\"68be041d5975a113e73b38e1ee9fbc44b0f1e51df8f2fc3116de8'
    b'5fa099c0640\\",\\"last_year\\":null,\\"layer\\":\\"silver\\",\\"model_sql_sha256\\":null,\\"m'
    b'odel_version\\":1,\\"partition_column\\":\\"year\\",\\"partition_set_sha256\\":\\"6200df5b1e3'
    b'1e2735e20454a54981345ed13a6cfca464ca19c750d22b6cbe755\\",\\"partition_values\\":[2020,2021],'
    b'\\"postgres_relation\\":null,\\"recipe_sha256\\":\\"b31fadd9b65590e862b2850db52582968e7c599da'
    b'3ae39fb5a5a53d7931b7fa5\\",\\"registry_catalog_sha256\\":\\"b75bbf47839f41656f21d9e4db9296f71'
    b'ec41705cc38fc58fd868f45c248386e\\",\\"registry_commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
    b'aaaaaaa\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":2,\\"shard_count\\":'
    b'2,\\"size_bytes\\":647,\\"source_inputs\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"dat'
    b'asets/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42'
    b'aa6df8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"source_parquet_sha256\\":\\"837de8b1d4d'
    b'a1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a95\\",\\"sources\\":[{\\"dataset_id\\":\\"'
    b'example\\",\\"description\\":\\"Reviewed example values\\",\\"license_name\\":\\"CC BY 4.0\\"'
    b',\\"license_url\\":\\"https://creativecommons.org/licenses/by/4.0/\\",\\"metadata_url\\":\\"h'
    b"ttps://github.com/DiogoRibeiro7/data/blob/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/datasets/e"
    b'xample/metadata.yaml\\",\\"objects\\":[{\\"dataset_id\\":\\"example\\",\\"path\\":\\"datasets'
    b'/example/raw/observations.csv\\",\\"sha256\\":\\"c5d3be5e75e0cfbbbd77bf11931db6c81dc6b42aa6df'
    b'8bd43ba1801e646ac043\\",\\"size_bytes\\":26}],\\"redistribution\\":\\"allowed\\",\\"registry_'
    b'commit\\":\\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\\",\\"source\\":{\\"publisher\\":\\"Exa'
    b'mple publisher\\",\\"snapshot\\":\\"2021\\",\\"url\\":\\"https://example.org/data\\"},\\"titl'
    b'e\\":\\"Example example observations\\"}],\\"state\\":\\"archived_partitioned_parquet\\",\\"v'
    b'intage_sha256\\":\\"08b87cf5186ee86285c64b3400f550b5a1a40a0c1711e24322d6a199a7ad9ac9\\",\\"ye'
    b'ar_column\\":null}]}"\n  ],\n  "stderr": []\n },\n "archive": [\n  "catalog/v2/58a69abaaa85b0'
    b'98a65facb01c8b7ebe7b03b77797a1ab0172231c30fedef4c3.json",\n  "catalog/v3/9d04da2040fd5dbb8bfe'
    b'0e9a5aba6b32428099bd99dc19dff3bf54c70212ac81.json",\n  "parquet/v1/1fb7276bf37d13a19d1b0ba4a2'
    b'14413eb512fdda26524ea6d7b630568255d13a.parquet",\n  "parquet/v1/837de8b1d4da1f4bef74112a63d20'
    b'f272dbac65c0c2f7eedbdf9389cd6974a95.parquet",\n  "parquet/v1/f4341501a62982a0545e7b852a939b46'
    b'd55f4aad2222751e303649b044112036.parquet"\n ],\n "export": {\n  "path": "<tmp>/export/values.'
    b'parquet",\n  "rows": 2,\n  "columns": [\n   "year",\n   "value"\n  ],\n  "file_sha256": "6def'
    b'5e688b3ba48951821650becee9c487d83d3df2f549ba5c79679c76d07c7e",\n  "content_sha256": "e6df81b4'
    b'f3b5fbf3567156d49f2f783d61f357ad6e2e2c64874bca250d846226",\n  "verified": true\n },\n "export'
    b'_again": "ExportError: The Parquet target already exists; it is never overwritten.",\n "expor'
    b't_file": "6def5e688b3ba48951821650becee9c487d83d3df2f549ba5c79679c76d07c7e",\n "source": {\n '
    b' "dataset_id": "example.observations",\n  "name": "observations",\n  "columns": [\n   [\n    '
    b'"year",\n    "INTEGER"\n   ],\n   [\n    "value",\n    "DOUBLE"\n   ]\n  ],\n  "keys": [\n   '
    b'"year"\n  ],\n  "catalog_sha256": "58a69abaaa85b098a65facb01c8b7ebe7b03b77797a1ab0172231c30fe'
    b'def4c3",\n  "parquet_sha256": "837de8b1d4da1f4bef74112a63d20f272dbac65c0c2f7eedbdf9389cd6974a'
    b'95",\n  "rows": [\n   [\n    2020,\n    1.5\n   ],\n   [\n    2021,\n    null\n   ]\n  ],\n  '
    b'"size_bytes": 355\n }\n}'
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("lab", "lakehouse"), sorted(ALIASED.items()))
def test_copied_module_is_the_lakehouse_module(lab: str, lakehouse: str) -> None:
    module = _lab(lab)
    assert module is _lakehouse(lakehouse)
    assert sys.modules[f"data_platform_lab.{lab}"] is module
    parent, _, name = f"data_platform_lab.{lab}".rpartition(".")
    assert getattr(importlib.import_module(parent), name) is module


def test_lab_commands_run_the_lakehouse_mains() -> None:
    table = _lab("cli.main")._COMMANDS
    for command, lab in COMMANDS.items():
        assert table[command] is _lakehouse(ALIASED[lab]).main


@pytest.mark.parametrize(("lab", "name"), PATCHED)
def test_patching_through_the_lab_path_reaches_the_lakehouse_code(lab: str, name: str) -> None:
    lakehouse = _lakehouse(ALIASED[lab])
    original = getattr(lakehouse, name)
    marker = object()
    with patch(f"data_platform_lab.{lab}.{name}", marker):
        assert getattr(lakehouse, name) is marker
    assert getattr(lakehouse, name) is original


def test_public_names_cover_every_copied_module() -> None:
    assert set(PUBLIC_NAMES) == {*ALIASED, "research.definitions"}
    assert set(PRIVATE_NAMES) <= set(ALIASED)


@pytest.mark.parametrize("lab", sorted(ALIASED))
def test_every_public_name_from_before_the_change_is_still_exposed(lab: str) -> None:
    module = _lab(lab)
    names = (*PUBLIC_NAMES[lab], *PRIVATE_NAMES.get(lab, ()))
    assert [name for name in names if not hasattr(module, name)] == []


def test_definitions_keep_every_name_but_their_builders_imports() -> None:
    definitions = _lab("research.definitions")
    missing = {
        name for name in PUBLIC_NAMES["research.definitions"] if not hasattr(definitions, name)
    }
    assert missing == DROPPED_DEFINITION_NAMES


def test_lab_and_lakehouse_register_the_same_definitions() -> None:
    definitions = _lab("research.definitions")
    models_v1 = _lakehouse("archive.models_v1")
    registry = _lakehouse("archive.registry")
    assert definitions.DEFINITIONS is models_v1.DEFINITIONS
    assert definitions.unit is models_v1.unit
    assert definitions.register is models_v1.register
    assert definitions.Definition is registry.Definition
    assert definitions.register_definitions is registry.register_definitions
    found = registry.definitions()
    assert list(found) == list(models_v1.DEFINITIONS)
    for dataset_id, definition in models_v1.DEFINITIONS.items():
        assert found[dataset_id] is definition
        assert registry._units[dataset_id] is models_v1.unit
    # Registering again, from either path, is a no-op.
    definitions.register()
    _lab("research.registry").register_definitions(
        models_v1.DEFINITIONS.values(), unit=models_v1.unit
    )
    assert dict(registry.definitions()) == dict(models_v1.DEFINITIONS)


def test_lab_registrations_hold() -> None:
    adapters_cli = _lab("research.adapters_cli")
    contracts_cli = _lab("research.contracts_cli")
    raw_contracts_cli = _lab("research.raw_contracts_cli")
    cli = _lakehouse("archive.cli")
    _lakehouse("archive.registry").COMMANDS.load()
    _lakehouse("archive.registry").MANIFEST_PARSERS.load()
    reports, sources, queries = cli._REPORTS, cli._ARCHIVE_SOURCES, cli._CATALOG_QUERIES
    assert reports == {"models": adapters_cli.models}
    assert sources == {
        "archive-gdp": adapters_cli.archive_gdp,
        "archive-ons": adapters_cli.archive_ons,
    }
    assert queries == {"resolve": contracts_cli.resolve}
    parsers = _lakehouse("archive.catalogue")._MANIFEST_PARSERS
    assert parsers == {2: _lakehouse("archive.generic").parse_generic_manifest}
    resolver = _lakehouse("raw.extensions").contract_resolver()
    assert resolver is raw_contracts_cli.resolve_contract_files


_REGISTRATIONS = """
import importlib
import json
import sys

for name in sys.argv[1:]:
    importlib.import_module(name)
registry = importlib.import_module("data_platform_lakehouse.archive.registry")
models_v1 = importlib.import_module("data_platform_lakehouse.archive.models_v1")
cli = importlib.import_module("data_platform_lakehouse.archive.cli")
catalogue = importlib.import_module("data_platform_lakehouse.archive.catalogue")
extensions = importlib.import_module("data_platform_lakehouse.raw.extensions")
found = registry.definitions()
registry.COMMANDS.load()
registry.MANIFEST_PARSERS.load()
print(json.dumps({
    "definitions": all(found[key] is value for key, value in models_v1.DEFINITIONS.items())
    and len(found) == len(models_v1.DEFINITIONS),
    "units": all(registry._units[key] is models_v1.unit for key in models_v1.DEFINITIONS),
    "operations": [
        sorted(cli._REPORTS), sorted(cli._ARCHIVE_SOURCES), sorted(cli._CATALOG_QUERIES)
    ],
    "parsers": sorted(catalogue._MANIFEST_PARSERS),
    "contracts": extensions.contract_resolver().__module__,
    "lab": "data_platform_lab" in sys.modules,
}))
"""


@pytest.mark.parametrize(
    "imports",
    [
        ["data_platform_lab"],
        ["data_platform_lakehouse.archive.cli", "data_platform_lab.research.definitions"],
        ["data_platform_lab.research.cli"],
        ["data_platform_lab.research.raw_cli"],
    ],
)
def test_registrations_hold_whichever_module_a_process_imports_first(
    imports: list[str], tmp_path: Path
) -> None:
    result = _subprocess(["-c", _REGISTRATIONS, *imports], tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "definitions": True,
        "units": True,
        "operations": [["models"], ["archive-gdp", "archive-ons"], ["resolve"]],
        "parsers": [2],
        "contracts": "data_platform_lab.research.raw_contracts_cli",
        "lab": True,
    }


def test_lab_builders_still_build_the_lakehouse_definitions() -> None:
    models_v1 = _lakehouse("archive.models_v1")
    built, unit = _lab_builders()
    assert list(built) == list(models_v1.DEFINITIONS)
    assert built == models_v1.DEFINITIONS
    names = {name for item in built.values() for name, _ in item.columns}
    names |= {"year", "pay_year", "previous_year", "value", "unknown", "hhi_x", "effective_x"}
    assert {name: unit(name) for name in sorted(names)} == {
        name: models_v1.unit(name) for name in sorted(names)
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


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_lab_paths_still_run_as_scripts(command: str, tmp_path: Path) -> None:
    result = _subprocess(["-m", f"data_platform_lab.{COMMANDS[command]}", "--help"], tmp_path)
    assert result.returncode == 0, result.stderr
    lines = _lines(result.stdout)
    if command == "research-data":
        # Run as a script, the parser names the file (or, on Python 3.14, the module).
        lines[0] = re.sub(r"^usage: .*? \[-h\]", f"usage: {PROG} [-h]", lines[0])
    with _report_environment():
        assert lines == _run(command, ["--help"])["stdout"]


def test_research_data_script_reads_the_lab_registrations(tmp_path: Path) -> None:
    result = _subprocess(["-m", "data_platform_lab.research.cli", "models"], tmp_path)
    assert result.returncode == 0, result.stderr
    models = _lab("research.adapters_cli").models()
    assert result.stdout == _lab("research.catalog").canonical(models).decode("utf-8")


@pytest.mark.parametrize(
    "argv",
    [
        ["-c", "import data_platform_lab"],
        ["-c", "from data_platform_lab.cli.main import main"],
        ["-m", "data_platform_lab.cli.main", "--help"],
        *(["-c", f"import data_platform_lab.{name}"] for name in sorted(ALIASED)),
        ["-c", "import data_platform_lab.research.definitions"],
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
    report = lakehouse_report()
    frozen = _sections(REPORT)
    actual = _sections(report)
    for section in frozen:
        assert actual[section] == frozen[section], section
    assert report == REPORT


def test_parquet_reports_match_the_pre_shim_code() -> None:
    for name, version in PARQUET_VERSIONS.items():
        pytest.importorskip(name)
        if importlib.metadata.version(name) != version:
            pytest.skip(f"The frozen Parquet bytes are {name} {version}'s.")
    report = parquet_report()
    frozen = _sections(PARQUET_REPORT)
    actual = _sections(report)
    for section in frozen:
        assert actual[section] == frozen[section], section
    assert report == PARQUET_REPORT
