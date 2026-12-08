"""The lab's aliases of data-platform-access v0.2.0 keep their behaviour (ADR 0004).

The lab modules listed under data-platform-access v0.2.0 in
``docs/architecture/deprecations.md`` are now the access modules. These tests show that:

* every module access copied (``research.contracts`` and ``research.raw_contracts``) is, at
  runtime, the access module itself, so classes, exceptions and module globals agree whichever
  path a caller imports, and an attribute patched through the lab path reaches the access code,
  also when a lab command runs it;
* every public name each of those modules exposed before the change is still exposed;
* the glue that stays in the lab (``research.contracts_cli`` and ``research.raw_contracts_cli``)
  runs the access functions, and what the lab's package root registers with it (the
  research-data ``resolve`` operation and the raw-data contract resolver) holds whichever module
  a process imports first;
* the article-data v1 schema the lab ships is the one access ships as package data;
* the help texts and contract usage errors of the raw-data and research-data commands, and,
  over temporary synthetic fixtures, ``RawContract.contract_sha256`` and every parsed field of
  raw contracts, the errors of refused ones, the ``resolve_raw_contracts`` reports through a
  recording mirror, from the workspace, from the cache and of refused batches, the
  ``read_contract`` and ``resolve_contract`` JSON of article contracts over a synthetic
  catalogue, through the archive and offline, the errors of refused ones, and the output of
  ``raw-data --contract`` and ``research-data resolve`` are the bytes the pre-shim code
  produced.

The frozen names and bytes below were derived from the pre-shim code at ``4175cd4`` (the lab's
pipelines 0.3.0 branch, before this change) by running the helpers in this file against it, in
its own environment, not written by hand. Public names are the names without a leading
underscore that a module has when imported alone in a fresh interpreter, less the names its
source binds by importing from the standard library. Every fixture is synthetic, the registry
commit an example; no settings file is read and no network is used.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import importlib.resources
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any, BinaryIO
from unittest.mock import patch

import pytest

# This module checks the deprecated lab paths themselves, so it imports them on purpose.
pytestmark = pytest.mark.filterwarnings(
    "ignore::data_platform_lab._deprecation.LabAliasDeprecationWarning"
)

# Lab module -> the access module that is now its code.
ALIASED = {
    "research.contracts": "contracts.article",
    "research.raw_contracts": "contracts.raw",
}
# The lab's glue for these contracts, which access did not copy: it stays the lab's code.
STAYS = ("research.contracts_cli", "research.raw_contracts_cli")
# Module globals of the access code, patched through a lab path.
PATCHED = (
    ("research.contracts", "read_file"),
    ("research.contracts", "MAX_MANIFEST"),
    ("research.contracts", "DatasetPin"),
    ("research.contracts", "sha256"),
    ("research.raw_contracts", "verify_raw_stream"),
    ("research.raw_contracts", "tempfile"),
    ("research.raw_contracts", "_MAX_CONTRACT"),
    ("research.raw_contracts", "_REPOSITORY"),
    ("research.raw_contracts", "_copy_verified"),
)
# The lab's command names -> the lab path of the module whose ``main`` each one runs. Both
# commands run these contracts through the glue that the lab's package root registers.
COMMANDS = {
    "raw-data": "research.raw_cli",
    "research-data": "research.cli",
}


def _lab(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lab.{name}")


def _access(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_access.{name}")


def _lakehouse(name: str) -> ModuleType:
    return importlib.import_module(f"data_platform_lakehouse.{name}")


# ---------------------------------------------------------------------------
# The helpers that produced the frozen report from the pre-shim code
# ---------------------------------------------------------------------------

CLI_ENVIRONMENT = {"COLUMNS": "1000", "PYTHON_COLORS": "0", "NO_COLOR": "1", "FORCE_COLOR": None}
"""Process settings while a command runs: argparse never wraps and never uses colour."""
PROG = "research-data"
"""The research-data parser takes its program name from the process; the report fixes it."""
COMMIT = "abcdef0123456789abcdef0123456789abcdef01"
"""An example registry commit, not a real one."""
REGISTRY = f"https://raw.githubusercontent.com/DiogoRibeiro7/data/{COMMIT}/datasets"
PAYLOADS = {
    "values": b"year,value\n2024,1.5\n2025,2.5\n",
    "notes": b"Example notes for a synthetic dataset.\n",
    "counts": b"year,count\n2024,3\n",
    "large": bytes(range(256)) * 4100,
}
"""Example raw files; ``large`` spans two of the resolver's 1 MiB chunks."""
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
    """The value of ``call()``, or the class and message of what it raised."""
    try:
        value = call()
    except Exception as error:
        return {"error": type(error).__name__, "message": _clean(str(error))}
    return {"value": _value(value)}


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


def _listing(root: Path) -> list[str]:
    """Every file below ``root``, relative, with its size: leftover temporary files show."""
    if not root.exists():
        return []
    return sorted(
        f"{path.relative_to(root).as_posix()} {path.stat().st_size}"
        for path in root.rglob("*")
        if path.is_file()
    )


def _pretty(document: object) -> bytes:
    return (json.dumps(document, indent=2) + "\n").encode("utf-8")


class _Mirror:
    """A raw mirror that serves example bytes by key and records every request."""

    def __init__(self) -> None:
        self.log: list[str] = []
        self.objects = {f"sha256/{_sha(payload)}": payload for payload in PAYLOADS.values()}
        self.served: dict[str, bytes] = {}
        self.lengths: dict[str, int] = {}

    @contextlib.contextmanager
    def open_reader(self, key: str) -> Iterator[tuple[int, BinaryIO]]:
        self.log.append(key)
        payload = self.served.get(key, self.objects[key])
        with io.BytesIO(payload) as stream:
            yield self.lengths.get(key, len(payload)), stream


def _file(
    path: str, source: str, name: str, *, dataset: str = "example", **changes: object
) -> dict[str, object]:
    payload = PAYLOADS[name]
    entry: dict[str, object] = {
        "path": path,
        "url": f"{REGISTRY}/{dataset}/{source}",
        "sha256": _sha(payload),
        "bytes": len(payload),
    }
    entry.update(changes)
    return entry


def _raw_document(
    target: str, files: list[dict[str, object]], *, dataset: str = "example", **changes: object
) -> dict[str, object]:
    document: dict[str, object] = {
        "schema_version": 1,
        "dataset": dataset,
        "layer": "canonical",
        "repository": "DiogoRibeiro7/data",
        "commit": COMMIT,
        "record": f"datasets/{dataset}/metadata.yaml",
        "target": target,
        "files": files,
    }
    document.update(changes)
    return document


VALUES = _file("raw/values.csv", "raw/values.csv", "values")
RAW_CONTRACTS = {
    "a.json": _pretty(
        _raw_document(
            "article/data/example",
            [VALUES, _file("raw/notes.txt", "raw/notes.txt", "notes")],
        )
    ),
    "b.json": json.dumps(
        _raw_document(
            "other/data",
            [
                _file("local/values.csv", "raw/values.csv", "values", dataset="two-words"),
                _file("counts.csv", "raw/counts.csv", "counts", dataset="two-words"),
                _file("large.bin", "raw/large%20file.bin", "large", dataset="two-words"),
            ],
            dataset="two-words",
        )
    ).encode("utf-8"),
    "c.json": _pretty(
        _raw_document(
            "article/data/example", [_file("raw/values.csv", "raw/%76alues.csv", "values")]
        )
    ),
    "d.json": b"\xef\xbb\xbf" + _pretty(_raw_document("bom", [VALUES])),
}
"""Four contracts: ``c`` selects one of ``a``'s files again; ``d`` starts with a byte-order mark."""


def _raw_refusals() -> dict[str, bytes]:
    def changed(**changes: object) -> bytes:
        return _pretty({**_raw_document("article/data/example", [VALUES]), **changes})

    def file(**changes: object) -> bytes:
        return _pretty(_raw_document("article/data/example", [{**VALUES, **changes}]))

    url = f"{REGISTRY}/example/raw/values.csv"
    return {
        "not JSON": b"{",
        "a list": b"[]",
        "schema version true": changed(schema_version=True),
        "schema version 2": changed(schema_version=2),
        "another layer": changed(layer="external"),
        "another repository": changed(repository="example-owner/data"),
        "an uppercase dataset": changed(dataset="Example"),
        "a numeric dataset": changed(dataset=7),
        "a branch": changed(commit="main"),
        "a short commit": changed(commit=COMMIT[:7]),
        "another record": changed(record="datasets/other/metadata.yaml"),
        "a traversing target": changed(target="../escape"),
        "a drive target": changed(target="C:/escape"),
        "a reserved target": changed(target="article/CON"),
        "a trailing dot": changed(target="article."),
        "no files": changed(files=[]),
        "files as an object": changed(files={}),
        "a file as a string": changed(files=["raw/values.csv"]),
        "bytes true": file(bytes=True),
        "bytes negative": file(bytes=-1),
        "bytes as text": file(bytes="29"),
        "sha256 latest": file(sha256="latest"),
        "a backslash path": file(path="raw\\values.csv"),
        "a reserved path": file(path="LPT1.txt"),
        "an http URL": file(url=url.replace("https:", "http:")),
        "another host": file(url=url.replace("raw.githubusercontent.com", "example.invalid")),
        "another commit": file(url=url.replace(COMMIT, "e" * 40)),
        "another dataset": file(url=url.replace("/example/", "/other/")),
        "a query": file(url=url + "?download=1"),
        "a fragment": file(url=url + "#top"),
        "an undecodable URL": file(url=f"{REGISTRY}/example/raw/%ff.csv"),
        "the metadata record as a file, accepted": file(
            url=f"{REGISTRY}/example/metadata.yaml", path="metadata.yaml"
        ),
        "a duplicate destination": _pretty(_raw_document("article/data/example", [VALUES] * 2)),
        "too large": b"{" + b" " * (4 * 1024 * 1024),
    }


def _describe_raw(contract: Any) -> dict[str, object]:
    return {
        "dataset": contract.dataset,
        "commit": contract.commit,
        "contract_sha256": contract.contract_sha256,
        "files": [
            {
                "source_path": item.source_path.as_posix(),
                "destination": item.destination.as_posix(),
                "sha256": item.pin.sha256,
                "size_bytes": item.pin.size_bytes,
            }
            for item in contract.files
        ],
    }


def _raw_report(work: Path) -> dict[str, Any]:
    """Read, resolve and refuse raw contracts below ``work``, directly and through raw-data."""
    contracts, raw = _lab("research.raw_contracts"), _lab("research.raw")
    report: dict[str, Any] = {}
    directory = work / "contracts"
    directory.mkdir(parents=True)
    paths: dict[str, Path] = {}
    for name, payload in RAW_CONTRACTS.items():
        paths[name] = directory / name
        paths[name].write_bytes(payload)
    read = {name: contracts.read_raw_contract(path) for name, path in paths.items()}
    report["read"] = {name: _describe_raw(contract) for name, contract in read.items()}
    refused: dict[str, Any] = {}
    path = directory / "refused.json"
    for label, payload in _raw_refusals().items():
        path.write_bytes(payload)
        refused[label] = _outcome(lambda: _describe_raw(contracts.read_raw_contract(path)))
    report["read refusals"] = refused

    def run(
        batch: tuple[Any, ...], workspace: Path, cache: Path, mirror: _Mirror | None = None
    ) -> dict[str, Any]:
        log: list[str] = [] if mirror is None else mirror.log
        log.clear()
        resolver = raw.RawResolver(cache, mirror_factory=None if mirror is None else lambda: mirror)
        result = _outcome(lambda: contracts.resolve_raw_contracts(resolver, batch, workspace))
        return {**result, "requests": list(log), "workspace": _listing(workspace)}

    batch = tuple(read.values())
    workspace, cache = work / "workspace", work / "cache"
    workspace.mkdir()
    mirror = _Mirror()
    report["first"] = run(batch, workspace, cache, mirror)
    report["replay"] = run(batch, workspace, cache, mirror)
    elsewhere = work / "elsewhere"
    elsewhere.mkdir()
    report["from the cache"] = run(batch, elsewhere, cache)
    report["cache"] = _listing(cache)

    def contract(name: str, document: dict[str, object]) -> Any:
        target = directory / name
        target.write_bytes(_pretty(document))
        return contracts.read_raw_contract(target)

    a = read["a.json"]
    other_bytes = contract(
        "other.json",
        _raw_document("article/data/example", [_file("raw/values.csv", "raw/n.txt", "notes")]),
    )
    other_size = contract(
        "size.json", _raw_document("size", [_file("v.csv", "raw/values.csv", "values", bytes=30)])
    )
    as_file = contract(
        "file.json", _raw_document("article", [_file("data", "raw/values.csv", "values")])
    )
    in_cache = contract("cache.json", _raw_document("cache/sha256", [VALUES]))
    by_case = contract(
        "case.json",
        _raw_document(
            "article/data/example", [VALUES, _file("raw/Values.csv", "raw/values.csv", "values")]
        ),
    )
    key = f"sha256/{VALUES['sha256']}"
    failures: dict[str, Any] = {}
    cases: list[tuple[str, str | None, tuple[Any, ...], bool]] = [
        ("no contracts", None, (), True),
        ("no workspace", "missing", (a,), True),
        ("conflicting destinations", None, (a, other_bytes), True),
        ("conflicting byte counts", None, (a, other_size), True),
        ("destinations differing by case", None, (by_case,), True),
        ("a file and a directory", None, (as_file, a), True),
        ("a destination in the cache", "cache in workspace", (in_cache,), True),
        ("a file as an ancestor", "ancestor", (a,), True),
        ("a corrupt destination", "corrupt destination", (a,), True),
        ("a corrupt cache entry", "corrupt cache", (a,), True),
        ("offline", None, (a,), False),
        ("tampered bytes", "tampered", (a,), True),
        ("an announced length", "length", (a,), True),
    ]
    for label, prepare, batch_, use_mirror in cases:
        root = work / "failures" / label.replace(" ", "-")
        space = root / "workspace"
        space.mkdir(parents=True)
        store = space / "cache" if prepare == "cache in workspace" else root / "cache"
        stand_in = _Mirror() if use_mirror else None
        destination = space / "article/data/example/raw/values.csv"
        if prepare == "missing":
            space.rmdir()
        elif prepare == "ancestor":
            (space / "article").write_bytes(b"x")
        elif prepare == "corrupt destination":
            destination.parent.mkdir(parents=True)
            destination.write_bytes(b"corrupt")
        elif prepare == "corrupt cache":
            (store / "sha256").mkdir(parents=True)
            (store / key).write_bytes(b"corrupt")
        elif prepare == "tampered" and stand_in is not None:
            stand_in.served[key] = PAYLOADS["values"].upper()
        elif prepare == "length" and stand_in is not None:
            stand_in.lengths[key] = len(PAYLOADS["values"]) + 1
        failures[label] = {**run(batch_, space, store, stand_in), "cache": _listing(store)}
    report["resolution refusals"] = failures

    # The raw-data command, which runs the contract resolver the lab's package root registers.
    command = work / "command"
    base = ["--cache-root", str(cache)]
    selected = ["--contract", str(paths["a.json"]), "--contract", str(paths["b.json"])]
    for name in ("offline", "replay"):
        (command / "workspace").mkdir(parents=True, exist_ok=True)
        run_ = _run("raw-data", [*selected, "--workspace", str(command / "workspace"), *base])
        report[f"raw-data {name}"] = {**run_, "workspace": _listing(command / "workspace")}
    (command / "invalid").mkdir()
    invalid = ["--contract", str(paths["a.json"]), "--contract", str(path)]
    report["raw-data invalid later contract"] = {
        **_run("raw-data", [*invalid, "--workspace", str(command / "invalid"), *base]),
        "workspace": _listing(command / "invalid"),
    }
    (command / "miss").mkdir()
    empty = ["--cache-root", str(command / "empty-cache")]
    report["raw-data offline miss"] = {
        **_run("raw-data", [*selected, "--workspace", str(command / "miss"), *empty]),
        "workspace": _listing(command / "miss"),
    }
    registered = _lakehouse("raw.extensions").contract_resolver()
    (command / "registered").mkdir()
    report["registered resolver"] = _outcome(
        lambda: registered(
            raw.RawResolver(cache),
            (paths["c.json"], paths["d.json"]),
            command / "registered",
        )
    )
    return report


def _describe_article(contract: Any) -> dict[str, object]:
    return {
        "article_id": contract.article_id,
        "sha256": contract.sha256,
        "dependencies": [
            {
                "name": item.name,
                "dataset_id": item.pin.dataset_id,
                "catalog_sha256": item.pin.catalog_sha256,
                "parquet_sha256": item.pin.parquet_sha256,
                "columns": list(item.pin.columns),
            }
            for item in contract.dependencies
        ],
    }


def _portable(report: Any, root: Path) -> Any:
    """A resolution with each cached path relative to the cache root, its key order kept."""
    for item in report["datasets"].values():
        item["path"] = Path(item["path"]).relative_to(root).as_posix()
    return report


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
        payload = f"synthetic stand-in for the {name} table\n".encode()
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
        "manifest_sha256": _sha(b"synthetic registry manifest for the contracts"),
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
                "sha256": _sha(b"synthetic raw object for the contracts"),
            }
        ],
    }
    manifest = {
        "schema_version": 1,
        "family": "ons-pay",
        "vintage_sha256": _sha(b"synthetic vintage for the contracts"),
        "sources": [source],
        "sql_sha256": {},
        "tables": tables,
    }
    return manifest, tuple(candidates)


