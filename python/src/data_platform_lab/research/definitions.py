"""Static analytical model definitions; these do not assert deployed availability.

The v1 definitions and their unit resolver are the frozen table of data-platform-lakehouse,
:mod:`data_platform_lakehouse.archive.models_v1` (ADR 0004). This module re-exports its
``DEFINITIONS``, ``unit`` and ``register``, so the lab and the lakehouse register the same
objects: the archive registry refuses the same dataset ID with another unit resolver. The
builders that derived the table from the GDP curation and serving code, and from the ONS
schemas, are a drift test in data-platform-pipelines (``tests/test_archive_definitions.py``),
which checks that the pipelines' code still builds exactly these definitions. ``columns`` and
``describe_models`` stay here, for the lab's adapters and ``models`` report.
"""

from __future__ import annotations

from data_platform_lakehouse.archive.models_v1 import DEFINITIONS as DEFINITIONS
from data_platform_lakehouse.archive.models_v1 import register as register
from data_platform_lakehouse.archive.models_v1 import unit as unit
from data_platform_lakehouse.archive.registry import Definition as Definition
from data_platform_lakehouse.archive.registry import register_definitions as register_definitions

ONS = "ons-gross-median-weekly-pay"


def columns(definition: Definition) -> list[dict[str, str | None]]:
    """Return machine-readable names, physical types and unit metadata."""
    return [{"name": name, "type": dtype, "unit": unit(name)} for name, dtype in definition.columns]


def describe_models() -> list[dict[str, object]]:
    """Advertise supported definitions, not proof of any archived deployment."""
    return [
        {
            "dataset_id": item.dataset_id,
            "model_version": 1,
            "layer": item.layer,
            "description": item.description,
            "grain": list(item.grain),
            "columns": columns(item),
            "source_dataset_ids": list(item.sources),
            "year_column": item.year_column,
            "geography_column": item.geography_column,
            "postgres_relation": item.postgres_relation,
            "state": "model_defined",
        }
        for item in sorted(DEFINITIONS.values(), key=lambda value: value.dataset_id)
    ]


register()
