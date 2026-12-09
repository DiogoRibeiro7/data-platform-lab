"""Publication pieces stay in their layers: core tables, provider CLIs, installed services.

The table contract lives in ``data_platform_core.tables`` (standard library only). The
provider CLIs resolve pins and export Parquet through services the ``data-platform-lab``
entry point installs, so they never import the research catalogue or the Parquet export.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from data_platform_connectors import parquet as parquet_rows
from data_platform_connectors.cli import motherduck as motherduck_cli
from data_platform_connectors.cli.google_runtime import run
from data_platform_connectors.cli.motherduck import install_parquet_exporter
from data_platform_connectors.cli.support import install_source_resolver, pinned_source
from data_platform_connectors.cli.tidb import main as tidb_main
from data_platform_connectors.relational.mysql import publication as mysql_publication
from data_platform_core import tables
from data_platform_lakehouse.archive import source
from data_platform_lakehouse.archive.catalogue import ResearchDataError
from data_platform_lakehouse.parquet import export

from data_platform_lab.cli.main import _COMMANDS

CATALOG = "c" * 64
PARQUET = "0" * 64
SOURCE = tables.SourceTable(
    dataset_id="gdp-resilience.sector_year",
    name="sector_year",
    columns=(("geo", "VARCHAR"), ("value", "DOUBLE")),
    keys=("geo",),
    catalog_sha256=CATALOG,
    parquet_sha256=PARQUET,
    rows=(("PT", 1.5),),
)
# Modules bound for core or connectors: neither may import the lakehouse modules below.
LOWER_LAYERS = (
    "data_platform_core.documents.contracts",
    "data_platform_connectors.document.publication",
    "data_platform_connectors.cli.google",
    "data_platform_connectors.google.publication",
    "data_platform_connectors.cli.google_runtime",
    "data_platform_connectors.cli.mongodb",
    "data_platform_connectors.cli.motherduck",
    "data_platform_connectors.analytical.motherduck.publication",
    "data_platform_connectors.relational.mysql.publication",
    "data_platform_connectors.parquet",
    "data_platform_connectors.cli.support",
    "data_platform_connectors.cli.tidb",
)
LAKEHOUSE = (
    "data_platform_lakehouse.parquet.export",
    "data_platform_lakehouse.archive.source",
    "data_platform_lab.research",
)


def _imports(module: str) -> set[str]:
    """Every module an import statement in ``module`` names, inside functions too."""
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{module} uses a relative import"
            base = node.module or ""
            names.add(base)
            names.update(f"{base}.{alias.name}" for alias in node.names)
    return names


@pytest.fixture
def no_services() -> Iterator[None]:
    """Remove the installed resolver and exporter for one test, then put them back."""
    resolver = install_source_resolver(None)
    exporter = install_parquet_exporter(None)
    try:
        yield
    finally:
        install_source_resolver(resolver)
        install_parquet_exporter(exporter)


def test_tables_imports_only_the_standard_library() -> None:
    imported = {name.split(".")[0] for name in _imports("data_platform_core.tables")}
    assert imported <= set(sys.stdlib_module_names)


@pytest.mark.parametrize("module", LOWER_LAYERS)
def test_lower_layers_do_not_import_the_lakehouse(module: str) -> None:
    upward = {
        name
        for name in _imports(module)
        if any(name == prefix or name.startswith(f"{prefix}.") for prefix in LAKEHOUSE)
    }
    assert upward == set()


def test_old_import_paths_name_the_same_objects() -> None:
    for name in ("PublicationError", "Row", "SourceTable", "canonical_sha256", "canonical_value"):
        assert getattr(source, name) is getattr(tables, name)
    for name in ("PublicationError", "SourceTable", "canonical_sha256"):
        assert getattr(mysql_publication, name) is getattr(tables, name)
    assert mysql_publication.read_parquet_rows is parquet_rows.read_parquet_rows
    assert source.read_parquet_rows is parquet_rows.read_parquet_rows


def test_the_entry_point_installs_the_lakehouse_services() -> None:
    assert "tidb" in _COMMANDS
    resolver = install_source_resolver(None)
    exporter = install_parquet_exporter(None)
    install_source_resolver(resolver)
    install_parquet_exporter(exporter)
    assert resolver is source.resolve_pinned_source
    assert exporter is export.export_parquet


def test_a_catalogue_refusal_becomes_a_publication_error(tmp_path: Path) -> None:
    with pytest.raises(tables.PublicationError, match=r"^Expected a complete SHA-256\.$") as error:
        source.resolve_pinned_source(
            "gdp-resilience.sector_year", "latest", PARQUET, backend="cache", cache_root=tmp_path
        )
    assert isinstance(error.value.__cause__, ResearchDataError)


def test_an_export_failure_is_a_publication_error() -> None:
    assert issubclass(export.ExportError, tables.PublicationError)


def test_a_refused_pin_keeps_its_message_and_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["publish", "--dataset", "gdp-resilience.sector_year", "--catalog", "latest"]
    argv += ["--parquet", PARQUET, "--cache-root", str(tmp_path)]
    with pytest.raises(SystemExit) as exit_info:
        tidb_main(argv, environ={})
    assert exit_info.value.code == 4
    report = json.loads(capsys.readouterr().out)
    assert report == {"status": "failed", "error": "Expected a complete SHA-256."}


def test_google_commands_reject_a_refused_pin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Not exit 2: a ResearchDataError is a ValueError, which Google commands map to 2."""

    def body() -> None:
        source.resolve_pinned_source(
            "gdp-resilience.sector_year", CATALOG, "latest", backend="cache", cache_root=tmp_path
        )

    with pytest.raises(SystemExit) as exit_info:
        run(body, [])
    assert exit_info.value.code == 4
    assert json.loads(capsys.readouterr().out)["error"] == "Expected a complete SHA-256."


def test_pinned_source_passes_the_pins_to_the_installed_resolver(no_services: None) -> None:
    calls: list[tuple[object, ...]] = []

    def resolver(
        dataset_id: str,
        catalog_sha256: str,
        parquet_sha256: str,
        *,
        backend: str,
        cache_root: Path,
        environ: Mapping[str, str] | None,
        root: Path | None,
    ) -> tuple[tables.SourceTable, int]:
        calls.append((dataset_id, catalog_sha256, parquet_sha256, backend, cache_root))
        calls.append((environ, root))
        return SOURCE, 4096

    install_source_resolver(resolver)
    args = argparse.Namespace(
        dataset=SOURCE.dataset_id,
        catalog=CATALOG,
        parquet=PARQUET,
        backend="r2",
        cache_root=Path("cache"),
    )
    assert pinned_source(args, {"A": "1"}, Path("root")) == (SOURCE, 4096)
    assert calls == [
        (SOURCE.dataset_id, CATALOG, PARQUET, "r2", Path("cache")),
        ({"A": "1"}, Path("root")),
    ]


def test_without_installed_services_the_cli_helpers_fail_loudly(no_services: None) -> None:
    args = argparse.Namespace(
        dataset=SOURCE.dataset_id,
        catalog=CATALOG,
        parquet=PARQUET,
        backend="cache",
        cache_root=Path("cache"),
    )
    engine: Any = object()
    with pytest.raises(RuntimeError, match="No source resolver is installed"):
        pinned_source(args, {}, None)
    with pytest.raises(RuntimeError, match="No Parquet exporter is installed"):
        motherduck_cli.export_parquet(engine, "SELECT 1", [], Path("out.parquet"))