def _dependency(entry: Any, name: str, columns: list[str] | None = None) -> dict[str, object]:
    item: dict[str, object] = {
        "name": name,
        "dataset_id": entry.definition.dataset_id,
        "catalog_sha256": entry.catalog_sha256,
        "parquet_sha256": entry.parquet_sha256,
    }
    if columns is not None:
        item["columns"] = columns
    return item


def _article_report(work: Path) -> dict[str, Any]:
    """Read, resolve and refuse article contracts over a synthetic catalogue below ``work``."""
    contracts, catalog = _lab("research.contracts"), _lab("research.catalog")
    report: dict[str, Any] = {}
    manifest, candidates = _ons_catalogue(work / "candidates")
    archive_root = work / "archive"
    archive = catalog.LocalBlobStore(archive_root)
    report["published"] = catalog.publish_catalogue(archive, manifest, candidates)["catalog_sha256"]
    cache = work / "cache"
    reader = catalog.DataCatalog(cache, store=archive)
    entries = {entry.definition.dataset_id: entry for entry in reader.list()}
    pay = entries["ons-pay.geography_year"]
    yoy = entries["ons-pay.local_authority_yoy"]
    observations = entries["ons-pay.observations"]
    first = _dependency(pay, "pay", ["pay_year", "median_area_weekly_pay_gbp"])
    one = {"schema_version": 1, "article_id": "wage-comparison", "datasets": [first]}
    three = {
        "schema_version": 1,
        "article_id": "ons-pay-example-3",
        "datasets": [
            _dependency(observations, "observations"),
            _dependency(yoy, "yoy", ["area_code", "pay_year", "yoy_nominal_pct"]),
            _dependency(pay, "pay_all", []),
        ],
    }
    generic = {
        "schema_version": 1,
        "article_id": "generic",
        "datasets": [
            {
                "name": "example",
                "dataset_id": "example.observations",
                "catalog_sha256": "1" * 64,
                "parquet_sha256": "2" * 64,
                "columns": ["year", "anything"],
            }
        ],
    }
    hundred = {
        "schema_version": 1,
        "article_id": "a",
        "datasets": [_dependency(pay, f"pay_{index}") for index in range(100)],
    }
    directory = work / "contracts"
    directory.mkdir()
    documents = {
        "one.json": catalog.canonical(one),
        "three.json": _pretty(three),
        "generic.json": _pretty(generic),
        "hundred.json": json.dumps(hundred).encode("utf-8"),
    }
    read: dict[str, Any] = {}
    for name, payload in documents.items():
        (directory / name).write_bytes(payload)
        read[name] = contracts.read_contract(directory / name)
    report["read"] = {name: _describe_article(contract) for name, contract in read.items()}
    report["resolve"] = {
        name: _portable(contracts.resolve_contract(reader, read[name]), reader.cache_root)
        for name in ("one.json", "three.json")
    }
    offline = catalog.DataCatalog(cache)
    report["resolve offline"] = {
        name: _portable(contracts.resolve_contract(offline, read[name]), offline.cache_root)
        for name in ("one.json", "three.json")
    }
    report["cache"] = _listing(cache)

    def changed(**changes: object) -> bytes:
        payload: bytes = catalog.canonical({**one, "datasets": [{**first, **changes}]})
        return payload

    def top(**changes: object) -> bytes:
        payload: bytes = catalog.canonical({**one, **changes})
        return payload

    refusals: dict[str, bytes] = {
        "not JSON": b"{",
        "a list": b"[]",
        "no datasets key": catalog.canonical({"schema_version": 1, "article_id": "a"}),
        "another key": top(title="Example"),
        "schema version true": top(schema_version=True),
        "schema version as text": top(schema_version="1"),
        "an uppercase article ID": top(article_id="Wage"),
        "a trailing hyphen": top(article_id="wage-"),
        "no dependency": top(datasets=[]),
        "101 dependencies": top(datasets=[{**first, "name": f"pay_{n}"} for n in range(101)]),
        "a dependency as a string": top(datasets=["pay"]),
        "no Parquet pin": top(
            datasets=[{key: value for key, value in first.items() if key != "parquet_sha256"}]
        ),
        "another dependency key": changed(path="x.parquet"),
        "an alias starting with a digit": changed(name="1pay"),
        "a 65-character alias": changed(name="a" * 65),
        "a duplicate alias": top(datasets=[first, first]),
        "columns as text": changed(columns="pay_year"),
        "a catalogue named latest": changed(catalog_sha256="latest"),
        "an uppercase catalogue pin": changed(catalog_sha256="F" * 64),
        "a short Parquet pin": changed(parquet_sha256="d" * 63),
        "an invalid dataset ID": changed(dataset_id="ons-pay"),
        "a duplicate column": changed(columns=["pay_year", "pay_year"]),
        "a column outside the model": changed(columns=["missing"]),
        "an unknown static dataset": changed(dataset_id="gdp-resilience.unknown"),
        "too large": b"{" + b" " * (1024 * 1024),
    }
    refused: dict[str, Any] = {}
    path = directory / "refused.json"
    for label, payload in refusals.items():
        path.write_bytes(payload)
        refused[label] = _outcome(lambda: _describe_article(contracts.read_contract(path)))
    refused["a directory"] = _outcome(lambda: contracts.read_contract(directory))
    refused["a missing file"] = _outcome(lambda: contracts.read_contract(directory / "absent"))
    report["read refusals"] = refused

    def resolution(name: str, document: object, store: Any, root: Path) -> dict[str, Any]:
        target = directory / name
        target.write_bytes(catalog.canonical(document))
        local = catalog.DataCatalog(root, store=store)
        result = _outcome(
            lambda: _portable(
                contracts.resolve_contract(local, contracts.read_contract(target)), local.cache_root
            )
        )
        return {**result, "cache": _listing(root)}

    failures: dict[str, Any] = {}
    failures["another table's Parquet pin"] = resolution(
        "differs.json",
        {**one, "datasets": [{**first, "parquet_sha256": yoy.parquet_sha256}]},
        archive,
        work / "failures" / "differs",
    )
    failures["an unknown catalogue"] = resolution(
        "unknown.json",
        {**one, "datasets": [{**first, "catalog_sha256": "c" * 64}]},
        archive,
        work / "failures" / "unknown",
    )
    failures["no catalogue offline"] = resolution(
        "offline.json", one, None, work / "failures" / "offline"
    )
    tampered = work / "failures" / "tampered"
    tampered_archive = catalog.LocalBlobStore(tampered / "archive")
    catalog.publish_catalogue(tampered_archive, manifest, candidates)
    (tampered / "archive" / "parquet" / "v1" / f"{pay.parquet_sha256}.parquet").write_bytes(
        b"tampered"
    )
    failures["a tampered archive"] = resolution(
        "tampered.json", one, tampered_archive, tampered / "cache"
    )
    report["resolution refusals"] = failures

    # The research-data resolve operation, which the lab's package root registers.
    local = ["--backend", "local", "--archive-root", str(archive_root)]
    command = work / "command-cache"
    one_path, three_path = str(directory / "one.json"), str(directory / "three.json")
    report["research-data resolve"] = _run(
        "research-data", ["resolve", "--contract", one_path, *local, "--cache-root", str(command)]
    )
    report["research-data resolve offline"] = _run(
        "research-data", ["resolve", "--contract", one_path, "--cache-root", str(command)]
    )
    report["research-data resolve offline miss"] = _run(
        "research-data", ["resolve", "--contract", three_path, "--cache-root", str(command)]
    )
    report["research-data resolve refused contract"] = _run(
        "research-data", ["resolve", "--contract", str(path), *local]
    )
    report["research-data cache"] = _listing(command)
    return report


def _usage_report(root: Path) -> dict[str, Any]:
    contract = ["--contract", str(root / "c.json")]
    return {
        "raw-data": [
            _run("raw-data", contract),
            _run("raw-data", [*contract, "--workspace", str(root), "--size-bytes", "1"]),
            _run("raw-data", [*contract, "--sha256", "e" * 64]),
            _run("raw-data", ["--contract"]),
        ],
        "research-data": [
            _run("research-data", ["resolve"]),
            _run("research-data", ["resolve", "--contract"]),
            _run("research-data", ["resolve", "--backend", "local"]),
        ],
    }


def access_report() -> bytes:
    """The report: help texts, usage errors and contract outputs over temporary data."""
    with _report_environment() as root:
        report = {
            "help": {name: _run(name, ["--help"]) for name in COMMANDS},
            "usage": _usage_report(root),
            "raw": _raw_report(root / "raw"),
            "article": _article_report(root / "article"),
        }
        return json.dumps(_value(report), indent=1, ensure_ascii=False).encode("utf-8")


# ---------------------------------------------------------------------------
# Frozen names and report
# ---------------------------------------------------------------------------

PUBLIC_NAMES = {
    "research.contracts": (
        "ArticleContract",
        "ArticleDependency",
        "DataCatalog",
        "DatasetPin",
        "MAX_MANIFEST",
        "ResearchDataError",
        "hash_value",
        "read_contract",
        "read_file",
        "resolve_contract",
        "sha256",
    ),
    "research.raw_contracts": (
        "ContractFile",
        "RawContract",
        "RawDataError",
        "RawPin",
        "RawResolver",
        "read_raw_contract",
        "resolve_raw_contracts",
        "verify_raw_stream",
    ),
}
"""The public names each aliased lab module had before the change, from its own source."""

