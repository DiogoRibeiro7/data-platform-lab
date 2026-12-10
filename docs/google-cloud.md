# Google Cloud (BigQuery Sandbox and Firestore)

The lab uses one existing Google Cloud project (`GOOGLE_CLOUD_PROJECT`, number
`GOOGLE_CLOUD_PROJECT_NUMBER`), with **no billing account**. Two services are in use:

- **BigQuery** in Sandbox mode: dataset `data_platform_lab` in the `EU` multi-region.
- **Firestore** in Native mode: the `(default)` database in `eur3`, Standard edition, on
  the free tier.

Local DuckDB, PostgreSQL, MongoDB and the other providers work without any of this.
Nothing outside the `gcp`, `bigquery` and `firestore` commands imports a Google library.

The code is in data-platform-connectors (v0.2.1), which the lab installs:

- [`google/settings.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/google/settings.py): settings and
  validation;
- [`google/`](https://github.com/DiogoRibeiro7/data-platform-connectors/tree/v0.2.1/src/data_platform_connectors/google): credentials (`auth.py`), billing and
  project identity (`project.py`), the BigQuery and Firestore adapters, capability probes
  and sanitised errors, with the command line in [`cli/google.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/cli/google.py);
- [`gcp-integration.yml`](../.github/workflows/gcp-integration.yml): the GitHub Actions
  workflow.

The Google client libraries are optional extras: `bigquery`, `firestore`, or `gcp` for
both. They are imported only when a command first needs them. Tests use in-memory fakes
([`tests/gcp_fakes.py`](../python/tests/gcp_fakes.py)) and need neither credentials nor
the libraries.

## Status (2026-12-06)

