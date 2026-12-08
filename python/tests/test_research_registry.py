"""Extension points through which higher layers extend the generic research archive."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from data_platform_core.config.extensions import ExtensionPoint, RegistryError
from data_platform_lakehouse.archive import catalogue as catalog
from data_platform_lakehouse.archive import cli, registry
from data_platform_lakehouse.archive.catalogue import canonical, parse_manifest, sha256
from data_platform_lakehouse.archive.generic import parse_generic_manifest
from data_platform_lakehouse.archive.models_v1 import DEFINITIONS, unit
from data_platform_lakehouse.archive.registry import Definition
from data_platform_lakehouse.raw import extensions as raw_extensions
from data_platform_pipelines.archive import adapters_cli

import data_platform_lab
from data_platform_lab.research import contracts_cli, raw_contracts_cli
from data_platform_lab.research.definitions import describe_models

_PACKAGE = Path(data_platform_lab.__file__).parent
_EXAMPLE = Definition(
    "example.table", "silver", "Example", (("id", "BIGINT"),), ("id",), None, None, ("example",)
)
# Lower layers must not reach the modules registered into them, not even lazily.
_ARCHIVE = {
    "data_platform_lab.research.catalog",
    "data_platform_lab.research.cli",
    "data_platform_lab.research.definitions",
    "data_platform_lab.research.generic_archive",
    "data_platform_lab.research.registry",
}
# Every alias module imports the deprecation helper, which needs only the standard library.
_HELPER = "data_platform_lab._deprecation"
_FORBIDDEN = {
    "config/extensions.py": {"data_platform_lab"},
    "research/registry.py": {"data_platform_lab.research", "data_platform_lab.curation"},
    "research/catalog.py": {
        "data_platform_lab.research.definitions",
        "data_platform_lab.research.generic_archive",
    },
    "research/generic_archive.py": {"data_platform_lab.research.definitions"},
    "research/cli.py": {
        "data_platform_lab.orchestration",
        "data_platform_lab.research.adapters",
        "data_platform_lab.research.contracts",
        "data_platform_lab.research.definitions",
    },
    "research/raw_cli.py": {"data_platform_lab.research.raw_contracts", *_ARCHIVE},
    "research/raw_extensions.py": {"data_platform_lab.research.raw_contracts", *_ARCHIVE},
}


def _imports(path: Path) -> set[str]:
    """Every absolute import in a module, including imports inside functions."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return {name for name in names if not (name + ".").startswith(_HELPER + ".")}


def _run(*arguments: str) -> subprocess.CompletedProcess[str]:
    """Run Python in a fresh process that imports this source tree."""
    path = os.pathsep.join(filter(None, (str(_PACKAGE.parent), os.environ.get("PYTHONPATH"))))
    return subprocess.run(
        [sys.executable, *arguments],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": path},
        check=False,
    )


@pytest.fixture
def isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give one test an empty definitions registry without loaders."""
    monkeypatch.setattr(registry, "MODELS", ExtensionPoint("test models"))
    monkeypatch.setattr(registry, "_definitions", {})
    monkeypatch.setattr(registry, "_units", {})


@pytest.mark.parametrize("module", sorted(_FORBIDDEN))
def test_archive_modules_do_not_import_their_extensions(module: str) -> None:
    imported = _imports(_PACKAGE / module)
    assert not {
        name
        for name in imported
        for forbidden in _FORBIDDEN[module]
        if name == forbidden or name.startswith(forbidden + ".")
    }


def test_first_lookup_registers_what_importing_the_catalogue_used_to() -> None:
    code = """
import sys
import data_platform_lab  # the composition root the lab path imported
from data_platform_lakehouse.archive.catalogue import (
    DatasetPin, ResearchDataError, canonical, parse_manifest, sha256
)
assert "data_platform_lab.research.definitions" not in sys.modules
try:
    DatasetPin("gdp-resilience.unknown", "a" * 64, "a" * 64).validate()
except ResearchDataError as error:
    print(error)
raw = canonical({"schema_version": 2})
try:
    parse_manifest(raw, sha256(raw))
except ResearchDataError as error:
    print(error)
