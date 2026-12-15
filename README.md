# Data Platform Lab

A hands-on data-engineering laboratory implemented in Python and JavaScript. The repository starts from dependency-light implementations of core pipeline patterns and is evolving into a small local data platform behind explicit application contracts.

Milestone 3 adds optional infrastructure adapters without making those vendors part of the workflow architecture.

The reusable parts of this repository are moving into separately versioned packages. The audit, migration inventory and architectural decisions are in [docs/architecture](docs/architecture/README.md); nothing has moved yet, and every existing command keeps working.

## Platform architecture

```mermaid
flowchart LR
    CLI[Unified CLI] --> Workflows[Workflow logic]
    Workflows --> Contract[BlobStore contract]
    Contract --> Local[LocalBlobStore]
    Contract --> S3[S3BlobStore]
    Local --> FS[(Local filesystem)]
    S3 --> API[S3-compatible API]
    API --> Garage[(Garage - local)]
    API -. portable endpoint .-> AWS[(AWS S3 / compatible service)]
```

The important boundary is `workflow logic -> platform contracts -> adapters`. Workflows do not import Garage-specific APIs, boto3, or AWS SDK clients directly.

## Run the core demos

Start each Python or JavaScript example from the repository root.

### E-commerce demo

The [e-commerce demo](docs/end-to-end-demo.md) cleans four related datasets and writes curated CSVs with a shared run manifest.

```bash
# Python
cd python
poetry install
poetry run python -m data_platform_lab.demo

# JavaScript
cd javascript
corepack enable && yarn install
node src/demo.js
```

### Sensor demo

The [sensor demo](docs/sensor-pipeline-demo.md) exercises orchestration, validation, deduplication, hourly aggregation, dead-letter routing, and run metadata.

```bash
# Python
cd python && poetry run python -m data_platform_lab.sensor_demo

# JavaScript
cd javascript && node src/sensor-demo.js
```

### Warehouse CLI

The [warehouse CLI](docs/warehouse-cli.md) loads the sample CSVs and events into a SQLite star schema, applies warehouse transforms, and writes analytical reports to `data/gold/warehouse/`. These commands use an in-memory database by default.

```bash
# Python
cd python
poetry run data-platform-lab warehouse

# JavaScript
cd javascript
node src/cli/main.js warehouse
```

The streaming, warehouse, and benchmark CLIs also accept `--config` with JSON settings from [configs/](configs/). Explicit CLI flags override config values, which override built-in defaults. Paths inside the config are relative to the working directory; the bundled configs use repository-root paths. See [config-driven workflows](docs/config-driven-workflows.md) for supported keys and precedence.

## Local S3-compatible platform

Milestone 3 introduces a common object-storage boundary. The local integration stack uses Garage as a disposable S3-compatible service. The image is pinned in `compose.yaml`, and deterministic development-only credentials are kept under `infra/garage/` so the stack can be reproduced in CI and on a laptop.

```bash
sh infra/garage/bootstrap.sh
```

Run the same storage smoke contract from either runtime:

```bash
# Python
cd python
. ../infra/garage/dev.env
poetry install
poetry run data-platform-lab storage --backend s3

# JavaScript
cd javascript
. ../infra/garage/dev.env
corepack enable && yarn install
node src/cli/main.js storage --backend s3
```

See [S3-compatible object storage](docs/s3-object-storage.md) for architecture and local setup.

The existing PostgreSQL volume can also host a
[persistent curated-dataset service](docs/persistent-postgres-datasets.md).
Use `postgres-service` to preview migrations, `--apply` to initialize the schema and
reader/writer roles, and `--verify` for read-only readiness. ONS publishing retains
its current table contracts and acceptance checks.
Use the [pinned ONS PostgreSQL workflow](docs/ons-pay-postgres-workflow.md) to preview
or explicitly ingest, curate, publish and independently verify both Gold tables.
The [PostgreSQL research reader](docs/ons-pay-postgres-research.md) adds accepted
vintage discovery and read-only queries to the same API, with Python and R examples.
For an isolated Neon development branch, follow the
[ONS-to-Neon operator runbook](docs/neon-ons-pay-runbook.md) before enabling writes.

## Hosted workflows have moved

The workflows that use hosted credentials now run from the private control plane
([ADR 0008](docs/architecture/adr/0008-credentials-and-hosted-workflows.md)). Their copies here
are disabled and marked `MOVED` in their headers: `gcp-integration`, `mongodb-atlas`,
`tidb-verification`, `tidb-publication`, `motherduck`, `registry-ingestion`, `research-refresh`
and `economic-dashboard-handoff`. In particular, a push to `main` here no longer publishes
registry ingestion jobs to R2. The documents in `docs/` still describe what each workflow does;
the copies are removed in the migration's last phase.

## Configuration and credentials

Provider settings live in git-ignored env files (`.env.r2`, `.env.neon`, `.env.local`)
created from the tracked `*.example` templates. The process environment always wins.
Each operation loads only the names it needs. Cloudflare R2 access is split into
`raw-mirror-read`, `curated-read` and `curated-publish` roles, each with its own
bucket-scoped token. To inspect what is configured without printing any value, run
`data-platform-lab config check --role curated-read` or `data-platform-lab config files`.
See [configuration and credentials](docs/configuration.md) for precedence, R2
permission boundaries, GitHub Actions secrets and free-tier quota checks.

[TiDB Cloud Starter](docs/tidb.md) (`.env.tidb`) adds a MySQL-compatible service with
separate administrator, writer and reader identities. It publishes pinned Parquet tables
from the curated archive with reader-verified acceptance. It also covers TiFlash, JSON,
vector and full-text probes, and free-tier quota checks, all under a $0 spending limit.

[MongoDB Atlas](docs/mongodb-atlas.md) (`.env.mongodb`, one cluster on the Free
tier) publishes pinned tables as validated documents. Each publication gets a
content-addressed collection, a `$jsonSchema` contract, reconciliation and a ledger. Hosted
writes run only after the Atlas Administration API confirms that the cluster is the
configured Free (M0) cluster. CI runners get a single, self-expiring access-list entry,
never `0.0.0.0/0`.

