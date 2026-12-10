# EU tax incidence series: platform proposal

Status: **published**. The recipe `configs/research-ingest/eu-tax-incidence.recipe.json` curates eleven
canonical registry files from three datasets into seven Silver tables under the `eu-tax-incidence` namespace, read
at registry commit `0c5ae37`, the `main` commit whose regenerated catalogue lists all three datasets. The hosted run
published the catalogue `f75a45cfac56ce3ce17f09deb7a0d525035ad2be50afc85b952430ba73877eb2`, the same as the local
offline preview, and the series' parts pin it in their `article-data.json`. The DVF aggregate of Part 5 is a
separate job, [`eu-tax-incidence-dvf`](#dvf-aggregate-part-5), in the same namespace.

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

## Oil Bulletin and AMECO (Parts 3 and 6)

The Weekly Oil Bulletin workbooks (`ec-weekly-oil-bulletin-2026-12-08`, Part 3) and the AMECO bulk
download (`ec-ameco-autumn-2026-2026-11-27`, Part 6) needed reviewed adapters, which lakehouse v0.4.0
adds: `ec-oil-bulletin-prices` unpivots the two weekly price sheets (several header rows, one column
per country and product, Excel dates) to `date, geo, series, value`, `ec-oil-bulletin-rates` reads the
duties and taxes sheets as `tax, geo, since, product, value`, and `ameco-zip` reads the semicolon-separated
chapter files of `ameco0.zip` as one row per series and year with a value. The job
`configs/research-ingest/eu-tax-incidence-oil-bulletin-ameco.job.json` reads them at registry commit
`0d0b467`, whose regenerated catalogue lists both datasets, into the `eu-tax-incidence` namespace.

| Table | Rows | Parquet SHA-256 (local preview) |
| --- | ---: | --- |
| `eu-tax-incidence.oil_bulletin_prices_with_tax` | 213,525 | `ca9fc95c39aba20f8e43d542fac75e7d78099acad6ad885a99a49b950c812a64` |
| `eu-tax-incidence.oil_bulletin_prices_wo_tax` | 213,525 | `5e53b2242ee6ecf1daed1e4c2928dee0d884aa2d3780e0d59d84ed632091021d` |
| `eu-tax-incidence.oil_bulletin_vat` | 162 | `d53aab9d1614686e4d37b409c4d682477b9755303765387c305ffa1e90d5bca0` |
| `eu-tax-incidence.oil_bulletin_excise` | 162 | `0ddaa56bf3972e6f3b60bb12563bbad2e12e85960ea07eca3368d805971e5d02` |
| `eu-tax-incidence.oil_bulletin_other_taxes` | 162 | `500854572fa9bc421b2b9bfa8bdac24e803529a0ce33eafc5f2209ac65de4372` |
| `eu-tax-incidence.ameco` | 1,459,930 | `871868f7b647a282d76d9bdccbef984f4a7eab251a2da24ad7a89062b949203e` |

The price tables hold every reporting week (1,095, from 3 January 2005) of every code column of the
sheet (195, the 15 exchange-rate columns included), null where a cell is empty. The rates tables hold the
27 countries and six products of each sheet. The AMECO table keeps 160 series that the archive lists in two
chapters, so its grain includes the sub-chapter. The local preview gave curation manifest
`24c14696e1cc48c6d9fede945bd02c1039dfbc4c113fa8773ed5348ecb1262b5` and archive catalogue
`ffc3d41c7c7055659943927fe22fc23c9b8cfca97edbd02af3c406d3ca65148e`. Read from these tables, Part 3 and
Part 6 reproduce their registry results: Part 6 byte for byte, Part 3 except the provenance keys of its
`estimates.json`. Articles pin what discovery returns after the hosted job is accepted.

## DVF aggregate (Part 5)

The DVF files are personal data under the DGFiP terms and stay outside the registry and the platform. The registry
stores only their aggregate, `dgfip-dvf-residential-monthly-2026-10-12` (data
[#412](https://github.com/DiogoRibeiro7/data/pull/412)): single-dwelling residential sales by département, month
of deed, nature of sale and type of dwelling, January 2023 to June 2026, built by the registry's
`scripts/aggregate_dvf_residential.py` from the four pinned files of the delivery of 12 October 2026. A cell with
fewer than 11 priced sales keeps its counts and has no price or area statistic. The registry's pull request check
rebuilt both stored files from DVF and found them byte-identical.

The job `configs/research-ingest/eu-tax-incidence-dvf.job.json` reads that CSV at registry commit `fbc707f`, the
merge of data #412, whose catalogue already lists the dataset (the regeneration run after the merge changed nothing).
It is a separate job because published jobs are not edited, and it shares the `eu-tax-incidence` namespace, as the
Maddison and Alfani-Schifano jobs share `historical-economics`.

| Table | Rows | Parquet SHA-256 (local preview) |
| --- | ---: | --- |
| `eu-tax-incidence.dvf_residential_monthly` | 10,930 | `f4fd8b7207333abe40c8267b38306d2f361a0946536df34c344800103f35ff59` |

Two local previews gave the same curation manifest
(`5e6ba84ee6ee301f59106e910d65bae154508acd217556b08c93f167f8091fde`) and archive catalogue
(`e247dab1ea02f56c6a609812e1fcdb40dd805a4dbe2b1ae36b8cdab52b96052a`). Every cell of the Parquet file equals the
CSV: département codes keep their leading zeros and `2A` and `2B`, counts are integers, and the 2,149 suppressed
cells are nulls in all eight statistic columns. Articles pin what discovery returns after the hosted job is accepted.

## Proposed platform contract after approval

| Layer | Contract |
| --- | --- |
| Silver | The seven tables above, the DVF aggregate and the Oil Bulletin and AMECO tables, typed as declared in their recipes. |
| Consumers | The series' parts read these tables (and `eu-wages-house-prices.earn_mw_cur`) by exact catalogue and Parquet SHA-256 through the offline access adapter, recorded in each part's `article-data.json`. Part 5 reads `eu-tax-incidence.dvf_residential_monthly`. |
| Vintage | Registry commit, dataset IDs and file hashes, from the job and the curation manifest. |
