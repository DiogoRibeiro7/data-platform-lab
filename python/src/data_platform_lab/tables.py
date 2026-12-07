"""Provider-independent table contracts and content hashing shared by every publication.

A :class:`SourceTable` is one verified table with its column contract, its key and the exact
catalogue and Parquet SHA-256 pins it was resolved from. :func:`canonical_sha256`
fingerprints its rows independently of row order and of each driver's value types, so a
sink's read-back can be compared with the source.

This module imports only the standard library. Resolving pins through the curated research
archive lives in :mod:`data_platform_lab.publishing.source`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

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
