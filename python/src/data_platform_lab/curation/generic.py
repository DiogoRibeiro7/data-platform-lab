"""Curate pinned canonical files into immutable, validated local Silver Parquet."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

from data_platform_lab.research.inventory import Inventory, InventoryFile
from data_platform_lab.research.raw import RawResolver

_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_TABLE_ID = re.compile(r"[a-z0-9][a-z0-9-]*\.[a-z][a-z0-9_]*")
_TYPES = {"VARCHAR", "BIGINT", "INTEGER", "DOUBLE", "BOOLEAN", "DATE", "TIMESTAMP"}
_FORMATS = {"csv", "csv.gz", "parquet", "json", "jsonl"}
_MAX_RECIPE = 1024 * 1024


class CurationError(ValueError):
    """The recipe, source schema, quality gate or output integrity is invalid."""


class Connection(Protocol):
    """Small typed subset of the existing optional DuckDB runtime."""

    def execute(self, query: str, parameters: list[object] | None = None) -> Connection: ...
    def fetchone(self) -> tuple[object, ...] | None: ...
    def fetchall(self) -> list[tuple[object, ...]]: ...
    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class Column:
    """Explicit analytical field and nullability contract."""

    name: str
    kind: str
    nullable: bool


@dataclass(frozen=True, slots=True)
class Table:
    """Declarative table model over selected canonical file identities."""

    dataset_id: str
    sources: tuple[InventoryFile, ...]
    format: str
    columns: tuple[Column, ...]
    grain: tuple[str, ...]
    expected_rows: int | None


@dataclass(frozen=True, slots=True)
class Plan:
    """Validated recipe bound to the independent registry inventory."""

    inventory: Inventory
    recipe_sha256: str
    tables: tuple[Table, ...]


def _mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise CurationError("Expected a recipe JSON object.")
    return cast(dict[str, object], value)


def _string(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise CurationError("Expected a nonempty recipe string.")
    return value


def _list(value: object) -> list[object]:
    if not isinstance(value, list) or not value:
        raise CurationError("Expected a nonempty recipe list.")
    return cast(list[object], value)


def _column(value: object) -> Column:
    raw = _mapping(value)
    if set(raw) != {"name", "type", "nullable"}:
        raise CurationError("Expected name, type and nullable in each column.")
    name = _string(raw["name"])
    kind = _string(raw["type"])
    nullable = raw["nullable"]
    if _IDENTIFIER.fullmatch(name) is None or kind not in _TYPES:
        raise CurationError("Invalid column identifier or unsupported SQL type.")
    if not isinstance(nullable, bool):
        raise CurationError("Column nullability must be boolean.")
    return Column(name, kind, nullable)


def read_plan(recipe: Path, inventory: Inventory) -> Plan:
    """Validate all models and exact source membership before any data access."""
    with recipe.open("rb") as stream:
        payload = stream.read(_MAX_RECIPE + 1)
    if len(payload) > _MAX_RECIPE:
        raise CurationError("Recipe exceeds 1 MiB.")
    try:
        raw = _mapping(json.loads(payload))
    except ValueError as exc:
        raise CurationError("Invalid recipe JSON.") from exc
    if (
        set(raw) != {"schema_version", "tables"}
        or type(raw["schema_version"]) is not int
        or raw["schema_version"] != 1
    ):
        raise CurationError("Expected a v1 generic Silver recipe.")
    by_path = {item.path: item for item in inventory.files}
    tables: list[Table] = []
    ids: set[str] = set()
    for entry in _list(raw["tables"]):
        item = _mapping(entry)
        required = {"dataset_id", "sources", "format", "columns", "grain"}
        if not required <= set(item) or set(item) - required - {"expected_rows"}:
            raise CurationError("Invalid table recipe fields.")
        dataset_id = _string(item["dataset_id"])
        kind = _string(item["format"])
        if _TABLE_ID.fullmatch(dataset_id) is None or dataset_id in ids or kind not in _FORMATS:
            raise CurationError("Invalid, duplicate or unsupported table model.")
        ids.add(dataset_id)
        source_paths = tuple(_string(path) for path in _list(item["sources"]))
        if len(set(source_paths)) != len(source_paths) or any(
            path not in by_path for path in source_paths
        ):
            raise CurationError("Source paths must uniquely identify canonical inventory files.")
        columns = tuple(_column(value) for value in _list(item["columns"]))
        names = {column.name.casefold() for column in columns}
        if len(names) != len(columns):
            raise CurationError("Duplicate column names.")
        nonnull = {column.name for column in columns if not column.nullable}
        grain = tuple(_string(value) for value in _list(item["grain"]))
        if len(set(grain)) != len(grain) or not set(grain) <= nonnull:
            raise CurationError("Grain must select unique nonnullable columns.")
        expected_raw = item.get("expected_rows")
        expected: int | None = None
        if expected_raw is not None:
            if (
                not isinstance(expected_raw, int)
                or isinstance(expected_raw, bool)
                or expected_raw < 1
            ):
                raise CurationError("Expected rows must be a positive integer.")
            expected = expected_raw
        tables.append(
            Table(
                dataset_id,
                tuple(by_path[path] for path in source_paths),
                kind,
                columns,
                grain,
                expected,
            )
        )
    return Plan(inventory, hashlib.sha256(payload).hexdigest(), tuple(tables))


def _identifier(name: str) -> str:
    # Called only for identifiers that passed the restricted recipe grammar.
    return f'"{name}"'


def _schema(table: Table) -> str:
    return ", ".join(f"'{column.name}': '{column.kind}'" for column in table.columns)


def _csv_header(path: Path, table: Table) -> None:
    """Compare the real header, not names supplied positionally to DuckDB."""
    if table.format == "csv.gz":
        with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream, strict=True), None)
    else:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream, strict=True), None)
    if header != [column.name for column in table.columns]:
        raise CurationError("CSV header does not match the ordered recipe schema.")


def _scan(connection: Connection, table: Table, path: Path) -> str:
    """Build only allowlisted, parameterized local scans; never execute recipe SQL."""
    if table.format in {"csv", "csv.gz"}:
        _csv_header(path, table)
        compression = "gzip" if table.format == "csv.gz" else "none"
        return (
            f"read_csv(?, header=true, auto_detect=false, columns={{{_schema(table)}}}, "
            f"delim=',', compression='{compression}', strict_mode=true, ignore_errors=false)"
        )
    if table.format == "parquet":
        cursor = connection.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)])
        fields = cursor.fetchall()
        expected_schema = [(column.name, column.kind) for column in table.columns]
        if [(row[0], row[1]) for row in fields] != expected_schema:
            raise CurationError("Parquet source schema does not match the recipe.")
        return "read_parquet(?)"
    json_format = "array" if table.format == "json" else "newline_delimited"
    return (
        f"read_json(?, format='{json_format}', records=true, "
        f"columns={{{_schema(table)}}}, ignore_errors=false)"
    )


def _count(connection: Connection, query: str, parameters: list[object] | None = None) -> int:
    result = connection.execute(query, parameters).fetchone()
    if result is None or type(result[0]) is not int:
        raise CurationError("Quality check did not return an integer count.")
    return result[0]


def _digest(path: Path) -> tuple[str, int]:
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        size = os.fstat(stream.fileno()).st_size
    return digest, size


def _publish(source: Path, target: Path) -> None:
    """Publish a staged immutable file without overwriting an existing identity."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.hardlink_to(source)
    except FileExistsError:
        if target.is_symlink() or not target.is_file() or _digest(target) != _digest(source):
            raise CurationError("Existing immutable output is corrupt.") from None


