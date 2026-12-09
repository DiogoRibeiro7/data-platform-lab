# EU fiscal and cycle panel: canonical source proposal

Status: **published**. The three registry datasets are on the registry's `main`, and the
[ingestion job](../configs/research-ingest/eu-fiscal-cycle.job.json) pins them at the catalogue commit
`0feb04e816f65dcb19d7b861a451e0d0ef6242a9`. The control plane published the job on 9 December 2026
from its `main` at `aec16ab`, and the lagged-policy-correlations study reads the tables through its
article-data contract. This page defines the consumer contract for a country-year panel of general
government ratios next to growth, inflation, unemployment and debt.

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
| Registry datasets | `eurostat-government-spending-gdp-2026-11-28`, `eurostat-debt-adjustment-incidence-2026-12-01` (HICP file only) and `eurostat-unemployment-gross-debt-2026-12-08`, all at registry commit `0feb04e` |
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

## Contract

Five generic Silver tables in the `eu-fiscal-cycle` namespace, one per canonical file, read with the
reviewed `jsonstat` adapter. Each keeps every dimension of its source as a column, then `value` and the
Eurostat `status` flag, one row per cell that has a value or a flag. Nothing is filtered, renamed,
converted or imputed.

| Table | Source file | Natural grain | Rows |
| --- | --- | --- | ---: |
| `eu-fiscal-cycle.gov_10a_main` | `eurostat-government-spending-gdp-2026-11-28/raw/fiscal.json` | freq, unit, sector, na_item, geo, time | 9,203 |
| `eu-fiscal-cycle.nama_10_gdp` | `eurostat-government-spending-gdp-2026-11-28/raw/growth.json` | freq, unit, na_item, geo, time | 809 |
| `eu-fiscal-cycle.prc_hicp_aind` | `eurostat-debt-adjustment-incidence-2026-12-01/raw/prc_hicp_aind.json` | freq, unit, coicop, geo, time | 2,436 |
| `eu-fiscal-cycle.lfsa_urgan` | `eurostat-unemployment-gross-debt-2026-12-08/raw/lfsa_urgan.json` | freq, unit, sex, age, citizen, geo, time | 797 |
| `eu-fiscal-cycle.gov_10dd_edpt1` | `eurostat-unemployment-gross-debt-2026-12-08/raw/gov_10dd_edpt1.json` | freq, unit, sector, na_item, geo, time | 832 |

The source characteristics above stay visible in these tables: the `b` break flags of `lfsa_urgan`,
Denmark's and Malta's gaps and Bulgaria's 1996-1997 debt ratio are stored as published. The HICP file
has 45 geographies and two units (annual average rate and index), so consumers select CP00, the rate and
the member states themselves. The Engel job's `eu-engel-basic-needs.prc_hicp_aind` is a different file
(food, rent and energy indices) and is not reused here.

The gold views proposed earlier (changes, real expenditure growth, year-demeaned panel, break mask) are
statistical transformations for one study. Following the [reuse policy](research-data-reuse.md), they
stay in the research companion and are not warehouse tables.

## Local preview

The PR preview path, run locally on 9 December 2026 (registry worktree at `0feb04e`, inputs from
`scripts/registry_ingest_inputs.py`, offline `generic-curate`, `archive-generic` preview and two local
archive publications), produced curation manifest
`3010d043d932298fdb725924c996a3cd02904c0607519d3c7bc26360efa30368` and archive catalogue
`c6ba6c2c1909290ea1cd6f0413e507ee79932d706ae909bc67d878766e24b6b0`, identical on replay. These are
preview identities from the locked engine, not evidence of hosted publication. Consumers pin the
identities that hosted search returns after publication.

## Handoff

1. Done: the control plane published the job (9 December 2026). The hosted curation manifest and all
   five Parquet SHA-256 values equal the local preview, and the publish step requires the published
   catalogue to equal the preview.
2. Done: the registry records data-platform-lab and medium-research-lab as consumers of the three
   datasets (registry PR 407).
3. Done: the study's `article-data.json` pins the published catalogue and Parquet SHA-256 values
   (medium-research-lab PR 33).
