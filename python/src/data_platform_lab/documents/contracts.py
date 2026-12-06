"""Document contracts: how one pinned table becomes validated documents, and back.

A contract fixes the collection's fields, their BSON types and the key that forms each
document's ``_id``. It produces the ``$jsonSchema`` validator the collection enforces
(``validationAction: error``), converts rows to documents for publication, and converts
documents back to rows so a read-back can be fingerprinted like the source.

* ``_id`` is the JSON array of the key values (``["PRT",2020]``): stable, unique and
  reversible, so replaying a publication replaces documents instead of duplicating them.
* ``DATE`` values become BSON dates at midnight UTC and are restored as dates on read.
* Non-key fields may be ``null``; extra fields are rejected.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime

from data_platform_lab.publishing.source import PublicationError, Row, SourceTable

CONTRACT_VERSION = 1
_BSON: dict[str, list[str]] = {
    "VARCHAR": ["string"],
    "SMALLINT": ["int"],
    "INTEGER": ["int", "long"],
    "BIGINT": ["int", "long"],
    "DOUBLE": ["double"],
    "BOOLEAN": ["bool"],
    "DATE": ["date"],
    "TIMESTAMP": ["date"],
}
_PYTHON: dict[str, tuple[type, ...]] = {
    "VARCHAR": (str,),
    "SMALLINT": (int,),
    "INTEGER": (int,),
    "BIGINT": (int,),
    "DOUBLE": (float,),
    "BOOLEAN": (bool,),
    "DATE": (date,),
    "TIMESTAMP": (datetime,),
}


@dataclass(frozen=True, slots=True)
class DocumentContract:
    """Fields, types and key of one document collection."""

    dataset_id: str
    fields: tuple[tuple[str, str], ...]
    keys: tuple[str, ...]
    version: int = CONTRACT_VERSION

    @classmethod
    def from_source(cls, source: SourceTable) -> DocumentContract:
        for name, kind in source.columns:
            if kind.upper() not in _BSON:
                raise PublicationError(f"No document mapping for column {name} ({kind}).")
            if name == "_id" or name.startswith("$") or "." in name:
                raise PublicationError(f"Column {name} cannot be a document field.")
        return cls(source.dataset_id, source.columns, source.keys)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.fields)

    def json_schema(self) -> dict[str, object]:
        """The ``$jsonSchema`` validator for the collection."""
        properties: dict[str, object] = {"_id": {"bsonType": "string"}}
        for name, kind in self.fields:
            types = list(_BSON[kind.upper()])
            if name not in self.keys:
                types.append("null")
            properties[name] = {"bsonType": types[0] if len(types) == 1 else types}
        return {
            "bsonType": "object",
            "title": f"{self.dataset_id} contract v{self.version}",
            "required": ["_id", *self.names],
            "additionalProperties": False,
            "properties": properties,
        }

    def document_id(self, row: Row) -> str:
        values = [row[self.names.index(key)] for key in self.keys]
        return json.dumps(
            [value.isoformat() if isinstance(value, date) else value for value in values],
            ensure_ascii=False,
            separators=(",", ":"),
        )

    def to_document(self, row: Row) -> dict[str, object]:
        """One row as a validated document."""
        if len(row) != len(self.fields):
            raise PublicationError("A row does not match the contract's fields.")
        document: dict[str, object] = {"_id": self.document_id(row)}
        for (name, kind), value in zip(self.fields, row, strict=True):
            kind = kind.upper()
            if value is None:
                if name in self.keys:
                    raise PublicationError("A key field holds NULL.")
            elif not isinstance(value, _PYTHON[kind]) or (
                isinstance(value, bool) and kind != "BOOLEAN"
            ):
                raise PublicationError(f"Field {name} does not hold a {kind} value.")
            if kind == "DATE" and isinstance(value, date) and not isinstance(value, datetime):
                value = datetime(value.year, value.month, value.day, tzinfo=UTC)
            document[name] = value
        return document

    def to_row(self, document: Mapping[str, object]) -> Row:
        """One stored document back as a row in contract order (for fingerprinting)."""
        extra = set(document) - {"_id", *self.names}
        if extra:
            raise PublicationError("A document holds fields outside its contract.")
        values: list[object] = []
        for name, kind in self.fields:
            if name not in document:
                raise PublicationError(f"A document lacks field {name}.")
            value = document[name]
            if kind.upper() == "DATE" and isinstance(value, datetime):
                value = value.date()
            elif kind.upper() == "TIMESTAMP" and isinstance(value, datetime):
                value = value.replace(tzinfo=None)
            values.append(value)
        row = tuple(values)
        if document.get("_id") != self.document_id(row):
            raise PublicationError("A document's _id does not match its key fields.")
        return row
