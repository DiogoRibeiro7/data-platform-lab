# Infrastructure inventory

What exists on 2026-12-06, by logical provider ID from `config/providers.py`. This page is public,
so it names no account, project, cluster, bucket, host or organisation identifiers. Those stay in
local environment files and GitHub settings, and will move to the private `data-platform` control
plane (see [ADR 0008](adr/0008-credentials-and-hosted-workflows.md)).

Status words:

- **configured**: settings exist locally and, where a workflow needs them, in GitHub.
- **verified locally**: a probe passed from an operator machine.
- **verified hosted**: a GitHub Actions run from `main` passed against the real service.
- **local**: Docker or embedded only; verified by CI integration workflows.
- **inactive**: an adapter exists but the service needs billing, which stays disabled.

## Hosted providers

| Provider ID | Technology | Category | Plan | Status | Evidence |
|---|---|---|---|---|---|
| `cloudflare-r2` | S3-compatible object storage | object storage | free tier | configured, verified hosted | `registry-ingestion` published to and read back from the curated archive on 2026-12-06; `gcp-integration` reads curated objects |
| `neon` | PostgreSQL | relational | free | configured, verified locally | no hosted workflow; operator-run publication and promotion |
| `tidb-starter` | TiDB (MySQL protocol) | relational | Starter (free) | configured, verified hosted (reader) | `tidb-verification` passed 2026-12-06; `tidb-publication` has never run hosted |
| `mongodb-atlas` | MongoDB | document | M0 (free) | configured, verified hosted | `mongodb-atlas` passed 2026-12-06; the registry still says `unverified`, fixed in #172 |
| `motherduck` | hosted DuckDB | analytical | Lite (free) | configured, verified locally | `motherduck` has never run hosted |
| `bigquery` | BigQuery Sandbox | analytical | Sandbox, billing disabled | configured, verified hosted | `gcp-integration` passed 2026-12-06 through Workload Identity Federation |
| `firestore` | Firestore Native | document | free quota, billing disabled | configured, verified hosted | `gcp-integration` passed 2026-12-06; usage figures unknown because Cloud Monitoring needs billing |
| `gcs` | Cloud Storage | object storage | needs billing | inactive | adapter and unit tests only |
| `biglake` | Iceberg REST catalogue | lakehouse catalogue | needs billing | inactive | not implemented; investigation in `docs/google-cloud.md` |
| `pubsub` | Pub/Sub | event broker | needs billing | inactive | adapter and unit tests only |

Google Cloud billing was read from the Billing API, not from an environment variable, during the
hosted runs on 2026-12-06: disabled.

## Local providers

| Provider | Used for | Verified by |
|---|---|---|
| DuckDB (embedded) | analytical engine, curation, archive reads | unit tests |
| SQLite (embedded) | educational analytics and warehouse | unit tests |
| PostgreSQL (Docker) | run metadata, dataset service, Iceberg SQL catalogue | `postgres-integration`, `iceberg-integration` |
| MongoDB (Docker, `mongodb` ID) | document publication tests | `mongodb-integration` |
| Garage (Docker) | S3-compatible object storage | `s3-integration`, `platform-recovery` |
| Kafka (Docker) | event broker | `kafka-integration`, `platform-recovery` |
| Apache Iceberg (PyIceberg, SQL catalogue) | analytical tables | `iceberg-integration` |

## Object storage layout

Two buckets on `cloudflare-r2`, owned by two repositories:

- The platform bucket holds handoff objects under `canonical/<dataset>/<sha256>/...` and the
  content-addressed curated archive under `research/curated/`, including the published research
  catalogue.
- The registry bucket (owned by `DiogoRibeiro7/data`) mirrors registry bytes under
  `sha256/<hash>` with `manifests/<commit>.json`, plus restricted copies under `restricted/`.

The same source bytes can exist in both under different keys. That is deliberate (the registry
mirror is a backup of the registry; the platform bucket holds verified handoffs), but the mirror
manifest has no schema version (see [blockers](blockers.md)).