[MotherDuck](docs/motherduck.md) (`.env.motherduck`, database `data_platform_lab` on the
Lite plan) adds hosted DuckDB behind one typed analytical engine. Local DuckDB stays the
default; remote and hybrid execution must be asked for, and a failed local query is never
sent to MotherDuck. Pinned Parquet tables are published with full reconciliation and a
ledger. Hosted writes run only after `md_user_info()` confirms the configured organisation
and the Lite plan. The token never appears in a URI, SQL statement, log or artifact.

[Google Cloud](docs/google-cloud.md) (`.env.gcp`, one project
with no billing account) adds BigQuery in Sandbox mode and Firestore in Native mode.
Credentials come from Application Default Credentials locally and from Workload Identity
Federation in GitHub Actions; no service-account keys or Google secrets exist. Every
BigQuery statement is dry-run, refused locally if the Sandbox cannot run it, and capped
by `maximum_bytes_billed`. Firestore implements the shared `DocumentSink` with a
platform-enforced contract. Every hosted command reads the project's real billing state
and stops if billing is found enabled. Cloud Storage, BigLake and Pub/Sub are registered
but inactive, because they need billing.

## What is implemented

Nine exercises are implemented in both Python and JavaScript:

| # | Exercise | Key concepts |
| --- | --- | --- |
| 01 | [CSV ingestion](docs/01-csv-ingestion-pipeline.md) | Header standardisation, deduplication, bronze writes |
| 02 | [API ingestion](docs/02-api-ingestion-pipeline.md) | Pagination, retries, raw and processed outputs |
| 03 | [Validation framework](docs/03-validation-framework.md) | Composable rules, severity, pass/fail gating |
| 04 | [Incremental ETL](docs/04-incremental-etl-pipeline.md) | Checkpoints, idempotent reruns, new-record processing |
| 05 | [Snapshot diff / CDC](docs/05-snapshot-diff.md) | Inserts, updates, and deletes between snapshots |
| 06 | [Orchestration runner](docs/06-orchestration-runner.md) | Sequential execution, retry logic, shared context |
| 07 | [Observability](docs/07-observability.md) | Timing, counters, run metadata, structured reports |
| 08 | [Streaming processor](docs/streaming-exercise.md) | Event-time watermarks, lateness, dead-letter routing |
| 09 | [Benchmark runner](docs/benchmark-exercise.md) | Sequential, concurrent, and asynchronous ingestion |

Supporting platform capabilities include SQLite warehouse ELT, config precedence, shared manifests, a unified CLI, local and S3-compatible object-store adapters, and live S3 integration checks.

## Repository layout

Selected directories for running and extending the exercises:

```text
data-platform-lab/
├── configs/                         # JSON workflow settings and ONS alert policies
├── data/sample/                     # Shared input fixtures
├── python/
│   ├── src/data_platform_lab/
│   │   ├── streaming/               # Event processing and streaming CLI
│   │   ├── warehouse/               # SQLite loading, transforms, and CLI
│   │   ├── benchmark/               # Ingestion strategies and benchmark CLI
│   │   └── cli/                     # Unified command dispatcher
│   └── tests/                       # Python tests
├── javascript/
│   ├── src/
│   │   ├── streaming/               # JavaScript streaming implementation
│   │   ├── warehouse/               # JavaScript warehouse implementation
│   │   ├── benchmark/               # JavaScript benchmark implementation
│   │   └── cli/                     # Unified command dispatcher
│   └── tests/                       # Node.js tests
├── sql/                             # Staging, warehouse, and analytics SQL
└── docs/                            # Exercise guides and platform contracts
```

## Canonical registry ingestion

