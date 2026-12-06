"""TiDB vector helpers: validated literals, distance SQL and deterministic synthetic vectors.

No embedding model is called. Tests and probes use :func:`synthetic_vectors`, whose
components are multiples of 1/1024 in [-1, 1] and so survive TiDB's float32 storage exactly.
"""

from __future__ import annotations

import hashlib
import math
import re
import struct
from collections.abc import Sequence
from typing import Literal

from data_platform_lab.mysql.client import quote_identifier

Distance = Literal["cosine", "l2"]
MAX_DIMENSIONS = 16_383
_FUNCTIONS: dict[str, str] = {"cosine": "VEC_COSINE_DISTANCE", "l2": "VEC_L2_DISTANCE"}
_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_VECTOR_TEXT = re.compile(rf"\[\s*(?:{_NUMBER}(?:\s*,\s*{_NUMBER})*)?\s*\]")

Vector = tuple[float, ...]


def _validate(values: Sequence[float]) -> Vector:
    if not 1 <= len(values) <= MAX_DIMENSIONS:
        raise ValueError(f"A vector needs 1 to {MAX_DIMENSIONS} dimensions.")
    result: list[float] = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError("Vector components must be numbers.")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Vector components must be finite.")
        result.append(number)
    return tuple(result)


def vector_literal(values: Sequence[float]) -> str:
    """The text form TiDB accepts for a ``VECTOR`` value, passed as a query parameter."""
    return "[" + ",".join(repr(value) for value in _validate(values)) + "]"


def parse_vector(text: object) -> Vector:
    """Parse the ``[x,y,...]`` text TiDB returns for a ``VECTOR`` column."""
    if isinstance(text, bytes):
        text = text.decode("ascii")
    if not isinstance(text, str) or not _VECTOR_TEXT.fullmatch(text.strip()):
        raise ValueError("Not a vector literal.")
    body = text.strip()[1:-1].strip()
    return _validate([float(item) for item in body.split(",")]) if body else ()


def float32(values: Sequence[float]) -> Vector:
    """Round each component to the nearest float32, as TiDB stores it.

    TiDB prints the shortest text that round-trips to float32, so a stored value must be
    rounded to float32 again before it is compared with the source.
    """
    return tuple(struct.unpack("<f", struct.pack("<f", value))[0] for value in _validate(values))


def column_type(dimensions: int) -> str:
    if type(dimensions) is not int or not 1 <= dimensions <= MAX_DIMENSIONS:
        raise ValueError(f"Dimensions must be 1 to {MAX_DIMENSIONS}.")
    return f"VECTOR({dimensions})"


def synthetic_vectors(count: int, dimensions: int, *, seed: str = "dpl") -> list[Vector]:
    """Deterministic pseudo-random vectors whose components are exact in float32."""
    if not 1 <= count <= 100_000:
        raise ValueError("count must be 1 to 100000.")
    column_type(dimensions)
    vectors: list[Vector] = []
    for row in range(count):
        components: list[float] = []
        for index in range(dimensions):
            digest = hashlib.sha256(f"{seed}:{row}:{index}".encode()).digest()
            components.append((int.from_bytes(digest[:2], "big") % 2049 - 1024) / 1024)
        if not any(components):
            components[0] = 1.0  # cosine distance needs a non-zero vector
        vectors.append(tuple(components))
    return vectors


def cosine_distance(left: Sequence[float], right: Sequence[float]) -> float:
    a, b = _validate(left), _validate(right)
    if len(a) != len(b):
        raise ValueError("Vectors differ in dimension.")
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    if norm == 0:
        raise ValueError("Cosine distance is undefined for a zero vector.")
    return 1.0 - sum(x * y for x, y in zip(a, b, strict=True)) / norm


def l2_distance(left: Sequence[float], right: Sequence[float]) -> float:
    a, b = _validate(left), _validate(right)
    if len(a) != len(b):
        raise ValueError("Vectors differ in dimension.")
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b, strict=True)))


def distance(kind: Distance, left: Sequence[float], right: Sequence[float]) -> float:
    return cosine_distance(left, right) if kind == "cosine" else l2_distance(left, right)


def nearest(
    query: Sequence[float], vectors: Sequence[Sequence[float]], k: int, kind: Distance
) -> list[tuple[int, float]]:
    """Exact k nearest neighbours as ``(index, distance)``, ties broken by index."""
    if not 1 <= k <= len(vectors):
        raise ValueError("k must be between 1 and the number of vectors.")
    scored = sorted(
        ((index, distance(kind, query, vector)) for index, vector in enumerate(vectors)),
        key=lambda pair: (pair[1], pair[0]),
    )
    return scored[:k]


def distance_sql(kind: Distance, column: str) -> str:
    """``VEC_*_DISTANCE(<column>, %s)``; the query vector is a parameter."""
    return f"{_FUNCTIONS[kind]}({quote_identifier(column)}, %s)"


def knn_sql(table: str, id_column: str, column: str, kind: Distance, k: int) -> str:
    """A k-nearest-neighbour query that a vector index can serve (ORDER BY distance LIMIT k)."""
    if type(k) is not int or not 1 <= k <= 1_000:
        raise ValueError("k must be 1 to 1000.")
    expression = distance_sql(kind, column)
    return (
        f"SELECT {quote_identifier(id_column)}, {expression} AS distance "
        f"FROM {quote_identifier(table)} ORDER BY {expression} LIMIT {k}"
    )


def index_sql(table: str, index: str, column: str, kind: Distance) -> str:
    """Create an HNSW vector index for one distance function."""
    return (
        f"ALTER TABLE {quote_identifier(table)} ADD VECTOR INDEX {quote_identifier(index)} "
        f"(({_FUNCTIONS[kind]}({quote_identifier(column)}))) USING HNSW"
    )
