# Productivity and the prices of what is sold: platform proposal

Status: **ingestion configured**. The recipe `configs/research-ingest/balanced-economy-prices.recipe.json` curates
two canonical registry datasets into three Silver tables under the `balanced-economy-prices` namespace, read at
registry commit `c65f37f`, the `main` commit whose regenerated catalogue lists both. A local offline run of
`generic-curate` and the archive preview at that commit, with the locked dependencies, built every table with its
expected row count:

| Table | Source | Rows | Parquet SHA-256 |
| --- | --- | ---: | --- |
| `balanced-economy-prices.comext_exports` | `eurostat-comext-wine-footwear-exports-2026-12-24` | 832 | `b12852071d517e075a35c1897b8fccac8467adf3d0f2ebd94dd96383cfd24656` |
| `balanced-economy-prices.nama_10_a64` | `eurostat-services-relative-prices` | 144,899 | `dbf5e0eb5d1196b6dbb86538245d8be40f176707c23b54752423746a07fb941f` |
| `balanced-economy-prices.nama_10_a64_e` | `eurostat-services-relative-prices` | 41,116 | `de70f9aa3ec9dd652c2bbc54609e9ec5cd4edee76a056d1560748474b307f07d` |

Curation manifest `3346bafb7fd434ddd2f369414f195600d473b0780c17af535850a4358a1bd7d2`, archive catalogue preview
`80a56376497281eaba5645a8e57ede5c1d7b6df81a3914e7113ff32dd2f22fac`. A preview is not a publication: hosted
availability is attested only by the control plane's acceptance record.

## Why keep it

The book *A Balanced Economy for Portugal* argues that measured productivity depends on the prices of what is
produced. Its chapter on productivity splits value added per hour by industry into price and volume, and compares
the unit values of Portugal's wine and shoe exports with those of Italy, Spain and France. The industry tables
reuse the registry's existing `eurostat-services-relative-prices` snapshot (no new acquisition); only the trade
data is new.

## Source characteristics to preserve

- Comext net masses break before 2010: unit values for Portugal in 2000-2007 and for Italy and France in 2006-2009
  are implausible. Keep every row; consumers use 2010 onward for unit values.
- Comext reports no supplementary units (litres, pairs) at HS6 or HS4 level.
- `nama_10_a64` holds current prices (`CP_MEUR`) and chain-linked volumes (`CLV20_MEUR`). Chain-linked industry
  volumes are not additive across industries.
- Status flags without values remain rows, as the jsonstat adapter defines.

First consumer: medium-research-lab, study `balanced-economy-portugal` (planned part on productivity and prices).