REPORT = (
    b'{\n "help": {\n  "raw-data": {\n   "exit": 0,\n   "stdout": [\n    "usage: data-platform-lab '
    b"raw-data [-h] (--sha256 SHA256 | --contract CONTRACT) [--size-bytes SIZE_BYTES] [--workspace "
    b"WORKSPACE] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-e"
    b'ndpoint R2_ENDPOINT]",\n    "",\n    "options:",\n    "  -h, --help            show this help'
    b' message and exit",\n    "  --sha256 SHA256",\n    "  --contract CONTRACT",\n    "  --size-by'
    b'tes SIZE_BYTES",\n    "  --workspace WORKSPACE",\n    "  --backend {offline,r2}",\n    "  --c'
    b'ache-root CACHE_ROOT",\n    "  --r2-bucket R2_BUCKET",\n    "  --r2-endpoint R2_ENDPOINT"\n  '
    b' ],\n   "stderr": []\n  },\n  "research-data": {\n   "exit": 0,\n   "stdout": [\n    "usage: '
    b"research-data [-h] [--backend {offline,local,r2}] [--archive-root ARCHIVE_ROOT] [--cache-root"
    b" CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT] [--query QUERY] [--include-p"
    b"artitioned] [--dataset-id DATASET_ID] [--catalog-sha256 CATALOG_SHA256] [--parquet-sha256 PAR"
    b"QUET_SHA256] [--column COLUMN] [--contract CONTRACT] [--sources SOURCES] [--handoff-dir HANDO"
    b"FF_DIR] [--work-root WORK_ROOT] [--prepared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTA"
    b"GE_SHA256] [--registry-commit REGISTRY_COMMIT] [--source-sha256 SOURCE_SHA256] [--curation-ma"
    b"nifest-sha256 CURATION_MANIFEST_SHA256] [--recipe RECIPE] [--inventory-manifest INVENTORY_MAN"
    b"IFEST] [--registry-catalog REGISTRY_CATALOG] [--apply] {models,list,search,archive-gdp,archiv"
    b'e-ons,archive-generic,load,resolve}",\n    "",\n    "Discover, archive and reuse immutable an'
    b'alytical data across articles.",\n    "",\n    "positional arguments:",\n    "  {models,list,'
    b'search,archive-gdp,archive-ons,archive-generic,load,resolve}",\n    "",\n    "options:",\n   '
    b' "  -h, --help            show this help message and exit",\n    "  --backend {offline,local,'
    b'r2}",\n    "  --archive-root ARCHIVE_ROOT",\n    "  --cache-root CACHE_ROOT",\n    "  --r2-bu'
    b'cket R2_BUCKET",\n    "  --r2-endpoint R2_ENDPOINT",\n    "  --query QUERY",\n    "  --includ'
    b'e-partitioned",\n    "  --dataset-id DATASET_ID",\n    "  --catalog-sha256 CATALOG_SHA256",\n'
    b'    "  --parquet-sha256 PARQUET_SHA256",\n    "  --column COLUMN",\n    "  --contract CONTRAC'
    b'T",\n    "  --sources SOURCES",\n    "  --handoff-dir HANDOFF_DIR",\n    "  --work-root WORK_'
    b'ROOT",\n    "  --prepared-receipt PREPARED_RECEIPT",\n    "  --vintage-sha256 VINTAGE_SHA256"'
    b',\n    "  --registry-commit REGISTRY_COMMIT",\n    "  --source-sha256 SOURCE_SHA256",\n    " '
    b' --curation-manifest-sha256 CURATION_MANIFEST_SHA256",\n    "  --recipe RECIPE",\n    "  --in'
    b'ventory-manifest INVENTORY_MANIFEST",\n    "  --registry-catalog REGISTRY_CATALOG",\n    "  -'
    b'-apply"\n   ],\n   "stderr": []\n  }\n },\n "usage": {\n  "raw-data": [\n   {\n    "exit": 2,'
    b'\n    "stdout": [],\n    "stderr": [\n     "usage: data-platform-lab raw-data [-h] (--sha256 '
    b"SHA256 | --contract CONTRACT) [--size-bytes SIZE_BYTES] [--workspace WORKSPACE] [--backend {o"
    b'ffline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT]",\n'
    b'     "data-platform-lab raw-data: error: --contract requires --workspace and excludes --size-'
    b'bytes."\n    ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage:'
    b" data-platform-lab raw-data [-h] (--sha256 SHA256 | --contract CONTRACT) [--size-bytes SIZE_B"
    b"YTES] [--workspace WORKSPACE] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket"
    b' R2_BUCKET] [--r2-endpoint R2_ENDPOINT]",\n     "data-platform-lab raw-data: error: --contrac'
    b't requires --workspace and excludes --size-bytes."\n    ]\n   },\n   {\n    "exit": 2,\n    "'
    b'stdout": [],\n    "stderr": [\n     "usage: data-platform-lab raw-data [-h] (--sha256 SHA256 '
    b"| --contract CONTRACT) [--size-bytes SIZE_BYTES] [--workspace WORKSPACE] [--backend {offline,"
    b'r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoint R2_ENDPOINT]",\n     "d'
    b'ata-platform-lab raw-data: error: argument --sha256: not allowed with argument --contract"\n '
    b'   ]\n   },\n   {\n    "exit": 2,\n    "stdout": [],\n    "stderr": [\n     "usage: data-plat'
    b"form-lab raw-data [-h] (--sha256 SHA256 | --contract CONTRACT) [--size-bytes SIZE_BYTES] [--w"
    b"orkspace WORKSPACE] [--backend {offline,r2}] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET"
    b'] [--r2-endpoint R2_ENDPOINT]",\n     "data-platform-lab raw-data: error: argument --contract'
    b': expected one argument"\n    ]\n   }\n  ],\n  "research-data": [\n   {\n    "exit": 2,\n    '
    b'"stdout": [],\n    "stderr": [\n     "usage: research-data [-h] [--backend {offline,local,r2}'
    b"] [--archive-root ARCHIVE_ROOT] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpo"
    b"int R2_ENDPOINT] [--query QUERY] [--include-partitioned] [--dataset-id DATASET_ID] [--catalog"
    b"-sha256 CATALOG_SHA256] [--parquet-sha256 PARQUET_SHA256] [--column COLUMN] [--contract CONTR"
    b"ACT] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prepared-rece"
    b"ipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--registry-commit REGISTRY_COMMIT] ["
    b"--source-sha256 SOURCE_SHA256] [--curation-manifest-sha256 CURATION_MANIFEST_SHA256] [--recip"
    b"e RECIPE] [--inventory-manifest INVENTORY_MANIFEST] [--registry-catalog REGISTRY_CATALOG] [--"
    b'apply] {models,list,search,archive-gdp,archive-ons,archive-generic,load,resolve}",\n     "res'
    b'earch-data: error: Select an article --contract."\n    ]\n   },\n   {\n    "exit": 2,\n    "s'
    b'tdout": [],\n    "stderr": [\n     "usage: research-data [-h] [--backend {offline,local,r2}] '
    b"[--archive-root ARCHIVE_ROOT] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [--r2-endpoin"
    b"t R2_ENDPOINT] [--query QUERY] [--include-partitioned] [--dataset-id DATASET_ID] [--catalog-s"
    b"ha256 CATALOG_SHA256] [--parquet-sha256 PARQUET_SHA256] [--column COLUMN] [--contract CONTRAC"
    b"T] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prepared-receip"
    b"t PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--registry-commit REGISTRY_COMMIT] [--"
    b"source-sha256 SOURCE_SHA256] [--curation-manifest-sha256 CURATION_MANIFEST_SHA256] [--recipe "
    b"RECIPE] [--inventory-manifest INVENTORY_MANIFEST] [--registry-catalog REGISTRY_CATALOG] [--ap"
    b'ply] {models,list,search,archive-gdp,archive-ons,archive-generic,load,resolve}",\n     "resea'
    b'rch-data: error: argument --contract: expected one argument"\n    ]\n   },\n   {\n    "exit":'
    b' 2,\n    "stdout": [],\n    "stderr": [\n     "usage: research-data [-h] [--backend {offline,'
    b"local,r2}] [--archive-root ARCHIVE_ROOT] [--cache-root CACHE_ROOT] [--r2-bucket R2_BUCKET] [-"
    b"-r2-endpoint R2_ENDPOINT] [--query QUERY] [--include-partitioned] [--dataset-id DATASET_ID] ["
    b"--catalog-sha256 CATALOG_SHA256] [--parquet-sha256 PARQUET_SHA256] [--column COLUMN] [--contr"
    b"act CONTRACT] [--sources SOURCES] [--handoff-dir HANDOFF_DIR] [--work-root WORK_ROOT] [--prep"
    b"ared-receipt PREPARED_RECEIPT] [--vintage-sha256 VINTAGE_SHA256] [--registry-commit REGISTRY_"
    b"COMMIT] [--source-sha256 SOURCE_SHA256] [--curation-manifest-sha256 CURATION_MANIFEST_SHA256]"
    b" [--recipe RECIPE] [--inventory-manifest INVENTORY_MANIFEST] [--registry-catalog REGISTRY_CAT"
    b'ALOG] [--apply] {models,list,search,archive-gdp,archive-ons,archive-generic,load,resolve}",\n'
    b'     "research-data: error: Select an article --contract."\n    ]\n   }\n  ]\n },\n "raw": {'
    b'\n  "read": {\n   "a.json": {\n    "dataset": "example",\n    "commit": "abcdef0123456789abcd'
    b'ef0123456789abcdef01",\n    "contract_sha256": "587cb8ce1e09d0c7fc65020f824bee2a208b573dd5548'
    b'0cf7dae2181832f6617",\n    "files": [\n     {\n      "source_path": "datasets/example/raw/val'
    b'ues.csv",\n      "destination": "article/data/example/raw/values.csv",\n      "sha256": "944e'
    b'249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n      "size_bytes": 29\n     '
    b'},\n     {\n      "source_path": "datasets/example/raw/notes.txt",\n      "destination": "art'
    b'icle/data/example/raw/notes.txt",\n      "sha256": "dfc1616b1d5321b88dc1d0a455bcc12c77defce87'
    b'b76ca49b019309a6f96fb85",\n      "size_bytes": 39\n     }\n    ]\n   },\n   "b.json": {\n    '
    b'"dataset": "two-words",\n    "commit": "abcdef0123456789abcdef0123456789abcdef01",\n    "cont'
    b'ract_sha256": "4ffc252834508a6620533f1201ed64a03cc1fd7178b7865a9cb58450f2eca417",\n    "files'
    b'": [\n     {\n      "source_path": "datasets/two-words/raw/values.csv",\n      "destination":'
    b' "other/data/local/values.csv",\n      "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1'
    b'bb6fdac6da05f4cbadc07",\n      "size_bytes": 29\n     },\n     {\n      "source_path": "datas'
    b'ets/two-words/raw/counts.csv",\n      "destination": "other/data/counts.csv",\n      "sha256"'
    b': "2f68c6f739db949b134fff1842a36271ee895c474e4d4e87f40b480769a607c4",\n      "size_bytes": 18'
    b'\n     },\n     {\n      "source_path": "datasets/two-words/raw/large file.bin",\n      "dest'
    b'ination": "other/data/large.bin",\n      "sha256": "5458c23abbce8d80a1b5b46d0555aa348c762d344'
    b'e86b9f833d54ce982f3832f",\n      "size_bytes": 1049600\n     }\n    ]\n   },\n   "c.json": {'
    b'\n    "dataset": "example",\n    "commit": "abcdef0123456789abcdef0123456789abcdef01",\n    "'
    b'contract_sha256": "68d00f8245249f2bb9794be83043f642b42483e20a94f631bbdd99458b854173",\n    "f'
    b'iles": [\n     {\n      "source_path": "datasets/example/raw/values.csv",\n      "destination'
    b'": "article/data/example/raw/values.csv",\n      "sha256": "944e249cff502e6a4719dfbfc1aec7289'
    b'6b41fb5bc1bb6fdac6da05f4cbadc07",\n      "size_bytes": 29\n     }\n    ]\n   },\n   "d.json":'
    b' {\n    "dataset": "example",\n    "commit": "abcdef0123456789abcdef0123456789abcdef01",\n   '
    b' "contract_sha256": "f3586304aa6d1e9d5ff17628df4dfb349b0e2937f3df05d97da3ee90e6362573",\n    '
    b'"files": [\n     {\n      "source_path": "datasets/example/raw/values.csv",\n      "destinati'
    b'on": "bom/raw/values.csv",\n      "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fd'
    b'ac6da05f4cbadc07",\n      "size_bytes": 29\n     }\n    ]\n   }\n  },\n  "read refusals": {\n'
    b'   "not JSON": {\n    "error": "RawDataError",\n    "message": "Invalid consumer contract JSO'
    b'N."\n   },\n   "a list": {\n    "error": "RawDataError",\n    "message": "Invalid consumer co'
    b'ntract JSON."\n   },\n   "schema version true": {\n    "error": "RawDataError",\n    "message'
    b'": "Only canonical v1 registry file-list contracts are supported."\n   },\n   "schema version'
    b' 2": {\n    "error": "RawDataError",\n    "message": "Only canonical v1 registry file-list co'
    b'ntracts are supported."\n   },\n   "another layer": {\n    "error": "RawDataError",\n    "mes'
    b'sage": "Only canonical v1 registry file-list contracts are supported."\n   },\n   "another re'
    b'pository": {\n    "error": "RawDataError",\n    "message": "Only canonical v1 registry file-l'
    b'ist contracts are supported."\n   },\n   "an uppercase dataset": {\n    "error": "RawDataErro'
    b'r",\n    "message": "Expected a canonical dataset ID and full registry commit."\n   },\n   "a'
    b' numeric dataset": {\n    "error": "RawDataError",\n    "message": "Expected a nonempty strin'
    b'g in the consumer contract."\n   },\n   "a branch": {\n    "error": "RawDataError",\n    "mes'
    b'sage": "Expected a canonical dataset ID and full registry commit."\n   },\n   "a short commit'
    b'": {\n    "error": "RawDataError",\n    "message": "Expected a canonical dataset ID and full '
    b'registry commit."\n   },\n   "another record": {\n    "error": "RawDataError",\n    "message"'
    b': "Registry metadata path does not match the dataset."\n   },\n   "a traversing target": {\n '
    b'   "error": "RawDataError",\n    "message": "Unsafe relative path in the consumer contract."'
    b'\n   },\n   "a drive target": {\n    "error": "RawDataError",\n    "message": "Unsafe relativ'
    b'e path in the consumer contract."\n   },\n   "a reserved target": {\n    "error": "RawDataErr'
    b'or",\n    "message": "Reserved destination path in the consumer contract."\n   },\n   "a trai'
    b'ling dot": {\n    "error": "RawDataError",\n    "message": "Unsafe relative path in the consu'
    b'mer contract."\n   },\n   "no files": {\n    "error": "RawDataError",\n    "message": "Expect'
    b'ed a nonempty canonical file list."\n   },\n   "files as an object": {\n    "error": "RawData'
    b'Error",\n    "message": "Expected a nonempty canonical file list."\n   },\n   "a file as a st'
    b'ring": {\n    "error": "RawDataError",\n    "message": "Expected a JSON object in the consume'
    b'r contract."\n   },\n   "bytes true": {\n    "error": "RawDataError",\n    "message": "Each c'
    b'anonical file must have an exact byte count."\n   },\n   "bytes negative": {\n    "error": "R'
    b'awDataError",\n    "message": "Expected a nonnegative integer file size."\n   },\n   "bytes a'
    b's text": {\n    "error": "RawDataError",\n    "message": "Each canonical file must have an ex'
    b'act byte count."\n   },\n   "sha256 latest": {\n    "error": "RawDataError",\n    "message": '
    b'"Expected a lowercase SHA-256 digest."\n   },\n   "a backslash path": {\n    "error": "RawDat'
    b'aError",\n    "message": "Unsafe relative path in the consumer contract."\n   },\n   "a reser'
    b'ved path": {\n    "error": "RawDataError",\n    "message": "Reserved destination path in the '
    b'consumer contract."\n   },\n   "an http URL": {\n    "error": "RawDataError",\n    "message":'
    b' "Canonical URL does not match the pinned registry dataset."\n   },\n   "another host": {\n  '
    b'  "error": "RawDataError",\n    "message": "Canonical URL does not match the pinned registry '
    b'dataset."\n   },\n   "another commit": {\n    "error": "RawDataError",\n    "message": "Canon'
    b'ical URL does not match the pinned registry dataset."\n   },\n   "another dataset": {\n    "e'
    b'rror": "RawDataError",\n    "message": "Canonical URL does not match the pinned registry data'
    b'set."\n   },\n   "a query": {\n    "error": "RawDataError",\n    "message": "Canonical URL do'
    b'es not match the pinned registry dataset."\n   },\n   "a fragment": {\n    "error": "RawDataE'
    b'rror",\n    "message": "Canonical URL does not match the pinned registry dataset."\n   },\n  '
    b' "an undecodable URL": {\n    "error": "UnicodeDecodeError",\n    "message": "\'utf-8\' codec'
    b' can\'t decode byte 0xff in position 82: invalid start byte"\n   },\n   "the metadata record '
    b'as a file, accepted": {\n    "value": {\n     "dataset": "example",\n     "commit": "abcdef01'
    b'23456789abcdef0123456789abcdef01",\n     "contract_sha256": "144b1472aaf2681424f09f7c13aeab3a'
    b'57de8921850700bc8b7b568660670e37",\n     "files": [\n      {\n       "source_path": "datasets'
    b'/example/metadata.yaml",\n       "destination": "article/data/example/metadata.yaml",\n      '
    b' "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n       "size_'
    b'bytes": 29\n      }\n     ]\n    }\n   },\n   "a duplicate destination": {\n    "error": "Raw'
    b'DataError",\n    "message": "Duplicate destination inside a consumer contract."\n   },\n   "t'
    b'oo large": {\n    "error": "RawDataError",\n    "message": "Consumer contract exceeds the sup'
    b'ported size."\n   }\n  },\n  "first": {\n   "value": {\n    "contracts": [\n     {\n      "da'
    b'taset": "example",\n      "repository": "DiogoRibeiro7/data",\n      "commit": "abcdef0123456'
    b'789abcdef0123456789abcdef01",\n      "contract_sha256": "587cb8ce1e09d0c7fc65020f824bee2a208b'
    b'573dd55480cf7dae2181832f6617",\n      "files": [\n       {\n        "source_path": "datasets/'
    b'example/raw/values.csv",\n        "path": "article/data/example/raw/values.csv",\n        "sh'
    b'a256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n        "size_byt'
    b'es": 29,\n        "transport": "r2"\n       },\n       {\n        "source_path": "datasets/ex'
    b'ample/raw/notes.txt",\n        "path": "article/data/example/raw/notes.txt",\n        "sha256'
    b'": "dfc1616b1d5321b88dc1d0a455bcc12c77defce87b76ca49b019309a6f96fb85",\n        "size_bytes":'
    b' 39,\n        "transport": "r2"\n       }\n      ]\n     },\n     {\n      "dataset": "two-wo'
    b'rds",\n      "repository": "DiogoRibeiro7/data",\n      "commit": "abcdef0123456789abcdef0123'
    b'456789abcdef01",\n      "contract_sha256": "4ffc252834508a6620533f1201ed64a03cc1fd7178b7865a9'
    b'cb58450f2eca417",\n      "files": [\n       {\n        "source_path": "datasets/two-words/raw'
    b'/values.csv",\n        "path": "other/data/local/values.csv",\n        "sha256": "944e249cff5'
    b'02e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n        "size_bytes": 29,\n        "'
    b'transport": "cache"\n       },\n       {\n        "source_path": "datasets/two-words/raw/coun'
    b'ts.csv",\n        "path": "other/data/counts.csv",\n        "sha256": "2f68c6f739db949b134fff'
    b'1842a36271ee895c474e4d4e87f40b480769a607c4",\n        "size_bytes": 18,\n        "transport":'
    b' "r2"\n       },\n       {\n        "source_path": "datasets/two-words/raw/large file.bin",\n'
    b'        "path": "other/data/large.bin",\n        "sha256": "5458c23abbce8d80a1b5b46d0555aa348'
    b'c762d344e86b9f833d54ce982f3832f",\n        "size_bytes": 1049600,\n        "transport": "r2"'
    b'\n       }\n      ]\n     },\n     {\n      "dataset": "example",\n      "repository": "Diogo'
    b'Ribeiro7/data",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract'
    b'_sha256": "68d00f8245249f2bb9794be83043f642b42483e20a94f631bbdd99458b854173",\n      "files":'
    b' [\n       {\n        "source_path": "datasets/example/raw/values.csv",\n        "path": "art'
    b'icle/data/example/raw/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41f'
    b'b5bc1bb6fdac6da05f4cbadc07",\n        "size_bytes": 29,\n        "transport": "r2"\n       }'
    b'\n      ]\n     },\n     {\n      "dataset": "example",\n      "repository": "DiogoRibeiro7/d'
    b'ata",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha256": '
    b'"f3586304aa6d1e9d5ff17628df4dfb349b0e2937f3df05d97da3ee90e6362573",\n      "files": [\n      '
    b' {\n        "source_path": "datasets/example/raw/values.csv",\n        "path": "bom/raw/value'
    b's.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07"'
    b',\n        "size_bytes": 29,\n        "transport": "cache"\n       }\n      ]\n     }\n    ],'
    b'\n    "unique_destinations": 6,\n    "workspace_reused": 0,\n    "r2_downloads": 4,\n    "cac'
    b'he_hits": 2\n   },\n   "requests": [\n    "sha256/944e249cff502e6a4719dfbfc1aec72896b41fb5bc1'
    b'bb6fdac6da05f4cbadc07",\n    "sha256/dfc1616b1d5321b88dc1d0a455bcc12c77defce87b76ca49b019309a'
    b'6f96fb85",\n    "sha256/2f68c6f739db949b134fff1842a36271ee895c474e4d4e87f40b480769a607c4",\n '
    b'   "sha256/5458c23abbce8d80a1b5b46d0555aa348c762d344e86b9f833d54ce982f3832f"\n   ],\n   "work'
    b'space": [\n    "article/data/example/raw/notes.txt 39",\n    "article/data/example/raw/values'
    b'.csv 29",\n    "bom/raw/values.csv 29",\n    "other/data/counts.csv 18",\n    "other/data/lar'
    b'ge.bin 1049600",\n    "other/data/local/values.csv 29"\n   ]\n  },\n  "replay": {\n   "value"'
    b': {\n    "contracts": [\n     {\n      "dataset": "example",\n      "repository": "DiogoRibei'
    b'ro7/data",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha2'
    b'56": "587cb8ce1e09d0c7fc65020f824bee2a208b573dd55480cf7dae2181832f6617",\n      "files": [\n '
    b'      {\n        "source_path": "datasets/example/raw/values.csv",\n        "path": "article/'
    b'data/example/raw/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1'
    b'bb6fdac6da05f4cbadc07",\n        "size_bytes": 29,\n        "transport": "workspace"\n       '
    b'},\n       {\n        "source_path": "datasets/example/raw/notes.txt",\n        "path": "arti'
    b'cle/data/example/raw/notes.txt",\n        "sha256": "dfc1616b1d5321b88dc1d0a455bcc12c77defce8'
    b'7b76ca49b019309a6f96fb85",\n        "size_bytes": 39,\n        "transport": "workspace"\n    '
    b'   }\n      ]\n     },\n     {\n      "dataset": "two-words",\n      "repository": "DiogoRibe'
    b'iro7/data",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha'
    b'256": "4ffc252834508a6620533f1201ed64a03cc1fd7178b7865a9cb58450f2eca417",\n      "files": [\n'
    b'       {\n        "source_path": "datasets/two-words/raw/values.csv",\n        "path": "other'
    b'/data/local/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fd'
    b'ac6da05f4cbadc07",\n        "size_bytes": 29,\n        "transport": "workspace"\n       },\n '
    b'      {\n        "source_path": "datasets/two-words/raw/counts.csv",\n        "path": "other/'
    b'data/counts.csv",\n        "sha256": "2f68c6f739db949b134fff1842a36271ee895c474e4d4e87f40b480'
    b'769a607c4",\n        "size_bytes": 18,\n        "transport": "workspace"\n       },\n       {'
    b'\n        "source_path": "datasets/two-words/raw/large file.bin",\n        "path": "other/dat'
    b'a/large.bin",\n        "sha256": "5458c23abbce8d80a1b5b46d0555aa348c762d344e86b9f833d54ce982f'
    b'3832f",\n        "size_bytes": 1049600,\n        "transport": "workspace"\n       }\n      ]'
    b'\n     },\n     {\n      "dataset": "example",\n      "repository": "DiogoRibeiro7/data",\n  '
    b'    "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha256": "68d00f82'
    b'45249f2bb9794be83043f642b42483e20a94f631bbdd99458b854173",\n      "files": [\n       {\n     '
    b'   "source_path": "datasets/example/raw/values.csv",\n        "path": "article/data/example/r'
    b'aw/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4'
    b'cbadc07",\n        "size_bytes": 29,\n        "transport": "workspace"\n       }\n      ]\n  '
    b'   },\n     {\n      "dataset": "example",\n      "repository": "DiogoRibeiro7/data",\n      '
    b'"commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha256": "f3586304aa6d'
    b'1e9d5ff17628df4dfb349b0e2937f3df05d97da3ee90e6362573",\n      "files": [\n       {\n        "'
    b'source_path": "datasets/example/raw/values.csv",\n        "path": "bom/raw/values.csv",\n    '
    b'    "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n        "s'
    b'ize_bytes": 29,\n        "transport": "workspace"\n       }\n      ]\n     }\n    ],\n    "un'
    b'ique_destinations": 6,\n    "workspace_reused": 6,\n    "r2_downloads": 0,\n    "cache_hits":'
    b' 0\n   },\n   "requests": [],\n   "workspace": [\n    "article/data/example/raw/notes.txt 39"'
    b',\n    "article/data/example/raw/values.csv 29",\n    "bom/raw/values.csv 29",\n    "other/da'
    b'ta/counts.csv 18",\n    "other/data/large.bin 1049600",\n    "other/data/local/values.csv 29"'
    b'\n   ]\n  },\n  "from the cache": {\n   "value": {\n    "contracts": [\n     {\n      "datase'
    b't": "example",\n      "repository": "DiogoRibeiro7/data",\n      "commit": "abcdef0123456789a'
    b'bcdef0123456789abcdef01",\n      "contract_sha256": "587cb8ce1e09d0c7fc65020f824bee2a208b573d'
    b'd55480cf7dae2181832f6617",\n      "files": [\n       {\n        "source_path": "datasets/exam'
    b'ple/raw/values.csv",\n        "path": "article/data/example/raw/values.csv",\n        "sha256'
    b'": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n        "size_bytes":'
    b' 29,\n        "transport": "cache"\n       },\n       {\n        "source_path": "datasets/exa'
    b'mple/raw/notes.txt",\n        "path": "article/data/example/raw/notes.txt",\n        "sha256"'
    b': "dfc1616b1d5321b88dc1d0a455bcc12c77defce87b76ca49b019309a6f96fb85",\n        "size_bytes": '
    b'39,\n        "transport": "cache"\n       }\n      ]\n     },\n     {\n      "dataset": "two-'
    b'words",\n      "repository": "DiogoRibeiro7/data",\n      "commit": "abcdef0123456789abcdef01'
    b'23456789abcdef01",\n      "contract_sha256": "4ffc252834508a6620533f1201ed64a03cc1fd7178b7865'
    b'a9cb58450f2eca417",\n      "files": [\n       {\n        "source_path": "datasets/two-words/r'
    b'aw/values.csv",\n        "path": "other/data/local/values.csv",\n        "sha256": "944e249cf'
    b'f502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n        "size_bytes": 29,\n       '
    b' "transport": "cache"\n       },\n       {\n        "source_path": "datasets/two-words/raw/co'
    b'unts.csv",\n        "path": "other/data/counts.csv",\n        "sha256": "2f68c6f739db949b134f'
    b'ff1842a36271ee895c474e4d4e87f40b480769a607c4",\n        "size_bytes": 18,\n        "transport'
    b'": "cache"\n       },\n       {\n        "source_path": "datasets/two-words/raw/large file.bi'
    b'n",\n        "path": "other/data/large.bin",\n        "sha256": "5458c23abbce8d80a1b5b46d0555'
    b'aa348c762d344e86b9f833d54ce982f3832f",\n        "size_bytes": 1049600,\n        "transport": '
    b'"cache"\n       }\n      ]\n     },\n     {\n      "dataset": "example",\n      "repository":'
    b' "DiogoRibeiro7/data",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "c'
    b'ontract_sha256": "68d00f8245249f2bb9794be83043f642b42483e20a94f631bbdd99458b854173",\n      "'
    b'files": [\n       {\n        "source_path": "datasets/example/raw/values.csv",\n        "path'
    b'": "article/data/example/raw/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72'
    b'896b41fb5bc1bb6fdac6da05f4cbadc07",\n        "size_bytes": 29,\n        "transport": "cache"'
    b'\n       }\n      ]\n     },\n     {\n      "dataset": "example",\n      "repository": "Diogo'
    b'Ribeiro7/data",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract'
    b'_sha256": "f3586304aa6d1e9d5ff17628df4dfb349b0e2937f3df05d97da3ee90e6362573",\n      "files":'
    b' [\n       {\n        "source_path": "datasets/example/raw/values.csv",\n        "path": "bom'
    b'/raw/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05'
    b'f4cbadc07",\n        "size_bytes": 29,\n        "transport": "cache"\n       }\n      ]\n    '
    b' }\n    ],\n    "unique_destinations": 6,\n    "workspace_reused": 0,\n    "r2_downloads": 0,'
    b'\n    "cache_hits": 6\n   },\n   "requests": [],\n   "workspace": [\n    "article/data/exampl'
    b'e/raw/notes.txt 39",\n    "article/data/example/raw/values.csv 29",\n    "bom/raw/values.csv '
    b'29",\n    "other/data/counts.csv 18",\n    "other/data/large.bin 1049600",\n    "other/data/l'
    b'ocal/values.csv 29"\n   ]\n  },\n  "cache": [\n   "sha256/2f68c6f739db949b134fff1842a36271ee8'
    b'95c474e4d4e87f40b480769a607c4 18",\n   "sha256/5458c23abbce8d80a1b5b46d0555aa348c762d344e86b9'
    b'f833d54ce982f3832f 1049600",\n   "sha256/944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6d'
    b'a05f4cbadc07 29",\n   "sha256/dfc1616b1d5321b88dc1d0a455bcc12c77defce87b76ca49b019309a6f96fb8'
    b'5 39"\n  ],\n  "resolution refusals": {\n   "no contracts": {\n    "error": "RawDataError",\n'
    b'    "message": "Select contracts and an existing research workspace.",\n    "requests": [],\n'
    b'    "workspace": [],\n    "cache": []\n   },\n   "no workspace": {\n    "error": "RawDataErro'
    b'r",\n    "message": "Select contracts and an existing research workspace.",\n    "requests": '
    b'[],\n    "workspace": [],\n    "cache": []\n   },\n   "conflicting destinations": {\n    "err'
    b'or": "RawDataError",\n    "message": "Conflicting consumer destination paths.",\n    "request'
    b's": [],\n    "workspace": [],\n    "cache": []\n   },\n   "conflicting byte counts": {\n    "'
    b'error": "RawDataError",\n    "message": "Conflicting byte counts for the same object.",\n    '
    b'"requests": [],\n    "workspace": [],\n    "cache": []\n   },\n   "destinations differing by '
    b'case": {\n    "error": "RawDataError",\n    "message": "Conflicting consumer destination path'
    b's.",\n    "requests": [],\n    "workspace": [],\n    "cache": []\n   },\n   "a file and a dir'
    b'ectory": {\n    "error": "RawDataError",\n    "message": "Consumer destinations overlap as fi'
    b'le and directory.",\n    "requests": [],\n    "workspace": [],\n    "cache": []\n   },\n   "a'
    b' destination in the cache": {\n    "error": "RawDataError",\n    "message": "Research destina'
    b'tions must not overlap the shared cache.",\n    "requests": [],\n    "workspace": [],\n    "c'
    b'ache": []\n   },\n   "a file as an ancestor": {\n    "error": "RawDataError",\n    "message":'
    b' "A destination ancestor is not a directory.",\n    "requests": [],\n    "workspace": [\n    '
    b' "article 1"\n    ],\n    "cache": []\n   },\n   "a corrupt destination": {\n    "error": "Ra'
    b'wDataError",\n    "message": "Raw object length does not match the trusted pin.",\n    "reque'
    b'sts": [],\n    "workspace": [\n     "article/data/example/raw/values.csv 7"\n    ],\n    "cac'
    b'he": []\n   },\n   "a corrupt cache entry": {\n    "error": "RawDataError",\n    "message": "'
    b'Raw object length does not match the trusted pin.",\n    "requests": [],\n    "workspace": []'
    b',\n    "cache": [\n     "sha256/944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbad'
    b'c07 7"\n    ]\n   },\n   "offline": {\n    "error": "RawDataError",\n    "message": "Raw obje'
    b'ct is not in the offline cache.",\n    "requests": [],\n    "workspace": [],\n    "cache": []'
    b'\n   },\n   "tampered bytes": {\n    "error": "RawDataError",\n    "message": "Raw object len'
    b'gth or SHA-256 does not match the trusted pin.",\n    "requests": [\n     "sha256/944e249cff5'
    b'02e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07"\n    ],\n    "workspace": [],\n    "ca'
    b'che": []\n   },\n   "an announced length": {\n    "error": "RawDataError",\n    "message": "M'
    b'irror length does not match the trusted pin.",\n    "requests": [\n     "sha256/944e249cff502'
    b'e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07"\n    ],\n    "workspace": [],\n    "cach'
    b'e": []\n   }\n  },\n  "raw-data offline": {\n   "exit": 0,\n   "stdout": [\n    "{\\"cache_hi'
    b'ts\\": 5, \\"contracts\\": [{\\"commit\\": \\"abcdef0123456789abcdef0123456789abcdef01\\", \\'
    b'"contract_sha256\\": \\"587cb8ce1e09d0c7fc65020f824bee2a208b573dd55480cf7dae2181832f6617\\", '
    b'\\"dataset\\": \\"example\\", \\"files\\": [{\\"path\\": \\"article/data/example/raw/values.c'
    b'sv\\", \\"sha256\\": \\"944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07\\", '
    b'\\"size_bytes\\": 29, \\"source_path\\": \\"datasets/example/raw/values.csv\\", \\"transport'
    b'\\": \\"cache\\"}, {\\"path\\": \\"article/data/example/raw/notes.txt\\", \\"sha256\\": \\"df'
    b'c1616b1d5321b88dc1d0a455bcc12c77defce87b76ca49b019309a6f96fb85\\", \\"size_bytes\\": 39, \\"s'
    b'ource_path\\": \\"datasets/example/raw/notes.txt\\", \\"transport\\": \\"cache\\"}], \\"repos'
    b'itory\\": \\"DiogoRibeiro7/data\\"}, {\\"commit\\": \\"abcdef0123456789abcdef0123456789abcdef'
    b'01\\", \\"contract_sha256\\": \\"4ffc252834508a6620533f1201ed64a03cc1fd7178b7865a9cb58450f2ec'
    b'a417\\", \\"dataset\\": \\"two-words\\", \\"files\\": [{\\"path\\": \\"other/data/local/value'
    b's.csv\\", \\"sha256\\": \\"944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07\\'
    b'", \\"size_bytes\\": 29, \\"source_path\\": \\"datasets/two-words/raw/values.csv\\", \\"trans'
    b'port\\": \\"cache\\"}, {\\"path\\": \\"other/data/counts.csv\\", \\"sha256\\": \\"2f68c6f739d'
    b'b949b134fff1842a36271ee895c474e4d4e87f40b480769a607c4\\", \\"size_bytes\\": 18, \\"source_pat'
    b'h\\": \\"datasets/two-words/raw/counts.csv\\", \\"transport\\": \\"cache\\"}, {\\"path\\": \\'
    b'"other/data/large.bin\\", \\"sha256\\": \\"5458c23abbce8d80a1b5b46d0555aa348c762d344e86b9f833'
    b'd54ce982f3832f\\", \\"size_bytes\\": 1049600, \\"source_path\\": \\"datasets/two-words/raw/la'
    b'rge file.bin\\", \\"transport\\": \\"cache\\"}], \\"repository\\": \\"DiogoRibeiro7/data\\"}]'
    b', \\"r2_downloads\\": 0, \\"unique_destinations\\": 5, \\"workspace_reused\\": 0}"\n   ],\n  '
    b' "stderr": [],\n   "workspace": [\n    "article/data/example/raw/notes.txt 39",\n    "article'
    b'/data/example/raw/values.csv 29",\n    "other/data/counts.csv 18",\n    "other/data/large.bin'
    b' 1049600",\n    "other/data/local/values.csv 29"\n   ]\n  },\n  "raw-data replay": {\n   "exi'
    b't": 0,\n   "stdout": [\n    "{\\"cache_hits\\": 0, \\"contracts\\": [{\\"commit\\": \\"abcdef'
    b'0123456789abcdef0123456789abcdef01\\", \\"contract_sha256\\": \\"587cb8ce1e09d0c7fc65020f824b'
    b'ee2a208b573dd55480cf7dae2181832f6617\\", \\"dataset\\": \\"example\\", \\"files\\": [{\\"path'
    b'\\": \\"article/data/example/raw/values.csv\\", \\"sha256\\": \\"944e249cff502e6a4719dfbfc1ae'
    b'c72896b41fb5bc1bb6fdac6da05f4cbadc07\\", \\"size_bytes\\": 29, \\"source_path\\": \\"datasets'
    b'/example/raw/values.csv\\", \\"transport\\": \\"workspace\\"}, {\\"path\\": \\"article/data/e'
    b'xample/raw/notes.txt\\", \\"sha256\\": \\"dfc1616b1d5321b88dc1d0a455bcc12c77defce87b76ca49b01'
    b'9309a6f96fb85\\", \\"size_bytes\\": 39, \\"source_path\\": \\"datasets/example/raw/notes.txt'
    b'\\", \\"transport\\": \\"workspace\\"}], \\"repository\\": \\"DiogoRibeiro7/data\\"}, {\\"com'
    b'mit\\": \\"abcdef0123456789abcdef0123456789abcdef01\\", \\"contract_sha256\\": \\"4ffc2528345'
    b'08a6620533f1201ed64a03cc1fd7178b7865a9cb58450f2eca417\\", \\"dataset\\": \\"two-words\\", \\"'
    b'files\\": [{\\"path\\": \\"other/data/local/values.csv\\", \\"sha256\\": \\"944e249cff502e6a4'
    b'719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07\\", \\"size_bytes\\": 29, \\"source_path\\": '
    b'\\"datasets/two-words/raw/values.csv\\", \\"transport\\": \\"workspace\\"}, {\\"path\\": \\"o'
    b'ther/data/counts.csv\\", \\"sha256\\": \\"2f68c6f739db949b134fff1842a36271ee895c474e4d4e87f40'
    b'b480769a607c4\\", \\"size_bytes\\": 18, \\"source_path\\": \\"datasets/two-words/raw/counts.c'
    b'sv\\", \\"transport\\": \\"workspace\\"}, {\\"path\\": \\"other/data/large.bin\\", \\"sha256'
    b'\\": \\"5458c23abbce8d80a1b5b46d0555aa348c762d344e86b9f833d54ce982f3832f\\", \\"size_bytes\\"'
    b': 1049600, \\"source_path\\": \\"datasets/two-words/raw/large file.bin\\", \\"transport\\": '
    b'\\"workspace\\"}], \\"repository\\": \\"DiogoRibeiro7/data\\"}], \\"r2_downloads\\": 0, \\"un'
    b'ique_destinations\\": 5, \\"workspace_reused\\": 5}"\n   ],\n   "stderr": [],\n   "workspace"'
    b': [\n    "article/data/example/raw/notes.txt 39",\n    "article/data/example/raw/values.csv 2'
    b'9",\n    "other/data/counts.csv 18",\n    "other/data/large.bin 1049600",\n    "other/data/lo'
    b'cal/values.csv 29"\n   ]\n  },\n  "raw-data invalid later contract": {\n   "exit": 1,\n   "st'
    b'dout": [],\n   "stderr": [\n    "Raw resolution failed; check the trusted pin, cache and mirr'
    b'or access."\n   ],\n   "workspace": []\n  },\n  "raw-data offline miss": {\n   "exit": 1,\n  '
    b' "stdout": [],\n   "stderr": [\n    "Raw resolution failed; check the trusted pin, cache and '
    b'mirror access."\n   ],\n   "workspace": []\n  },\n  "registered resolver": {\n   "value": {\n'
    b'    "contracts": [\n     {\n      "dataset": "example",\n      "repository": "DiogoRibeiro7/d'
    b'ata",\n      "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha256": '
    b'"68d00f8245249f2bb9794be83043f642b42483e20a94f631bbdd99458b854173",\n      "files": [\n      '
    b' {\n        "source_path": "datasets/example/raw/values.csv",\n        "path": "article/data/'
    b'example/raw/values.csv",\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fd'
    b'ac6da05f4cbadc07",\n        "size_bytes": 29,\n        "transport": "cache"\n       }\n      '
    b']\n     },\n     {\n      "dataset": "example",\n      "repository": "DiogoRibeiro7/data",\n '
    b'     "commit": "abcdef0123456789abcdef0123456789abcdef01",\n      "contract_sha256": "f358630'
    b'4aa6d1e9d5ff17628df4dfb349b0e2937f3df05d97da3ee90e6362573",\n      "files": [\n       {\n    '
    b'    "source_path": "datasets/example/raw/values.csv",\n        "path": "bom/raw/values.csv",'
    b'\n        "sha256": "944e249cff502e6a4719dfbfc1aec72896b41fb5bc1bb6fdac6da05f4cbadc07",\n    '
    b'    "size_bytes": 29,\n        "transport": "cache"\n       }\n      ]\n     }\n    ],\n    "'
    b'unique_destinations": 2,\n    "workspace_reused": 0,\n    "r2_downloads": 0,\n    "cache_hits'
    b'": 2\n   }\n  }\n },\n "article": {\n  "published": "f2ce70bd006ba579d70abbb8687ad6999eec0881'
    b'c57d80c2937bbeabe0ff6383",\n  "read": {\n   "one.json": {\n    "article_id": "wage-comparison'
    b'",\n    "sha256": "93fa777deae2e175d0d4b6a58db1fa6c2c68df1a81b7a5c1816b2fc1a7a96536",\n    "d'
    b'ependencies": [\n     {\n      "name": "pay",\n      "dataset_id": "ons-pay.geography_year",'
    b'\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",'
    b'\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",'
    b'\n      "columns": [\n       "pay_year",\n       "median_area_weekly_pay_gbp"\n      ]\n     '
    b'}\n    ]\n   },\n   "three.json": {\n    "article_id": "ons-pay-example-3",\n    "sha256": "1'
    b'2f3d7958717e4019586cad8a99325cbc70ef5f4dbddd7f24eb8b1f5f20c6f46",\n    "dependencies": [\n   '
    b'  {\n      "name": "observations",\n      "dataset_id": "ons-pay.observations",\n      "catal'
    b'og_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parqu'
    b'et_sha256": "fa6a4d7ec292168a50b1fb0c1c1169e4b776333e2e9baf398b70115f228c1c3a",\n      "colum'
    b'ns": []\n     },\n     {\n      "name": "yoy",\n      "dataset_id": "ons-pay.local_authority_'
    b'yoy",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6'
    b'383",\n      "parquet_sha256": "74218fe8bed291ee4699299b04b1414344a7b3d96598773196819e8304199'
    b'e93",\n      "columns": [\n       "area_code",\n       "pay_year",\n       "yoy_nominal_pct"'
    b'\n      ]\n     },\n     {\n      "name": "pay_all",\n      "dataset_id": "ons-pay.geography_'
    b'year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff'
    b'6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24d'
    b'cb89",\n      "columns": []\n     }\n    ]\n   },\n   "generic.json": {\n    "article_id": "g'
    b'eneric",\n    "sha256": "499cf03fc6a872f4165ac74fde02337e8c933d795aced1ec6fcd82c8c2a52488",\n'
    b'    "dependencies": [\n     {\n      "name": "example",\n      "dataset_id": "example.observa'
    b'tions",\n      "catalog_sha256": "11111111111111111111111111111111111111111111111111111111111'
    b'11111",\n      "parquet_sha256": "22222222222222222222222222222222222222222222222222222222222'
    b'22222",\n      "columns": [\n       "year",\n       "anything"\n      ]\n     }\n    ]\n   },'
    b'\n   "hundred.json": {\n    "article_id": "a",\n    "sha256": "8064c9c3b96cd2e4405123a0d8e8d4'
    b'0165dd25bd708f57037daf1a8f5c4617f4",\n    "dependencies": [\n     {\n      "name": "pay_0",\n'
    b'      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70ab'
    b'bb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e851'
    b'7f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "n'
    b'ame": "pay_1",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce7'
    b'0bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903'
    b'e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n'
    b'     {\n      "name": "pay_2",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog'
    b'_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet'
    b'_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns'
    b'": []\n     },\n     {\n      "name": "pay_3",\n      "dataset_id": "ons-pay.geography_year",'
    b'\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",'
    b'\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",'
    b'\n      "columns": []\n     },\n     {\n      "name": "pay_4",\n      "dataset_id": "ons-pay.'
    b'geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c293'
    b'7bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7c'
    b'ef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_5",\n      "datase'
    b't_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999e'
    b'ec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff'
    b'1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_6"'
    b',\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d7'
    b'0abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e'
    b'8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n     '
    b' "name": "pay_7",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2'
    b'ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37'
    b'903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     }'
    b',\n     {\n      "name": "pay_8",\n      "dataset_id": "ons-pay.geography_year",\n      "cata'
    b'log_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parq'
    b'uet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "colu'
    b'mns": []\n     },\n     {\n      "name": "pay_9",\n      "dataset_id": "ons-pay.geography_yea'
    b'r",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff638'
    b'3",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb8'
    b'9",\n      "columns": []\n     },\n     {\n      "name": "pay_10",\n      "dataset_id": "ons-'
    b'pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80'
    b'c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f'
    b'3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_11",\n      "d'
    b'ataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad'
    b'6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e6'
    b'2a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "p'
    b'ay_12",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006b'
    b'a579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1'
    b'859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {'
    b'\n      "name": "pay_13",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha2'
    b'56": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha2'
    b'56": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []'
    b'\n     },\n     {\n      "name": "pay_14",\n      "dataset_id": "ons-pay.geography_year",\n  '
    b'    "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n  '
    b'    "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n  '
    b'    "columns": []\n     },\n     {\n      "name": "pay_15",\n      "dataset_id": "ons-pay.geo'
    b'graphy_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bb'
    b'eabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef8'
    b'94de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_16",\n      "dataset_'
    b'id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec'
    b'0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff13'
    b'56dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_17",'
    b'\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70'
    b'abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8'
    b'517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      '
    b'"name": "pay_18",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2'
    b'ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37'
    b'903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     }'
    b',\n     {\n      "name": "pay_19",\n      "dataset_id": "ons-pay.geography_year",\n      "cat'
    b'alog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "par'
    b'quet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "col'
    b'umns": []\n     },\n     {\n      "name": "pay_20",\n      "dataset_id": "ons-pay.geography_y'
    b'ear",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6'
    b'383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dc'
    b'b89",\n      "columns": []\n     },\n     {\n      "name": "pay_21",\n      "dataset_id": "on'
    b's-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d'
    b'80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed42'
    b'8f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_22",\n      '
    b'"dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687'
    b'ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06'
    b'e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": '
    b'"pay_23",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd00'
    b'6ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3'
    b'b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     '
    b'{\n      "name": "pay_24",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha'
    b'256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha'
    b'256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": ['
    b']\n     },\n     {\n      "name": "pay_25",\n      "dataset_id": "ons-pay.geography_year",\n '
    b'     "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n '
    b'     "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n '
    b'     "columns": []\n     },\n     {\n      "name": "pay_26",\n      "dataset_id": "ons-pay.ge'
    b'ography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937b'
    b'beabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef'
    b'894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_27",\n      "dataset'
    b'_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999ee'
    b'c0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1'
    b'356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_28"'
    b',\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d7'
    b'0abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e'
    b'8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n     '
    b' "name": "pay_29",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f'
    b'2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "3'
    b'7903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     '
    b'},\n     {\n      "name": "pay_30",\n      "dataset_id": "ons-pay.geography_year",\n      "ca'
    b'talog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "pa'
    b'rquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "co'
    b'lumns": []\n     },\n     {\n      "name": "pay_31",\n      "dataset_id": "ons-pay.geography_'
    b'year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff'
    b'6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24d'
    b'cb89",\n      "columns": []\n     },\n     {\n      "name": "pay_32",\n      "dataset_id": "o'
    b'ns-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57'
    b'd80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed4'
    b'28f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_33",\n     '
    b' "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb868'
    b'7ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c0'
    b'6e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name":'
    b' "pay_34",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd0'
    b'06ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd'
    b'3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n    '
    b' {\n      "name": "pay_35",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sh'
    b'a256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sh'
    b'a256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": '
    b'[]\n     },\n     {\n      "name": "pay_36",\n      "dataset_id": "ons-pay.geography_year",\n'
    b'      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n'
    b'      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n'
    b'      "columns": []\n     },\n     {\n      "name": "pay_37",\n      "dataset_id": "ons-pay.g'
    b'eography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937'
    b'bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7ce'
    b'f894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_38",\n      "datase'
    b't_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999e'
    b'ec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff'
    b'1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_39'
    b'",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d'
    b'70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4'
    b'e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n    '
    b'  "name": "pay_40",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "'
    b'f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "'
    b'37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n    '
    b' },\n     {\n      "name": "pay_41",\n      "dataset_id": "ons-pay.geography_year",\n      "c'
    b'atalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "p'
    b'arquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "c'
    b'olumns": []\n     },\n     {\n      "name": "pay_42",\n      "dataset_id": "ons-pay.geography'
    b'_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0f'
    b'f6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24'
    b'dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_43",\n      "dataset_id": "'
    b'ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c5'
    b'7d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed'
    b'428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_44",\n    '
    b'  "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb86'
    b'87ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c'
    b'06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name"'
    b': "pay_45",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd'
    b'006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5f'
    b'd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n   '
    b'  {\n      "name": "pay_46",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_s'
    b'ha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_s'
    b'ha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns":'
    b' []\n     },\n     {\n      "name": "pay_47",\n      "dataset_id": "ons-pay.geography_year",'
    b'\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",'
    b'\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",'
    b'\n      "columns": []\n     },\n     {\n      "name": "pay_48",\n      "dataset_id": "ons-pay'
    b'.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c29'
    b'37bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7'
    b'cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_49",\n      "data'
    b'set_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad699'
    b'9eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8'
    b'ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_'
    b'50",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba57'
    b'9d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859'
    b'd4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n  '
    b'    "name": "pay_51",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256":'
    b' "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256":'
    b' "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n  '
    b'   },\n     {\n      "name": "pay_52",\n      "dataset_id": "ons-pay.geography_year",\n      '
    b'"catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      '
    b'"parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      '
    b'"columns": []\n     },\n     {\n      "name": "pay_53",\n      "dataset_id": "ons-pay.geograp'
    b'hy_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe'
    b'0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de'
    b'24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_54",\n      "dataset_id":'
    b' "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881'
    b'c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356df'
    b'ed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_55",\n  '
    b'    "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb'
    b'8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f'
    b'4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "nam'
    b'e": "pay_56",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70'
    b'bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e'
    b'5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n '
    b'    {\n      "name": "pay_57",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog'
    b'_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet'
    b'_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns'
    b'": []\n     },\n     {\n      "name": "pay_58",\n      "dataset_id": "ons-pay.geography_year"'
    b',\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383"'
    b',\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89"'
    b',\n      "columns": []\n     },\n     {\n      "name": "pay_59",\n      "dataset_id": "ons-pa'
    b'y.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2'
    b'937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d'
    b'7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_60",\n      "dat'
    b'aset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad69'
    b'99eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a'
    b'8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay'
    b'_61",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba5'
    b'79d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b185'
    b'9d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n '
    b'     "name": "pay_62",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256"'
    b': "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256"'
    b': "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n '
    b'    },\n     {\n      "name": "pay_63",\n      "dataset_id": "ons-pay.geography_year",\n     '
    b' "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n     '
    b' "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n     '
    b' "columns": []\n     },\n     {\n      "name": "pay_64",\n      "dataset_id": "ons-pay.geogra'
    b'phy_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeab'
    b'e0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894d'
    b'e24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_65",\n      "dataset_id"'
    b': "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec088'
    b'1c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356d'
    b'fed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_66",\n '
    b'     "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abb'
    b'b8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517'
    b'f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "na'
    b'me": "pay_67",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce7'
    b'0bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903'
    b'e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n'
    b'     {\n      "name": "pay_68",\n      "dataset_id": "ons-pay.geography_year",\n      "catalo'
    b'g_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parque'
    b't_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "column'
    b's": []\n     },\n     {\n      "name": "pay_69",\n      "dataset_id": "ons-pay.geography_year'
    b'",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383'
    b'",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89'
    b'",\n      "columns": []\n     },\n     {\n      "name": "pay_70",\n      "dataset_id": "ons-p'
    b'ay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c'
    b'2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3'
    b'd7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_71",\n      "da'
    b'taset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6'
    b'999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62'
    b'a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pa'
    b'y_72",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba'
    b'579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b18'
    b'59d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n'
    b'      "name": "pay_73",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256'
    b'": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256'
    b'": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n'
    b'     },\n     {\n      "name": "pay_74",\n      "dataset_id": "ons-pay.geography_year",\n    '
    b'  "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n    '
    b'  "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n    '
    b'  "columns": []\n     },\n     {\n      "name": "pay_75",\n      "dataset_id": "ons-pay.geogr'
    b'aphy_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbea'
    b'be0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894'
    b'de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_76",\n      "dataset_id'
    b'": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec08'
    b'81c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356'
    b'dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_77",\n'
    b'      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70ab'
    b'bb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e851'
    b'7f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "n'
    b'ame": "pay_78",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce'
    b'70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "3790'
    b'3e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },'
    b'\n     {\n      "name": "pay_79",\n      "dataset_id": "ons-pay.geography_year",\n      "cata'
    b'log_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parq'
    b'uet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "colu'
    b'mns": []\n     },\n     {\n      "name": "pay_80",\n      "dataset_id": "ons-pay.geography_ye'
    b'ar",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff63'
    b'83",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb'
    b'89",\n      "columns": []\n     },\n     {\n      "name": "pay_81",\n      "dataset_id": "ons'
    b'-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d8'
    b'0c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428'
    b'f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_82",\n      "'
    b'dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687a'
    b'd6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e'
    b'62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "'
    b'pay_83",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006'
    b'ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b'
    b'1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {'
    b'\n      "name": "pay_84",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha2'
    b'56": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha2'
    b'56": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []'
    b'\n     },\n     {\n      "name": "pay_85",\n      "dataset_id": "ons-pay.geography_year",\n  '
    b'    "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n  '
    b'    "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n  '
    b'    "columns": []\n     },\n     {\n      "name": "pay_86",\n      "dataset_id": "ons-pay.geo'
    b'graphy_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bb'
    b'eabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef8'
    b'94de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_87",\n      "dataset_'
    b'id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec'
    b'0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff13'
    b'56dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_88",'
    b'\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70'
    b'abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8'
    b'517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      '
    b'"name": "pay_89",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2'
    b'ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37'
    b'903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     }'
    b',\n     {\n      "name": "pay_90",\n      "dataset_id": "ons-pay.geography_year",\n      "cat'
    b'alog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "par'
    b'quet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "col'
    b'umns": []\n     },\n     {\n      "name": "pay_91",\n      "dataset_id": "ons-pay.geography_y'
    b'ear",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6'
    b'383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dc'
    b'b89",\n      "columns": []\n     },\n     {\n      "name": "pay_92",\n      "dataset_id": "on'
    b's-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d'
    b'80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed42'
    b'8f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_93",\n      '
    b'"dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687'
    b'ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06'
    b'e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": '
    b'"pay_94",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd00'
    b'6ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3'
    b'b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     '
    b'{\n      "name": "pay_95",\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha'
    b'256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha'
    b'256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": ['
    b']\n     },\n     {\n      "name": "pay_96",\n      "dataset_id": "ons-pay.geography_year",\n '
    b'     "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n '
    b'     "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n '
    b'     "columns": []\n     },\n     {\n      "name": "pay_97",\n      "dataset_id": "ons-pay.ge'
    b'ography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937b'
    b'beabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef'
    b'894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_98",\n      "dataset'
    b'_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999ee'
    b'c0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1'
    b'356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     },\n     {\n      "name": "pay_99"'
    b',\n      "dataset_id": "ons-pay.geography_year",\n      "catalog_sha256": "f2ce70bd006ba579d7'
    b'0abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "parquet_sha256": "37903e5fd3b1859d4e'
    b'8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "columns": []\n     }\n    ]\n   }\n '
    b' },\n  "resolve": {\n   "one.json": {\n    "article_id": "wage-comparison",\n    "contract_sh'
    b'a256": "93fa777deae2e175d0d4b6a58db1fa6c2c68df1a81b7a5c1816b2fc1a7a96536",\n    "datasets": {'
    b'\n     "pay": {\n      "dataset_id": "ons-pay.geography_year",\n      "model_version": 1,\n  '
    b'    "layer": "gold",\n      "description": "Unweighted distributions of area-level weekly pay'
    b' by geography type; not national pay",\n      "columns": [\n       {\n        "name": "geogra'
    b'phy",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "name":'
    b' "pay_year",\n        "type": "INTEGER",\n        "unit": "calendar_year"\n       },\n       '
    b'{\n        "name": "areas_total",\n        "type": "BIGINT",\n        "unit": "count"\n      '
    b' },\n       {\n        "name": "areas_with_pay",\n        "type": "BIGINT",\n        "unit": '
    b'"count"\n       },\n       {\n        "name": "areas_without_pay",\n        "type": "BIGINT",'
    b'\n        "unit": "count"\n       },\n       {\n        "name": "min_area_weekly_pay_gbp",\n '
    b'       "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n      '
    b'  "name": "median_area_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_'
    b'gbp_per_week"\n       },\n       {\n        "name": "max_area_weekly_pay_gbp",\n        "type'
    b'": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name": "s'
    b'ource_sha256",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n      '
    b'  "name": "registry_commit",\n        "type": "VARCHAR",\n        "unit": null\n       }\n   '
    b'   ],\n      "grain": [\n       "geography",\n       "pay_year"\n      ],\n      "year_column'
    b'": "pay_year",\n      "geography_column": "geography",\n      "first_year": 2022,\n      "las'
    b't_year": 2025,\n      "geographies": [\n       "Local Authority District",\n       "Region"\n'
    b'      ],\n      "rows": 4,\n      "size_bytes": 48,\n      "catalog_sha256": "f2ce70bd006ba57'
    b'9d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "vintage_sha256": "a084a8b8f94e29d'
    b'4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f",\n      "parquet_sha256": "37903e5fd3b1859'
    b'd4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "sources": [\n       {\n        "c'
    b'itation": "Example citation",\n        "dataset_id": "ons-gross-median-weekly-pay",\n        '
    b'"license_name": "Example licence",\n        "license_url": "https://example.org/licence",\n  '
    b'      "manifest_sha256": "41b87e134086a083e64c49db9e117bcc213f5753365621240c797b6a3b05ce08",'
    b'\n        "objects": [\n         {\n          "path": "datasets/ons-gross-median-weekly-pay/r'
    b'aw/example.csv",\n          "sha256": "2eac196f88df9395822862ecbb970bae010880f3a8caaf0179b10e'
    b'7105f04671"\n         }\n        ],\n        "registry_commit": "abcdef0123456789abcdef012345'
    b'6789abcdef01",\n        "source": {\n         "publisher": "Example publisher",\n         "re'
    b'trieved_at": "2025-11-01T00:00:00Z",\n         "snapshot": "2025",\n         "url": "https://'
    b'example.org/pay"\n        }\n       }\n      ],\n      "registry_repository": "DiogoRibeiro7/'
    b'data",\n      "model_sql_sha256": null,\n      "postgres_relation": "public.ons_pay_geography'
    b'_year",\n      "state": "archived_parquet",\n      "path": "parquet/v1/37903e5fd3b1859d4e8517'
    b'f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet",\n      "selected_columns": [\n       "pa'
    b'y_year",\n       "median_area_weekly_pay_gbp"\n      ]\n     }\n    }\n   },\n   "three.json"'
    b': {\n    "article_id": "ons-pay-example-3",\n    "contract_sha256": "12f3d7958717e4019586cad8'
    b'a99325cbc70ef5f4dbddd7f24eb8b1f5f20c6f46",\n    "datasets": {\n     "observations": {\n      '
    b'"dataset_id": "ons-pay.observations",\n      "model_version": 1,\n      "layer": "silver",\n '
    b'     "description": "ONS nominal gross median weekly pay, confidence intervals and suppressio'
    b'n flags",\n      "columns": [\n       {\n        "name": "area_code",\n        "type": "VARCH'
    b'AR",\n        "unit": null\n       },\n       {\n        "name": "area_name",\n        "type"'
    b': "VARCHAR",\n        "unit": null\n       },\n       {\n        "name": "geography",\n      '
    b'  "type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "name": "reference_d'
    b'ate",\n        "type": "DATE",\n        "unit": null\n       },\n       {\n        "name": "p'
    b'ay_year",\n        "type": "INTEGER",\n        "unit": "calendar_year"\n       },\n       {\n'
    b'        "name": "weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_pe'
    b'r_week"\n       },\n       {\n        "name": "lci_95_gbp",\n        "type": "DOUBLE",\n     '
    b'   "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name": "uci_95_gbp",\n      '
    b'  "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n        "na'
    b'me": "status_code",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n '
    b'       "name": "notes",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       '
    b'{\n        "name": "source_sha256",\n        "type": "VARCHAR",\n        "unit": null\n      '
    b' },\n       {\n        "name": "registry_commit",\n        "type": "VARCHAR",\n        "unit"'
    b': null\n       }\n      ],\n      "grain": [\n       "area_code",\n       "reference_date"\n '
    b'     ],\n      "year_column": "pay_year",\n      "geography_column": "area_code",\n      "fir'
    b'st_year": 2022,\n      "last_year": 2025,\n      "geographies": [\n       "E06000001",\n     '
    b'  "E12000001"\n      ],\n      "rows": 6,\n      "size_bytes": 46,\n      "catalog_sha256": "'
    b'f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "vintage_sha256": "'
    b'a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f",\n      "parquet_sha256": "'
    b'fa6a4d7ec292168a50b1fb0c1c1169e4b776333e2e9baf398b70115f228c1c3a",\n      "sources": [\n     '
    b'  {\n        "citation": "Example citation",\n        "dataset_id": "ons-gross-median-weekly-'
    b'pay",\n        "license_name": "Example licence",\n        "license_url": "https://example.or'
    b'g/licence",\n        "manifest_sha256": "41b87e134086a083e64c49db9e117bcc213f5753365621240c79'
    b'7b6a3b05ce08",\n        "objects": [\n         {\n          "path": "datasets/ons-gross-media'
    b'n-weekly-pay/raw/example.csv",\n          "sha256": "2eac196f88df9395822862ecbb970bae010880f3'
    b'a8caaf0179b10e7105f04671"\n         }\n        ],\n        "registry_commit": "abcdef01234567'
    b'89abcdef0123456789abcdef01",\n        "source": {\n         "publisher": "Example publisher",'
    b'\n         "retrieved_at": "2025-11-01T00:00:00Z",\n         "snapshot": "2025",\n         "u'
    b'rl": "https://example.org/pay"\n        }\n       }\n      ],\n      "registry_repository": "'
    b'DiogoRibeiro7/data",\n      "model_sql_sha256": null,\n      "postgres_relation": null,\n    '
    b'  "state": "archived_parquet",\n      "path": "parquet/v1/fa6a4d7ec292168a50b1fb0c1c1169e4b77'
    b'6333e2e9baf398b70115f228c1c3a.parquet",\n      "selected_columns": [\n       "area_code",\n  '
    b'     "area_name",\n       "geography",\n       "reference_date",\n       "pay_year",\n       '
    b'"weekly_pay_gbp",\n       "lci_95_gbp",\n       "uci_95_gbp",\n       "status_code",\n       '
    b'"notes",\n       "source_sha256",\n       "registry_commit"\n      ]\n     },\n     "yoy": {'
    b'\n      "dataset_id": "ons-pay.local_authority_yoy",\n      "model_version": 1,\n      "layer'
    b'": "gold",\n      "description": "Local authority nominal weekly pay and adjacent-year percen'
    b'tage changes",\n      "columns": [\n       {\n        "name": "area_code",\n        "type": "'
    b'VARCHAR",\n        "unit": null\n       },\n       {\n        "name": "area_name",\n        "'
    b'type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "name": "reference_date'
    b'",\n        "type": "DATE",\n        "unit": null\n       },\n       {\n        "name": "pay_'
    b'year",\n        "type": "INTEGER",\n        "unit": "calendar_year"\n       },\n       {\n   '
    b'     "name": "weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_w'
    b'eek"\n       },\n       {\n        "name": "status_code",\n        "type": "VARCHAR",\n      '
    b'  "unit": null\n       },\n       {\n        "name": "previous_year",\n        "type": "INTEG'
    b'ER",\n        "unit": "calendar_year"\n       },\n       {\n        "name": "previous_weekly_'
    b'pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n    '
    b'   {\n        "name": "yoy_nominal_pct",\n        "type": "DOUBLE",\n        "unit": "percent'
    b'_change"\n       },\n       {\n        "name": "source_sha256",\n        "type": "VARCHAR",\n'
    b'        "unit": null\n       },\n       {\n        "name": "registry_commit",\n        "type"'
    b': "VARCHAR",\n        "unit": null\n       }\n      ],\n      "grain": [\n       "area_code",'
    b'\n       "pay_year"\n      ],\n      "year_column": "pay_year",\n      "geography_column": "a'
    b'rea_code",\n      "first_year": 2023,\n      "last_year": 2025,\n      "geographies": [\n    '
    b'   "E06000001"\n      ],\n      "rows": 3,\n      "size_bytes": 53,\n      "catalog_sha256": '
    b'"f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "vintage_sha256": '
    b'"a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f",\n      "parquet_sha256": '
    b'"74218fe8bed291ee4699299b04b1414344a7b3d96598773196819e8304199e93",\n      "sources": [\n    '
    b'   {\n        "citation": "Example citation",\n        "dataset_id": "ons-gross-median-weekly'
    b'-pay",\n        "license_name": "Example licence",\n        "license_url": "https://example.o'
    b'rg/licence",\n        "manifest_sha256": "41b87e134086a083e64c49db9e117bcc213f5753365621240c7'
    b'97b6a3b05ce08",\n        "objects": [\n         {\n          "path": "datasets/ons-gross-medi'
    b'an-weekly-pay/raw/example.csv",\n          "sha256": "2eac196f88df9395822862ecbb970bae010880f'
    b'3a8caaf0179b10e7105f04671"\n         }\n        ],\n        "registry_commit": "abcdef0123456'
    b'789abcdef0123456789abcdef01",\n        "source": {\n         "publisher": "Example publisher"'
    b',\n         "retrieved_at": "2025-11-01T00:00:00Z",\n         "snapshot": "2025",\n         "'
    b'url": "https://example.org/pay"\n        }\n       }\n      ],\n      "registry_repository": '
    b'"DiogoRibeiro7/data",\n      "model_sql_sha256": null,\n      "postgres_relation": "public.on'
    b's_pay_local_authority_yoy",\n      "state": "archived_parquet",\n      "path": "parquet/v1/74'
    b'218fe8bed291ee4699299b04b1414344a7b3d96598773196819e8304199e93.parquet",\n      "selected_col'
    b'umns": [\n       "area_code",\n       "pay_year",\n       "yoy_nominal_pct"\n      ]\n     },'
    b'\n     "pay_all": {\n      "dataset_id": "ons-pay.geography_year",\n      "model_version": 1,'
    b'\n      "layer": "gold",\n      "description": "Unweighted distributions of area-level weekly'
    b' pay by geography type; not national pay",\n      "columns": [\n       {\n        "name": "ge'
    b'ography",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "na'
    b'me": "pay_year",\n        "type": "INTEGER",\n        "unit": "calendar_year"\n       },\n   '
    b'    {\n        "name": "areas_total",\n        "type": "BIGINT",\n        "unit": "count"\n  '
    b'     },\n       {\n        "name": "areas_with_pay",\n        "type": "BIGINT",\n        "uni'
    b't": "count"\n       },\n       {\n        "name": "areas_without_pay",\n        "type": "BIGI'
    b'NT",\n        "unit": "count"\n       },\n       {\n        "name": "min_area_weekly_pay_gbp"'
    b',\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n  '
    b'      "name": "median_area_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nomi'
    b'nal_gbp_per_week"\n       },\n       {\n        "name": "max_area_weekly_pay_gbp",\n        "'
    b'type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name"'
    b': "source_sha256",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n  '
    b'      "name": "registry_commit",\n        "type": "VARCHAR",\n        "unit": null\n       }'
    b'\n      ],\n      "grain": [\n       "geography",\n       "pay_year"\n      ],\n      "year_c'
    b'olumn": "pay_year",\n      "geography_column": "geography",\n      "first_year": 2022,\n     '
    b' "last_year": 2025,\n      "geographies": [\n       "Local Authority District",\n       "Regi'
    b'on"\n      ],\n      "rows": 4,\n      "size_bytes": 48,\n      "catalog_sha256": "f2ce70bd00'
    b'6ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "vintage_sha256": "a084a8b8f9'
    b'4e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f",\n      "parquet_sha256": "37903e5fd3'
    b'b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "sources": [\n       {\n     '
    b'   "citation": "Example citation",\n        "dataset_id": "ons-gross-median-weekly-pay",\n   '
    b'     "license_name": "Example licence",\n        "license_url": "https://example.org/licence"'
    b',\n        "manifest_sha256": "41b87e134086a083e64c49db9e117bcc213f5753365621240c797b6a3b05ce'
    b'08",\n        "objects": [\n         {\n          "path": "datasets/ons-gross-median-weekly-p'
    b'ay/raw/example.csv",\n          "sha256": "2eac196f88df9395822862ecbb970bae010880f3a8caaf0179'
    b'b10e7105f04671"\n         }\n        ],\n        "registry_commit": "abcdef0123456789abcdef01'
    b'23456789abcdef01",\n        "source": {\n         "publisher": "Example publisher",\n        '
    b' "retrieved_at": "2025-11-01T00:00:00Z",\n         "snapshot": "2025",\n         "url": "http'
    b's://example.org/pay"\n        }\n       }\n      ],\n      "registry_repository": "DiogoRibei'
    b'ro7/data",\n      "model_sql_sha256": null,\n      "postgres_relation": "public.ons_pay_geogr'
    b'aphy_year",\n      "state": "archived_parquet",\n      "path": "parquet/v1/37903e5fd3b1859d4e'
    b'8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet",\n      "selected_columns": [\n      '
    b' "geography",\n       "pay_year",\n       "areas_total",\n       "areas_with_pay",\n       "a'
    b'reas_without_pay",\n       "min_area_weekly_pay_gbp",\n       "median_area_weekly_pay_gbp",\n'
    b'       "max_area_weekly_pay_gbp",\n       "source_sha256",\n       "registry_commit"\n      ]'
    b'\n     }\n    }\n   }\n  },\n  "resolve offline": {\n   "one.json": {\n    "article_id": "wag'
    b'e-comparison",\n    "contract_sha256": "93fa777deae2e175d0d4b6a58db1fa6c2c68df1a81b7a5c1816b2'
    b'fc1a7a96536",\n    "datasets": {\n     "pay": {\n      "dataset_id": "ons-pay.geography_year"'
    b',\n      "model_version": 1,\n      "layer": "gold",\n      "description": "Unweighted distri'
    b'butions of area-level weekly pay by geography type; not national pay",\n      "columns": [\n '
    b'      {\n        "name": "geography",\n        "type": "VARCHAR",\n        "unit": null\n    '
    b'   },\n       {\n        "name": "pay_year",\n        "type": "INTEGER",\n        "unit": "ca'
    b'lendar_year"\n       },\n       {\n        "name": "areas_total",\n        "type": "BIGINT",'
    b'\n        "unit": "count"\n       },\n       {\n        "name": "areas_with_pay",\n        "t'
    b'ype": "BIGINT",\n        "unit": "count"\n       },\n       {\n        "name": "areas_without'
    b'_pay",\n        "type": "BIGINT",\n        "unit": "count"\n       },\n       {\n        "nam'
    b'e": "min_area_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_w'
    b'eek"\n       },\n       {\n        "name": "median_area_weekly_pay_gbp",\n        "type": "DO'
    b'UBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name": "max_are'
    b'a_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n      '
    b' },\n       {\n        "name": "source_sha256",\n        "type": "VARCHAR",\n        "unit": '
    b'null\n       },\n       {\n        "name": "registry_commit",\n        "type": "VARCHAR",\n  '
    b'      "unit": null\n       }\n      ],\n      "grain": [\n       "geography",\n       "pay_ye'
    b'ar"\n      ],\n      "year_column": "pay_year",\n      "geography_column": "geography",\n    '
    b'  "first_year": 2022,\n      "last_year": 2025,\n      "geographies": [\n       "Local Author'
    b'ity District",\n       "Region"\n      ],\n      "rows": 4,\n      "size_bytes": 48,\n      "'
    b'catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n      "'
    b'vintage_sha256": "a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f",\n      "'
    b'parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n      "'
    b'sources": [\n       {\n        "citation": "Example citation",\n        "dataset_id": "ons-gr'
    b'oss-median-weekly-pay",\n        "license_name": "Example licence",\n        "license_url": "'
    b'https://example.org/licence",\n        "manifest_sha256": "41b87e134086a083e64c49db9e117bcc21'
    b'3f5753365621240c797b6a3b05ce08",\n        "objects": [\n         {\n          "path": "datase'
    b'ts/ons-gross-median-weekly-pay/raw/example.csv",\n          "sha256": "2eac196f88df9395822862'
    b'ecbb970bae010880f3a8caaf0179b10e7105f04671"\n         }\n        ],\n        "registry_commit'
    b'": "abcdef0123456789abcdef0123456789abcdef01",\n        "source": {\n         "publisher": "E'
    b'xample publisher",\n         "retrieved_at": "2025-11-01T00:00:00Z",\n         "snapshot": "2'
    b'025",\n         "url": "https://example.org/pay"\n        }\n       }\n      ],\n      "regis'
    b'try_repository": "DiogoRibeiro7/data",\n      "model_sql_sha256": null,\n      "postgres_rela'
    b'tion": "public.ons_pay_geography_year",\n      "state": "archived_parquet",\n      "path": "p'
    b'arquet/v1/37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet",\n      "'
    b'selected_columns": [\n       "pay_year",\n       "median_area_weekly_pay_gbp"\n      ]\n     '
    b'}\n    }\n   },\n   "three.json": {\n    "article_id": "ons-pay-example-3",\n    "contract_sh'
    b'a256": "12f3d7958717e4019586cad8a99325cbc70ef5f4dbddd7f24eb8b1f5f20c6f46",\n    "datasets": {'
    b'\n     "observations": {\n      "dataset_id": "ons-pay.observations",\n      "model_version":'
    b' 1,\n      "layer": "silver",\n      "description": "ONS nominal gross median weekly pay, con'
    b'fidence intervals and suppression flags",\n      "columns": [\n       {\n        "name": "are'
    b'a_code",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "nam'
    b'e": "area_name",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n    '
    b'    "name": "geography",\n        "type": "VARCHAR",\n        "unit": null\n       },\n      '
    b' {\n        "name": "reference_date",\n        "type": "DATE",\n        "unit": null\n       '
    b'},\n       {\n        "name": "pay_year",\n        "type": "INTEGER",\n        "unit": "calen'
    b'dar_year"\n       },\n       {\n        "name": "weekly_pay_gbp",\n        "type": "DOUBLE",'
    b'\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name": "lci_95_gbp",'
    b'\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n   '
    b'     "name": "uci_95_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"'
    b'\n       },\n       {\n        "name": "status_code",\n        "type": "VARCHAR",\n        "u'
    b'nit": null\n       },\n       {\n        "name": "notes",\n        "type": "VARCHAR",\n      '
    b'  "unit": null\n       },\n       {\n        "name": "source_sha256",\n        "type": "VARCH'
    b'AR",\n        "unit": null\n       },\n       {\n        "name": "registry_commit",\n        '
    b'"type": "VARCHAR",\n        "unit": null\n       }\n      ],\n      "grain": [\n       "area_'
    b'code",\n       "reference_date"\n      ],\n      "year_column": "pay_year",\n      "geography'
    b'_column": "area_code",\n      "first_year": 2022,\n      "last_year": 2025,\n      "geographi'
    b'es": [\n       "E06000001",\n       "E12000001"\n      ],\n      "rows": 6,\n      "size_byte'
    b's": 46,\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0f'
    b'f6383",\n      "vintage_sha256": "a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c5888281'
    b'0751f",\n      "parquet_sha256": "fa6a4d7ec292168a50b1fb0c1c1169e4b776333e2e9baf398b70115f228'
    b'c1c3a",\n      "sources": [\n       {\n        "citation": "Example citation",\n        "data'
    b'set_id": "ons-gross-median-weekly-pay",\n        "license_name": "Example licence",\n        '
    b'"license_url": "https://example.org/licence",\n        "manifest_sha256": "41b87e134086a083e6'
    b'4c49db9e117bcc213f5753365621240c797b6a3b05ce08",\n        "objects": [\n         {\n         '
    b' "path": "datasets/ons-gross-median-weekly-pay/raw/example.csv",\n          "sha256": "2eac19'
    b'6f88df9395822862ecbb970bae010880f3a8caaf0179b10e7105f04671"\n         }\n        ],\n        '
    b'"registry_commit": "abcdef0123456789abcdef0123456789abcdef01",\n        "source": {\n        '
    b' "publisher": "Example publisher",\n         "retrieved_at": "2025-11-01T00:00:00Z",\n       '
    b'  "snapshot": "2025",\n         "url": "https://example.org/pay"\n        }\n       }\n      '
    b'],\n      "registry_repository": "DiogoRibeiro7/data",\n      "model_sql_sha256": null,\n    '
    b'  "postgres_relation": null,\n      "state": "archived_parquet",\n      "path": "parquet/v1/f'
    b'a6a4d7ec292168a50b1fb0c1c1169e4b776333e2e9baf398b70115f228c1c3a.parquet",\n      "selected_co'
    b'lumns": [\n       "area_code",\n       "area_name",\n       "geography",\n       "reference_d'
    b'ate",\n       "pay_year",\n       "weekly_pay_gbp",\n       "lci_95_gbp",\n       "uci_95_gbp'
    b'",\n       "status_code",\n       "notes",\n       "source_sha256",\n       "registry_commit"'
    b'\n      ]\n     },\n     "yoy": {\n      "dataset_id": "ons-pay.local_authority_yoy",\n      '
    b'"model_version": 1,\n      "layer": "gold",\n      "description": "Local authority nominal we'
    b'ekly pay and adjacent-year percentage changes",\n      "columns": [\n       {\n        "name"'
    b': "area_code",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n      '
    b'  "name": "area_name",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {'
    b'\n        "name": "reference_date",\n        "type": "DATE",\n        "unit": null\n       },'
    b'\n       {\n        "name": "pay_year",\n        "type": "INTEGER",\n        "unit": "calenda'
    b'r_year"\n       },\n       {\n        "name": "weekly_pay_gbp",\n        "type": "DOUBLE",\n '
    b'       "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name": "status_code",\n '
    b'       "type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "name": "previo'
    b'us_year",\n        "type": "INTEGER",\n        "unit": "calendar_year"\n       },\n       {\n'
    b'        "name": "previous_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nomin'
    b'al_gbp_per_week"\n       },\n       {\n        "name": "yoy_nominal_pct",\n        "type": "D'
    b'OUBLE",\n        "unit": "percent_change"\n       },\n       {\n        "name": "source_sha25'
    b'6",\n        "type": "VARCHAR",\n        "unit": null\n       },\n       {\n        "name": "'
    b'registry_commit",\n        "type": "VARCHAR",\n        "unit": null\n       }\n      ],\n    '
    b'  "grain": [\n       "area_code",\n       "pay_year"\n      ],\n      "year_column": "pay_yea'
    b'r",\n      "geography_column": "area_code",\n      "first_year": 2023,\n      "last_year": 20'
    b'25,\n      "geographies": [\n       "E06000001"\n      ],\n      "rows": 3,\n      "size_byte'
    b's": 53,\n      "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0f'
    b'f6383",\n      "vintage_sha256": "a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c5888281'
    b'0751f",\n      "parquet_sha256": "74218fe8bed291ee4699299b04b1414344a7b3d96598773196819e83041'
    b'99e93",\n      "sources": [\n       {\n        "citation": "Example citation",\n        "data'
    b'set_id": "ons-gross-median-weekly-pay",\n        "license_name": "Example licence",\n        '
    b'"license_url": "https://example.org/licence",\n        "manifest_sha256": "41b87e134086a083e6'
    b'4c49db9e117bcc213f5753365621240c797b6a3b05ce08",\n        "objects": [\n         {\n         '
    b' "path": "datasets/ons-gross-median-weekly-pay/raw/example.csv",\n          "sha256": "2eac19'
    b'6f88df9395822862ecbb970bae010880f3a8caaf0179b10e7105f04671"\n         }\n        ],\n        '
    b'"registry_commit": "abcdef0123456789abcdef0123456789abcdef01",\n        "source": {\n        '
    b' "publisher": "Example publisher",\n         "retrieved_at": "2025-11-01T00:00:00Z",\n       '
    b'  "snapshot": "2025",\n         "url": "https://example.org/pay"\n        }\n       }\n      '
    b'],\n      "registry_repository": "DiogoRibeiro7/data",\n      "model_sql_sha256": null,\n    '
    b'  "postgres_relation": "public.ons_pay_local_authority_yoy",\n      "state": "archived_parque'
    b't",\n      "path": "parquet/v1/74218fe8bed291ee4699299b04b1414344a7b3d96598773196819e8304199e'
    b'93.parquet",\n      "selected_columns": [\n       "area_code",\n       "pay_year",\n       "y'
    b'oy_nominal_pct"\n      ]\n     },\n     "pay_all": {\n      "dataset_id": "ons-pay.geography_'
    b'year",\n      "model_version": 1,\n      "layer": "gold",\n      "description": "Unweighted d'
    b'istributions of area-level weekly pay by geography type; not national pay",\n      "columns":'
    b' [\n       {\n        "name": "geography",\n        "type": "VARCHAR",\n        "unit": null'
    b'\n       },\n       {\n        "name": "pay_year",\n        "type": "INTEGER",\n        "unit'
    b'": "calendar_year"\n       },\n       {\n        "name": "areas_total",\n        "type": "BIG'
    b'INT",\n        "unit": "count"\n       },\n       {\n        "name": "areas_with_pay",\n     '
    b'   "type": "BIGINT",\n        "unit": "count"\n       },\n       {\n        "name": "areas_wi'
    b'thout_pay",\n        "type": "BIGINT",\n        "unit": "count"\n       },\n       {\n       '
    b' "name": "min_area_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_'
    b'per_week"\n       },\n       {\n        "name": "median_area_weekly_pay_gbp",\n        "type"'
    b': "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n       },\n       {\n        "name": "ma'
    b'x_area_weekly_pay_gbp",\n        "type": "DOUBLE",\n        "unit": "nominal_gbp_per_week"\n '
    b'      },\n       {\n        "name": "source_sha256",\n        "type": "VARCHAR",\n        "un'
    b'it": null\n       },\n       {\n        "name": "registry_commit",\n        "type": "VARCHAR"'
    b',\n        "unit": null\n       }\n      ],\n      "grain": [\n       "geography",\n       "p'
    b'ay_year"\n      ],\n      "year_column": "pay_year",\n      "geography_column": "geography",'
    b'\n      "first_year": 2022,\n      "last_year": 2025,\n      "geographies": [\n       "Local '
    b'Authority District",\n       "Region"\n      ],\n      "rows": 4,\n      "size_bytes": 48,\n '
    b'     "catalog_sha256": "f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383",\n '
    b'     "vintage_sha256": "a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f",\n '
    b'     "parquet_sha256": "37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89",\n '
    b'     "sources": [\n       {\n        "citation": "Example citation",\n        "dataset_id": "'
    b'ons-gross-median-weekly-pay",\n        "license_name": "Example licence",\n        "license_u'
    b'rl": "https://example.org/licence",\n        "manifest_sha256": "41b87e134086a083e64c49db9e11'
    b'7bcc213f5753365621240c797b6a3b05ce08",\n        "objects": [\n         {\n          "path": "'
    b'datasets/ons-gross-median-weekly-pay/raw/example.csv",\n          "sha256": "2eac196f88df9395'
    b'822862ecbb970bae010880f3a8caaf0179b10e7105f04671"\n         }\n        ],\n        "registry_'
    b'commit": "abcdef0123456789abcdef0123456789abcdef01",\n        "source": {\n         "publishe'
    b'r": "Example publisher",\n         "retrieved_at": "2025-11-01T00:00:00Z",\n         "snapsho'
    b't": "2025",\n         "url": "https://example.org/pay"\n        }\n       }\n      ],\n      '
    b'"registry_repository": "DiogoRibeiro7/data",\n      "model_sql_sha256": null,\n      "postgre'
    b's_relation": "public.ons_pay_geography_year",\n      "state": "archived_parquet",\n      "pat'
    b'h": "parquet/v1/37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet",\n '
    b'     "selected_columns": [\n       "geography",\n       "pay_year",\n       "areas_total",\n '
    b'      "areas_with_pay",\n       "areas_without_pay",\n       "min_area_weekly_pay_gbp",\n    '
    b'   "median_area_weekly_pay_gbp",\n       "max_area_weekly_pay_gbp",\n       "source_sha256",'
    b'\n       "registry_commit"\n      ]\n     }\n    }\n   }\n  },\n  "cache": [\n   "catalog/v1/'
    b'f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383.json 3534",\n   "parquet/v1/'
    b'37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet 48",\n   "parquet/v1'
    b'/74218fe8bed291ee4699299b04b1414344a7b3d96598773196819e8304199e93.parquet 53",\n   "parquet/v'
    b'1/fa6a4d7ec292168a50b1fb0c1c1169e4b776333e2e9baf398b70115f228c1c3a.parquet 46"\n  ],\n  "read'
    b' refusals": {\n   "not JSON": {\n    "error": "JSONDecodeError",\n    "message": "Expecting p'
    b'roperty name enclosed in double quotes: line 1 column 2 (char 1)"\n   },\n   "a list": {\n   '
    b' "error": "ResearchDataError",\n    "message": "Invalid article data contract."\n   },\n   "n'
    b'o datasets key": {\n    "error": "ResearchDataError",\n    "message": "Invalid article data c'
    b'ontract."\n   },\n   "another key": {\n    "error": "ResearchDataError",\n    "message": "Inv'
    b'alid article data contract."\n   },\n   "schema version true": {\n    "error": "ResearchDataE'
    b'rror",\n    "message": "Invalid article data contract."\n   },\n   "schema version as text": '
    b'{\n    "error": "ResearchDataError",\n    "message": "Invalid article data contract."\n   },'
    b'\n   "an uppercase article ID": {\n    "error": "ResearchDataError",\n    "message": "Invalid'
    b' article data contract."\n   },\n   "a trailing hyphen": {\n    "error": "ResearchDataError",'
    b'\n    "message": "Invalid article data contract."\n   },\n   "no dependency": {\n    "error":'
    b' "ResearchDataError",\n    "message": "An article contract must pin one to 100 datasets."\n  '
    b' },\n   "101 dependencies": {\n    "error": "ResearchDataError",\n    "message": "An article '
    b'contract must pin one to 100 datasets."\n   },\n   "a dependency as a string": {\n    "error"'
    b': "ResearchDataError",\n    "message": "Invalid or duplicated article dependency alias."\n   '
    b'},\n   "no Parquet pin": {\n    "error": "ResearchDataError",\n    "message": "Invalid or dup'
    b'licated article dependency alias."\n   },\n   "another dependency key": {\n    "error": "Rese'
    b'archDataError",\n    "message": "Invalid or duplicated article dependency alias."\n   },\n   '
    b'"an alias starting with a digit": {\n    "error": "ResearchDataError",\n    "message": "Inval'
    b'id or duplicated article dependency alias."\n   },\n   "a 65-character alias": {\n    "error"'
    b': "ResearchDataError",\n    "message": "Invalid or duplicated article dependency alias."\n   '
    b'},\n   "a duplicate alias": {\n    "error": "ResearchDataError",\n    "message": "Invalid or '
    b'duplicated article dependency alias."\n   },\n   "columns as text": {\n    "error": "Research'
    b'DataError",\n    "message": "Invalid selected columns."\n   },\n   "a catalogue named latest"'
    b': {\n    "error": "ResearchDataError",\n    "message": "Expected a complete SHA-256."\n   },'
    b'\n   "an uppercase catalogue pin": {\n    "error": "ResearchDataError",\n    "message": "Expe'
    b'cted a complete SHA-256."\n   },\n   "a short Parquet pin": {\n    "error": "ResearchDataErro'
    b'r",\n    "message": "Expected a complete SHA-256."\n   },\n   "an invalid dataset ID": {\n   '
    b' "error": "ResearchDataError",\n    "message": "Invalid analytical dataset ID."\n   },\n   "a'
    b' duplicate column": {\n    "error": "ResearchDataError",\n    "message": "Invalid column sele'
    b'ction."\n   },\n   "a column outside the model": {\n    "error": "ResearchDataError",\n    "m'
    b'essage": "Invalid column selection."\n   },\n   "an unknown static dataset": {\n    "error": '
    b'"ResearchDataError",\n    "message": "Unknown static analytical dataset."\n   },\n   "too lar'
    b'ge": {\n    "error": "ResearchDataError",\n    "message": "File exceeds the configured byte b'
    b'udget."\n   },\n   "a directory": {\n    "error": "ResearchDataError",\n    "message": "Expec'
    b'ted a regular local artifact."\n   },\n   "a missing file": {\n    "error": "ResearchDataErro'
    b'r",\n    "message": "Expected a regular local artifact."\n   }\n  },\n  "resolution refusals"'
    b': {\n   "another table\'s Parquet pin": {\n    "error": "ResearchDataError",\n    "message": '
    b'"Article pin differs from the exact catalogue.",\n    "cache": [\n     "catalog/v1/f2ce70bd00'
    b'6ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383.json 3534"\n    ]\n   },\n   "an unkno'
    b'wn catalogue": {\n    "error": "ResearchDataError",\n    "message": "Expected a regular local'
    b' artifact.",\n    "cache": []\n   },\n   "no catalogue offline": {\n    "error": "ResearchDat'
    b'aError",\n    "message": "Pinned catalogue is not in the offline cache.",\n    "cache": []\n '
    b'  },\n   "a tampered archive": {\n    "error": "ResearchDataError",\n    "message": "Parquet '
    b'checksum or size differs from the selected version.",\n    "cache": [\n     "catalog/v1/f2ce7'
    b'0bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383.json 3534"\n    ]\n   }\n  },\n  '
    b'"research-data resolve": {\n   "exit": 0,\n   "stdout": [\n    "{\\"article_id\\":\\"wage-com'
    b'parison\\",\\"contract_sha256\\":\\"93fa777deae2e175d0d4b6a58db1fa6c2c68df1a81b7a5c1816b2fc1a'
    b'7a96536\\",\\"datasets\\":{\\"pay\\":{\\"catalog_sha256\\":\\"f2ce70bd006ba579d70abbb8687ad69'
    b'99eec0881c57d80c2937bbeabe0ff6383\\",\\"columns\\":[{\\"name\\":\\"geography\\",\\"type\\":\\'
    b'"VARCHAR\\",\\"unit\\":null},{\\"name\\":\\"pay_year\\",\\"type\\":\\"INTEGER\\",\\"unit\\":'
    b'\\"calendar_year\\"},{\\"name\\":\\"areas_total\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"coun'
    b't\\"},{\\"name\\":\\"areas_with_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"na'
    b'me\\":\\"areas_without_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"'
    b'min_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\'
    b'"name\\":\\"median_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_p'
    b'er_week\\"},{\\"name\\":\\"max_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"n'
    b'ominal_gbp_per_week\\"},{\\"name\\":\\"source_sha256\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":n'
    b'ull},{\\"name\\":\\"registry_commit\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null}],\\"dataset_'
    b'id\\":\\"ons-pay.geography_year\\",\\"description\\":\\"Unweighted distributions of area-leve'
    b'l weekly pay by geography type; not national pay\\",\\"first_year\\":2022,\\"geographies\\":['
    b'\\"Local Authority District\\",\\"Region\\"],\\"geography_column\\":\\"geography\\",\\"grain'
    b'\\":[\\"geography\\",\\"pay_year\\"],\\"last_year\\":2025,\\"layer\\":\\"gold\\",\\"model_sql'
    b'_sha256\\":null,\\"model_version\\":1,\\"parquet_sha256\\":\\"37903e5fd3b1859d4e8517f4c06e62a'
    b'8ff1356dfed428f3d7cef894de24dcb89\\",\\"path\\":\\"<tmp>/article/command-cache/parquet/v1/379'
    b'03e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet\\",\\"postgres_relation'
    b'\\":\\"public.ons_pay_geography_year\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\'
    b'"rows\\":4,\\"selected_columns\\":[\\"pay_year\\",\\"median_area_weekly_pay_gbp\\"],\\"size_b'
    b'ytes\\":48,\\"sources\\":[{\\"citation\\":\\"Example citation\\",\\"dataset_id\\":\\"ons-gros'
    b's-median-weekly-pay\\",\\"license_name\\":\\"Example licence\\",\\"license_url\\":\\"https://'
    b'example.org/licence\\",\\"manifest_sha256\\":\\"41b87e134086a083e64c49db9e117bcc213f575336562'
    b'1240c797b6a3b05ce08\\",\\"objects\\":[{\\"path\\":\\"datasets/ons-gross-median-weekly-pay/raw'
    b'/example.csv\\",\\"sha256\\":\\"2eac196f88df9395822862ecbb970bae010880f3a8caaf0179b10e7105f04'
    b'671\\"}],\\"registry_commit\\":\\"abcdef0123456789abcdef0123456789abcdef01\\",\\"source\\":{'
    b'\\"publisher\\":\\"Example publisher\\",\\"retrieved_at\\":\\"2025-11-01T00:00:00Z\\",\\"snap'
    b'shot\\":\\"2025\\",\\"url\\":\\"https://example.org/pay\\"}}],\\"state\\":\\"archived_parquet'
    b'\\",\\"vintage_sha256\\":\\"a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f'
    b'\\",\\"year_column\\":\\"pay_year\\"}}}"\n   ],\n   "stderr": []\n  },\n  "research-data reso'
    b'lve offline": {\n   "exit": 0,\n   "stdout": [\n    "{\\"article_id\\":\\"wage-comparison\\",'
    b'\\"contract_sha256\\":\\"93fa777deae2e175d0d4b6a58db1fa6c2c68df1a81b7a5c1816b2fc1a7a96536\\",'
    b'\\"datasets\\":{\\"pay\\":{\\"catalog_sha256\\":\\"f2ce70bd006ba579d70abbb8687ad6999eec0881c5'
    b'7d80c2937bbeabe0ff6383\\",\\"columns\\":[{\\"name\\":\\"geography\\",\\"type\\":\\"VARCHAR\\"'
    b',\\"unit\\":null},{\\"name\\":\\"pay_year\\",\\"type\\":\\"INTEGER\\",\\"unit\\":\\"calendar_'
    b'year\\"},{\\"name\\":\\"areas_total\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"na'
    b'me\\":\\"areas_with_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"are'
    b'as_without_pay\\",\\"type\\":\\"BIGINT\\",\\"unit\\":\\"count\\"},{\\"name\\":\\"min_area_wee'
    b'kly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},{\\"name\\":\\"'
    b'median_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_per_week\\"},'
    b'{\\"name\\":\\"max_area_weekly_pay_gbp\\",\\"type\\":\\"DOUBLE\\",\\"unit\\":\\"nominal_gbp_p'
    b'er_week\\"},{\\"name\\":\\"source_sha256\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null},{\\"nam'
    b'e\\":\\"registry_commit\\",\\"type\\":\\"VARCHAR\\",\\"unit\\":null}],\\"dataset_id\\":\\"ons'
    b'-pay.geography_year\\",\\"description\\":\\"Unweighted distributions of area-level weekly pay'
    b' by geography type; not national pay\\",\\"first_year\\":2022,\\"geographies\\":[\\"Local Aut'
    b'hority District\\",\\"Region\\"],\\"geography_column\\":\\"geography\\",\\"grain\\":[\\"geogr'
    b'aphy\\",\\"pay_year\\"],\\"last_year\\":2025,\\"layer\\":\\"gold\\",\\"model_sql_sha256\\":nu'
    b'll,\\"model_version\\":1,\\"parquet_sha256\\":\\"37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed42'
    b'8f3d7cef894de24dcb89\\",\\"path\\":\\"<tmp>/article/command-cache/parquet/v1/37903e5fd3b1859d'
    b'4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet\\",\\"postgres_relation\\":\\"public'
    b'.ons_pay_geography_year\\",\\"registry_repository\\":\\"DiogoRibeiro7/data\\",\\"rows\\":4,\\'
    b'"selected_columns\\":[\\"pay_year\\",\\"median_area_weekly_pay_gbp\\"],\\"size_bytes\\":48,\\'
    b'"sources\\":[{\\"citation\\":\\"Example citation\\",\\"dataset_id\\":\\"ons-gross-median-week'
    b'ly-pay\\",\\"license_name\\":\\"Example licence\\",\\"license_url\\":\\"https://example.org/l'
    b'icence\\",\\"manifest_sha256\\":\\"41b87e134086a083e64c49db9e117bcc213f5753365621240c797b6a3b'
    b'05ce08\\",\\"objects\\":[{\\"path\\":\\"datasets/ons-gross-median-weekly-pay/raw/example.csv'
    b'\\",\\"sha256\\":\\"2eac196f88df9395822862ecbb970bae010880f3a8caaf0179b10e7105f04671\\"}],\\"'
    b'registry_commit\\":\\"abcdef0123456789abcdef0123456789abcdef01\\",\\"source\\":{\\"publisher'
    b'\\":\\"Example publisher\\",\\"retrieved_at\\":\\"2025-11-01T00:00:00Z\\",\\"snapshot\\":\\"2'
    b'025\\",\\"url\\":\\"https://example.org/pay\\"}}],\\"state\\":\\"archived_parquet\\",\\"vinta'
    b'ge_sha256\\":\\"a084a8b8f94e29d4b0a1221b48d86adf7edd3fca56d2490fe01c58882810751f\\",\\"year_c'
    b'olumn\\":\\"pay_year\\"}}}"\n   ],\n   "stderr": []\n  },\n  "research-data resolve offline m'
    b'iss": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "Research data operation failed'
    b'; check exact pins, model and archive access."\n   ]\n  },\n  "research-data resolve refused '
    b'contract": {\n   "exit": 1,\n   "stdout": [],\n   "stderr": [\n    "Research data operation f'
    b'ailed; check exact pins, model and archive access."\n   ]\n  },\n  "research-data cache": [\n'
    b'   "catalog/v1/f2ce70bd006ba579d70abbb8687ad6999eec0881c57d80c2937bbeabe0ff6383.json 3534",\n'
    b'   "parquet/v1/37903e5fd3b1859d4e8517f4c06e62a8ff1356dfed428f3d7cef894de24dcb89.parquet 48"\n'
    b"  ]\n }\n}"
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("lab", "access"), sorted(ALIASED.items()))
def test_copied_module_is_the_access_module(lab: str, access: str) -> None:
    module = _lab(lab)
    assert module is _access(access)
    assert sys.modules[f"data_platform_lab.{lab}"] is module
    parent, _, name = f"data_platform_lab.{lab}".rpartition(".")
    assert getattr(importlib.import_module(parent), name) is module