## GitHub Actions configuration (names only)

Repository `data-platform-lab`, as listed by `gh secret list` and `gh variable list`:

| Kind | Names |
|---|---|
| Secrets | `DPL_CURATED_ACCESS_KEY_ID`, `DPL_CURATED_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID`, `MONGODB_ATLAS_CLIENT_ID`, `MONGODB_ATLAS_CLIENT_SECRET`, `MONGODB_USERNAME`, `MONGODB_PASSWORD`, `MOTHERDUCK_TOKEN`, `TIDB_HOST`, `TIDB_READER_USER`, `TIDB_READER_PASSWORD`, `TIDB_WRITER_USER`, `TIDB_WRITER_PASSWORD` |
| Variables | `DPL_CURATED_BUCKET`, `DPL_MIRROR_BUCKET`, `BIGQUERY_DATASET`, `BIGQUERY_LOCATION`, `BIGQUERY_MAX_BYTES_BILLED`, `BIGQUERY_MODE`, `FIRESTORE_DATABASE`, `FIRESTORE_LOCATION`, `GCP_ALLOW_BILLING`, `GCP_SERVICE_ACCOUNT`, `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_PROJECT_NUMBER`, `MONGODB_ATLAS_PROJECT_ID`, `MONGODB_CLUSTER`, `MONGODB_DATABASE`, `MONGODB_HOST`, `MOTHERDUCK_DATABASE`, `MOTHERDUCK_ORGANIZATION`, `MOTHERDUCK_SCHEMA`, `TIDB_DATABASE`, `TIDB_PORT` |

Referenced by workflows but not configured: `DPL_CURATED_ENDPOINT`, `DPL_CURATED_READ_ACCESS_KEY_ID`,
`DPL_CURATED_READ_SECRET_ACCESS_KEY`, `DPL_MIRROR_ACCESS_KEY_ID`, `DPL_MIRROR_SECRET_ACCESS_KEY`,
`DPL_MIRROR_ENDPOINT`, `DPL_DASHBOARD_READ_TOKEN`. The schedule gates
`DPL_RESEARCH_REFRESH_ENABLED`, `DPL_MOTHERDUCK_MONITORING_ENABLED`,
`DPL_MONGODB_MONITORING_ENABLED` and `DPL_TIDB_VERIFICATION_ENABLED` are unset, so no scheduled
hosted run fires.

Repository `data` holds `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` and `R2_BUCKET`
for its mirror and restricted-backup workflows.

## Hosted workflows in this repository

| Workflow | Trigger | Last `main` run | Moves to |
|---|---|---|---|
| `gcp-integration` | dispatch | success, 2026-12-06 | `data-platform` |
| `mongodb-atlas` | dispatch, weekly (gated off) | success, 2026-12-06 | `data-platform` |
| `tidb-verification` | dispatch, weekly (gated off) | success, 2026-12-06 | `data-platform` |
| `registry-ingestion` | push, pull request, dispatch | success, 2026-12-06 | `data-platform` (hosted part) |
| `tidb-publication` | dispatch | never run | `data-platform` |
| `motherduck` | dispatch, weekly (gated off) | never run | `data-platform` |
| `research-refresh` | dispatch, weekly (gated off) | never run; mirror credentials missing | `data-platform` |
| `economic-dashboard-handoff` | dispatch | never run; read credentials missing | `data-platform` |

None of these runs for pull requests with secrets: the hosted jobs are `workflow_dispatch` or
`schedule` on `main`, and the pull-request jobs of `registry-ingestion` read no secrets.

## Local environment files

`.env`, `.env.local`, `.env.r2`, `.env.neon`, `.env.tidb`, `.env.mongodb`, `.env.motherduck` and
`.env.gcp` exist on the operator machine and are ignored by Git; matching `*.example` templates
are tracked. Their contents were not read for this inventory.
