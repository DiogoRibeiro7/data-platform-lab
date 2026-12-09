# EU business statistics by size class, self-employment by industry and banking concentration: platform proposal

Status: **published, Gold proposed**. The recipe
`configs/research-ingest/eu-business-size-owners.recipe.json` curates the eight Eurostat responses of the
canonical dataset `eurostat-business-size-self-employment-2026-12-09` and the ECB response of
`ecb-banking-concentration-2026-12-09` into nine Silver tables under the `eu-business-size-owners`
namespace. The [ingestion job](../configs/research-ingest/eu-business-size-owners.job.json) pins registry
`main` at `ce3b7ef13c641df0fcdd5c2447df0e64c6801325`, the merge of DiogoRibeiro7/data#404. The control
plane published the job on 9 December 2026 from its `main` at `81797f2`, and the
concentration-owner-class study reads the tables through its article-data contract. The Gold panel below
is a proposal.

## Why keep it

Structural business statistics by employment size class are the only EU source that says, for every member
state and industry, how much of employment, turnover and the number of enterprises sits in firms of each
size. Beside the Labour Force Survey count of the self-employed by industry, with and without employees,
and the population aged 15 to 64, they support any study of firm size, concentration, small business and
the self-employed in the EU. The ECB's structural financial indicators add banking, which the business
statistics do not cover by size class. Eurostat's API and the ECB portal serve only the current vintage.
The first consumer is `medium-research-lab/studies/economics/concentration-owner-class`.

## Source

| Property | Selected value |
| --- | --- |
| Registry IDs | `eurostat-business-size-self-employment-2026-12-09` (8 JSON-stat 2.0 files and a manifest), `ecb-banking-concentration-2026-12-09` (1 SDMX-CSV file and a manifest), canonical |
| Business statistics 2008-2020 | `sbs_sc_ind_r2`, `sbs_sc_con_r2`, `sbs_sc_dt_r2`, `sbs_sc_1b_se_r2`: V11110, V16110, V12110 by size class, NACE sections and divisions B to N and S95 |
| Business statistics from 2021 | `sbs_sc_ovw`: ENT_NR, EMP_NR, SAL_NR, NETTUR_MEUR by size class |
| Labour Force Survey | `lfsa_esgan2` (SELF, SELF_S, SELF_NS by NACE section), `lfsa_egan2` (employment by section), ages 15 and over, thousands |
| Population | `demo_pjanbroad`, ages 15 to 64, 1 January |
| Banking | ECB `SSI`: CR5 (S10, counterpart areas A1 and U6) and Herfindahl index of total assets (H10, A1), credit institutions |
| Geography | The 27 member states (Greece is `GR` in the ECB file) |
| Keys | the JSON-stat dimensions of each table, in order (time last); `KEY` and `TIME_PERIOD` for the ECB file |
| Provenance | API URL, size, SHA-256 and upstream update stamp per file in the registry metadata and manifests, retrieved 9 December 2026 |

Expected row counts in the recipe were computed from the snapshot files with the `jsonstat` adapter rule
(one row per cell that has a value or a status) and the `sdmx-csv` rule (one row per data line). Column
nullability in the ECB table follows the file: columns with any empty field are nullable.

Source characteristics the platform must preserve rather than repair:

- The 2008-2020 size-class tables and `sbs_sc_ovw` break with each other (European business statistics
  regulation from reference year 2021). Never splice them.
- Inside 2008-2020, most member states moved from the legal unit to the enterprise as statistical unit in
  reference year 2018, and Eurostat flags a break in series (`b`). The move can lift the share of the
  largest size class in one step. Keep the flags.
- Confidential size-class cells (status `C`) are absent values. Never derive them from the other classes.
- Industry and construction publish the size class 0-9. Trade and services publish 0-1 and 2-9 instead.
- The Labour Force Survey breaks in 2021 and carries many low-reliability flags (`u`).
- The ECB CR5 is published for two counterpart areas. They agree where both exist except five observations
  (Cyprus 2016 and 2020, Czechia, Spain and Luxembourg 2020). Keep both, never average them.

## Proposed platform contract after approval

These are implementation requirements, **not available commands or tables**.

| Layer | Proposed contract |
| --- | --- |
| Silver | One typed table per response: dimension codes as text, `time` as integer, `value` as double, `status` as text, and the SDMX-CSV columns as published. Published (see the status above). |
| Gold | A member state × NACE section × year panel (2008-2020 and from 2021 kept apart) with the large-firm share of persons employed and turnover, micro-enterprises, self-employed with and without employees, employment and population, each with its source flags. |
| Vintage | Dataset ID, registry commit, file hashes and retrieval date. A new Eurostat or ECB release is a new canonical dataset, never an overwrite. |

## Handoff

1. Done: the control plane published the job (9 December 2026, run 48395147541). The hosted curation
   manifest `97b93058…c29f` and all nine Parquet SHA-256 values equal the local preview, and the publish
   step requires the published catalogue to equal the preview `e5db6adc…cc03`.
2. Done: the registry records medium-research-lab as a consumer of both datasets (registry PR 410).
   Registering data-platform-lab follows in the registry branch
   `consumers/data-platform-lab-eu-business-size-owners`.
3. Pending review: the study's `article-data.json` pins the published catalogue and Parquet SHA-256
   values (medium-research-lab branch `study/concentration-owner-class-platform-run`).