@pytest.mark.parametrize("lab", STAYS)
def test_the_lab_s_glue_stays_lab_code_and_runs_the_access_functions(lab: str) -> None:
    module = _lab(lab)
    assert module.__name__ == f"data_platform_lab.{lab}"
    assert Path(module.__file__ or "").parent == Path(_lab("research").__file__ or "").parent
    article, raw = _access("contracts.article"), _access("contracts.raw")
    if lab == "research.contracts_cli":
        assert module.read_contract is article.read_contract
        assert module.resolve_contract is article.resolve_contract
        assert module.DataCatalog is _lakehouse("archive.catalogue").DataCatalog
    else:
        assert module.read_raw_contract is raw.read_raw_contract
        assert module.resolve_raw_contracts is raw.resolve_raw_contracts
        assert module.RawResolver is _lakehouse("raw.mirror").RawResolver


def test_the_contracts_share_the_lakehouse_types_of_the_lab_paths() -> None:
    article, raw = _access("contracts.article"), _access("contracts.raw")
    catalog, mirror = _lab("research.catalog"), _lab("research.raw")
    for name in ("DataCatalog", "DatasetPin", "ResearchDataError", "read_file", "sha256"):
        assert getattr(article, name) is getattr(catalog, name), name
    for name in ("RawDataError", "RawPin", "RawResolver", "verify_raw_stream"):
        assert getattr(raw, name) is getattr(mirror, name), name


