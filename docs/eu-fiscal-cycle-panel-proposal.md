# EU fiscal and cycle panel: canonical source proposal

Status: **blocked on a trusted handoff**. One input is a new registry snapshot on the branch
`data/eurostat-unemployment-gross-debt-2026-12-08` (commit `7dc0f38`), not yet merged. The other two
are canonical datasets on the registry's `main`. This proposal defines the intended consumer contract
for a country-year panel of general government ratios next to growth, inflation, unemployment and debt.
It does not enable ingestion, curation, PostgreSQL publication or serving.

## Why keep it

The first consumer is the `medium-research-lab` study `statistics/lagged-policy-correlations`, which
audits lagged correlation matrices of fiscal and macroeconomic indicators for the 27 member states,
1995-2025. The same panel is the base for any later work on automatic stabilisers, fiscal reaction
functions, debt dynamics or dashboards of national indicators, including the Portugal economic
dashboard. Eurostat serves only the current vintage of each table, and the national accounts and the
EU-LFS are revised every year, so a pinned panel is the only way to reproduce a correlation later.

## Proposed sources

| Property | Selected value |
| --- | --- |
| Registry datasets | `eurostat-government-spending-gdp-2026-11-28`, `eurostat-debt-adjustment-incidence-2026-12-01` (HICP file only) and `eurostat-unemployment-gross-debt-2026-12-08` (branch commit `7dc0f38`) |
| General government ratios | `gov_10a_main`, S13, percent of GDP: TE, TR, B9, P51G, D62PAY (also P3, D1PAY, P2, D41PAY, B1G in the same file) |
| Growth | `nama_10_gdp`, B1GQ, chain-linked volumes, percentage change on the previous year |
| Prices | `prc_hicp_aind`, CP00, annual average rate of change and index |
| Labour market | `lfsa_urgan`, unemployment rate, total sex, ages 15-74, all citizenships, 1995 onward |
| Debt | `gov_10dd_edpt1`, S13, GD, percent of GDP, 1995 onward |

Source characteristics the platform must preserve rather than repair:

- Keep the JSON-stat `status` flag with every value. `lfsa_urgan` carries 127 break flags, 27 of them in
  2005 and 27 in 2021 (the IESS regulation). A change across a break year mixes economic change with a
  change of method, so gold views must be able to exclude it.
- `une_rt_a` now starts in 2009 for most member states. Do not substitute it for `lfsa_urgan` in a
  long panel, and do not splice the two.
- Denmark's revenue and balance end in 2023 in the current vintage. Malta's growth starts in 2001.
  Missing stays missing, no imputation.
- Bulgaria's debt ratio moves from 76.8 to 244.5 and back to 96.7 per cent of GDP between 1995 and
  1997 (the banking and currency crisis). Store as published. It dominates any pooled slope on raw
  changes, so gold views should expose it, not trim it.
- Every fiscal ratio has GDP in its denominator. Keep nominal GDP (`CP_MEUR`) next to the ratios so that
  euro amounts and real growth of spending can be derived without a second source.

## Intended contract

Silver tables: `gov_ratio` keyed by `geo`, `year`, `na_item`; `gdp_growth` keyed by `geo`, `year`;
`hicp_annual` keyed by `geo`, `year`, `unit`; `lfs_unemployment` keyed by `geo`, `year`; `gov_debt`
keyed by `geo`, `year`. Each row carries the value and its status flag. Gold views: the ten-indicator
country-year panel used by the study (levels), its changes (first differences of ratios, debt and
unemployment, rates kept as they are), real expenditure growth (change in the log expenditure ratio plus
log real growth), the same panel with year means removed, and a break-year mask for unemployment
changes.

## Handoff requested

1. Merge the registry snapshot, then hand off the three datasets at their commits, ingest the raw files
   without modification and build the silver tables.
2. Register the platform as a consumer of the three datasets.
3. Publish an `article-data-v1` contract for the study so the lab can resolve the inputs offline.
