# Production, national income and household consumption: platform proposal

Status: **ingestion configured**. The recipe `configs/research-ingest/balanced-economy.recipe.json` curates the
canonical snapshot `eurostat-balanced-economy-measures-2026-12-24` into five Silver tables under the
`balanced-economy` namespace, read at registry commit `4c78ae5`, the `main` commit whose regenerated catalogue lists
the dataset. A local offline run of `generic-curate` and the archive preview at that commit, with the locked
dependencies, built every table with its expected row count:

| Table | Rows | Parquet SHA-256 |
| --- | ---: | --- |
| `balanced-economy.nama_10_gdp` | 186 | `8f9a3e69b1a66a4070e11b4482bd929a5635914b1a6446bd1fe1744e12c310a4` |
| `balanced-economy.nama_10_pe` | 93 | `b4ff58ac2a9f51a08872ebe4e751307eb631c4d2509c2afc403c61ae628c00ab` |
| `balanced-economy.prc_ppp_ind_1` | 372 | `e9c36753563640908d5f96f445c14f4185bac2165a65e6c9cc4bc5b60d9c916a` |
| `balanced-economy.nasa_10_nf_tr` | 1,691 | `f9002c094c3d54f300ef45adc642f9c49716d881bd402744cac6803f9eaededb` |
| `balanced-economy.ilc_di03` | 308 | `7eef2ec6040b71e11a92e62caab3c166ae53c7d1de20a86060df7af87d340135` |

Curation manifest `d7ad1bd373681390a4c24f650d22558330b48b4549658629dd643d76a849c8dc`, archive catalogue preview
`958e653174af539f71086dd92acc490080542571ec0d8da6177f5e99b662b594`. A preview is not a publication: hosted
availability is attested only by the control plane's acceptance record.

## Why keep it

The book *A Balanced Economy for Portugal* compares Portugal and Ireland with the EU27 on gross domestic product,
national income, actual individual consumption and median household income. No curated table held purchasing power
parities on the COICOP 2018 basis (the first release with 2025) or the sector accounts of households. The tables
will serve later chapters on the labour share and income paid abroad.

The revised resident population of Portugal is not curated again: the study reads
`pt-gdp-population-revision.demo_gind`, already in the archive.

## Source characteristics to preserve

- `nama_10_pe` is the national-accounts population before INE's revision of 22 June 2026. Never join it to
  `demo_gind` as one series.
- In `nasa_10_nf_tr`, balancing items (`B5G`, `B6G`) appear under both `PAID` and `RECV` with the same value.
  Thirty cells carry a status flag without a value, so the table holds 1,691 rows for 1,661 values.
- `ilc_di03` is indexed by survey year: the 2025 survey records incomes of 2024.
- The 2024 and 2025 purchasing power parities are preliminary.

First consumer: medium-research-lab, the companion study of the book (planned).
