# Retail margins and returns on capital: platform proposal

Status: **ingestion configured**. The recipe `configs/research-ingest/balanced-economy-margins.recipe.json` curates
two canonical registry datasets into three Silver tables under the `balanced-economy-margins` namespace, read at
registry commit `ea354a5`, the `main` commit whose regenerated catalogue lists both. A local offline run of
`generic-curate` and the archive preview at that commit, with the locked dependencies, built every table with its
expected row count:

| Table | Source | Rows | Parquet SHA-256 |
| --- | --- | ---: | --- |
| `balanced-economy-margins.sbs_ovw_act` | `eurostat-retail-margins-2026-12-25` | 3,108 | `3663f7fe06a110287c26874730e450e5b3bc89ee1fea7f3dcc499268be5a9efd` |
| `balanced-economy-margins.sbs_na_dt_r2` | `eurostat-retail-margins-2026-12-25` | 5,895 | `750afd7908d917d19169224db959d8bf0b4e401304d7209f72bb4139573add33` |
| `balanced-economy-margins.jm_accounts` | `jeronimo-martins-accounts-2021-2025` | 396 | `b08b9ede66da3ceb16cec64c25a8073884de9c82fefaf91940d2630757d75fd8` |

Curation manifest `9f61d49ed6d2db061330000c71cba85cde22819d5ae0f117e07722af54ce768e`, archive catalogue preview
`a3849417fbc27bf1a47c9c3de67732802df043c624046139834b107844b6e941`. A preview is not a publication: hosted
availability is attested only by the control plane's acceptance record.

## Why keep it

The book *A Balanced Economy for Portugal* asks why a thin margin on sales can coexist with a high return on the
capital a business ties up. Its chapter on margins and returns compares the gross operating rate of Portuguese
retail, wholesale and food manufacturing with five other countries and the EU27, and reads the audited segment
accounts of Jeronimo Martins (Pingo Doce and Recheio in Portugal) for margins, net assets and supplier credit.

## Source characteristics to preserve

- `sbs_ovw_act` (2021 onward) and `sbs_na_dt_r2` (2008-2020) break in 2021; keep them as separate tables.
- The EU27 aggregate has gaps in `sbs_ovw_act` (turnover and gross operating rate of `G4711` in 2024, operating
  surplus of `G463` in 2024 and of `C11` in 2023-2024). Status flags without values remain rows, as the jsonstat
  adapter defines.
- The accounts table is long format, one value per row, with the source page and table of each value. Values are
  as printed (EUR million unless stated), signs follow the reports, and 2022-2023 segment values come from the
  2023 report without restatement. Keep every row and every note.

First consumer: medium-research-lab, study `balanced-economy-portugal` (planned part on margins and returns).