def validate_silver_rows(connection: Connection, table: Table) -> int:
    """Check the typed silver_rows relation against its schema and natural grain."""
    fields = connection.execute("DESCRIBE silver_rows").fetchall()
    expected_schema = [(column.name, column.kind) for column in table.columns]
    if [(row[0], row[1]) for row in fields] != expected_schema:
        raise CurationError("Curated schema differs from the declared model.")
    rows = _count(connection, "SELECT count(*) FROM silver_rows")
    if not rows or (table.expected_rows is not None and rows != table.expected_rows):
        raise CurationError("Empty table or unexpected row count.")
    invalid = [
        f"{_identifier(column.name)} IS NULL" for column in table.columns if not column.nullable
    ]
    invalid.extend(
        f"NOT isfinite({_identifier(column.name)})"
        for column in table.columns
        if column.kind == "DOUBLE"
    )
    invalid_query = "SELECT count(*) FROM silver_rows WHERE " + " OR ".join(invalid)
    if invalid and _count(connection, invalid_query):
        raise CurationError("Nullability or finite-value quality gate failed.")
    grain = ", ".join(_identifier(name) for name in table.grain)
    if _count(
        connection,
        f"SELECT count(*) FROM (SELECT {grain} FROM silver_rows "
        f"GROUP BY {grain} HAVING count(*) > 1)",
    ):
        raise CurationError("Duplicate natural grain.")
    return rows