@pytest.mark.parametrize(("lab", "name"), PATCHED)
def test_patching_through_the_lab_path_reaches_the_access_code(lab: str, name: str) -> None:
    access = _access(ALIASED[lab])
    original = getattr(access, name)
    marker = object()
    with patch(f"data_platform_lab.{lab}.{name}", marker):
        assert getattr(access, name) is marker
    assert getattr(access, name) is original


def test_a_global_patched_through_the_lab_path_changes_the_lab_s_glue(tmp_path: Path) -> None:
    raw_contract = tmp_path / "raw.json"
    raw_contract.write_bytes(RAW_CONTRACTS["a.json"])
    resolve_files = _lab("research.raw_contracts_cli").resolve_contract_files
    resolver = _lab("research.raw").RawResolver(tmp_path / "cache")
    raw_error = _lab("research.raw").RawDataError
    with pytest.raises(raw_error, match=r"^Raw object is not in the offline cache\.$"):
        resolve_files(resolver, (raw_contract,), tmp_path)
    with (
        patch("data_platform_lab.research.raw_contracts._MAX_CONTRACT", 8),
        pytest.raises(raw_error, match=r"^Consumer contract exceeds the supported size\.$"),
    ):
        resolve_files(resolver, (raw_contract,), tmp_path)

    article = tmp_path / "article.json"
    article.write_bytes(
        _pretty(
            {
                "schema_version": 1,
                "article_id": "example",
                "datasets": [
                    {
                        "name": "example",
                        "dataset_id": "example.observations",
                        "catalog_sha256": "1" * 64,
                        "parquet_sha256": "2" * 64,
                    }
                ],
            }
        )
    )
    query = _lab("research.contracts_cli").resolve
    arguments = argparse.Namespace(contract=article)
    assert callable(query(argparse.ArgumentParser(), arguments))
    with (
        patch("data_platform_lab.research.contracts.MAX_MANIFEST", 8),
        pytest.raises(
            _lab("research.catalog").ResearchDataError,
            match=r"^File exceeds the configured byte budget\.$",
        ),
    ):
        query(argparse.ArgumentParser(), arguments)