| Check | Result |
| --- | --- |
| Billing (`cloudbilling` `billingInfo`) | `billingEnabled: false`, read through the API; no billing account is linked |
| Settings (`gcp check`) | valid; no credential-like names in `.env.gcp` |
| Local ADC (`gcp auth`) | user credential, quota project set to the configured project, token refreshed (validity about one hour; the token is never printed) |
| Project identity | `ACTIVE`; the configured project number matches the real one |
| BigQuery health | `SELECT 1` ran with 0 bytes billed; dataset location `EU`, default table expiration 60 days |
| Firestore health | `FIRESTORE_NATIVE`, `eur3`, `STANDARD`, free tier, delete protection on, point-in-time recovery off; one bounded read |
| Capabilities, BigQuery | every probe passed or was refused as expected (see [Capabilities](#capabilities-documented-and-verified)) |
| Capabilities, Firestore (`--write-probes`) | all six probes verified; the probe documents were deleted afterwards |
| Sandbox DML (`bigquery query --sql "DELETE ..."`) | refused locally; no request was sent |
| GitHub Actions (federated) | **verified from `main`.** The first run authenticated but the Python refresh failed (quota project on the impersonation call, [Authentication](#authentication)); after the fix, [`health`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47707771852) passed as the service account with billing `disabled` |
| Hosted operations | passed: [`auth`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47707959319), [`inspect`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708169525), [`quota`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708273850), [`bigquery-verify`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708395047), [`firestore-verify`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708511961), both publish plans, and both publish replays with `apply` ([BigQuery](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708806866) `reused`; [Firestore](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708911907) `reused`, 0 writes). [`capabilities`](https://github.com/DiogoRibeiro7/data-platform-lab/actions/runs/47708064504) failed only its byte-ceiling probe: a region-wide `INFORMATION_SCHEMA` view needs the project-level role that was removed. The probe now uses the dataset's own view |
| BigQuery pilot (`bigquery publish --apply`) | `world_bank_wdi__46017fc30089`: 528 rows, 47,676 bytes, every gate passed; expires 2027-02-04 (recorded) |
| Replay and re-verification | `reused` with no second load; `bigquery verify` re-verified it read-only |
| Firestore pilot (`firestore publish --apply`) | `rebenchmark_episodes__8f82912988f4`: 5 documents, contract, count, content and ledger gates passed; replay `reused` |
| Consumption (`gcp quota`) | BigQuery storage 47,676 bytes (lower bound), queries 30 MiB billed this month (lower bound); Firestore storage about 44 KB (estimated); Firestore daily operations **unknown**: Cloud Monitoring requires billing |

A provider counts as operational only after a hosted run succeeds. Passing adapters or
local tests are not enough.

## Spending guard

The budget is zero. The platform never enables billing, links a billing account, registers
a payment method or upgrades the Sandbox. A requirement that needs any of those is
reported as **blocked**.

`GCP_ALLOW_BILLING` is an **application policy**, not a Google Cloud spending limit. It
changes nothing in the project. Every hosted command reads the project's actual billing
state first:

| Billing state | Reads | Writes |
| --- | --- | --- |
| `disabled` (expected) | allowed | allowed |
| `enabled` while `GCP_ALLOW_BILLING=false` | stopped, exit 4 | stopped, exit 4 |
| `unknown` (API unreachable or permission denied) | allowed, with a warning | refused (fail closed) |

The platform never changes billing settings. If billing is ever found enabled, stop and
investigate the discrepancy. Budget alerts are notifications, not caps, and are not
treated as a guard.

### BigQuery Sandbox limits

| Limit | Value | Consequence here |
| --- | --- | --- |
| Storage | 10 GiB, a lifetime allowance for the Sandbox | publications are small and deliberate. Deleting or expiring a table does **not** restore the allowance |
| Queries | 1 TiB processed per month | every query is dry-run first and capped by `BIGQUERY_MAX_BYTES_BILLED` (default 10 MiB) |
| Table expiry | 60 days, forced on tables and partitions | tables disappear; expired tables are **never recreated automatically** |
| DML (`INSERT`, `UPDATE`, `DELETE`, `MERGE`), streaming inserts, Data Transfer Service, continuous queries | unsupported (`billingNotEnabled`) | refused locally before any request; publication uses load jobs, never DML |
| Minimum bill | 10 MiB per referenced table, including `INFORMATION_SCHEMA` | a metadata query can exceed a tiny ceiling; use the metadata API (`bigquery inspect`) instead |

Dry runs and load jobs from local files cost nothing.
Sources: [Sandbox](https://cloud.google.com/bigquery/docs/sandbox),
[pricing](https://cloud.google.com/bigquery/pricing).

### Firestore free tier

The free quota applies to one database per project, the `(default)` database here:

| Quota | Free per day or month |
| --- | --- |
| Stored data (documents plus index entries) | 1 GiB |
| Document reads | 50,000 per day |
| Document writes | 20,000 per day |
| Document deletes | 20,000 per day |
| Outbound data transfer | 10 GiB per month |

Daily quotas reset at midnight Pacific time. Every query costs at least one read, even
when it returns nothing. `count()` costs one read per 1,000 index entries. Listing
collection IDs costs one read. Backups, point-in-time recovery, clones and TTL policies
are not used, and `firestore health` warns if point-in-time recovery is ever on.
Source: [Firestore pricing](https://firebase.google.com/docs/firestore/pricing).

## Resources

Everything below already existed or was configured once by the owner. Commands check
before they act and never create projects, datasets or databases.

| Resource | Identity | Notes |
| --- | --- | --- |
| Project | `GOOGLE_CLOUD_PROJECT` / `GOOGLE_CLOUD_PROJECT_NUMBER` | no billing account |
| BigQuery dataset | `data_platform_lab`, `EU` | Sandbox; 60-day default table and partition expiration |
| Firestore database | `(default)`, `eur3`, Native, Standard | free tier; delete protection on |
| Service account | `GCP_SERVICE_ACCOUNT`: `<service-account>@<project-id>.iam.gserviceaccount.com` | no user-managed keys |
| Workload identity pool | `<pool>` | `ACTIVE` |
| Workload identity provider | `<provider>` (OIDC, `https://token.actions.githubusercontent.com/`); its full resource name is `GCP_WORKLOAD_IDENTITY_PROVIDER` | attribute condition below |
| Custom role | `dplProjectMetadataReader` | `resourcemanager.projects.get` only |

Of the enabled APIs, this work turned on only the Cloud Resource Manager API and the
Cloud Billing API (both free) so the billing state can be read. BigQuery, Firestore,
IAM, IAM Credentials and Security Token Service were already enabled.

## Authentication

Credentials always come from **Application Default Credentials**. The platform:

- never uses service-account key files: a key that ADC finds through
  `GOOGLE_APPLICATION_CREDENTIALS` stops the command (exit 4);
- never prints, logs or stores access tokens;
- never copies the ADC file into the repository. `.gitignore` also excludes
  `application_default_credentials.json`, `*-service-account*.json` and `gha-creds-*.json`
  as a safety net.

Every client is pointed explicitly at `GOOGLE_CLOUD_PROJECT`. A user credential gets that
project as its quota project, so the project an ADC login happens to carry is never used.

A federated credential gets **no** quota project. google-auth would also send the
`x-goog-user-project` header on the `generateAccessToken` call that impersonates the
service account. Google then requires `serviceusage.services.use` from the GitHub
identity itself, and the token exchange fails. The first hosted run failed this way.
Without the header, usage is attributed to the service account's own project, which is
the configured one, so no extra grant is needed.

`GCP_AUTH_MODE=adc` accepts a user credential, a federated credential or an impersonated
credential. `GCP_AUTH_MODE=workload-identity` (set in the workflow) accepts only a
federated credential.

### Local setup

Install the Google Cloud CLI and log in once per machine. The credential lives in
gcloud's own configuration directory: `%APPDATA%\gcloud` on Windows,
`~/.config/gcloud` on Linux.

PowerShell (Windows):

```powershell
gcloud auth application-default login
gcloud auth application-default set-quota-project <project-id>
Copy-Item .env.gcp.example .env.gcp   # then fill in the project ID and number
cd python
Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue
poetry install --extras gcp
poetry run data-platform-lab gcp check
poetry run data-platform-lab gcp health
```

Linux, macOS and WSL (bash):

```bash
gcloud auth application-default login --no-launch-browser   # --no-launch-browser on WSL or SSH
gcloud auth application-default set-quota-project <project-id>
cp .env.gcp.example .env.gcp
cd python && unset VIRTUAL_ENV && poetry install --extras gcp
poetry run data-platform-lab gcp check && poetry run data-platform-lab gcp health
```

WSL has its own home directory and therefore its own gcloud login. Log in inside WSL
rather than pointing it at the Windows credential file.

### GitHub Actions: Workload Identity Federation

The workflow exchanges the job's GitHub OIDC token for a short-lived credential that
impersonates the service account. There are no Google secrets in GitHub.

The provider's attribute condition admits only this repository, its owner and this
workflow, all matched by immutable ID or exact path, never by name alone:

```text
assertion.repository_id == '<repository-id>'
&& assertion.repository_owner_id == '<owner-id>'
&& assertion.ref == 'refs/heads/main'
&& assertion.event_name == 'workflow_dispatch'
&& assertion.workflow_ref == 'DiogoRibeiro7/data-platform-lab/.github/workflows/gcp-integration.yml@refs/heads/main'
```

The service account grants `roles/iam.workloadIdentityUser` only to
`principalSet://.../attribute.repository_id/<repository-id>`.

Pull requests, forks, other branches, schedules and other workflows cannot obtain a
token. The workflow also refuses any ref but `main` before authenticating, and
`id-token: write` is granted only to the job that needs it.

Google lists a billing account among the prerequisites for Workload Identity Federation.
It is not yet known whether the token exchange or impersonation actually fails without
one; the first hosted run will show. If billing blocks it, the workflow stays and the
blocker is reported. Hosted CI is not called operational until a run succeeds.

## IAM

The service account (`GCP_SERVICE_ACCOUNT`) holds:

| Role | Scope | Why |
| --- | --- | --- |
| `roles/bigquery.jobUser` | project | run (dry-run and capped) query jobs; jobs are project-scoped |
| `READER` access entry | dataset `data_platform_lab` | read tables and metadata in that dataset only |
| `roles/datastore.viewer` | project | Firestore reads and database metadata |
| `dplProjectMetadataReader` (custom) | project | `resourcemanager.projects.get`, needed to read project identity and billing state |

No role is Owner, Editor or an unrestricted administrator, and no user-managed key
exists.

A project-level `roles/bigquery.dataViewer` was found during the audit. It let the
service account read every dataset in the project, which was broader than necessary: the
dataset-level `READER` entry already covers what the platform needs. The owner removed it
on 2026-12-06.

The service account holds **no write access**. The pilots were published locally with the
owner's ADC, and the workflow's publish operations replay them read-only (`reused`), which
the roles above allow. Publishing *new* pins from GitHub Actions needs two scoped grants,
an owner decision made when there is such a requirement:

- a dataset-level `WRITER` access entry on `data_platform_lab` (load jobs, labels), never a
  project-level `bigquery.dataEditor`;
- `roles/datastore.user` with an IAM condition limiting it to the `(default)` database:

```bash
gcloud projects add-iam-policy-binding <project-id> \
  --member=serviceAccount:<service-account>@<project-id>.iam.gserviceaccount.com \
  --role=roles/datastore.user \
  --condition='expression=resource.name=="projects/<project-id>/databases/(default)",title=default-database-only'
```

In CI, `gcp quota` lists only the service account's own jobs. The figure is a lower
bound, and it is not required by the publication gate.

## Configuration

Settings come from `.env.gcp`, which is git-ignored and created from
[`.env.gcp.example`](../.env.gcp.example). The process environment overrides the file.
Each command loads only the names its service needs: a BigQuery command never reads the
Firestore names, and the reverse.

| Name | Required | Validation |
| --- | --- | --- |
| `GOOGLE_CLOUD_PROJECT` | yes | a project ID |
| `GOOGLE_CLOUD_PROJECT_NUMBER` | yes | digits; compared with the real project on every hosted command |
| `GCP_AUTH_MODE` | no (`adc`) | `adc` or `workload-identity` |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | CI | full provider resource name; its project number must equal the configured one |
| `GCP_SERVICE_ACCOUNT` | CI | a service-account email in the configured project |
| `BIGQUERY_DATASET` | BigQuery | dataset ID |
| `BIGQUERY_LOCATION` | BigQuery | `EU`, `US` or a region; must match the dataset's real location |
| `BIGQUERY_MODE` | no (`sandbox`) | `sandbox` or `standard`; `standard` with `GCP_ALLOW_BILLING=false` is a conflict |
| `BIGQUERY_MAX_BYTES_BILLED` | no (10 MiB) | positive integer, at most 1 TiB |
| `FIRESTORE_DATABASE` | no (`(default)`) | database ID |
| `FIRESTORE_LOCATION` | Firestore | must match the database's real location |
| `GCS_BUCKET`, `GCS_LOCATION`, `BIGLAKE_CATALOG`, `PUBSUB_TOPIC` | no | validated; the services are inactive |
| `GCP_ALLOW_BILLING` | no (`false`) | `true` or `false`; an application policy |

`gcp check` validates everything without credentials or network access. It reports
which layer supplied each name, never values. It fails with exit 4 if `.env.gcp` contains
a credential-looking name such as `GOOGLE_APPLICATION_CREDENTIALS`, `*_TOKEN`, `*_KEY` or
`*PRIVATE*`, and reports only the name.

## Commands

```text
data-platform-lab gcp check                                  # settings only, no credentials
data-platform-lab gcp auth                                   # ADC, project identity, billing state
data-platform-lab gcp health [--service bigquery|firestore]  # read-only health
data-platform-lab gcp capabilities [--service ...] [--write-probes]
data-platform-lab gcp quota                                  # consumption, with basis

data-platform-lab bigquery inspect [--schemas]               # dataset, tables, rows, bytes, expiry
data-platform-lab bigquery query-plan --sql SQL [--params JSON]
data-platform-lab bigquery query --sql SQL [--params JSON] [--max-rows N] [--output FILE]
data-platform-lab bigquery publish PINS [--apply] [--essential] [--receipt FILE]
data-platform-lab bigquery verify PINS                       # read-only; exit 4 if expired
data-platform-lab bigquery publications                      # ledger, and whether each table exists

data-platform-lab firestore inspect [--counts]
data-platform-lab firestore query --collection C [--where FIELD OP JSON]... \
    [--order-by FIELD] [--descending] [--limit N] [--after DOCUMENT_ID]
data-platform-lab firestore publish PINS [--apply] [--essential] [--batch-size N]
data-platform-lab firestore verify PINS
```

`PINS` is `--dataset ID --catalog SHA256 --parquet SHA256 [--backend r2|cache]
[--cache-root DIR]`: an exact catalogue and Parquet pin, never an implicit latest.
`publish` without `--apply` prints the plan and needs no Google credentials.

Every command prints one JSON document. Exit codes: 0 success, 2 configuration or
arguments, 3 a Google Cloud API error (sanitised), 4 refused by policy or a failed probe.

Errors are sanitised. Google's messages quote principals, resource paths and SQL, so a
failure is reported as an operation, a fixed category, the HTTP status and Google's
reason code (`accessDenied`, `SERVICE_DISABLED`, `billingNotEnabled`, ...). The original
message is never shown.

## BigQuery adapter

Every statement goes through the same controls:

1. **Local Sandbox refusal.** In Sandbox mode, DML, transactions, `EXPORT DATA` and
   `LOAD DATA` are refused before any request, including when they follow comments.
2. **Dry run.** It is free and reports the statement type and processed-byte estimate.
   Read-only callers accept only `SELECT`. A statement type the Sandbox refuses, or an
   estimate above the ceiling, is refused before the job runs.
3. **Server ceiling.** The real job carries `maximum_bytes_billed`, so BigQuery itself
   fails a job rather than bill more. A caller may lower the ceiling for one query, never
   raise it.

Values are bound as query parameters (`@name` or `?`). Results are bounded (at most
10,000 rows; truncation is reported) or returned as Arrow over REST. Query caching is
off, so reported bytes are real. Each job carries `dpl` labels and reports its ID,
state, bytes processed and billed, slot milliseconds and duration. A dataset whose real
location differs from `BIGQUERY_LOCATION` is refused as an ambiguous target.

## Firestore adapter

`FirestoreAdapter` implements the same `DocumentSink` protocol as MongoDB, so the
document publication code is shared. The differences are explicit:

- **No server-side schema.** Firestore has no collection validator for server clients.
  The contract (the same JSON Schema used for MongoDB) is recorded in
  `dpl_contracts/<collection>` and enforced by the platform before writes and on
  read-back. The acceptance gate is reported as `contract`, never `validator`.
- **Document IDs.** The key-derived `_id` (for example `["PRT",2020]`) can contain
  characters Firestore forbids, so the document ID is its SHA-256 in hex. A read-back
  whose ID does not match its `_id` is rejected.
- **Atomicity.** Writes are idempotent `set`s in batches of at most 500. Each batch is
  atomic; a publication as a whole is not. A failed batch reports how many documents
  were already committed, and a replay converges.
- **Limits checked before writing:** documents up to 1 MiB (computed with Firestore's
  storage-size rules), nesting up to 20 levels, 64-bit integers, finite numbers, and no
  reserved `__*__` field names.
- **Reads are bounded** (at most 1,000 documents per page, cursor pagination by document
  ID), and no real-time listeners are opened. Filters on one field plus ordering use
  Firestore's automatic single-field indexes. An equality filter combined with a range on
  another field needs a composite index, and none are created.
- **Transactions:** read-modify-write through Firestore transactions, as exercised by the
  capability probe.
- **Ledger:** acceptance is written with `create`, so the same pin cannot be recorded
  twice.

## Capabilities: documented and verified

`gcp capabilities` runs probes against the hosted services. Its output puts each probe
next to the registry's evidence (`config providers`).

| Service | Probe | Result (local ADC, 2026-12-06) |
| --- | --- | --- |
| BigQuery | `SELECT 1`, named and positional parameters, dry run | verified, 0 bytes billed |
| BigQuery | byte ceiling (an `INFORMATION_SCHEMA` query under a 1 MiB ceiling) | refused locally: the dry run estimated 10 MiB |
| BigQuery | Arrow results (1,000 rows), `JSON_VALUE`, `SEARCH` function | verified |
| BigQuery | DML in the Sandbox | refused locally, as designed |
| BigQuery | dataset metadata | verified: `EU`, 60-day expiration |
| Firestore | database metadata, bounded read, `count()` | verified |
| Firestore | batch write and read, filters with ordering and cursor pages, nested maps and arrays, two transactions (with `--write-probes`) | verified; probe documents live in a fresh `dpl_probes/<run>/items` subcollection and are deleted |

BigQuery probes store nothing, because Sandbox storage is a lifetime allowance.

Registry entries ([`config/providers.py`](../python/src/data_platform_lab/config/providers.py)):

- **`bigquery`:** relational SQL, columnar analytics, JSON documents and full-text search
  (the `SEARCH` function) are verified. Transactions (no DML), Iceberg tables and
  document storage are unsupported.
- **`firestore`:** document store, JSON documents and transactions are verified. Change
  streams (listeners) are documented but unused. Relational SQL and full-text search are
  unsupported.
- **`gcs`, `biglake`, `pubsub`:** registered as **inactive**. Asking them for a
  capability fails, and they never appear in `providers_for`.

## Publication

Both services publish pinned Parquet tables from the curated archive. Before any write,
the project's billing state must read as `disabled` (writes fail closed otherwise), and
the target's storage figure must be known.

### BigQuery

[`google/publication.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/google/publication.py):

- **Table.** `<name>__<parquet sha256[:12]>` in `data_platform_lab`. New pins make a new
  table; an accepted table is never rewritten.
- **Write.** One load job from in-memory Parquet with explicit types, using
  `WRITE_EMPTY`, so BigQuery refuses to write into a table that holds data. No DML is
  ever used. Key columns are `REQUIRED`, so BigQuery itself rejects a NULL key.
- **Plan.** `publish` without `--apply` shows the columns, BigQuery's logical size of the
  rows (the pilot's estimate matched the stored size exactly) and the expiry policy.
- **Verification.** A separate client checks:
  - schema, with legacy type names normalised (BigQuery reads `INT64` back as `INTEGER`);
  - row count from metadata and from SQL;
  - key uniqueness and per-column NULL counts, in one aggregate query under the byte
    ceiling. BigQuery bills its 10 MiB minimum for it;
  - the content SHA-256 of every row, read through `tabledata.list`, which runs no query
    job and bills nothing;
  - the recorded expiry.
- **Acceptance.** The table is labelled `dpl-status=accepted` and its description holds
  its provenance. Acceptance is recorded in Firestore (`dpl_bigquery_publications`), not
  in BigQuery: a ledger table in the Sandbox would expire and could not take DML. The
  ledger is written with `create`, so a pin is accepted once.
- **Replays and recovery.** A replay re-verifies and reports `reused`. A table loaded by
  a run that failed before acceptance is verified and accepted as `recovered`.
- **Expiry.** Sandbox tables expire 60 days after creation. When the ledger names a table
  that no longer exists, `publish` refuses with exit 4 and `verify` reports `expired`. The
  table is **never recreated automatically**, and expiry does not restore the lifetime
  storage it used.
- **Quota gate.** The current storage lower bound plus the plan's logical bytes go
  through the shared thresholds.

### Firestore

The shared document publication ([`document/publication.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/document/publication.py))
with `FirestoreAdapter` as writer and a separate adapter as reader:

- collection `<name>__<parquet sha256[:12]>`;
- the contract is recorded in `dpl_contracts` and enforced by the platform;
- batched idempotent writes;
- count and content gates, then a `dpl_publications` ledger entry that also records the
  publication's estimated storage.

The quota gate needs a storage figure (see below). Daily operation counts cannot be
read, so they are reported as unknown.

### Pilots

| Service | Dataset | Pins | Result |
| --- | --- | --- | --- |
| BigQuery | `pt-gdp-population-revision.world_bank_wdi` | catalogue `cc551eab…17e6`, Parquet `46017fc3…b481` | `world_bank_wdi__46017fc30089`, 528 rows |
| Firestore | `pt-gdp-population-revision.rebenchmark_episodes` | catalogue `cc551eab…17e6`, Parquet `8f829129…02a4` | `rebenchmark_episodes__8f82912988f4`, 5 documents |

No other provider holds either table. `world_bank_wdi` is a mixed-type tabular source
with nullable floats. `rebenchmark_episodes` is semi-structured research metadata:
revision episodes with notes and source links.

The first BigQuery attempt loaded the table, but the schema gate failed on legacy type
names, so nothing was accepted. After the fix, the same command verified and accepted
the existing table (`recovered`) without a second load.

## Quotas and monitoring

The registry carries the documented limits with their sources: BigQuery storage (10 GiB,
lifetime) and query bytes (1 TiB per month), and the Firestore quotas above. `config quota`
applies the shared thresholds:

- 70%: `info`;
- 85%: no large or optional publications;
- 95%: no non-essential publications;
- unmeasured: `unknown`, never treated as zero.

`gcp quota` reports each figure with its basis:

| Figure | Source | Basis |
| --- | --- | --- |
| BigQuery `storage-lifetime` | `num_bytes` of the dataset's current tables | lower bound: expired and deleted tables still count but are no longer listed |
| BigQuery `query-bytes` | bytes billed by this principal's jobs this month (`jobs.list`) | lower bound: other principals' jobs are not listed |
| Firestore `document-reads`, `-writes`, `-deletes` | Cloud Monitoring | **unknown**: `timeSeries.list` returns HTTP 403 "This API method requires billing to be enabled" |
| Firestore `storage` | Cloud Monitoring, or else an estimate | estimated: the storage recorded with each publication, plus the platform's ledgers and contracts sized with Firestore's rules |
| Firestore `outbound-transfer` | not read | unknown |

Publication fails closed when a required figure is unknown. BigQuery requires
`storage-lifetime`; Firestore requires `storage`.

Firestore's daily operation counts are not required. Without billing, an exhausted free
quota makes Firestore refuse requests rather than bill. Paid monitoring is never enabled
just to get a number.

## Future services (inactive)

| Service | State | Blocker |
| --- | --- | --- |
| Cloud Storage | registered, inactive; adapter `GcsBlobStore`; `GCS_BUCKET` empty; no bucket exists | buckets need a billing account (the Always Free 5 GB-months apply only in `us-east1`, `us-west1` and `us-central1`, and only to a billed account) |
| Pub/Sub | registered, inactive; adapter `PubSubEventBroker`; `PUBSUB_TOPIC` empty; API not enabled | requires billing; Kafka remains the event broker |
| BigLake Iceberg REST catalogue | registered, inactive; investigation below; API not enabled | requires billing and a Cloud Storage bucket. The local PostgreSQL Iceberg catalogue stays in use, and existing Iceberg tables are not migrated |

These states were checked read-only on 2026-12-06:

- `gcloud services list --enabled`: `storage.googleapis.com` is enabled, as in every project. `pubsub.googleapis.com` and `biglake.googleapis.com` are not.
- `gcloud storage buckets list`: no buckets.

Nothing was enabled or created. The two adapters exist so that activation is a
configuration change rather than new code. Until then they run only against fakes
(`tests/test_gcp_inactive_services.py`), and the provider registry never offers an
inactive provider.

### Cloud Storage adapter

[`google/storage.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/google/storage.py) implements the
platform's `BlobStore`, with the same semantics as the S3 adapter:

- keys are validated (no absolute paths or traversal) and namespaced by an optional
  prefix;
- `put_bytes` replaces an existing object;
- listings are sorted and skip folder placeholders;
- a missing object raises `FileNotFoundError`, and other failures raise a `StorageError`
  that carries a fixed description, never the library's message.

`open_store` refuses while `GCS_BUCKET` is empty. Install the library with
`poetry install --extras gcs`.

### Pub/Sub adapter

[`google/pubsub.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/google/pubsub.py) implements the platform's
`EventBroker` over topics and subscriptions that already exist; it never creates either.
Pub/Sub differs from Kafka:

| Kafka | Pub/Sub adapter |
| --- | --- |
| consumer group | subscription `<topic>.<group_id>` |
| partition | always 0 |
| offset | the numeric message ID. A redelivery keeps it, so it identifies duplicates but does not order messages |
| key | the `dpl_key` attribute (base64url), so any bytes round-trip. Ordering keys are not used, so delivery order is not guaranteed |
| uncommitted offset | an unacknowledged message is redelivered after the subscription's ack deadline (at least once) |

`open_broker` refuses while `PUBSUB_TOPIC` is empty. Install the library with
`poetry install --extras pubsub`.

### BigLake investigation

Google renamed BigLake to **Lakehouse** in April 2026. The API, client libraries, CLI
commands and IAM names still use `biglake`, which is why the service list shows
`biglake.googleapis.com` titled "Lakehouse API".

Findings:

- **Prerequisites.** Google's setup guide starts with enabling billing and the BigLake
  API. Neither is done here, and enabling the API is itself provisioning, so it was not
  attempted.
- **Endpoint.** The Iceberg REST catalogue is at
  `https://biglake.googleapis.com/iceberg/v1/restcatalog`. Its warehouse is either a
  catalogue (`bl://projects/PROJECT/catalogs/CATALOG`) or a Cloud Storage bucket
  (`gs://…`). Either way the table data lives in Cloud Storage, so BigLake depends on a
  bucket, which needs billing too.
- **Client.** PyIceberg would use `type: rest` with Google authentication and two
  headers:
  - `x-goog-user-project`, which names the project charged for the calls;
  - `X-Iceberg-Access-Delegation`, for vended credentials.
- **Permissions.** The caller needs `serviceusage.services.use` on the project named in
  `x-goog-user-project`. That is the same permission the federated GitHub identity lacks
  (see [Authentication](#authentication)), so a hosted BigLake client would need either
  that grant or a principal that already holds it.
- **Migration.** None is planned. The platform's Iceberg tables stay in the local
  PostgreSQL SQL catalogue with Garage (S3) storage. A BigLake catalogue would hold new
  tables only, after the owner authorises billing, and no hosted catalogue is created and
  no paid table optimisation is enabled before then.

### Activation, if the owner authorises billing

Each step is an owner decision, taken in this order:

1. **Choose the region.** A bucket in `us-east1`, `us-west1` or `us-central1` stays
   inside the Always Free storage allowance. Data residency is EU for BigQuery and
   Firestore, so a US bucket is a deliberate trade-off.
2. **Create the resource** (bucket, topic or subscriptions) with the CLI, and set
   `GCS_BUCKET` or `PUBSUB_TOPIC`.
3. **Grant the service account the narrowest role:**
   - `roles/storage.objectUser` on the bucket only;
   - `roles/pubsub.publisher` on the topic and `roles/pubsub.subscriber` on the
     subscription.
4. **Set a budget alert.** It is a notification, not a spending cap.
5. **Verify.** Mark the provider `active` in the registry only after a hosted run
   verifies it.

## GitHub Actions

[`gcp-integration.yml`](../.github/workflows/gcp-integration.yml) runs on manual dispatch
from `main` only.

- **Read-only operations:** `health` (the default), `auth`, `bigquery`, `firestore`,
  `capabilities` (without write probes), `inspect` and `quota`.
- **Publication operations:** `bigquery-publish`, `bigquery-verify`, `firestore-publish`
  and `firestore-verify`. They take `dataset`, `catalog` and `parquet` inputs; publishing
  writes only with `apply`.
- **Fetching the source.** A step fetches the pinned Parquet table from R2 into the
  runner cache *before* any Google credential exists. It uses `DPL_CURATED_READ_*` if
  present, otherwise the curated keys. The Google step then reads only that cache, so R2
  and Google credentials never share a step.

- **Gate.** The `gate` job holds no credentials and refuses any other ref.
- **Order.** The `gcp` job installs the locked environment and runs `gcp check` before
  any credential exists, then authenticates with `google-github-actions/auth@v3`. It
  checks that the generated `gha-creds-*.json` is git-ignored, sets up gcloud, and runs
  the operation through the application adapters.
- **Isolation.** The job has `id-token: write`, a 20-minute timeout and the concurrency
  group `gcp-integration`. Checkout does not persist the Git token.
- **Reports.** Only the JSON reports from `$RUNNER_TEMP/gcp-reports` are uploaded, never
  the credential file. The step summary shows a `jq` digest of each report.

The workflow uses these repository variables (no secrets):

- `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_PROJECT_NUMBER`;
- `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`;
- `BIGQUERY_DATASET`, `BIGQUERY_LOCATION`, `BIGQUERY_MODE`, `BIGQUERY_MAX_BYTES_BILLED`;
- `FIRESTORE_DATABASE`, `FIRESTORE_LOCATION`;
- `GCP_ALLOW_BILLING`.

Run it with:

```bash
gh workflow run gcp-integration.yml --ref main -f operation=health
gh workflow run gcp-integration.yml --ref main -f operation=bigquery-verify \
  -f dataset=pt-gdp-population-revision.world_bank_wdi \
  -f catalog=cc551eab148aaac6c833f6c4a9922a255b1372c69ff8bf69b62c94dd6daf17e6 \
  -f parquet=46017fc300895d866218b54ccb488f940d0ba95d75e8f3baca7da0fa8db9b481
```

## Bootstrap runbook (idempotent)

For a fresh clone or to re-check the project. Each step reads first and acts only if
something is missing. Nothing here creates a project, a dataset or a database, or touches
billing. Commands are for bash (Linux, macOS, WSL or Git Bash). In PowerShell, set
variables as `$P = "..."` and use a backtick (`` ` ``) for line continuations.

```bash
P="<project-id>"
N="<project-number>"
SA="<service-account>@$P.iam.gserviceaccount.com"
POOL="<pool>"
PROVIDER="<provider>"
REPO=DiogoRibeiro7/data-platform-lab

# 1. Billing must be disabled. Stop here if it is not.
gcloud billing projects describe "$P" --format='value(billingEnabled)'   # expect False

# 2. APIs (enabling an already-enabled API is a no-op; all are free).
gcloud services list --enabled --project="$P" --format='value(config.name)' \
  | grep -E '^(bigquery|firestore|iam|iamcredentials|sts|cloudresourcemanager|cloudbilling)\.googleapis\.com$'
# Enable only what is missing, e.g.:
# gcloud services enable cloudresourcemanager.googleapis.com cloudbilling.googleapis.com --project="$P"

# 3. Existing data resources: verify, never create or recreate.
bq show --format=prettyjson "$P:data_platform_lab" | grep -E '"location"|ExpirationMs'
gcloud firestore databases describe --database='(default)' --project="$P" \
  --format='value(type,locationId,pointInTimeRecoveryEnablement)'

# 4. Federation: describe first; create only on NOT_FOUND.
gcloud iam workload-identity-pools describe "$POOL" --location=global --project="$P"
gcloud iam workload-identity-pools providers describe "$PROVIDER" --location=global \
  --workload-identity-pool="$POOL" --project="$P" --format='value(attributeCondition)'
# Repository and owner IDs are immutable; read them, never trust names:
gh api "repos/$REPO" --jq '.id, .owner.id'
# Update the condition only if it differs from the one documented above:
# gcloud iam workload-identity-pools providers update-oidc "$PROVIDER" --location=global \
#   --workload-identity-pool="$POOL" --project="$P" --attribute-condition="..."

# 5. Service account and its bindings (no keys, ever).
gcloud iam service-accounts describe "$SA" --project="$P" --format='value(email,disabled)'
gcloud iam service-accounts keys list --iam-account="$SA" --managed-by=user   # expect none
gcloud iam service-accounts get-iam-policy "$SA" --project="$P"   # workloadIdentityUser on the repository_id principalSet
gcloud projects get-iam-policy "$P" --flatten='bindings[].members' \
  --filter="bindings.members:$SA" --format='table(bindings.role)'
gcloud iam roles describe dplProjectMetadataReader --project="$P"   # resourcemanager.projects.get only

# 6. Repository variables: list names, set only what is missing (values are identifiers).
gh variable list --repo "$REPO" --json name --jq '.[].name'
# gh variable set GOOGLE_CLOUD_PROJECT --repo "$REPO" --body "$P"

# 7. Local and hosted verification.
cd python && poetry run data-platform-lab gcp check && poetry run data-platform-lab gcp health
gh workflow run gcp-integration.yml --ref main -f operation=health
```

## Blockers and manual actions

- **Hosted federation works without billing.** It was verified from `main` on 2026-12-06
  (see [Status](#status-2026-12-06)).
- **No read-only R2 token exists.** The workflow's fetch step falls back to the curated
  publisher keys. A token scoped to Object Read on the curated bucket, stored as
  `DPL_CURATED_READ_ACCESS_KEY_ID` and `DPL_CURATED_READ_SECRET_ACCESS_KEY`, would be
  used first.
- **Firestore daily operations are unmeasurable** without billing (Cloud Monitoring
  refuses `timeSeries.list`). They are reported as unknown; storage is estimated.
- **Hosted publication of new pins** needs the two scoped write grants under [IAM](#iam).
  They are an owner decision, not made here.
- **Pilot expiry:** `world_bank_wdi__46017fc30089` expires on 2027-02-04 and will not be
  recreated automatically.
- **Billing-gated, not provisioned:** Cloud Storage buckets, BigLake, Pub/Sub, Standard
  BigQuery (DML, streaming, Data Transfer Service), Firestore backups and point-in-time
  recovery.