def _curate_table(
    connection: Connection, table: Table, resolver: RawResolver, output: Path
) -> dict[str, object]:
    """Materialize typed rows, enforce quality and independently verify round-trip."""
    connection.execute("DROP TABLE IF EXISTS silver_rows")
    for index, source in enumerate(table.sources):
        resolved = resolver.resolve(source.pin)
        scan = _scan(connection, table, resolved.path)
        command = "INSERT INTO silver_rows" if index else "CREATE TEMP TABLE silver_rows AS"
        connection.execute(f"{command} SELECT * FROM {scan}", [str(resolved.path)])

    rows = validate_silver_rows(connection, table)
    grain = ", ".join(_identifier(name) for name in table.grain)
    connection.execute(
        f"COPY (SELECT * FROM silver_rows ORDER BY {grain}) "
        "TO ? (FORMAT PARQUET, COMPRESSION zstd)",
        [str(output)],
    )
    if _count(connection, "SELECT count(*) FROM read_parquet(?)", [str(output)]) != rows:
        raise CurationError("Parquet row conservation failed.")
    for difference in (
        "SELECT * FROM silver_rows EXCEPT ALL SELECT * FROM read_parquet(?)",
        "SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM silver_rows",
    ):
        if _count(connection, f"SELECT count(*) FROM ({difference})", [str(output)]):
            raise CurationError("Parquet values differ from the curated table.")
    digest, size = _digest(output)
    return {
        "dataset_id": table.dataset_id,
        "layer": "silver",
        "model_version": 1,
        "format": table.format,
        "columns": [
            {"name": column.name, "type": column.kind, "nullable": column.nullable}
            for column in table.columns
        ],
        "grain": list(table.grain),
        "rows": rows,
        "sources": [
            {
                "dataset_id": source.dataset_id,
                "path": source.path,
                "sha256": source.pin.sha256,
                "size_bytes": source.pin.size_bytes,
            }
            for source in table.sources
        ],
        "parquet_sha256": digest,
        "size_bytes": size,
        "artifact": f"parquet/{digest}.parquet",
    }


def curate(plan: Plan, resolver: RawResolver, output_root: Path) -> dict[str, object]:
    """Stage an entire batch before exposing its immutable success manifest.

    Valid content-addressed artifacts can remain after a publication failure,
    but a manifest is exposed only after every table passed its quality gates.
    """
    root = output_root.expanduser().resolve()
    if root.is_relative_to(resolver.cache_root) or resolver.cache_root.is_relative_to(root):
        raise CurationError("Curated output must not overlap the raw cache.")
    module = import_module("duckdb")
    connection = cast(Connection, module.connect(":memory:"))
    try:
        connection.execute("SET autoinstall_known_extensions = false")
        connection.execute("SET threads = 1")
        version = connection.execute("SELECT version()").fetchone()
        if version is None or not isinstance(version[0], str):
            raise CurationError("Could not identify the analytical engine.")
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as directory:
            stage = Path(directory)
            tables: list[dict[str, object]] = []
            for index, table in enumerate(plan.tables):
                stage_path = stage / f"{index}.parquet"
                tables.append(_curate_table(connection, table, resolver, stage_path))
            manifest: dict[str, object] = {
                "schema_version": 1,
                "family": "generic-silver",
                "registry": {"repository": "DiogoRibeiro7/data", "commit": plan.inventory.commit},
                "inventory_sha256": plan.inventory.manifest_sha256,
                "catalog_sha256": plan.inventory.catalog_sha256,
                "recipe_sha256": plan.recipe_sha256,
                "engine_version": version[0],
                "tables": tables,
            }
            payload = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode()
            identity = hashlib.sha256(payload).hexdigest()
            for index, metadata in enumerate(tables):
                _publish(stage / f"{index}.parquet", root / str(metadata["artifact"]))
            manifest_path = stage / "manifest.json"
            manifest_path.write_bytes(payload)
            relative = f"manifests/{identity}.json"
            _publish(manifest_path, root / relative)
            return {
                "manifest_sha256": identity,
                "manifest": relative,
                "table_count": len(tables),
                "tables": tables,
            }
    finally:
        connection.close()