The Python platform can now consume the v1 SHA-pinned handoff emitted by
[`DiogoRibeiro7/data`](https://github.com/DiogoRibeiro7/data) without committing
source payloads or selecting a database provider. With an exact Git checkout
of the registry and its JSON handoff manifest:

```bash
cd python
data-platform-lab registry-ingest \
  --manifest ../data/manifests/canonical-handoff.json \
  --registry-root /path/to/pinned/data-checkout \
  --backend local \
  --root ../data/object-store \
  --receipt-dir ../data/manifests
```

The command verifies the checkout commit, source SHA-256, and destination
contents, then writes a lineage receipt. Repeating it reuses identical objects;
corrupt objects stop the run. The same workflow can target the existing S3
adapter via `--backend s3` when a supplier is chosen. See
[canonical ingestion guide](docs/registry-handoff-ingestion.md) for a complete
handoff generation example, limitations, and tests.

For explicit extraction without a local registry checkout, use `registry-ingest
--fetch` with a trusted handoff and independently selected repository, commit and
dataset ID. `--dry-run` validates that selection without network access or writes.
The [ONS extraction and loading guide](docs/registry-handoff-ingestion.md#extract-and-load-pinned-ons-data)
covers verified raw loading, optional transformation and later database publication.
Both HTTPS ingestion and ONS refresh support
[opt-in bounded retries](docs/registry-handoff-ingestion.md#retry-temporary-extraction-failures)
for temporary source failures, with byte budgets preserved across attempts.
Add [`--reuse-verified`](docs/registry-handoff-ingestion.md#reuse-verified-raw-objects)
to verify existing raw objects and download only missing ones. Saved ONS jobs retain
the option; source dates stay unchanged and damaged objects fail without repair.

The [INE new-lease rents proposal](docs/ine-rents-registry-proposal.md) identifies
a genuine 2025 snapshot and the intended municipal dataset contract. INE ingestion
and publication remain blocked on canonical registry approval and a trusted handoff.

The [OECD health systems panel proposal](docs/oecd-health-systems-panel-proposal.md) defines the
intended contract for a country-year panel of mortality, health expenditure and covariates;
it is blocked on resolving redistribution rights, a stored canonical snapshot and a trusted handoff.

The [postwar settlement panel proposal](docs/postwar-settlement-panel-proposal.md) defines the
intended contract for a 1960-onwards country-year panel of top incomes, wage share, unemployment,
union density and life expectancy for the United States, the United Kingdom and eleven European
countries, with American survey shares; it is blocked on the same three conditions.

The [SKAB pump testbed proposal](docs/skab-pump-testbed-proposal.md) defines the intended contract
for second-by-second sensor readings of a real pump loop with labelled anomalies and three operating
points; it is blocked on confirming GPL-3.0 redistribution, a stored canonical snapshot and a trusted handoff.

The [Europe pay and productivity panel proposal](docs/europe-pay-productivity-panel-proposal.md)
defines the intended contract for a 1960-onwards country-year panel of real pay, productivity,
the wage share, the price wedge, unemployment and union density for twelve EU countries; it is
blocked on the same three conditions.

The [European football club control proposal](docs/european-football-club-control-proposal.md)
defines the intended contract for a club-season panel of who controls the first-division clubs of
the big five leagues and Liga Portugal; its first snapshot (2026/27) is already a canonical
registry dataset, so it is blocked only on a trusted handoff and a second season.

The [U.S. House votes, seats and map drawers proposal](docs/us-house-votes-seats-proposal.md)
defines the intended contract for a district table (1972-2024) and a state-election panel (1972-2026)
of House votes, seats and who controlled each map; the 2026 statewide count and the map-drawer codes
are already canonical registry datasets and the three upstream election files are pinned external
references, so it is blocked only on a trusted handoff and the 2026 district file.

The [house and techno origins and earnings proposal](docs/house-techno-origins-proposal.md)
defines the intended contract for six hand-compiled tables: Detroit and Chicago population, the Roland
TR-808, TB-303 and TR-909, Forbes' highest-paid DJs 2012-2019, the DJ Mag Top 100 number one 1997-2026
and a reference list of founding-generation house and techno figures; its first snapshot is already a
canonical registry dataset, so it is blocked only on a trusted handoff and a second poll year.

The [Europe quality-of-life country panel proposal](docs/europe-quality-of-life-proposal.md)
defines the intended contract for a country-year panel of income, prices, health, safety, climate,
air quality, well-being, migration and tourism for the EU 27, Norway, Switzerland and Iceland; its
first vintage (thirteen Eurostat responses retrieved on 1 December 2026) is already a canonical
registry dataset, so it is blocked only on a trusted handoff and a second vintage.

The [sports franchise relocation proposal](docs/sports-franchise-relocation-proposal.md)
defines the intended contract for a panel of top-tier franchise relocations and the structural
guardrails against them in the North American major leagues and European football; its first
snapshot (1950-2025) is already a canonical registry dataset, so it is blocked only on a trusted
handoff and a second vintage.

The [structural-break forecasting benchmark proposal](docs/structural-break-benchmark-proposal.md)
defines the intended contract for 1,300 simulated AR(1) series with a known break and their ground
truth, scored against an oracle forecast; the benchmark is a canonical registry dataset on an
unmerged branch, so it is blocked on that merge and a trusted handoff.

The [EU government finance panel proposal](docs/eu-government-finance-panel-proposal.md)
defines the intended contract for a 1995-onwards country-year panel of EU27 general government
revenue, expenditure, investment, depreciation, interest, capital transfers and subsector balances,
with the subsector accounts in euros (contributions, benefits, transfers between subsectors) that
split a headline balance between the State and the social security funds; all three inputs are
canonical registry datasets, so it is blocked only on a trusted handoff.

The [Portuguese public contracts panel proposal](docs/portugal-public-contracts-panel-proposal.md)
defines the intended contract for a contract-level table of 2.3 million Portal BASE contracts signed
since 2012, with suppliers as codes and the legal basis classified; the pseudonymised extract is a
canonical registry dataset on an unmerged branch, so it is blocked on that merge and a trusted handoff.

The [household wealth, saving and debt panel proposal](docs/household-wealth-debt-panel-proposal.md)
defines the intended contract for a quarterly panel of euro area household wealth by wealth group (ECB
Distributional Wealth Accounts) and annual panels of saving by income quintile and debt and net lending by
sector for the euro area and the United States; the inputs are canonical registry datasets on `main`, so it
is blocked only on a trusted handoff.

The [debt adjustment incidence panel proposal](docs/debt-adjustment-incidence-panel-proposal.md)
defines the intended contract for a country-year panel of who bore the adjustment after a debt limit (EU-SILC
income by decile, poverty against the 2008 line, deprivation, EU-LFS unemployment by age, education and
duration, emigration) next to the AMECO series that describe the adjustment and the debt arithmetic. Both
inputs are canonical registry datasets on `main`, so it is blocked only on a trusted handoff.

The [EU funds absorption panel proposal](docs/eu-funds-absorption-panel-proposal.md) defines the intended
contract for a member-state panel of how fast EU funds are selected, spent and paid (cohesion policy 2007-2013,
2014-2020 and 2021-2027, and the Recovery and Resilience Facility in government accounts), next to
administrative capacity (Worldwide Governance Indicators) and fiscal space (AMECO). All four inputs are
canonical registry datasets on `main`, so it is blocked only on a trusted handoff.

The [spending-line multipliers panel proposal](docs/spending-line-multipliers-panel-proposal.md) defines the
intended contract for a quarterly EU27 panel of general government expenditure by ESA transaction (wages, cash
benefits, transfers in kind, intermediate consumption, subsidies, investment) next to GDP and private
consumption, an annual split of cash benefits by social protection function, and the Commission's archived
autumn forecasts of each line. The new input is a canonical registry dataset on an unmerged branch, so it is
blocked on that merge and a trusted handoff.

The [LLM political reference proposal](docs/llm-political-reference-proposal.md)
defines a reusable contract for published model questionnaire summaries, European party-wave
positions and matched cross-national opinion similarities. Ten research input file identities
are recorded as external references. Platform ingestion remains blocked on source-specific
rights approval, canonical promotion and a trusted handoff; no database or storage writes are enabled.

The [techno heritage in Detroit and Berlin proposal](docs/detroit-berlin-techno-heritage-proposal.md)
defines the intended contract for five hand-compiled tables: Berlin tourism, the Clubcommission
study figures, Love Parade attendance, Movement festival figures and a dated list of public acts that
recognised or funded techno in Germany, Berlin and Detroit. The canonical snapshot is registered;
platform ingestion is not enabled.
The [SEC EDGAR buyback events proposal](docs/sec-edgar-buyback-events-proposal.md) describes an
event table of buyback announcements and insider sales for S&P 500 firms. The inputs are public
filings, and the open points are historical index membership and one pinned run.

The [Ibiza tourism, hotel concentration and club ticketing proposal](docs/ibiza-tourism-clubs-history-proposal.md)
defines the intended contract for ten hand-compiled tables: Ibiza's population 1900-2025, tourist
lodgings and the concentration of hotel beds in Ibiza and Formentera 1960-2000, airport passengers
2000-2025 and by month in 2025, IMS club ticketing 2019-2025 and a dated timeline of venues and owners.
The canonical snapshot is registered. Platform ingestion is not enabled.

The [Portuguese electronic music and age structure proposal](docs/portugal-electronic-music-1990s-proposal.md)
defines the intended contract for two datasets used together: Eurostat's live births and population by
five-year age group for Portugal, 1960-2025, with the 2022 break in series, and three hand-compiled tables
on Portuguese electronic dance music (a dated timeline 1982-2026, reported figures with their basis and
Kaos Records catalogue milestones). The canonical snapshots are registered. Platform ingestion is not enabled.

The [US and German GDP, household balance sheets and share prices proposal](docs/us-germany-gdp-gap-proposal.md)
defines the intended contract for an annual United States and Germany panel joining AMECO national accounts,
the OECD household financial dashboard and OECD and Shiller share prices, with the West German link, the
Deutsche Mark conversion and the forecast years kept explicit. One of the three canonical snapshots is on a
registry branch. Platform ingestion is not enabled.

The [New York dance clubs and NYPD murders proposal](docs/new-york-dance-clubs-proposal.md)
defines the intended contract for two datasets used together with the registered BLS rent snapshot:
hand-compiled tables of New York dance venues and parties with coded closing causes, dated licensing,
policing and zoning events and reported figures, and the NYPD historical murder table, 1939-2017,
transcribed from a 2018 press release. The canonical snapshots are registered. Platform ingestion is not enabled.

The [San Francisco AIDS deaths, Ellis Act evictions and dance floors proposal](docs/san-francisco-dance-floor-proposal.md)
defines the intended contract for three datasets used together with the registered BLS rent snapshot:
the SFDPH table of AIDS diagnoses, deaths and persons living with AIDS, 1980-2025, Ellis Act eviction notices
by Rent Board year, 1997-98 to 2025-26, and hand-compiled tables of venues, dated events, the population of
Burning Man and reported figures. The canonical snapshots are registered. Platform ingestion is not enabled.

The [Portugal population bases, declared wages and GDP history proposal](docs/portugal-gdp-population-revision-proposal.md)
defines the intended contract for an annual Portugal panel that keeps the national-accounts and the revised
demographic populations side by side across INE's June 2026 revision, with Eurostat national accounts, LFS
employment rates for Portugal, Spain, Ireland and the EU27, OECD employment by place of birth, INE's declared
remuneration per job, and the World Bank GDP history since 1960, vintages kept apart. Its 13 Silver tables are
published to R2 by the [registry ingestion workflow](docs/registry-ingestion.md), which turns any reviewed
recipe over a pinned registry commit into searchable archive tables on merge.

The [UCI feature-selection benchmarks proposal](docs/uci-feature-selection-benchmarks-proposal.md)
defines the intended contract for SECOM, Sonar, Spambase and Ionosphere as typed tables kept as published,
with SECOM's missing values, constant columns and timestamps and PMLB's class coding preserved, for reuse in
studies of feature selection and model selection. The four sources are registered as pinned external
references. Canonical snapshots and platform ingestion are not enabled.

The [SNAP arXiv citation networks proposal](docs/snap-arxiv-citation-networks-proposal.md) defines the
intended contract for the HEP-PH and HEP-TH citation networks as paper and citation tables with each paper's
month taken from its arXiv identifier, and a monthly panel for studies of network growth. It records that the
HEP-TH dates file in circulation is the HEP-PH file. The two sources are registered as pinned external
references. Canonical snapshots and platform ingestion are not enabled.

The [clustered binary benchmarks proposal](docs/rdatasets-glmm-benchmarks-proposal.md) defines the intended
contract for the toenail trial, the Bangladesh contraception survey and the CBPP herds as typed tables kept as
published, with a cluster summary by response pattern, for studies of estimation in mixed models. The three
sources are registered as pinned external references. Canonical snapshots and platform ingestion are not
enabled.

The [GDP resilience research ingestion batch](docs/gdp-resilience-ingestion.md)
uses four SHA-pinned World Bank and Eurostat snapshots (53 canonical objects)
with the existing local/S3 adapters, a no-write preview and verified replay.
The [GDP resilience Silver model](docs/gdp-resilience-silver.md) produces six
receipt-bound Parquet observation tables with original units, classifications
and missingness. The [Gold analytical model](docs/gdp-resilience-gold.md)
produces four immutable country and industry panels with growth, wealth,
productivity and concentration metrics. The [GDP PostgreSQL publisher](docs/gdp-resilience-postgres.md)
provides explicit atomic four-table publication and exact read-back on a
selected local or Neon development target. The [GDP research reader](docs/gdp-resilience-reader.md)
exposes one explicitly selected accepted vintage over a loopback-only read-only
API, with standalone Python and R clients. The [shared research catalogue](docs/research-data-reuse.md)
archives verified Silver/Gold Parquet and resolves exact article contracts
from a shared private R2 or local archive into a reusable offline cache. The [deployment runbook](docs/gdp-resilience-deployment.md)
composes the verified stages into explicit preparation, initialization,
publication and read-only verification commands for private R2 and Neon development.

The [S&P 500 buybacks and CEO pay proposal](docs/sp500-buybacks-ceo-pay-proposal.md) defines the
intended contract for three small annual series transcribed from web pages. It is blocked on
reuse terms, a downloadable upstream file and a trusted handoff.

The [NoSQL course teaching datasets proposal](docs/nosql-teaching-datasets-proposal.md) records
fifteen datasets (about 370 MB: NYSE prices, Enron, FoodMart, Crunchbase and others) that left
`nosql-databases-labs` because no lab used them. The bytes stay pinned at a commit of that
repository, the [source inventory](configs/nosql-teaching-datasets-sources.json) holds every
file's URL, size and SHA-256, and each folder is an external record in the data registry with a
private copy in its R2 bucket. Canonical datasets wait for their licences.

## DuckDB/Parquet analytical layer

The first curated consumer uses the approved ONS gross median weekly pay
dataset. It conserves suppressed/unavailable values, validates source grain and
confidence intervals, and materializes a typed Silver table plus two Gold
tables (unweighted geography-year distributions and nominal local-authority
year-on-year changes). Every Parquet output is tied to the input's source hash,
Git commit, and a versioned SQL model.

```bash
cd python
poetry install --extras analytics
poetry run data-platform-lab ons-pay-curate \
  --receipt ../data/manifests/registry_handoff_ingestion_<run-id>.json \
  --object-root ../data/object-store \
  --output-root ../data
```

See [the ONS pay analytical walkthrough](docs/ons-pay-analytics.md) for the
lineage, SQL models, quality gates, actual ONS data coverage, and limitations.
The core platform does not require DuckDB unless the optional analytics extra
or this command is used.

## Read-only analytical serving API

An optional local FastAPI service exposes those curated Gold Parquet tables
through a stable, supplier-neutral contract. Clients select a **full registry
commit and source SHA-256**; the service verifies the published curation receipt
and output hashes before reading. A safe replay does not create a new vintage.

```bash
cd python
poetry install --extras serving
poetry run data-platform-lab ons-pay-serve --data-root ../data
# GET http://127.0.0.1:8000/v1/ons-pay/vintages
```

See [the serving API contract](docs/ons-pay-serving.md) for endpoints,
filters, pagination, integrity and safety boundaries, and offline tests.
It requires no hosted database and binds to loopback by default (no auth).

## Relational and document publishing

The [release-readiness checklist](docs/ons-pay-publishing-readiness.md) records
the supported execution paths, verification evidence and operational limits.
[Unreleased publishing notes](docs/ons-pay-publishing-release-notes.md) describe
the operator commands and recovery behavior.

Run the complete synthetic source-to-database walkthrough with local Docker:

```bash
python scripts/ons_pay_publishing_demo.py --exercise-recovery
```

It verifies real Git-pinned source bytes, curates Silver/Gold, publishes both
Gold tables to disposable PostgreSQL and MongoDB, checks idempotency, rejects
controlled drift and explicitly recovers. JSON reports, plans and durable
evidence remain in a fresh output directory after the services are removed.
See the [complete walkthrough and architecture](docs/ons-pay-publishing-demo.md)
for prerequisites, stage outcomes, artifact inspection and consistency limits.

Before choosing hosted SQL and NoSQL suppliers, the read-only
`ons-pay-publish-plan` command projects a verified, exact ONS pay Gold vintage
into either flat relational rows or nested documents. Both shapes have
identical deterministic record IDs, full lineage pins, preserved nulls and a
canonical batch fingerprint. It does not write to either type of database.

```bash
cd python
poetry run data-platform-lab ons-pay-publish-plan \
  --data-root ../data \
  --registry-commit COMMIT_SHA40 --source-sha256 SOURCE_SHA256 \
  --table local_authority_yoy --shape document
```

The [portable publishing guide](docs/ons-pay-portable-publishing.md)
documents the target shapes, natural keys, data contracts, trust boundaries
and offline verification. Explicit Python adapters now support transactional,
parameterized PostgreSQL upserts and idempotent MongoDB-style document
replacements using injected connections. There are **no automatic writes**,
hosted credentials or scheduled publication steps; the choice of hosting
supplier remains open. Read-only `reconcile_postgres` and `reconcile_mongodb`
functions compare a complete pinned sink vintage to the independently verified
plan, reporting missing, unexpected and altered records without exposing values.
An opt-in `accept_publication` gate now requires the write receipt and complete
read-back report to agree with that plan, including an independently recomputed
sink hash. `publish_and_accept_postgres` and `publish_and_accept_mongodb`
combine the explicit steps with injected handles. Acceptance does not advance
a release pointer or roll back writes that already committed.

The operator command `ons-pay-publish` combines these contracts. It requires
all source pins, a model version, table and sink. With no operation flag it
prints a summary preview without connecting to a sink or writing files:

```bash
poetry run data-platform-lab ons-pay-publish \
  --data-root ../data --model-version 1 \
  --registry-commit COMMIT_SHA40 --source-sha256 SOURCE_SHA256 \
  --table local_authority_yoy --sink postgresql
```

Set `ONS_PAY_POSTGRES_DSN`, or use Neon-provided `DATABASE_URL_UNPOOLED` / `DATABASE_URL`.
When the Neon CLI has written a root `.env.local`, pass `--env-file ../.env.local`
from `python/` to read its PostgreSQL URL without exposing it in command arguments.
See [Neon configuration](docs/neon-integration.md) for branch isolation, secret
handling and Claude Code setup. Add `--apply` to publish and require acceptance,
or `--verify` to reconcile an existing vintage without writes. For `--sink mongodb`,
install the optional driver with `poetry install --extras "serving mongodb"`
and set `ONS_PAY_MONGODB_URI` and `ONS_PAY_MONGODB_DATABASE`.
Verification reports `verified`, never `accepted`.
Every operation emits JSON summaries without credentials or record values.
Exit codes are `0` success, `2` validation/configuration failure, `3`
reconciliation/acceptance rejection and `4` database failure. See the
[operator walkthrough](docs/ons-pay-portable-publishing.md#operator-publishing-cli)
for both sinks, error semantics and recovery.

To retain a publication outcome, add `--apply --record-evidence`. The command
records an immutable, content-addressed manifest with a UUID attempt ID;
`--attempt-id UUID` lets an operator retry the same recorded attempt without
repeating database writes. Use a new UUID for a new publication or recovery.
Inspect records with `data-platform-lab ons-pay-publication-history --data-root ../data`.
Durable writes require a local POSIX filesystem; inspection is read-only.
See [durable publication evidence](docs/ons-pay-portable-publishing.md#durable-publication-evidence)
for outcome semantics, persistence failures, concurrency and trust limits.

For scheduled outcome and freshness checks, use `ons-pay-publication-status`
with the exact source pins, sink, table, target label and optional `--max-age-hours`.
It inspects saved evidence without source files or database access and returns a
nonzero exit for missing, failed, rejected, stale or uncertain outcomes. See
[publication status and freshness](docs/ons-pay-portable-publishing.md#publication-status-and-freshness).
Add `--format prometheus` for gauges or `--format prometheus --textfile PATH.prom`
for an atomic export to a local collector. Monitor the check timestamp as well as
publication health; see [publication metrics](docs/ons-pay-portable-publishing.md#publication-status-metrics).

Real PyMongo integration is available through the optional `mongodb` Compose
profile, using MongoDB 9.0.4 with disposable storage and a loopback-only port.
The [local test commands](docs/ons-pay-portable-publishing.md#disposable-local-mongodb-integration)
exercise both Gold tables, idempotency, vintage isolation, drift, partial-write
recovery and durable outcomes. The same suite runs in CI without hosted
credentials. MongoDB batches remain non-atomic; recovery is explicit and
CLI-owned clients disable automatic driver retries.

## Pinned refresh and historical backfill

The ONS pay pipeline now has a single machine-invokable refresh command. It
checks upstream retrieval age against an optional SLA, verifies a canonical
handoff against its exact Git checkout or explicit HTTPS commit, loads the immutable raw object,
curates the Silver/Gold Parquet tables, and writes a success/failure audit.
Repeat `--source` or `--fetch-source` pairs to backfill historical snapshots; reruns check and
reuse previously published outputs without changing the serving API's pins.

```bash
cd python
poetry install --extras serving
poetry run data-platform-lab ons-pay-refresh \
  --source ../data/manifests/ons-handoff.json /path/to/pinned/data-checkout \
  --object-root ../data/object-store --output-root ../data
```

See [the refresh and backfill guide](docs/ons-pay-refresh.md) for the read-only
dry run, freshness SLA, batch recovery, audit schema, and limits. Source
discovery and scheduling remain explicit rather than silently switching to
a floating dataset version.

To extract, load and transform without a registry checkout, replace `--source`
with `--fetch-source ../data/manifests/ons-handoff.json "$ONS_REGISTRY_COMMIT"`,
using an independently selected full commit. See the
[HTTPS refresh example](docs/ons-pay-refresh.md#extract-load-and-transform-over-https).

For repeated runs, save source pins, output paths and policies in a
[JSON refresh job](docs/ons-pay-refresh-jobs.md), then run
`data-platform-lab ons-pay-refresh --job /path/to/ons-refresh.json`.
Generate a job from direct source arguments with `--save-job /path/to/new-job.json`;
add `--dry-run` to preview its pinned configuration without writes.
Refreshes sharing a local destination are rejected with exit code `3` before
source loading. See [local run guards](docs/ons-pay-refresh.md#overlapping-runs)
for scheduling, automatic release and coordination limits.
Jobs support mixed checkout/HTTPS batches and verify each saved handoff digest.
For raw-only loading, add `--load-only` to direct arguments or `"load_only": true`
to a saved job. [Load audits](docs/ons-pay-refresh.md#load-raw-data-without-transformation)
retain verified lineage without creating Parquet or resetting curated refresh health.
Check retained raw data with [`ons-pay-load-verify`](docs/ons-pay-load-verification.md).
It verifies load evidence, local or S3 checksums and optional source age without
source downloads, analytics dependencies or writes. S3 checks use bounded streaming reads.
Use [`ons-pay-transform`](docs/ons-pay-offline-transform.md) with a successful load
audit to transform the whole batch later, without downloading its sources again.
It supports metadata previews, checks stored bytes and records partial failures for retry.
Assess the result with `ons-pay-monitor --workflow transform --max-transform-age-hours 24`
and the exact source pins. [Transformation health](docs/ons-pay-monitoring.md#monitor-offline-transformations)
checks its own run history while retaining source-age and data-quality checks.

Use [`--backend s3`](docs/ons-pay-s3-storage.md) to keep raw objects in an
S3-compatible bucket for refresh, load-only jobs and deferred transformation.
Saved jobs retain the location; Parquet and audit evidence stay local.
For hosted raw storage, see the [private Cloudflare R2 setup](docs/cloudflare-r2.md).

Check either saved job with
`data-platform-lab ons-pay-job-status --job /path/to/job.json --max-success-age-hours 24`.
The [read-only job status command](docs/ons-pay-job-status.md) reports its latest
completed run, last success and failure progress, with exit codes for failed,
stale or missing runs.

## Operational health and freshness alerts

The read-only `ons-pay-monitor` command validates one explicitly pinned
vintage's Silver/Gold table contracts and refresh audit history. It reports
source retrieval age, time since the last successful refresh, missing-pay
share, and the latest overall batch outcome. JSON and Prometheus-style
metrics are available, with exit code `1` when a threshold or integrity check
fails. A [cron template](docs/examples/ons-pay-ops.crontab.example) illustrates
local scheduling but is not activated automatically.

```bash
cd python
poetry run data-platform-lab ons-pay-monitor \
  --data-root ../data --registry-commit COMMIT_SHA40 \
  --source-sha256 SOURCE_SHA256 --max-source-age-days 365 \
  --max-refresh-age-hours 30 --max-missing-pay-percent 5
```

See [the operational monitoring guide](docs/ons-pay-monitoring.md) for check
semantics, machine-readable metrics, exit codes and scheduling boundaries.

For a deployed metrics stack, an **explicit `--format prometheus --textfile
/path/ons-pay.prom`** option publishes an atomic scrape file, including a
last-evaluation timestamp for stale-run detection. The repository also provides
sample [Prometheus alert rules and a Grafana dashboard](docs/ons-pay-alerting.md)
for manual import. These templates do not start services, send notifications,
schedule runs, or select a database provider.

## Reproducible candidate release comparison

The read-only `ons-pay-compare` command evaluates the differences between two
explicitly pinned ONS pay vintages before an operator considers publication.
It verifies both Silver/Gold contracts, then uses a null-safe full outer join
on area code and reference date to distinguish added, removed, revised and
unchanged observations. Optional thresholds gate unexpected row churn,
new missing pay, and increases in the missing-pay percentage. It never
silently chooses `latest` or activates a deployment.

```bash
cd python
poetry run data-platform-lab ons-pay-compare \
  --data-root ../data \
  --baseline-registry-commit BASELINE_COMMIT_SHA40 \
  --baseline-source-sha256 BASELINE_SOURCE_SHA256 \
  --candidate-registry-commit CANDIDATE_COMMIT_SHA40 \
  --candidate-source-sha256 CANDIDATE_SOURCE_SHA256 \
  --max-removed-rows 0 --max-newly-missing-pay-rows 0
```

See the [release comparison contract](docs/ons-pay-release-comparison.md) for
policy semantics, null handling, examples, reproducibility and CLI exit codes.

## Manual release activation and rollback

The `ons-pay-release` CLI makes the final release decision explicit. An
operator previews a curated candidate, then deliberately adds `--apply` to
advance a single active-vintage pointer. The first activation requires
`--bootstrap`; later promotions require **all six** release-comparison
thresholds to pass. Each change creates a SHA-linked immutable decision record
with a reason and generation number, and rollback can restore a previously
active, still-verified vintage. A stale generation or failed quality gate
cannot silently switch the active pin.

```bash
cd python
# Safe and read-only without an existing active release:
poetry run data-platform-lab ons-pay-release --data-root ../data status

# Preview a first activation; add --apply only after reviewing the result:
poetry run data-platform-lab ons-pay-release --data-root ../data activate \
  --candidate-registry-commit COMMIT_SHA40 \
  --candidate-source-sha256 SOURCE_SHA256 \
  --expected-generation 0 --bootstrap --reason "Initial release"
```

The optional read-only `GET /v1/ons-pay/releases/active` endpoint lets clients
discover this manually selected vintage. All existing data queries **still
require exact pins**; nothing is deployed, scheduled, or automatically selected.
See the [manual release lifecycle guide](docs/ons-pay-release-lifecycle.md)
for promotion policy, rollback, audit durability, and limitations. The database
supplier choice remains open.

### Active-release health and rollback advice

The read-only `ons-pay-release assess` action evaluates the manually activated
pin with the existing integrity, freshness, missing-pay and refresh-audit
checks. It emits a generation-bound report and may recommend **reviewing** an
earlier activated vintage only when the active missing-pay SLA fails and that
earlier vintage passes the same health checks plus rollback preflight.
Corruption, freshness problems and shared refresh failures lead to an
investigation recommendation, not an automatic version switch.

```bash
poetry run data-platform-lab ons-pay-release --data-root ../data assess \
  --max-source-age-days 365 --max-refresh-age-hours 30 \
  --max-missing-pay-percent 5
```

The command can print Prometheus gauges or explicitly export an atomic
`.prom` textfile. Nothing schedules a run or executes a rollback. See the
[active-release health guide](docs/ons-pay-release-health.md) for decision
rules, failure handling, metrics, and tests.

### Historical release-health trends

Add `--record` to `ons-pay-release assess` to explicitly archive a complete
health report as canonical, SHA-256-addressed JSON linked to the exact active
generation. The archive is append-only and can preserve incidents even when
the active curated Parquet has become untrusted. Without `--record`, assessment
still writes no archive data.

```bash
# Explicitly save an assessment (including failed checks).
poetry run data-platform-lab ons-pay-release --data-root ../data assess \
  --max-missing-pay-percent 5 --record

# Read-only trends, summaries and flat CSV export.
poetry run data-platform-lab ons-pay-release --data-root ../data trends --last 50
poetry run data-platform-lab ons-pay-release --data-root ../data trends \
  --generation 2 --last 100 --format csv
```

The [health-history guide](docs/ons-pay-release-health-history.md) documents
cross-generation lineage, deterministic transitions, CSV columns, append-only
durability and trust boundaries. No hosted database, scheduler, or automatic
rollback is introduced.

### History-based release quality alerts

Evaluate **opt-in** policies over verified, generation-pinned assessment
history. A mandatory check flags missing evidence for the currently active
generation; optional thresholds detect stale assessments, consecutive unhealthy
observations, unhealthy share, and adjacent/cumulative missing-pay-rate drift.
Unknown evidence is reported as `unavailable`, not silently counted as healthy.

```bash
poetry run data-platform-lab ons-pay-release --data-root ../data alerts \
  --last 50 --max-assessment-age-hours 36 --alert-after-unhealthy 3 \
  --max-missing-pay-increase-pp 3 --max-cumulative-missing-pay-drift-pp 8
```

The command is read-only by default, returns machine-readable JSON or
Prometheus gauges, and can atomically write a `.prom` file **only** with an
explicit `--format prometheus --textfile` destination. Versioned JSON
**policy-as-code** is also supported: validate a policy without any active
release, or evaluate it with explicit CLI overrides and a canonical fingerprint.

```bash
poetry run data-platform-lab ons-pay-release validate-alert-policy \
  --policy-file ../configs/ons-pay-alert-policy.example.json
poetry run data-platform-lab ons-pay-release --data-root ../data alerts \
  --policy-file ../configs/ons-pay-alert-policy.example.json
```

See the [history-alerting guide](docs/ons-pay-history-alerting.md) for policy details,
missing-evidence semantics, threshold examples, and offline tests. No provider,
scheduler, notification system or automatic release action is introduced.

### Replaying alert policies over historical releases

`ons-pay-release replay-alerts` re-evaluates a versioned policy at verified
historical assessment checkpoints. It keeps the complete preceding observation
window even when only a few recent checkpoints are requested, preventing
look-ahead leakage and truncated drift comparisons. Deterministic JSON and
flat CSV provide reproducible evidence for threshold review.

```bash
poetry run data-platform-lab ons-pay-release --data-root ../data replay-alerts \
  --policy-file ../configs/ons-pay-alert-policy.example.json \
  --replay-last 100 --format csv
```

The [historical replay guide](docs/ons-pay-history-replay.md) explains the
distinction between simulated assessment outcomes and real-time incident
detection, as well as policy fingerprints, exit codes, and offline tests.
Replay never schedules a job, pages an operator, writes a record, or changes
an active release.

### Comparing two historical alert policies

`ons-pay-release compare-alert-policies` evaluates two explicit, versioned
policies against the **same verified recorded checkpoints**. A deterministic
JSON report includes the full `ok`/`alert`/`unavailable` transition matrix,
changed check evidence and both policy fingerprints; flat paired CSV can be
used for offline review. A transition from `alert` to `unavailable` is never
misreported as a resolved alert.

```bash
poetry run data-platform-lab ons-pay-release --data-root ../data \
  compare-alert-policies \
  --baseline-policy-file ../configs/ons-pay-alert-policy.example.json \
  --candidate-policy-file ../configs/ons-pay-alert-policy.candidate.example.json \
  --replay-last 50 --format csv
```

The [paired comparison guide](docs/ons-pay-alert-policy-comparison.md)
explains checkpoint alignment, interpretation, evidence gaps, and integrity
checks. No supplier, service, schedule, persisted result or automatic action
is required.

For reproducible candidate review in CI, an optional **versioned acceptance
gate** checks the number of newly alerting, newly unavailable, and changed
checkpoints against explicit operator budgets. It includes a mandatory
minimum-evidence check and emits an auditable JSON verdict and exit code.

```bash
poetry run data-platform-lab ons-pay-release --data-root ../data \
  compare-alert-policies \
  --baseline-policy-file ../configs/ons-pay-alert-policy.example.json \
  --candidate-policy-file ../configs/ons-pay-alert-policy.candidate.example.json \
  --gate-file ../configs/ons-pay-alert-comparison-gate.example.json
```

The [comparison acceptance-gate guide](docs/ons-pay-alert-comparison-gates.md)
documents strict policy-as-code validation, counts, missing-evidence
semantics and read-only CI use. A gate never deploys an alert policy or
selects a database provider.

## Unified CLI

```text
data-platform-lab benchmark ...
data-platform-lab bigquery ...
data-platform-lab firestore ...
data-platform-lab gcp ...
data-platform-lab ons-pay-compare ...
data-platform-lab ons-pay-curate ...
data-platform-lab ons-pay-job-status ...
data-platform-lab ons-pay-monitor ...
data-platform-lab ons-pay-refresh ...
data-platform-lab ons-pay-release ...
data-platform-lab ons-pay-serve ...
data-platform-lab ons-pay-transform ...
data-platform-lab registry-ingest ...
data-platform-lab storage ...
data-platform-lab stream ...
data-platform-lab warehouse ...
```

The root CLI delegates to the existing workflow CLIs rather than duplicating their arguments.

## Quickstart

### Prerequisites

- Python 3.11–3.14 and Poetry
- Node.js 22.13+ (22.x) or 24+ and Corepack/Yarn
- SQLite 3.35+ for warehouse exercises
- Docker Compose for the optional local infrastructure stack

### Tests

```bash
# Python
cd python
poetry install --extras serving
poetry run pytest
poetry run ruff check --config pyproject.toml . ../scripts
poetry run ruff format --config pyproject.toml --check . ../scripts
poetry run mypy src/ ../scripts

# JavaScript
cd javascript
corepack enable
yarn install
yarn test
yarn lint
```

## Data architecture

Data examples still follow the medallion model: raw, bronze, silver, gold, checkpoints, and manifests. Milestone 3 changes how platform services are reached; it does not discard the dependency-light educational workflows.

## Technology stack

| Area | Tools |
| --- | --- |
| Python | Poetry, pytest, Ruff, mypy strict, boto3 for S3 access |
| JavaScript | Yarn, Node.js test runner, ESLint, AWS SDK v3 for S3 access |
| SQL | SQLite exercises, PostgreSQL metadata/publishing, and DuckDB/Parquet analytics |
| Object storage | Local filesystem or S3-compatible API; Garage for local integration |
| CI | GitHub Actions with Python 3.11–3.14 tests, live platform integrations and the packaged ONS demo |

## Milestones

- [Milestone 3](docs/milestone-m3.md) — local platform contracts and infrastructure adapters.
- [Milestone 2](docs/milestone-m2.md) — streaming, warehouse, benchmarks, config, manifests.
- [Milestone 1](docs/milestone-m1.md) — core exercises and the e-commerce workflow.

The next Milestone 3 slice is a PostgreSQL-backed run and metadata store, followed by Iceberg analytical tables and a broker-backed streaming adapter.

Additional documentation is indexed in [docs/exercise-index.md](docs/exercise-index.md) and [docs/roadmap.md](docs/roadmap.md).

## License

[PolyForm Noncommercial License 1.0.0](LICENSE), since 2026-12-10. Any noncommercial use is
permitted, including personal research and use by educational, public research and government
institutions. Commercial use needs a separate licence from the copyright holder
([DiogoRibeiro7](https://github.com/DiogoRibeiro7)).

Everything published here before 2026-12-10 remains available under the MIT License.
