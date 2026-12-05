"""Exercise the reviewed provider adapters: JSON-stat 2.0, World Bank API v2 and SDMX-CSV."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from data_platform_lab.curation.generic import CurationError, curate, read_plan
from data_platform_lab.research.inventory import Inventory, InventoryFile
from data_platform_lab.research.raw import RawPin, RawResolver


def _run(
    tmp_path: Path,
    kind: str,
    payloads: list[bytes],
    columns: list[dict],
    grain: list[str],
    rows: int,
) -> list[tuple]:
    duckdb = pytest.importorskip("duckdb")
    cache = tmp_path / "cache"
    inputs = []
    for index, payload in enumerate(payloads):
        pin = RawPin(hashlib.sha256(payload).hexdigest(), len(payload))
        target = cache / pin.key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        inputs.append(InventoryFile("example", f"datasets/example/raw/{index}", pin))
    inventory = Inventory("a" * 40, "b" * 64, "c" * 64, tuple(inputs))
    recipe = tmp_path / "recipe.json"
    recipe.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tables": [
                    {
                        "dataset_id": "example.adapted",
                        "sources": [item.path for item in inputs],
                        "format": kind,
                        "columns": columns,
                        "grain": grain,
                        "expected_rows": rows,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    result = curate(read_plan(recipe, inventory), RawResolver(cache), tmp_path / "silver")
    table = result["tables"][0]
    with duckdb.connect(":memory:") as connection:
        order = ", ".join(f'"{name}"' for name in grain)
        query = f"SELECT * FROM read_parquet(?) ORDER BY {order}"
        return connection.execute(query, [str(tmp_path / "silver" / table["artifact"])]).fetchall()


def _col(name: str, kind: str, nullable: bool = False) -> dict:
    return {"name": name, "type": kind, "nullable": nullable}


JSONSTAT_COLUMNS = [
    _col("geo", "VARCHAR"),
    _col("time", "INTEGER"),
    _col("value", "DOUBLE", True),
    _col("status", "VARCHAR", True),
]


def _jsonstat(values: object, status: object) -> bytes:
    return json.dumps(
        {
            "version": "2.0",
            "class": "dataset",
            "id": ["geo", "time"],
            "size": [2, 2],
            "dimension": {
                "geo": {"category": {"index": {"PT": 0, "ES": 1}}},
                "time": {"category": {"index": ["2024", "2025"]}},
            },
            "value": values,
            "status": status,
        }
    ).encode()


def test_jsonstat_sparse_values_and_status(tmp_path: Path) -> None:
    payload = _jsonstat({"0": 1.5, "1": 2.0, "3": 4.0}, {"1": "p", "2": ":"})
    rows = _run(tmp_path, "jsonstat", [payload], JSONSTAT_COLUMNS, ["geo", "time"], 4)
    assert rows == [
        ("ES", 2024, None, ":"),
        ("ES", 2025, 4.0, None),
        ("PT", 2024, 1.5, None),
        ("PT", 2025, 2.0, "p"),
    ]


def test_jsonstat_dense_values(tmp_path: Path) -> None:
    payload = _jsonstat([1.0, None, 3.0, 4.0], None)
    rows = _run(tmp_path, "jsonstat", [payload], JSONSTAT_COLUMNS, ["geo", "time"], 3)
    assert rows == [("ES", 2024, 3.0, None), ("ES", 2025, 4.0, None), ("PT", 2024, 1.0, None)]


def test_jsonstat_columns_must_follow_dimensions(tmp_path: Path) -> None:
    swapped = [JSONSTAT_COLUMNS[1], JSONSTAT_COLUMNS[0], *JSONSTAT_COLUMNS[2:]]
    with pytest.raises(CurationError):
        _run(tmp_path, "jsonstat", [_jsonstat({"0": 1.0}, None)], swapped, ["geo", "time"], 1)


WORLD_BANK_COLUMNS = [
    _col("indicator_id", "VARCHAR"),
    _col("indicator", "VARCHAR"),
    _col("country_id", "VARCHAR"),
    _col("country", "VARCHAR"),
    _col("countryiso3code", "VARCHAR"),
    _col("date", "INTEGER"),
    _col("value", "DOUBLE", True),
    _col("unit", "VARCHAR", True),
    _col("obs_status", "VARCHAR", True),
    _col("decimal", "INTEGER", True),
]


def _world_bank(code: str, records: list[tuple[str, float | None]], pages: int = 1) -> bytes:
    body = [
        {
            "indicator": {"id": code, "value": f"Indicator {code}"},
            "country": {"id": "PT", "value": "Portugal"},
            "countryiso3code": "PRT",
            "date": date,
            "value": value,
            "unit": "",
            "obs_status": "",
            "decimal": 0,
        }
        for date, value in records
    ]
    header = {
        "page": 1,
        "pages": pages,
        "per_page": 20000,
        "total": len(body),
        "lastupdated": "2026-11-11",
    }
    return json.dumps([header, body]).encode()


def test_world_bank_pages_are_flattened_and_appended(tmp_path: Path) -> None:
    payloads = [
        _world_bank("NY.GDP.MKTP.CN", [("2025", 3.0e11), ("2024", 2.9e11)]),
        _world_bank("SP.POP.TOTL", [("2025", None)]),
    ]
    rows = _run(
        tmp_path,
        "worldbank-json",
        payloads,
        WORLD_BANK_COLUMNS,
        ["indicator_id", "country_id", "date"],
        3,
    )
    assert rows[0][:7] == (
        "NY.GDP.MKTP.CN",
        "Indicator NY.GDP.MKTP.CN",
        "PT",
        "Portugal",
        "PRT",
        2024,
        2.9e11,
    )
    assert rows[0][7:] == (None, None, 0)
    assert rows[2][5:7] == (2025, None)


def test_world_bank_incomplete_response_is_refused(tmp_path: Path) -> None:
    payload = _world_bank("NY.GDP.MKTP.CN", [("2025", 1.0)], pages=2)
    with pytest.raises(CurationError):
        _run(
            tmp_path,
            "worldbank-json",
            [payload],
            WORLD_BANK_COLUMNS,
            ["indicator_id", "country_id", "date"],
            1,
        )


SDMX = (
    b"STRUCTURE,REF_AREA,Reference area,MEASURE,Measure,"
    b"TIME_PERIOD,Time period,OBS_VALUE,Observation value\n"
    b"DATAFLOW,PRT,Portugal,EMP,Employment rate,2024,,76.5,\n"
    b"DATAFLOW,PRT,Portugal,EMP,Employment rate,2025,,77.0,\n"
)

SDMX_COLUMNS = [
    _col("STRUCTURE", "VARCHAR"),
    _col("REF_AREA", "VARCHAR"),
    _col("MEASURE", "VARCHAR"),
    _col("TIME_PERIOD", "INTEGER"),
    _col("OBS_VALUE", "DOUBLE"),
]


def test_sdmx_csv_keeps_code_columns_and_drops_labels(tmp_path: Path) -> None:
    rows = _run(
        tmp_path, "sdmx-csv", [SDMX], SDMX_COLUMNS, ["REF_AREA", "MEASURE", "TIME_PERIOD"], 2
    )
    assert rows == [("DATAFLOW", "PRT", "EMP", 2024, 76.5), ("DATAFLOW", "PRT", "EMP", 2025, 77.0)]


def test_sdmx_csv_must_declare_every_code_column(tmp_path: Path) -> None:
    with pytest.raises(CurationError):
        _run(
            tmp_path,
            "sdmx-csv",
            [SDMX],
            SDMX_COLUMNS[1:],
            ["REF_AREA", "MEASURE", "TIME_PERIOD"],
            2,
        )
