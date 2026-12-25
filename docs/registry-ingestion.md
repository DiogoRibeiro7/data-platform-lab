# Registry ingestion to R2

> **Moved (2026-12-08).** This workflow now runs from the private control plane; the copy in this
> repository is disabled, and a push to `main` here no longer publishes. The jobs and recipes below
> are unchanged ([ADR 0008](architecture/adr/0008-credentials-and-hosted-workflows.md)).

The [registry ingestion workflow](../.github/workflows/registry-ingestion.yml) turns pinned registry
snapshots into typed Silver tables in the private R2 research archive, where articles find them with
`research-data search --backend r2` and pin them in `article-data.json`. No manual steps are
required for normal ingestion.

## Add a job

1. Write a [generic Silver recipe](generic-silver-curation.md) under `configs/research-ingest/`. Every
   source is an exact canonical path; JSON-stat, World Bank API and SDMX-CSV responses use the reviewed
   adapters described there.
2. Add `configs/research-ingest/<name>.job.json`:

   ```json
   {
     "schema_version": 1,
     "registry_commit": "<full 40-character commit of DiogoRibeiro7/data>",
     "recipe": "configs/research-ingest/<name>.recipe.json"
   }
   ```

   Pick a registry `main` commit that contains every source file and whose `datasets/catalog.json`
   lists them. The registry regenerates that catalogue on `main` after each merge, in a separate
   commit named "Regenerate registry catalogues and reports", so pin that commit or a later one,
   never a pull request branch commit. The helper refuses a stale catalogue and names the missing
   datasets.
3. Open a pull request. The workflow checks out the registry at that commit, builds the expected
   inventory with the registry's own `scripts/mirror_to_r2.py` (stamped with the commit date, so the
   same commit always gives the same inventory), seeds the raw cache from the checkout, curates offline
   and previews the archive identity. The run summary lists every table with its row count and Parquet
   SHA-256. No secret is available to pull requests.
4. Merge. On `main` the configuration is validated first (`config check --role curated-publish
   --no-legacy`), then the same steps run and `archive-generic --backend r2 --apply` publishes the
   Parquet files and, last, the complete catalogue. The published catalogue must equal the preview.
   A separate process with an empty cache then loads every table by its exact catalogue and Parquet
   SHA-256 and searches the namespace; only after that read-back is the job recorded as accepted
   (`acceptance.json`). Matching objects are reused, so a rerun publishes nothing new.
5. Manual runs can select one job. They publish only when started from `main` with `publish`
   ticked; asking to publish from another branch fails before any work.

The curation evidence (inputs, curation manifest, archive plan, result, read-back and acceptance) is
kept as a workflow artifact for 90 days. It contains no credentials. The registry, the recipe and the
job file remain the durable record. Publishing runs share the `r2-curated-archive-writer` concurrency
group with the central research refresh.

## Credentials

The curated archive is the `research/curated` prefix of the `DPL_CURATED_BUCKET` bucket, the
same archive that holds the GDP resilience catalogue, so consumers search one place.
Publication uses the platform's `curated-publish` role ([configuration](configuration.md)):

| Name | Kind |
| --- | --- |
| `R2_ACCOUNT_ID` | secret (derives the endpoint) |
| `DPL_CURATED_BUCKET` | repository variable, the curated bucket's name |
| `DPL_CURATED_ACCESS_KEY_ID`, `DPL_CURATED_SECRET_ACCESS_KEY` | secrets: Object Read & Write token for that bucket |
| `DPL_CURATED_READ_ACCESS_KEY_ID`, `DPL_CURATED_READ_SECRET_ACCESS_KEY` | optional secrets: Object Read token for the read-back |
| `DPL_CURATED_ENDPOINT` | optional secret, only for a non-default jurisdiction |

