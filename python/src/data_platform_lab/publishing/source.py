"""Pinned source tables and content hashing shared by every serving publication.

A :class:`SourceTable` is one verified Parquet table from the curated research archive,
resolved by exact catalogue and Parquet SHA-256 pins (no implicit "latest", no new
download). :func:`canonical_sha256` fingerprints its rows independently of row order and
of each driver's value types, so a sink's read-back can be compared with the source.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from typing import Any

from data_platform_lab.config.object_storage import StorageRole, resolve_object_store
from data_platform_lab.research.catalog import DataCatalog, DatasetPin

Row = tuple[object, ...]
_SHA256 = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[a-z][a-z0-9_]{0,46}")
_DATASET = re.compile(r"[a-z0-9][a-z0-9_.-]{0,127}")
_COLUMN = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


class PublicationError(RuntimeError):
    """A publication could not be completed or verified; nothing was accepted."""


def canonical_value(value: object) -> object:
    """A JSON-stable form of one cell (bool as int, float by repr, dates as ISO text)."""
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PublicationError("A non-finite number cannot be published.")
        return repr(value)
    if isinstance(value, Decimal):
        return str(value.normalize())
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    raise PublicationError(f"Unsupported value type {type(value).__name__}.")


def canonical_sha256(columns: Sequence[str], rows: Sequence[Row]) -> str:
    """SHA-256 over every row, independent of row order and driver value types."""
    lines = sorted(
        json.dumps(
            [canonical_value(value) for value in row], ensure_ascii=False, separators=(",", ":")
        )
        for row in rows
    )
    digest = hashlib.sha256(json.dumps(list(columns)).encode("utf-8") + b"\n")
    for line in lines:
        digest.update(line.encode("utf-8") + b"\n")
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class SourceTable:
    """One verified Parquet table and its contract."""

    dataset_id: str
    name: str
    columns: tuple[tuple[str, str], ...]
    keys: tuple[str, ...]
    catalog_sha256: str
    parquet_sha256: str
    rows: tuple[Row, ...] = field(repr=False)

    def __post_init__(self) -> None:
        if not _DATASET.fullmatch(self.dataset_id) or not _NAME.fullmatch(self.name):
            raise PublicationError("Invalid dataset identifier or table name.")
        if not _SHA256.fullmatch(self.catalog_sha256) or not _SHA256.fullmatch(self.parquet_sha256):
            raise PublicationError("Catalogue and Parquet pins must be SHA-256 digests.")
        names = [name for name, _ in self.columns]
        if len(set(names)) != len(names) or not set(self.keys) <= set(names) or not self.keys:
            raise PublicationError("Keys must be a non-empty subset of distinct columns.")
        if not all(_COLUMN.fullmatch(name) for name in names):
            raise PublicationError("Column names must be plain identifiers.")

    @property
    def column_names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.columns)

    def check_keys(self, *, max_key_bytes: int = 1_020) -> None:
        """Refuse duplicate, NULL or over-long keys before any write."""
        keys = [self.column_names.index(key) for key in self.keys]
        identities = {tuple(row[index] for index in keys) for row in self.rows}
        if len(identities) != len(self.rows):
            raise PublicationError("The source has duplicate keys.")
        for row in self.rows:
            for index in keys:
                value = row[index]
                if value is None:
                    raise PublicationError("A key column holds NULL.")
                if isinstance(value, str) and len(value.encode("utf-8")) > max_key_bytes:
                    raise PublicationError("A key value is too long for its index.")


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