def test_public_names_cover_every_copied_module() -> None:
    assert set(PUBLIC_NAMES) == set(ALIASED)
    assert {lab for lab, _ in PATCHED} <= set(ALIASED)
    assert not set(STAYS) & set(ALIASED)


@pytest.mark.parametrize("lab", sorted(ALIASED))
def test_every_public_name_from_before_the_change_is_still_exposed(lab: str) -> None:
    module = _lab(lab)
    assert [name for name in PUBLIC_NAMES[lab] if not hasattr(module, name)] == []


def test_lab_registrations_hold() -> None:
    contracts_cli = _lab("research.contracts_cli")
    raw_contracts_cli = _lab("research.raw_contracts_cli")
    cli = _lakehouse("archive.cli")
    _lakehouse("archive.registry").COMMANDS.load()
    queries = cli._CATALOG_QUERIES
    assert queries == {"resolve": contracts_cli.resolve}
    resolver = _lakehouse("raw.extensions").contract_resolver()
    assert resolver is raw_contracts_cli.resolve_contract_files


_REGISTRATIONS = """
import importlib
import json
import sys

for name in sys.argv[1:]:
    importlib.import_module(name)
registry = importlib.import_module("data_platform_lakehouse.archive.registry")
cli = importlib.import_module("data_platform_lakehouse.archive.cli")
extensions = importlib.import_module("data_platform_lakehouse.raw.extensions")
registry.COMMANDS.load()
resolver = extensions.contract_resolver()
query = cli._CATALOG_QUERIES["resolve"]
contracts_cli = importlib.import_module("data_platform_lab.research.contracts_cli")
raw_contracts_cli = importlib.import_module("data_platform_lab.research.raw_contracts_cli")
pairs = {
    "data_platform_lab.research.contracts": "data_platform_access.contracts.article",
    "data_platform_lab.research.raw_contracts": "data_platform_access.contracts.raw",
}
print(json.dumps({
    "resolver": f"{resolver.__module__}.{resolver.__qualname__}",
    "query": f"{query.__module__}.{query.__qualname__}",
    "reads": [
        contracts_cli.read_contract.__module__,
        raw_contracts_cli.read_raw_contract.__module__,
        raw_contracts_cli.resolve_raw_contracts.__module__,
    ],
    "aliases": {
        lab: importlib.import_module(lab) is importlib.import_module(access)
        for lab, access in pairs.items()
    },
}))
"""