"""
    result = _run("-c", code)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "Unknown static analytical dataset.",
        "Invalid generic catalogue envelope.",
    ]


def test_script_entry_points_use_the_registered_operations(tmp_path: Path) -> None:
    models = _run("-m", "data_platform_lab.research.cli", "models")
    assert models.returncode == 0, models.stderr
    assert json.loads(models.stdout) == {"models": describe_models()}
    raw = _run(
        "-m",
        "data_platform_lab.research.raw_cli",
        "--contract",
        str(tmp_path / "missing.json"),
        "--workspace",
        str(tmp_path),
        "--cache-root",
        str(tmp_path / "cache"),
    )
    assert raw.returncode == 1
    assert raw.stderr == "Raw resolution failed; check the trusted pin, cache and mirror access.\n"


def test_registered_definitions_are_the_installed_models() -> None:
    assert dict(registry.definitions()) == DEFINITIONS
    entry = DEFINITIONS["ons-pay.observations"]
    assert registry.columns(entry)[-1] == {
        "name": "registry_commit",
        "type": "VARCHAR",
        "unit": None,
    }
    assert registry.columns(entry)[4] == {
        "name": "pay_year",
        "type": "INTEGER",
        "unit": "calendar_year",
    }
    registry.register_definitions(DEFINITIONS.values(), unit=unit)
    with pytest.raises(RegistryError, match="Conflicting"):
        registry.register_definitions([replace(entry, description="changed")], unit=unit)
    with pytest.raises(RegistryError, match="Conflicting"):
        registry.register_definitions([entry], unit=lambda name: None)
    with pytest.raises(RegistryError, match="Conflicting"):
        registry.register_definitions([_EXAMPLE, replace(_EXAMPLE, layer="gold")], unit=unit)
    assert "example.table" not in registry.definitions()
    assert registry.definitions()["ons-pay.observations"] is entry


@pytest.mark.usefixtures("isolated")
def test_an_empty_definitions_registry_fails_loudly() -> None:
    with pytest.raises(RegistryError, match="No analytical model definitions"):
        registry.definitions()


@pytest.mark.usefixtures("isolated")
def test_a_loader_runs_until_it_first_succeeds() -> None:
    calls: list[int] = []

    def loader() -> None:
        calls.append(len(calls))
        if len(calls) == 1:
            raise OSError("transient")
        registry.register_definitions([_EXAMPLE], unit=lambda name: "count")
        # A lookup made by the running loader does not run it again.
        assert dict(registry.definitions()) == {"example.table": _EXAMPLE}

    registry.MODELS.add_loader(loader)
    with pytest.raises(OSError, match="transient"):
        registry.definitions()
    assert dict(registry.definitions()) == {"example.table": _EXAMPLE}
    assert dict(registry.definitions()) == {"example.table": _EXAMPLE}
    assert calls == [0, 1]
    assert registry.columns(_EXAMPLE) == [{"name": "id", "type": "BIGINT", "unit": "count"}]
    unregistered = replace(_EXAMPLE, dataset_id="other.table")
    assert registry.columns(unregistered) == [{"name": "id", "type": "BIGINT", "unit": None}]


def test_manifest_parsers_dispatch_by_schema_version(monkeypatch: pytest.MonkeyPatch) -> None:
    catalog.register_manifest_parser(2, parse_generic_manifest)
    with pytest.raises(RegistryError, match="Conflicting parser"):
        catalog.register_manifest_parser(2, lambda value, identity: ())
    for version in (1, True):
        with pytest.raises(ValueError, match="other than 1"):
            catalog.register_manifest_parser(version, parse_generic_manifest)
    monkeypatch.setattr(catalog, "_MANIFEST_PARSERS", dict(catalog._MANIFEST_PARSERS))
    seen: list[tuple[dict[str, object], str]] = []

    def parser(value: dict[str, object], identity: str) -> tuple[catalog.TableEntry, ...]:
        seen.append((value, identity))
        return ()

    catalog.register_manifest_parser(7, parser)
    raw = canonical({"schema_version": 7})
    assert parse_manifest(raw, sha256(raw)) == ()
    assert seen == [({"schema_version": 7}, sha256(raw))]


def test_research_cli_lists_registered_operations_in_order(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--help"])
    assert exit_info.value.code == 0
    assert (
        "{models,list,search,archive-gdp,archive-ons,archive-generic,load,resolve}"
        in capsys.readouterr().out
    )


def test_cli_operations_register_once_and_never_replace_another() -> None:
    adapters_cli.register()
    contracts_cli.register()
    raw_contracts_cli.register()
    with pytest.raises(RegistryError, match="already defined"):
        cli.register_report("list", adapters_cli.models)
    with pytest.raises(RegistryError, match="already defined"):
        cli.register_catalog_query("models", contracts_cli.resolve)
    with pytest.raises(RegistryError, match="already registered"):
        cli.register_archive_source("archive-gdp", adapters_cli.archive_ons)
    with pytest.raises(RegistryError, match="already registered"):
        raw_extensions.register_contract_resolver(lambda resolver, paths, workspace: {})
