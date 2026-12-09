# EU tax incidence series: platform proposal

Status: **ingestion configured, not yet published**. The recipe
`configs/research-ingest/eu-tax-incidence.recipe.json` curates eleven canonical registry files from three
datasets into seven Silver tables under the `eu-tax-incidence` namespace, read at registry commit `0c5ae37`,
the `main` commit whose regenerated catalogue lists all three datasets. A local offline preview, run with the
same steps as the ingestion workflow, built every table with the expected row count and previewed the archive
catalogue `f75a45cfac56ce3ce17f09deb7a0d525035ad2be50afc85b952430ba73877eb2`. Hosted publication waits for the
job to be dispatched from the control plane after this change is merged.

## Why keep it

The six-part series "Tax Incidence in EU Data" (`medium-research-lab`, study `economics/eu-tax-incidence`)
has provisional results that read registry files directly. Its parts need pinned platform inputs before their
`article-data.json` contracts and runner evidence can be written. The tables are also reusable beyond the
series: the HICP at constant tax rates, by COICOP class and country, is the benchmark for any study of tax
pass-through into consumer prices, and the OECD statutory corporate rate and employer contribution series are
standard treatment variables in public finance.

## Source

| Property | Selected value |
| --- | --- |
| Labour costs | `eurostat-payroll-contribution-shift-2026-12-08`: `lc_lci_r2_q` (labour cost index, quarterly, calendar and seasonally adjusted, 2010-Q1 to 2026-Q2) and `lc_lci_lev` (labour cost levels, 2008 to 2025) |
| Consumer prices | `eurostat-hicp-constant-tax-2026-12-08`: `prc_hicp_midx` (HICP, 2015 = 100, monthly, 2002-01 to 2025-12) and `prc_hicp_cind` (HICP at constant tax rates), each delivered in three files by country group and appended, and `prc_hicp_inw` (item weights, 95 COICOP classes, 2002 to 2025) |
| Tax rates | `oecd-corporate-tax-employer-ssc-2026-12-09`: combined statutory corporate income tax rate (`CIT_C`, 26 EU countries, 2000 to 2026) and employer social security contributions for a single worker at the average wage, in percent of gross earnings (`AV_R_EMPER_SSC`, 22 EU countries that are OECD members, 2000 to 2025) |
| Keys | JSON-stat dimensions of each response in order, then `value` and `status`. SDMX-CSV: every upper-case column, in file order, with the dimension columns and `TIME_PERIOD` as grain |

| Table | Rows | Parquet SHA-256 (local preview) |
| --- | ---: | --- |
| `eu-tax-incidence.lc_lci_r2_q` | 74,676 | `680a34d027c724eb098ccaf76c3d44e49d84904ed6f1314f7521d16e65cb1fb1` |
| `eu-tax-incidence.lc_lci_lev` | 26,876 | `60faaed1f455902c72e9ac6b3ef4f5ecac44a4cdc91a685002d328838b9d3cfa` |
| `eu-tax-incidence.prc_hicp_midx` | 610,151 | `d3f6645244ed1373dc1c6caa00fc1f8c167209460966792260a21b38c7b53240` |
| `eu-tax-incidence.prc_hicp_cind` | 475,727 | `91815fb060e164d09e8205e687f384f98c79aaffcef50c599e88c7aa4b07d636` |
| `eu-tax-incidence.prc_hicp_inw` | 54,902 | `491ec834fc7ec5ce18e46f9eeaa9545551e1bbf8f0658d140157d5b25bba80e8` |
| `eu-tax-incidence.oecd_cit_statutory` | 702 | `30f4334f219aba4a2014580882645d940c6061e1d56a76b00582aa062b66ac16` |
| `eu-tax-incidence.oecd_employer_ssc_aw100` | 572 | `13a8e6c992949a3704e0407bb45f420fecfeed7612025f81f073901dd043c878` |

The preview ran twice from the same inputs with identical curation manifests. The hosted run computes its own
preview and must publish exactly that catalogue, so these local hashes are a check, not the pins: articles pin
what discovery returns after the job is accepted.

Source characteristics the platform must preserve rather than repair:

- Eurostat status flags stay in `status` as published (`p` provisional, `b` break, `d` definition differs, `u` low
  reliability, `|C` confidential). Cells with a status and no value are rows with a null `value`.
- The OECD statutory rate is the top combined rate, including temporary surtaxes as the OECD publishes them
  (France 2016 and 2017, for example), and Cyprus is absent from the series. Hungary's employer rate includes a
  1.5% vocational training contribution. Keep the series as published.
- A new Eurostat or OECD release is a new canonical dataset, never an overwrite of these tables.

## Reused, not curated again

- **Minimum wages.** The payroll snapshot's `earn_mw_cur.json` (1,836 cells, EUR and national currency) comes
  from the same Eurostat release, updated 31 July 2026, as `eu-wages-house-prices.earn_mw_cur`, which also has
  PPS and more half-years. Every one of the 1,836 cells is present there with the same value and status, so the
  series reads that table instead of curating a duplicate.
- **HICP item weights.** `eu-engel-basic-needs.prc_hicp_inw` comes from the same release but holds four COICOP
  aggregates. The series needs all 95 classes, so its weights are curated here as additional coverage.

## Not covered by this recipe

These inputs of the series need reviewed adapters or a decision before they can be curated:

- **AMECO** (`ec-ameco-autumn-2026-2026-11-27`, Part 6): the canonical file is the `ameco0.zip` archive of
  semicolon-separated wide tables. ZIP archives other than gzip-compressed CSV and wide layouts are outside
  the generic adapters.
- **Weekly Oil Bulletin** (`ec-weekly-oil-bulletin-2026-12-08`, Part 3): the price history and duty workbooks
  have several header rows, one column per country and product, and Excel dates, which `xlsx-flat` refuses.
- **DVF transactions** (Part 5): personal data under the DGFiP terms, registered only as an external reference.
  Whether an aggregate without personal data can be curated, and from which pinned source, is a separate
  decision.

## Proposed platform contract after approval

| Layer | Contract |
| --- | --- |
| Silver | The seven tables above, typed as declared in the recipe. Enabled by this change. |
| Consumers | The series' parts read these tables (and `eu-wages-house-prices.earn_mw_cur`) by exact catalogue and Parquet SHA-256 through the offline access adapter, recorded in each part's `article-data.json`. |
| Vintage | Registry commit, dataset IDs and file hashes, from the job and the curation manifest. |