@pytest.mark.parametrize(
    "imports",
    [
        ["data_platform_lab"],
        [
            "data_platform_access.contracts.raw",
            "data_platform_access.contracts.article",
            "data_platform_lab",
        ],
        ["data_platform_lab.research.raw_contracts"],
        ["data_platform_lab.research.contracts"],
        ["data_platform_lab.research.raw_contracts_cli"],
        ["data_platform_lab.research.contracts_cli"],
        ["data_platform_lab.cli.main"],
    ],
)
def test_registrations_hold_whichever_module_a_process_imports_first(
    imports: list[str], tmp_path: Path
) -> None:
    result = _subprocess(["-c", _REGISTRATIONS, *imports], tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "resolver": "data_platform_lab.research.raw_contracts_cli.resolve_contract_files",
        "query": "data_platform_lab.research.contracts_cli.resolve",
        "reads": [
            "data_platform_access.contracts.article",
            "data_platform_access.contracts.raw",
            "data_platform_access.contracts.raw",
        ],
        "aliases": {
            "data_platform_lab.research.contracts": True,
            "data_platform_lab.research.raw_contracts": True,
        },
    }


def _without_alias_warning(stderr: str) -> str:
    """Drop the warning that importing a deprecated lab path from ``-c`` prints."""
    prefix = "<string>:1: LabAliasDeprecationWarning: data_platform_lab."
    return "".join(line for line in stderr.splitlines(keepends=True) if not line.startswith(prefix))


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


