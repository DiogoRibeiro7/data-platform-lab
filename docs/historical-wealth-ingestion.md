# Historical wealth estimates: ingestion contract

The reviewed [registry snapshot](https://github.com/DiogoRibeiro7/data/tree/ba1050de6b74904e6dcd4b70fc568b71346d64d3/datasets/alfani-schifano-wealth-top10)
contains the original DataverseNL v1.2 files and a deterministic derived CSV.
The registry's normalization tests passed on pull request #405. The registry
commit is pinned to the merge containing the normalized data; its canonical
catalogue already lists the source dataset and matches the dataset directory
inventory. The registry mirror inventories all listed files, including derived
files, and verifies each against its metadata.

| Item | Contract |
| --- | --- |
| Job | [alfani-schifano-wealth-top10.job.json](../configs/research-ingest/alfani-schifano-wealth-top10.job.json) |
| Recipe | [alfani-schifano-wealth-top10.recipe.json](../configs/research-ingest/alfani-schifano-wealth-top10.recipe.json) |
| Registry commit | `ba1050de6b74904e6dcd4b70fc568b71346d64d3` |
| Source | `datasets/alfani-schifano-wealth-top10/derived/wealth_top10_observations.csv` |
| Source SHA-256 | `e9734f9fbf02ab5b6a7985190d15bd7f3f2a16977edd92aed0da62042baeec19` |
| Silver dataset | `historical-economics.wealth_top10` |
| Grain | `ccode, year` |
| Rows | 240 |
| Licence | CC0 1.0, DataverseNL release 1.2 |

The existing generic CSV reader is sufficient. Country and Webmapper codes
are identifiers, stored as text rather than numeric quantities. No conversion
to ISO codes is assumed. The year, original worksheet row and map boundary
years are integers; the percentage is a double. The canonical CSV retains the
original numeric lexemes. All nine fields are nonnullable for the retained
observations. The recipe enforces the declared schema, row count and natural
grain through the existing Silver quality gates.

A missing country-year is absent, not a zero or an imputed estimate.
The map entity start/end years do not define the observation window.
The original source includes historical reconstructions and the cell-level
measurement quality is not harmonized. Country matching to
`historical-economics.gdp_population`, coverage restrictions and any
comparability adjustments belong in the research study, not this Silver table.

Cite Alfani and Schifano (2021), *Wealth inequality in the long run*,
chapter 5 of *How Was Life? Volume II*, and the [pinned deposit](https://doi.org/10.34894/AYMP5W).
Consult the chapter and original sources for coverage and methodology.

This commit declares an ingestion job only. It does not publish to R2 or
MotherDuck. Hosted publication and fresh-process read-back in the private
control plane must succeed before consumers pin the accepted catalogue and
Parquet identities.
