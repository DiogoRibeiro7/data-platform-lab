# MotherDuck (Lite)

The lab uses one existing MotherDuck organisation on the Lite plan, with database
`data_platform_lab` and schema `main`, authenticated by an access token. MotherDuck adds
persistent hosted analytical tables, shared internal access and optional hybrid execution.
It complements local DuckDB and replaces none of it: local execution stays the default,
and nothing in the lab requires the hosted service.

The code is in the platform packages the lab installs:

- [`analytical/engine.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/analytical/engine.py) (data-platform-connectors v0.2.1): the
  engine and its execution policies; the verified Parquet export is
  [`parquet/export.py`](https://github.com/DiogoRibeiro7/data-platform-lakehouse/blob/v0.3.1/src/data_platform_lakehouse/parquet/export.py) (data-platform-lakehouse v0.3.1);
- [`analytical/motherduck/`](https://github.com/DiogoRibeiro7/data-platform-connectors/tree/v0.2.1/src/data_platform_connectors/analytical/motherduck) and
  [`cli/motherduck.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/cli/motherduck.py) (connectors): account checks, capability
  probes, publication, quota and the command line;
- [`analytical/motherduck/settings.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/analytical/motherduck/settings.py) (connectors): settings.

The existing DuckDB uses (Silver curation, the research archive, partitioned Parquet,
serving comparisons) each open their own in-process connection. They are unchanged and do
not depend on this package.

## Status (2026-12-06)

All checks below ran against the hosted service.

| Check | Result |
| --- | --- |
| Settings resolve (`motherduck check`) | passed; the token has no expiry claim (valid until revoked) |
| Connection (`motherduck connect`) | passed: DuckDB v2.0.1, MotherDuck extension `v2.0.1-2026-12-84`, SaaS mode |
| Account behind the token | organisation matched (by user name), plan `free` (Lite), region `uksouth` |
| Databases | `data_platform_lab` and `my_db`; `data_platform_lab` and `main` existed and were not created |
| Capabilities (`motherduck capabilities`) | 9 of 9 probes verified, with plan evidence for remote and hybrid execution |
| Pilot publication (`publish --apply`, on Lite) | `cwon_observations`: `published`, 6,006 rows, all six gates passed |
| Replay of the same pins | `reused`: re-reconciled, no write (shown on the first table) |
| Independent reconciliation (`reconcile`) | `reconciled` in a separate read-only process |
| Policy comparison (`compare`) | local, remote and hybrid results match; the hybrid join matched every row |
| Round trip (`query --parquet-out`) | the accepted table exported as Parquet has the publication's content SHA-256 |
| Quota (`motherduck quota`) | storage 24,576 bytes (lower bound); compute unknown on Lite; users and service accounts unknown |
| GitHub Actions | not yet run: the workflow runs from `main` only |

The organisation was on a seven-day Business trial (`free_trial`) when this work started,
and reported `free` after the owner chose Lite the same day. The first table and the first
probes ran during the trial. The pilot, capabilities, compare, the queries and quota ran
on Lite.

The registry marks seven capabilities *verified* (relational SQL, transactions, columnar
analytics, JSON documents, vector storage, vector similarity and hybrid execution). Iceberg
and DuckLake tables are *documented* only, and document storage is *unsupported*.

## Spending guard and terms

Lite costs $0. Never register a payment method or upgrade the plan; both are console
actions that no code here performs.

Lite includes 10 GB of storage, 10 Compute Unit hours of Pulse compute per month, 3 users
and 2 service accounts ([pricing](https://motherduck.com/docs/about-motherduck/billing/pricing/)).

What happens beyond those grants is documented inconsistently:

- [Managing billing](https://motherduck.com/docs/about-motherduck/billing/managing-billing/)
  says Lite without a credit card is not invoiced. Instead the organisation shares a
  daily budget of 20 minutes of CPU time, after which queries keep running on a quarter of
  a CPU core.
- The pricing page says additional usage is billed.

The quota gate therefore stays conservative:

- it stops non-essential publications at 95% of any figure, an estimate or lower bound
  included;
- it refuses *large* publications (over 64 MiB or a million rows) unless every figure is
  measured below 85%, which on Lite never happens.

Hosted writes (`capabilities`, `publish --apply` and `connect --create-database`) first
read the plan from `md_user_info()` and refuse any plan but Lite (`lite` or `free`), so
an upgraded or trial organisation is noticed before it is used.

**Terms.** The [Fees Addendum](https://motherduck.com/fees-addendum/) (§1.3) allows free
accounts internal business purposes only. It forbids using the service to deliver any
product, service or technology made available to third parties. The
[Terms of Service](https://motherduck.com/terms-of-service/) (§29) also limit free use to
internal evaluation, and MotherDuck may suspend a free account at any time. Consequences:

- **never connect a public-facing dashboard or API to MotherDuck**; public pages use the
  local policy or artifacts published elsewhere;
- R2 stays the durable archive, so a suspended account loses no accepted data.

The organisation's region (`uksouth`, Azure UK South) is fixed at sign-up and
[cannot be changed](https://motherduck.com/docs/about-motherduck/cloud-regions/).

## Account checks

`md_user_info()` reports the organisation name, the user name, the plan (`org_type`) and
the region. SaaS mode refuses it, so the commands read it through a hybrid session. They
report the organisation match, plan and region, never user or organisation IDs.

`MOTHERDUCK_ORGANIZATION` must name the token's organisation or its user. MotherDuck names
a personal organisation after its user (`<user>'s Organization`), so either value is
accepted, and the report says which one matched. A token for any other account is
refused (exit code 4).

## Execution policies

[`AnalyticalEngine`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/analytical/engine.py) runs SQL under
exactly one policy:

| Policy | Connection | Reads local data | Notes |
| --- | --- | --- | --- |
| `local` (default) | in-process DuckDB | yes | never reaches MotherDuck; needs no token or extension |
| `remote` | `md:<database>?saas_mode=true` | no | SaaS mode refuses local files, local databases, extensions and configuration changes |
| `hybrid` | `md:<database>` | yes | joins local Arrow tables or files with MotherDuck tables (dual execution) |

There is no fallback in either direction. A failure is raised as `AnalyticalError` with:

- the policy it happened under;
- a fixed category;
- the DuckDB exception class.

It never carries server text, paths or SQL, and it is never retried under another
policy. Hosted execution is always an explicit choice.

The engine provides:

- parameterised `query`, `execute` and `scalar`;
- `arrow` and bounded `stream` (Arrow record batches);
- `tables` and `columns` for inspection, `health`, and a `transaction` context;
- `register` for local Arrow tables;
- `explain`.

A session opened with `read_only=True` accepts exactly one `SELECT` per call. DuckDB's
parser decides the statement type, so `COPY`, `PRAGMA`, DDL, DML and multiple statements
are refused before execution.

**Where a query ran is measured, not assumed.** MotherDuck's `EXPLAIN` marks each
operator `(L)` (client) or `(R)` (MotherDuck)
([EXPLAIN](https://motherduck.com/docs/sql-reference/motherduck-sql-reference/explain/)),
and `explain` reports those markers. Without markers the location is *unknown*; the
local policy is local by construction. Observed live:

- a remote aggregate ran its scan, grouping and ordering in MotherDuck, with only the
  result download on the client;
- a hybrid join of local Parquet with a MotherDuck table ran the join on the client, over
  a remote scan.

The local policy is hardened:

- it turns off extension auto-loading and auto-installation, and community extensions;
- it then locks the configuration;
- it refuses any statement or string parameter that names `md:`, `motherduck`, or
  `INSTALL`/`LOAD md` before execution.

### Interactive-login hazard

A MotherDuck connection opened without a token does not fail. DuckDB starts MotherDuck's
device login instead: it prints a link and a code, may open a browser, and waits about a
minute for approval. This also happens in a *local* DuckDB with auto-loading off, if
another connection in the same process has already loaded the MotherDuck extension.
DuckDB has no setting that turns the login off.

The guards against it:

- `MOTHERDUCK_TOKEN` is required and must look like a token, or every command stops with
  exit code 2 before any connection (`check` included);
- the token goes to DuckDB in the connection's `config` mapping only;
- the local policy refuses MotherDuck references, as above;
- the workflow fails before installing anything when the secret is missing.

During setup on 2026-12-06, one exploratory script attached `md:` without a token, which
started the login. Nobody approved it and the code expired. Opening that link later shows
MotherDuck's "Activation Denied" page, which is expected and needs no action. **Approve a
MotherDuck device activation only when you started the login yourself.**

## Configuration

`.env.motherduck` (git-ignored; template
[`.env.motherduck.example`](../.env.motherduck.example)):

| Name | Purpose |
| --- | --- |
| `MOTHERDUCK_TOKEN` | access token; required for every hosted operation |
| `MOTHERDUCK_ORGANIZATION` | the token's organisation or user; checked against `md_user_info()` |
| `MOTHERDUCK_DATABASE` | required plain identifier; reserved names (`my_db`, `sample_data`, `md_information_schema`, ...) are refused |
| `MOTHERDUCK_SCHEMA` | default `main` |
| `MOTHERDUCK_URI` | optional; see below |

Precedence follows the [shared configuration](configuration.md): `.env`, then
`.env.motherduck`, then `.env.local`, then the process environment.

The connection string is built at runtime: `md:<database>`, plus `?saas_mode=true` for
the remote policy. DuckDB does not read the platform's variable names. The token is
handed to it as the `motherduck_token` entry of the connection's `config` mapping, and
never appears in a URI, an SQL statement (never `SET motherduck_token`), a log, an
exception or a report.

`MOTHERDUCK_URI` is optional:

- the template `md:${MOTHERDUCK_DATABASE}` is documentation only and is never used;
- a literal `md:<database>` must name `MOTHERDUCK_DATABASE`;
- a URI that carries or references a token, or has options other than `saas_mode`,
  `attach_mode` and `dbinstance_inactivity_ttl`, is rejected.

**Client version.** MotherDuck supports DuckDB 2.0.1, and 2.0.0 clients cannot connect
([version lifecycle](https://motherduck.com/docs/troubleshooting/version-lifecycle-schedules/),
release notes of 2026-12-03). The `motherduck` extra therefore pins `duckdb >=2.0.1,<3.0`.
Upgrade DuckDB deliberately, never automatically, and run `motherduck connect` after any
change to the lock file.

### Access tokens: creation and rotation

Create tokens in the MotherDuck UI: Settings → Integrations → Access Tokens. Choose the
default *Read/Write* type; *Read Scaling* tokens cannot write. An expiry is optional:

- `check`, `connect` and `quota` report it from the token's `exp` claim, decoded locally;
- a token without that claim stays valid until revoked;
- commands warn when fewer than 14 days remain.

To rotate the token, following MotherDuck's guidance
([service accounts and tokens](https://motherduck.com/docs/key-tasks/service-accounts-guide/manage-service-accounts-and-tokens/)):

1. Create the replacement token.
2. Put it in `.env.motherduck` and run `motherduck connect`.
3. Replace the repository secret from standard input (see
   [GitHub Actions](#github-actions)).
4. Revoke the old token in the UI. Connections already open can keep working for 10
   minutes or more.

A dedicated service account (Lite allows two) has its own tokens. Using one for CI keeps
the CI credential apart from a personal token.

## Local setup

1. Copy the template and fill in the token. Never commit the copy.
   - PowerShell: `Copy-Item .env.motherduck.example .env.motherduck`
   - CMD: `copy .env.motherduck.example .env.motherduck`
   - WSL: `cp .env.motherduck.example .env.motherduck`
2. Install DuckDB: `poetry -C python install --extras motherduck`.
3. Check the settings without connecting, then connect:

   ```text
   poetry -C python run data-platform-lab motherduck check
   poetry -C python run data-platform-lab motherduck connect
   ```

`connect` never creates anything by default. If the database or schema is missing, it
exits with code 4. `connect --create-database` creates only what is missing
(`CREATE DATABASE IF NOT EXISTS`), only on Lite, and only when you run it yourself; the
workflow never does.

Shell notes:

- **PowerShell:** run `Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue` first
  when a Conda or other environment is active.
- **CMD:** run `set VIRTUAL_ENV=` first.
- **WSL:** work in a clone on the Linux filesystem, and copy `.env.motherduck` there or
  point `DPL_ENV_DIR` at its directory.

## Commands

Every command prints one JSON document and never the token.

| Code | Meaning |
| --- | --- |
| 0 | success |
| 2 | configuration (including a missing or malformed token) |
| 3 | DuckDB or MotherDuck error, or a statement a read-only session refuses: policy, fixed category and exception class only |
| 4 | rejected: account, plan, quota or reconciliation gate, or an unsafe request |

| Command | Operation | Policy | Writes |
| --- | --- | --- | --- |
| `motherduck check` | configuration check | none | no |
| `motherduck connect [--create-database]` | health: versions, databases, account, schema | remote + hybrid | only with the flag |
| `motherduck capabilities` | documented versus verified capabilities | remote + hybrid | `dpl_probe_*` only |
| `motherduck inspect` | tables and accepted publications | remote, read-only | no |
| `motherduck quota` | Lite figures, account, query activity, token expiry | remote + hybrid, read-only | no |
| `motherduck publish --dataset --catalog --parquet` | publication plan (no token needed) | none | no |
| `motherduck publish ... --apply` | publication | hybrid writes, remote verifies | yes |
| `motherduck reconcile ...` | independent verification | remote, read-only | no |
| `motherduck compare ...` | one aggregate under each policy | local, remote, hybrid | no |
| `motherduck query --sql ... [--policy]` | one read-only `SELECT` | as chosen (default local) | no |

`query` options:

| Option | Effect |
| --- | --- |
| `--params '[...]'` | JSON array for `?` placeholders |
| `--max-rows N` | rows printed (default 100), streamed |
| `--explain` | where the operators ran |
| `--parquet-out PATH` | write the full result as verified Parquet |
| `--accepted DATASET_ID` | replaces `{accepted}` with the newest accepted table for that logical dataset |
| `--dataset --catalog --parquet` | registers a pinned, verified Parquet from the archive as the view `source` (local and hybrid only) |

Research code names datasets, not MotherDuck tables: `--accepted` and
`publication.latest_accepted()` resolve a dataset ID through the ledger.

## Data paths

R2 stays the durable archive of raw files, curated Parquet and every dataset version.
MotherDuck holds only tables someone publishes explicitly.

| Path | How | Verification |
| --- | --- | --- |
| R2 → local DuckDB | `query --policy local --dataset --catalog --parquet` (or `compare`) | catalogue and Parquet SHA-256 pins |
| Verified Parquet → MotherDuck | `publish --apply` | six reconciliation gates, then the ledger |
| MotherDuck query results → verified Parquet | `query --parquet-out` | read back; schema and content SHA-256 must match; written atomically; never overwrites |
| Accepted R2 artifacts → MotherDuck reconstruction | `publish --apply` with the archived pins | the same gates; content-addressed table names make it idempotent |

Archive layout: the curated bucket (`DPL_CURATED_BUCKET`), prefix `research/curated/`,
catalogue under `catalog/v1/`, Parquet under `parquet/v1/`. The runner reads with the
`curated-read` role through the existing archive code, which checks both SHA-256 pins
and caches the files under `--cache-root`.

MotherDuck receives rows only. It never receives R2 credentials, R2 URLs or a secret, and
nothing in MotherDuck reads the archive. Only explicitly published tables are copied, one
pinned table at a time, so the archive is never mirrored. Research projects keep
retrieving accepted datasets from R2 without contacting the original provider.

**Direct MotherDuck → R2 access (investigated, declined).** MotherDuck can read R2 itself,
through a secret stored in MotherDuck (`CREATE SECRET ... IN MOTHERDUCK`, type `R2`)
([create secret](https://motherduck.com/docs/sql-reference/motherduck-sql-reference/create-secret/)).
That would put a long-lived R2 credential in a third-party service, for no gain at this
scale, so the lab does not do it.

## Publication

1. A hybrid session registers the verified rows as an Arrow table.
2. It checks that its active database is the target (`current_database()`).
3. It creates `data_platform_lab.main.<table>__<parquet sha256[:12]>` with one
   `CREATE TABLE ... AS SELECT` with explicit casts, so the table either exists complete
   or not at all. A new vintage is a new table; nothing is overwritten or dropped.

A separate SaaS-mode session then reconciles the table, so every gate is computed in
MotherDuck:

| Gate | Check |
| --- | --- |
| `schema` | column names and types equal the contract |
| `row-count` | equals the source |
| `key-uniqueness` | distinct natural keys equal the row count |
| `column-profile` | per column: non-null count (null semantics), minimum and maximum equal the source |
| `content-sha256` | canonical SHA-256 of every row equals the source's |
| `ledger` | the acceptance row in `dpl_publications` is visible to the verifying session |

The `dpl_publications` ledger records:

- the dataset ID, the catalogue and Parquet SHA-256 pins, and the content SHA-256;
- the table name, the row count and the acceptance time.

Its key is the dataset and the Parquet SHA-256:

- a replay of accepted content reconciles again and reports `reused`;
- a complete table without a ledger row, from an interrupted run, is reconciled and
  reported `recovered`;
- a ledger row whose content differs from the pins is rejected.

Each publication is bounded by the quota gate's large-publication limit, and is written as
one atomic statement rather than in partial batches.

### Pilot

`gdp-resilience.cwon_observations` (World Bank comprehensive wealth indicators, Silver,
1995 to 2020) is a small table that no other hosted provider holds:

- Neon holds the four GDP Gold tables (`dpl_gdp_v1`), including `country_wealth_year`,
  which is derived from it, but not the observations themselves;
- TiDB's pilot is `wdi_observations`;
- MongoDB's planned pilot is `country_economy_year`.

It was published from the existing archive, without fetching anything new:

```text
poetry -C python run data-platform-lab motherduck publish --apply --backend r2 \
  --dataset gdp-resilience.cwon_observations \
  --catalog a015be95b133b5e9015c6add818d174011d5e9da0535a1816c18839895b2382a \
  --parquet 211697607e0fc85617fe8e3b0ffdfea2658fe412cbd6d41a8c22acad1554706c
```

Results on Lite:

- table `cwon_observations__211697607e0f`: 6,006 rows, 16 columns, key (`indicator`,
  `country_iso3`, `year`), content SHA-256 `096f56f3…b503e733`. Published in one second;
- `compare` grouped `value` by `indicator` (7 groups). Local (3 ms) and remote (64 ms)
  results were identical, and the hybrid join matched all 6,006 rows;
- the accepted table exported with `--parquet-out` reproduced the content SHA-256.

**An earlier table duplicates Neon.**

- *What it is:* the first publication, `eurostat_sector_year__072e2dc407bd` (31,248 rows,
  content `27798d83…adfbb`), made during the trial.
- *The problem:* it duplicates `dpl_gdp_v1.eurostat_sector_year` in Neon, which the lab's
  rules ask to avoid.
- *What it showed:* replay (`reused`), reconciliation and compare. Identical
  parameterised queries returned identical rows under the local and remote policies.
- *Its status:* it is an accepted publication, so it stays until the owner decides.
  Removing it would mean dropping the table and its ledger row by hand.

## Capabilities: documented and verified

`motherduck capabilities` writes only `dpl_probe_*` tables in the configured schema and
drops them at the end. Vectors are synthetic; no embedding service is called. Probes
avoid constant-only queries, which the client can evaluate without the server; each
verified probe reads or writes a MotherDuck object.

| Probe | Capability | Live result (Lite) |
| --- | --- | --- |
| `server-catalogue` | relational SQL | MotherDuck's catalogue lists the database |
| `local-policy-guard` | hybrid execution | the local policy refused an `md:` attach before execution |
| `remote-saas-isolation` | hybrid execution | SaaS mode refused a local file read (`PermissionException`) |
| `json-column` | JSON documents | JSON stored in a MotherDuck table and queried by path |
| `rollback-and-commit` | transactions | a rollback left nothing; a commit was visible to another session |
| `grouped-aggregate` | columnar analytics | 100,000 rows; plan: scan, grouping and ordering `(R)` |
| `local-remote-join` | hybrid execution | a local Arrow table joined a MotherDuck table; plan: local and remote |
| `double-arrays` | vector storage | 64 `DOUBLE[8]` vectors round-tripped exactly |
| `array-cosine` | vector similarity | `array_cosine_similarity` top 5 matched Python to 1e-9 |

Notes:

- **Document storage is *unsupported*.** MotherDuck stores JSON values in tables but has
  no document-store semantics; the lab uses MongoDB Atlas for those.
- **There is no vector *index*.** Similarity search is exact.
- **Engine capabilities versus deployment limits.** These rows are DuckDB engine features
  verified on this deployment. The deployment adds its own limits: the plan, SaaS-mode
  restrictions, and Lite's missing query history.

## Iceberg and DuckLake

Both are *documented* by MotherDuck and *unverified* here. Nothing was migrated,
attached or provisioned; local DuckDB extension support is not taken as proof of hosted
support.

| Capability | Documented by MotherDuck | Status in the lab |
| --- | --- | --- |
| Query Iceberg tables | `iceberg_scan('s3://…')` by path | unverified: needs storage credentials in MotherDuck |
| Iceberg REST catalogues | `CREATE DATABASE … (TYPE ICEBERG, …)` for S3 Tables, Polaris, Glue, Cloudflare R2 Data Catalog, Unity, OneLake, Snowflake Horizon; DuckDB 1.5.2 or later | unverified: no REST catalogue exists, and none is provisioned |
| Snapshot queries | `AT (VERSION => …)` and `AT (TIMESTAMP => …)` | unverified |
| Schema evolution | externally added columns appear on the next query; nothing else documented | unverified |
| Iceberg writes | create, insert, update, delete, merge, alter | unverified |
| External object storage | S3, S3-compatible (including R2), GCS, through secrets stored in MotherDuck | declined: no R2 credential in MotherDuck |
| Iceberg maintenance | not available: MotherDuck cannot compact, expire snapshots or remove orphan files | n/a |
| DuckLake catalogue | `CREATE DATABASE … (TYPE DUCKLAKE)`, managed or with `DATA_PATH` in your own bucket (S3, R2, Azure, GCS); labelled Preview; Lite availability not documented | unverified: would provision a new lakehouse catalogue |
| DuckLake maintenance | `ducklake_expire_snapshots`, `ducklake_merge_adjacent_files`, `ducklake_cleanup_old_files` and others | n/a |

Sources:

- [Apache Iceberg in MotherDuck](https://motherduck.com/docs/integrations/file-formats/apache-iceberg/);
- [DuckLake in MotherDuck](https://motherduck.com/docs/integrations/file-formats/ducklake/);
- [DuckLake maintenance](https://motherduck.com/docs/cookbook/flight-ducklake-maintenance/).

The release notes mark server-side Iceberg attach and DuckLake as Preview. MotherDuck's
own pages disagree on whether managed DuckLake gets background maintenance.

**The lab's Iceberg tables** use a PyIceberg SQL catalogue in PostgreSQL and a local
S3-compatible warehouse ([iceberg-analytical-tables.md](iceberg-analytical-tables.md)).
MotherDuck cannot reach either, and a SQL catalogue is not a REST catalogue.

- Local DuckDB is where they are read, with local credentials.
- They stay Iceberg: nothing is converted to DuckLake.
- Iceberg and DuckLake remain separate table technologies behind the platform's
  interfaces.

The capability report lists the client's `iceberg` and `ducklake` extensions; both were
neither installed nor loaded. SaaS mode refuses to list extensions, so the hybrid session
reads that list.

## Lite quotas and monitoring

`motherduck quota` reports each figure with its basis. A figure that cannot be read is
*unknown*, never zero. Thresholds: 70% informational, 85% restricts large publications,
95% blocks non-essential ones.

| Metric | Limit | Basis on Lite | Source |
| --- | --- | --- | --- |
| `storage` | 10 GB (month average) | lower bound | `md_information_schema.storage_info`: active, historical, clone-retained and failsafe bytes of the databases this login owns |
| `compute` | 10 CU-hours / month | unknown | `compute_usage` is refused on Lite ("not available on your plan"); check the console |
| `users` | 3 | unknown | not exposed over SQL; check the console |
| `service-accounts` | 2 | unknown | not exposed over SQL; check the console |

Observations in the same report:

- **`account`:** plan and region on every run, so a plan change is noticed.
- **`token_expiry`:** expires, no expiry claim, or unknown.
- **`query_activity`:** this month's query count, execution time and bytes uploaded or
  downloaded, from `query_history`. These are wall-clock and transfer figures, not
  metered compute. Lite refuses `query_history` too, so they are unknown there; during
  the Business trial they were readable.
- **`storage_info` lags.** It is recomputed periodically: right after the pilot it still
  showed 24,576 bytes (12,288 per owned database), so recent writes can be missing.

When figures approach the limits, keep data in R2 and use the local policy. If Lite is too
small for a workload, record the limitation so another free provider can be considered;
never upgrade.

## Adding another analytical provider

1. **Settings.** Add `config/<provider>.py` with a resolver on the shared loader
   (`load_settings`, one `.env.<provider>` file), a value-free `describe()`, and a
   `.env.<provider>.example` holding names and safe defaults only.
2. **Connection.** Add a connector to the engine, or a sibling engine with the same
   surface: policies, sanitised errors, read-only sessions and `explain`. Never fall back
   between providers.
3. **Registry.** Add the provider to `config/providers.py` with every capability
   *documented*, plus quotas with sources and a spending guard.
4. **Probes.** Write probes that touch the provider's own objects (not constants), and
   mark a capability *verified* only after they pass against the hosted service.
5. **Publication.** Reuse `publishing.source` (pins, contracts and canonical hashes) and
   the gate pattern above, with content-addressed tables and an acceptance ledger.
6. **Operations.** Add a CLI under the unified `data-platform-lab` command, a
   manual-only workflow that runs from `main`, tests against an in-process stand-in, and a
   page like this one.

## GitHub Actions

Workflow [`motherduck.yml`](../.github/workflows/motherduck.yml) is manual. It can also
run a weekly quota reading when the variable `DPL_MOTHERDUCK_MONITORING_ENABLED` is
`true`. It never runs for pull requests, and pull-request CI uses the in-process
stand-in only.

**Jobs:**

- The `plan` job has no MotherDuck token. It refuses operations outside `main`, and for
  pinned operations previews the table from R2.
- The `motherduck` job runs only from `main`, in one concurrency group. In order, it:
  1. fails before installing anything when `MOTHERDUCK_TOKEN` is missing;
  2. validates the settings;
  3. runs one operation: `connectivity`, `capabilities`, `inspect`, `quota`, `publish`
     (followed by an independent `reconcile` process), `reconcile` or `compare`;
  4. uploads the JSON reports, which hold names, counts, hashes and timings only.
- The token is set only on the steps that connect. The job never creates a database.

**Repository configuration:**

- Secret: `MOTHERDUCK_TOKEN`.
- Variables: `MOTHERDUCK_ORGANIZATION`, `MOTHERDUCK_DATABASE`, `MOTHERDUCK_SCHEMA` and,
  optionally, `DPL_MOTHERDUCK_MONITORING_ENABLED`.
- `MOTHERDUCK_URI` is never uploaded. Set the secret from standard input, never as a
  command-line argument and never with `--env-file`:

  ```text
  gh secret set MOTHERDUCK_TOKEN < file-holding-only-that-value
  ```

## Manual checks

These need the MotherDuck console; no code here can perform them.

1. Settings → Billing: the plan is Lite and no payment method is registered.
2. Usage: monthly compute, which SQL cannot read on Lite.
3. Settings → Members and Service Accounts: at most 3 users and 2 service accounts.
4. Optional: a service-account token for CI (see
   [Access tokens](#access-tokens-creation-and-rotation)).
