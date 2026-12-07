"""Pinned source tables resolved through the curated research archive.

A :class:`SourceTable` is one verified Parquet table from the curated research archive,
resolved by exact catalogue and Parquet SHA-256 pins (no implicit "latest", no new
download). The table contract and content hashing (:class:`SourceTable`,
:func:`canonical_sha256`) live in :mod:`data_platform_lab.tables` and are re-exported here,
so existing imports keep working.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from importlib import import_module
from pathlib import Path
from typing import Any

from data_platform_lab.config.object_storage import StorageRole, resolve_object_store
from data_platform_lab.research.catalog import DataCatalog, DatasetPin, ResearchDataError
from data_platform_lab.tables import PublicationError as PublicationError
from data_platform_lab.tables import Row as Row
from data_platform_lab.tables import SourceTable as SourceTable
from data_platform_lab.tables import canonical_sha256 as canonical_sha256
from data_platform_lab.tables import canonical_value as canonical_value


def read_parquet_rows(
    path: Path, columns: Sequence[tuple[str, str]], expected_rows: int
) -> tuple[Row, ...]:
    """Read every row in contract column order, checking names, count and finite numbers."""
    parquet: Any = import_module("pyarrow.parquet")
    table = parquet.read_table(path)
    names = [name for name, _ in columns]
    if list(table.schema.names) != names:
        raise PublicationError("Parquet columns differ from the table contract.")
    if table.num_rows != expected_rows:
        raise PublicationError("Parquet row count differs from the catalogue.")
    rows = tuple(zip(*(table.column(name).to_pylist() for name in names), strict=True))
    for row in rows:
        for value in row:
            if isinstance(value, float) and not math.isfinite(value):
                raise PublicationError("A non-finite number cannot be published.")
    return rows


def source_from_catalog(
    dataset_id: str,
    catalog_sha256: str,
    parquet_sha256: str,
    *,
    backend: str,
    cache_root: Path,
    environ: Mapping[str, str] | None = None,
    root: Path | None = None,
) -> tuple[SourceTable, int]:
    """Resolve exact pins through the verified research archive; return the table and size.

    ``backend="cache"`` reads only the local verified cache; ``"r2"`` may fill it from the
    curated archive with the ``curated-read`` role.
    """
    if backend not in {"cache", "r2"}:
        raise PublicationError("The source backend must be cache or r2.")
    pin = DatasetPin(dataset_id, catalog_sha256, parquet_sha256)
    pin.validate()
    store = None
    if backend == "r2":
        store = resolve_object_store(StorageRole.CURATED_READ, environ=environ, root=root).open()
    resolved = DataCatalog(cache_root, store=store).load(pin)
    entry = resolved.entry
    rows = read_parquet_rows(resolved.path, entry.definition.columns, entry.rows)
    source = SourceTable(
        dataset_id=entry.definition.dataset_id,
        name=entry.definition.name.replace("-", "_").lower(),
        columns=entry.definition.columns,
        keys=entry.definition.grain,
        catalog_sha256=entry.catalog_sha256,
        parquet_sha256=entry.parquet_sha256,
        rows=rows,
    )
    return source, entry.size_bytes


def resolve_pinned_source(
    dataset_id: str,
    catalog_sha256: str,
    parquet_sha256: str,
    *,
    backend: str,
    cache_root: Path,
    environ: Mapping[str, str] | None = None,
    root: Path | None = None,
) -> tuple[SourceTable, int]:
    """:func:`source_from_catalog` as the provider CLIs' source resolver.

    The provider CLIs sit below the research catalogue and cannot name its
    :class:`ResearchDataError`, so a catalogue refusal is raised as a
    :class:`PublicationError` with the same message. They report both the same way (exit 4
    and the message), so their output does not change.
    """
    try:
        return source_from_catalog(
            dataset_id,
            catalog_sha256,
            parquet_sha256,
            backend=backend,
            cache_root=cache_root,
            environ=environ,
            root=root,
        )
    except ResearchDataError as error:
        raise PublicationError(str(error)) from error