The registry's own `R2_BUCKET`, `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY` secrets belong to
[DiogoRibeiro7/data](https://github.com/DiogoRibeiro7/data) and its mirror bucket.
They are not used here: an earlier version of this workflow expected them in this repository, so
publication failed for want of secrets. A missing or malformed setting fails the run with its name,
never its value.

## Jobs

| Job | Registry commit | Tables |
| --- | --- | --- |
| [portugal-gdp-population-revision](../configs/research-ingest/portugal-gdp-population-revision.job.json) | `88f2ad2` | 13 tables in `pt-gdp-population-revision`: eight Eurostat tables, the World Bank WDI panel, OECD employment by place of birth, declared remuneration per job, anchors and rebenchmarking episodes |
| [eu-engel-basic-needs](../configs/research-ingest/eu-engel-basic-needs.job.json) | `80cb913` | 17 tables in `eu-engel-basic-needs`: household budget survey structure and spending by income fifth 1988-2020, HICP indices and weights for food, rent and energy, EU-SILC housing costs, tenure, poverty after housing costs and deprivation items by poverty status ([proposal](eu-engel-basic-needs-proposal.md)) |
| [eu-wages-house-prices](../configs/research-ingest/eu-wages-house-prices.job.json) | `e3593ff` | 3 tables in `eu-wages-house-prices`: net earnings of single workers at 50%, 67% and 100% of the average wage 2000-2025, half-yearly statutory minimum wages, and the annual house price index ([proposal](eu-wages-house-prices-proposal.md)) |
| [tennessee-project-star](../configs/research-ingest/tennessee-project-star.job.json) | `9cfd276` | 1 table, `tennessee-project-star.students`: the Project STAR student-level public-access file (AER), 11,598 children and 48 columns, one row per child |
| [frontier-model-price-anchors](../configs/research-ingest/frontier-model-price-anchors.job.json) | `90c30c6` | 2 tables in `frontier-model-price-anchors`: Artificial Analysis index scores, costs per task and token prices of Google's Gemini models 2025-2026 and GPT-6 Astra (10 rows), and scalar anchors with a source per row (Alphabet capex, DeepSeek-V3 training run, Epoch AI trend rates, coding-agent costs, 27 rows) |
| [pioneers-and-followers](../configs/research-ingest/pioneers-and-followers.job.json) | `08e51ec` | 1 table, `pioneers-and-followers.entrants`: 81 hand-coded entries (21 pioneers, 60 followers) in 21 product categories, 1948-2026, with entry, leadership and exit years, money and complementary-asset codes and sources per row, one row per entry |
| [eu-tax-incidence](../configs/research-ingest/eu-tax-incidence.job.json) | `0c5ae37` | 7 tables in `eu-tax-incidence`: Eurostat labour cost index (quarterly) and levels, HICP and HICP at constant tax rates by COICOP class (monthly, 2002-2025) and their item weights, the OECD combined statutory corporate income tax rate and employer contributions at the average wage ([proposal](eu-tax-incidence-proposal.md)) |
| [eu-fiscal-cycle](../configs/research-ingest/eu-fiscal-cycle.job.json) | `0feb04e` | 5 tables in `eu-fiscal-cycle`: general government ratios (`gov_10a_main`, 11 items, 9,203 cells), real GDP growth (`nama_10_gdp`, 809), HICP annual rate and index (`prc_hicp_aind`, 2,436), LFS unemployment 15-74 (`lfsa_urgan`, 797) and gross debt (`gov_10dd_edpt1`, 832), EU-27 1995-2025 with status flags ([proposal](eu-fiscal-cycle-panel-proposal.md)) |
| [alfani-schifano-wealth-top10](../configs/research-ingest/alfani-schifano-wealth-top10.job.json) | `ba1050d` | 1 table, `historical-economics.wealth_top10`: 240 populated top-decile wealth shares (percent), 39 source country codes, 1820-2010; original Webmapper identifiers, map boundary years and worksheet row retained ([contract](historical-wealth-ingestion.md)) |
| [eu-business-size-owners](../configs/research-ingest/eu-business-size-owners.job.json) | `ce3b7ef` | 9 tables in `eu-business-size-owners`: Eurostat business statistics by employment size class for industry, construction, trade and services (2008-2020, and the 2021-2024 overview kept apart), self-employed and employed by NACE section, population by broad age group, and the ECB five-largest-bank share and Herfindahl index of credit institutions (2008-2025) ([proposal](eu-business-size-owners-proposal.md)) |
| [eu-tax-incidence-dvf](../configs/research-ingest/eu-tax-incidence-dvf.job.json) | `fbc707f` | 1 table, `eu-tax-incidence.dvf_residential_monthly`: the registry's DVF residential aggregate (DGFiP, delivery of 12 October 2026), 10,930 cells by département, month of deed, nature and type, 2023-01 to 2026-06, no price statistic below 11 priced sales ([proposal](eu-tax-incidence-proposal.md#dvf-aggregate-part-5)) |
| [eu-tax-incidence-oil-bulletin-ameco](../configs/research-ingest/eu-tax-incidence-oil-bulletin-ameco.job.json) | `0d0b467` | 6 tables: the Weekly Oil Bulletin price history with and without taxes (`eu-tax-incidence.oil_bulletin_prices_with_tax`, `_wo_tax`, 213,525 rows each), its VAT, excise and other indirect tax rates (162 rows each), and AMECO autumn 2026 (`eu-tax-incidence.ameco`, 1,459,930 rows), through the lakehouse v0.4.0 adapters ([proposal](eu-tax-incidence-proposal.md#oil-bulletin-and-ameco-parts-3-and-6)) |
| [balanced-economy](../configs/research-ingest/balanced-economy.job.json) | `4c78ae5` | 5 tables in `balanced-economy`: GDP and actual individual consumption (`nama_10_gdp`, 186 cells), national-accounts population (`nama_10_pe`, 93), PPPs and volume indices per head on the COICOP 2018 basis (`prc_ppp_ind_1`, 372), sector accounts of the total economy and households (`nasa_10_nf_tr`, 1,691) and EU-SILC mean and median income (`ilc_di03`, 308), Portugal, Ireland and the EU27 1995-2025 ([proposal](balanced-economy-proposal.md)) |
| [balanced-economy-prices](../configs/research-ingest/balanced-economy-prices.job.json) | `c65f37f` | 3 tables in `balanced-economy-prices`: Comext exports of bottled wine (HS 220421) and leather footwear (HS 6403) of Portugal, Italy, Spain and France, value and net mass (`comext_exports`, 832 cells), and value added by industry at current prices and in volume with hours worked (`nama_10_a64`, 144,899, and `nama_10_a64_e`, 41,116), EU27 and member states 1995-2025 ([proposal](balanced-economy-prices-proposal.md)) |
| [balanced-economy-margins](../configs/research-ingest/balanced-economy-margins.job.json) | `ea354a5` | 3 tables in `balanced-economy-margins`: structural business statistics for retail, wholesale, food and beverage manufacturing and the business economy, 2021-2024 (`sbs_ovw_act`, 3,108 cells) and for trade 2008-2020 (`sbs_na_dt_r2`, 5,895), PT, ES, FR, IT, DE, PL and EU27, and Jeronimo Martins' group and segment accounts 2021-2025 transcribed with sources (`jm_accounts`, 396 rows) ([proposal](balanced-economy-margins-proposal.md)) |
