"""Static analytical model definitions; these do not assert deployed availability."""

from __future__ import annotations

from dataclasses import dataclass

from data_platform_lab.curation.gdp_silver import (
    EUROSTAT_COLUMNS,
    EUROSTAT_KEY,
    WORLD_BANK_COLUMNS,
    WORLD_BANK_KEY,
)
from data_platform_lab.curation.gdp_silver_decode import A10, A64, CWON, WDI
from data_platform_lab.serving.gdp_postgres import TABLES

ONS = "ons-gross-median-weekly-pay"


@dataclass(frozen=True, slots=True)
class Definition:
    """A stable, namespaced table contract, independent of any deployed vintage."""

    dataset_id: str
    layer: str
    description: str
    columns: tuple[tuple[str, str], ...]
    grain: tuple[str, ...]
    year_column: str | None
    geography_column: str | None
    sources: tuple[str, ...]
    postgres_relation: str | None = None

    @property
    def name(self) -> str:
        """Return the existing physical table name."""
        return self.dataset_id.split(".")[1]


def _gdp_gold(name: str, description: str, geography: str, sources: tuple[str, ...]) -> Definition:
    spec = TABLES[name]
    return Definition(
        f"gdp-resilience.{name}",
        "gold",
        description,
        spec.columns,
        spec.keys,
        "year",
        geography,
        sources,
        f"dpl_gdp_v1.{name}",
    )


def _gdp_silver(name: str, source: str, description: str, *, wb: bool) -> Definition:
    return Definition(
        f"gdp-resilience.{name}",
        "silver",
        description,
        WORLD_BANK_COLUMNS if wb else EUROSTAT_COLUMNS,
        tuple((WORLD_BANK_KEY if wb else EUROSTAT_KEY).split(", ")),
        "year",
        "country_iso3" if wb else "geo",
        (source,),
    )


def _ons(
    name: str, fields: str, grain: tuple[str, ...], geography: str, description: str, *, gold: bool
) -> Definition:
    columns = tuple((item.split(":")[0], item.split(":")[1]) for item in fields.split())
    return Definition(
        f"ons-pay.{name}",
        "gold" if gold else "silver",
        description,
        columns,
        grain,
        "pay_year",
        geography,
        (ONS,),
        f"public.ons_pay_{name}" if gold else None,
    )


DEFINITIONS = {
    item.dataset_id: item
    for item in (
        _gdp_gold(
            "country_economy_year",
            "GDP, population, real GDP per capita, growth, sector shares and concentration",
            "country_iso3",
            (WDI,),
        ),
        _gdp_gold(
            "country_wealth_year",
            "Real chained wealth per capita, capital components and GDP growth comparison",
            "country_iso3",
            (CWON, WDI),
        ),
        _gdp_gold(
            "eurostat_sector_year",
            "European industry gross value added, hours worked, sector shares and productivity",
            "geo",
            (A10, A64),
        ),
        _gdp_gold(
            "eurostat_concentration_year",
            "European industry concentration HHI, effective sectors and reconciliation residuals",
            "geo",
            (A10, A64),
        ),
        _gdp_silver(
            "wdi_observations", WDI, "World Bank WDI GDP and population indicators", wb=True
        ),
        _gdp_silver(
            "cwon_observations", CWON, "World Bank comprehensive wealth indicators", wb=True
        ),
        _gdp_silver("nama_10_a10", A10, "Eurostat A10 gross value added observations", wb=False),
        _gdp_silver("nama_10_a10_e", A10, "Eurostat A10 employment and hours", wb=False),
        _gdp_silver("nama_10_a64", A64, "Eurostat A64 industry national accounts", wb=False),
        _gdp_silver("nama_10_a64_e", A64, "Eurostat A64 employment and hours", wb=False),
        _ons(
            "observations",
            """area_code:VARCHAR area_name:VARCHAR geography:VARCHAR reference_date:DATE
            pay_year:INTEGER weekly_pay_gbp:DOUBLE lci_95_gbp:DOUBLE uci_95_gbp:DOUBLE
            status_code:VARCHAR notes:VARCHAR source_sha256:VARCHAR registry_commit:VARCHAR""",
            ("area_code", "reference_date"),
            "area_code",
            "ONS nominal gross median weekly pay, confidence intervals and suppression flags",
            gold=False,
        ),
        _ons(
            "geography_year",
            """geography:VARCHAR pay_year:INTEGER areas_total:BIGINT areas_with_pay:BIGINT
            areas_without_pay:BIGINT min_area_weekly_pay_gbp:DOUBLE
            median_area_weekly_pay_gbp:DOUBLE max_area_weekly_pay_gbp:DOUBLE
            source_sha256:VARCHAR registry_commit:VARCHAR""",
            ("geography", "pay_year"),
            "geography",
            "Unweighted distributions of area-level weekly pay by geography type; not national pay",
            gold=True,
        ),
        _ons(
            "local_authority_yoy",
            """area_code:VARCHAR area_name:VARCHAR reference_date:DATE pay_year:INTEGER
            weekly_pay_gbp:DOUBLE status_code:VARCHAR previous_year:INTEGER
            previous_weekly_pay_gbp:DOUBLE yoy_nominal_pct:DOUBLE
            source_sha256:VARCHAR registry_commit:VARCHAR""",
            ("area_code", "pay_year"),
            "area_code",
            "Local authority nominal weekly pay and adjacent-year percentage changes",
            gold=True,
        ),
    )
}