@pytest.mark.parametrize(
    "argv",
    [
        ["-c", "import data_platform_lab"],
        ["-c", "from data_platform_lab.cli.main import main"],
        *(["-c", f"import data_platform_lab.{name}"] for name in sorted(ALIASED)),
        *(["-c", f"import data_platform_lab.{name}"] for name in STAYS),
        *(
            ["-c", f"import data_platform_access.{ALIASED[lab]}; import data_platform_lab.{lab}"]
            for lab in sorted(ALIASED)
        ),
        *(["-m", f"data_platform_lab.{name}"] for name in sorted(ALIASED)),
    ],
)
def test_lab_paths_import_without_cycles(argv: list[str], tmp_path: Path) -> None:
    result = _subprocess(argv, tmp_path)
    assert result.returncode == 0, result.stderr
    assert (result.stdout, _without_alias_warning(result.stderr)) == ("", "")


def test_the_lab_s_article_schema_is_the_one_access_ships() -> None:
    schema = "article-data-v1.schema.json"
    lab = Path(__file__).resolve().parents[2] / "schemas" / schema
    shipped = importlib.resources.files("data_platform_access.contracts") / "schemas" / schema
    assert lab.read_bytes().replace(b"\r\n", b"\n") == shipped.read_bytes().replace(b"\r\n", b"\n")


def _sections(report: bytes) -> dict[str, Any]:
    value = json.loads(report)
    assert isinstance(value, dict)
    return value


def test_report_matches_the_pre_shim_code() -> None:
    report = access_report()
    frozen = _sections(REPORT)
    actual = _sections(report)
    for section in frozen:
        assert actual[section] == frozen[section], section
    assert report == REPORT