_UNITS = {
    "nominal_gdp_usd": "current_usd",
    "gdp_ppp_intl_dollars": "current_international_dollar_ppp",
    "real_gdp_2015_usd": "constant_2015_usd",
    "population": "persons",
    "nominal_gdp_per_capita_usd": "current_usd_per_capita",
    "gdp_ppp_per_capita_intl_dollars": "current_international_dollar_ppp_per_capita",
    "real_gdp_per_capita_2015_usd": "constant_2015_usd_per_capita",
    "unallocated_pct_gdp": "percentage_points_of_gdp",
    "residual_pct_total": "percentage_points_of_total_gva",
    "gva_share_pct": "percent_of_nominal_gva",
    "nominal_gva_million_eur": "current_million_eur",
    "total_nominal_gva_million_eur": "current_million_eur",
    "reported_total_gva": "current_million_eur",
    "observed_sector_sum": "current_million_eur",
    "real_gva_clv2020_million_eur": "chain_linked_2020_million_eur",
    "hours_thousand": "thousand_hours",
    "real_gva_per_hour_eur": "chain_linked_2020_eur_per_hour",
    "source_decimals": "decimal_places",
    "source_position": "zero_based_index",
    "value": "see_unit_code",
    "lci_95_gbp": "nominal_gbp_per_week",
    "uci_95_gbp": "nominal_gbp_per_week",
    "expected_sectors": "count",
    "partition_rows": "count",
    "observed_sectors": "count",
}


def unit(name: str) -> str | None:
    """Describe units conservatively, without guessing currency or price bases."""
    if name in _UNITS:
        return _UNITS[name]
    if name in ("year", "pay_year", "previous_year"):
        return "calendar_year"
    if name.endswith("_pct_gdp"):
        return "percent_gdp"
    if name.endswith("_yoy_pct") or name == "yoy_nominal_pct":
        return "percent_change"
    if name.startswith("hhi"):
        return "dimensionless"
    if name.startswith("effective_"):
        return "effective_sector_count"
    if name.endswith("_pc") or name == "real_wealth_pc_chained_2019_usd":
        return "real_chained_2019_usd_per_capita"
    if name.endswith("weekly_pay_gbp") or name.endswith("area_weekly_pay_gbp"):
        return "nominal_gbp_per_week"
    if name.startswith(("indicators_", "areas_")):
        return "count"
    return None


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
