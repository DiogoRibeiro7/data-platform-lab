# Configuration and credentials

This page is the reference for how Data Platform Lab finds settings and credentials,
locally and in GitHub Actions. The code is in
[`python/src/data_platform_lab/config/`](../python/src/data_platform_lab/config/).

## Environment files

| File | Tracked | Purpose |
| --- | --- | --- |
| `.env.example` | yes | Explains the layering and marks the repository root |
| `.env.r2.example`, `.env.neon.example`, `.env.tidb.example`, `.env.mongodb.example`, `.env.motherduck.example`, `.env.gcp.example` | yes | Templates: names and safe defaults only |
| `.env` | no | Shared, non-sensitive defaults |
| `.env.r2`, `.env.neon`, `.env.tidb`, `.env.mongodb`, `.env.motherduck`, `.env.gcp` | no | One file per provider |
| `.env.local` | no | Machine-local overrides |

For each setting, a later layer overrides an earlier one:

1. `.env`
2. `.env.<provider>`, only for the providers the operation uses (R2 operations read
   `.env.r2`), in the order the operation requests them
3. `.env.local`
4. the process environment

Rules:

- **Only the names an operation needs are loaded.** Other assignments in the same
  file are parsed and then discarded, and nothing is written to `os.environ`.
- **Empty values count as unset**, so a blank placeholder never hides a lower layer.
- **Files are data, not shell scripts.** The parser accepts `KEY=VALUE` and
  `export KEY=VALUE`, comments, single-quoted literals and double-quoted values with
  `\"` and `\\` escapes.
  - It does not support interpolation, command substitution or multi-line values.
  - Duplicate keys, malformed lines and unterminated quotes are errors.
  - Quote a value that starts with `#`, contains quotes, or contains a space followed by `#`.
- **Files are found** in the directory named by `DPL_ENV_DIR`, or otherwise the
  nearest ancestor of the working directory that contains `.env.example`.
- **Tests read no files.** They inject an environment, and that environment reads
  files only if it names `DPL_ENV_DIR` itself.
- **Errors never contain values.** They name settings, files and line numbers, never
  values or fragments of values. Credentials are held in a `Secret` wrapper whose
  `repr`, `str` and format output are `***`.

To create a provider file, copy its template and fill in the values. Never commit the
copy: `.gitignore` excludes `.env` and `.env.*` and admits only `*.example`.

## Inspecting configuration without printing values

Run these from the repository root.

PowerShell or CMD:

```powershell
poetry -C python run data-platform-lab config files --provider r2 --provider neon
poetry -C python run data-platform-lab config check --role curated-read
poetry -C python run data-platform-lab config roles
poetry -C python run data-platform-lab config providers --capability relational-sql
poetry -C python run data-platform-lab config quota --measurements usage.json
```

In PowerShell, run `Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue` first
when a Conda or other virtual environment is active.

In CMD, run `set VIRTUAL_ENV=` first.

WSL2 (bash): use a clone on the Linux filesystem rather than `/mnt/<drive>`, then run
the same commands. `DPL_ENV_DIR=/path/to/env-files` points at files kept elsewhere.

`config check` exits 2 when something is wrong and prints only names:
`{"status": "invalid", "missing": [...], "invalid": [...]}`. Workflows use it to fail
before doing any work.

## Object-storage roles (Cloudflare R2)

Every operation asks for exactly one role. Roles never share credentials implicitly.

| Role | Used by | Location | Credentials (first complete pair wins) | Cloudflare token |
| --- | --- | --- | --- | --- |
| `raw-mirror-read` | `raw-data`, `raw-inventory`, `generic-curate --backend r2`, `research-refresh apply` | `DPL_MIRROR_BUCKET`, `DPL_MIRROR_ENDPOINT` | `DPL_MIRROR_ACCESS_KEY_ID` / `DPL_MIRROR_SECRET_ACCESS_KEY` | Object Read, mirror bucket only |
| `curated-read` | `research-data list/search/load/resolve --backend r2`, `partitioned-data` reads, refresh `verify` | `DPL_CURATED_BUCKET`, `DPL_CURATED_ENDPOINT`, key prefix `research/curated` | `DPL_CURATED_READ_ACCESS_KEY_ID` / `..._SECRET_ACCESS_KEY`, then the publisher pair (reported `least_privilege: false`) | Object Read, curated bucket only |
| `curated-publish` | `research-data archive-* --apply`, `partitioned-data archive --apply`, refresh `apply` | as `curated-read` | `DPL_CURATED_ACCESS_KEY_ID` / `DPL_CURATED_SECRET_ACCESS_KEY` | Object Read & Write, curated bucket only |

Resolution details:

- **Endpoint.** When no endpoint is set, `R2_ACCOUNT_ID` derives
  `https://<account>.r2.cloudflarestorage.com`. An explicit endpoint that names a
  different account from `R2_ACCOUNT_ID` is rejected.
- **Command-line flags.** `--r2-bucket` and `--r2-endpoint` override the settings.
- **Half-set key pairs.** Setting only one name of a pair is an error. Resolution never
  falls through to broader credentials.
- **Shape checks.** Before any client is built, these values are checked:
  - access key IDs are 32 hex characters and secrets 64;
  - bucket names are valid R2 names;
  - endpoints are R2 endpoints.
- **Retries.** The S3 adapter retries transient failures at most 5 times in total
  (botocore standard mode). Integrity checks above it never retry silently.

The current deployment uses two buckets; its settings name them:

| Bucket | Owner | Contents |
| --- | --- | --- |
| `<curated-bucket>` (`DPL_CURATED_BUCKET`) | this repository | ONS raw bytes, the GDP raw batch and the curated research archive under `research/curated/` |
| `<mirror-bucket>` (`DPL_MIRROR_BUCKET`) | [DiogoRibeiro7/data](https://github.com/DiogoRibeiro7/data) | the registry's raw mirror |

### What R2 permissions can and cannot isolate

R2 API tokens for the S3 API are scoped to **whole buckets**: *Object Read* or *Object
Read & Write* on one or more buckets. There is no long-lived prefix scope. As a result:

- The `curated-publish` token for the curated bucket can also overwrite or delete the
  ONS and GDP raw prefixes in the same bucket. Isolation between those prefixes rests on
  code (content-addressed immutable writes, refusal to replace differing bytes) and on
  keeping the token on `main` only, not on Cloudflare.
- A `curated-read` token can read the raw prefixes of the same bucket.
- Cloudflare's temporary credentials can be limited to prefixes, but they carry a session
  token. The platform rejects session tokens (`AWS_SESSION_TOKEN`), because short-lived
  credentials cannot be stored as repository secrets.
- Full isolation therefore needs a separate bucket. This change does not create one. If
  the raw prefixes ever need protection from curated publishers, move the curated archive
  to its own bucket and set `DPL_CURATED_BUCKET`.

### Legacy names (backward compatible)

| Legacy | Canonical | Accepted where |
| --- | --- | --- |
| `DPL_S3_BUCKET`, `DPL_S3_ENDPOINT_URL` | `DPL_CURATED_BUCKET`, `DPL_CURATED_ENDPOINT` | curated roles, when the canonical names are unset |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | the role's own pair | process environment only, never from files; refused together with `AWS_SESSION_TOKEN`; disabled for `research-refresh` and for `config check --no-legacy` |
| `CLOUDFLARE_ACCESS_KEY_ID`, `CLOUDFLARE_SECRET_ACCESS_KEY`, `CLOUDFLARE_JURISDICTION_ENDPOINT` (older local `.env.local`) | `DPL_CURATED_*` in `.env.r2` | not read; copy the values into `.env.r2` |

`config check` lists any legacy names it used under `legacy_settings`. Hosted workflows
pass `--no-legacy`.

The ONS commands with `--backend s3` (`storage`, `ons-pay-*`) are unchanged. They still
use the AWS SDK credential chain, as described in [cloudflare-r2.md](cloudflare-r2.md).

### Cloudflare tokens to create

Create these under **R2 > Manage R2 API tokens**. Never paste the values into a
terminal command or a file other than the git-ignored env file.

1. **Curated publisher.** Object Read & Write, the curated bucket. Goes into
   `.env.r2` and the platform's Actions secrets.
2. **Curated reader** (recommended). Object Read, the curated bucket. Goes into
   `.env.r2` and the platform's Actions secrets.
3. **Mirror reader.** Object Read, the mirror bucket. Goes into `.env.r2` and the
   platform's Actions secrets. The registry's own read & write token stays in the
   registry repository.

## GitHub Actions configuration

Set values with `gh secret set NAME` and `gh variable set NAME`, from a prompt and
without echoing them. Do not upload a whole env file.
`gh secret set --env-file FILE` uploads every assignment in the file, so use it only
for a file built for that purpose whose names you have checked.

| Name | Kind | Workflows |
| --- | --- | --- |
| `R2_ACCOUNT_ID` | secret | registry-ingestion, research-refresh |
| `DPL_CURATED_BUCKET` | variable | registry-ingestion, research-refresh |
| `DPL_CURATED_ACCESS_KEY_ID`, `DPL_CURATED_SECRET_ACCESS_KEY` | secret | publishing steps only |
| `DPL_CURATED_READ_ACCESS_KEY_ID`, `DPL_CURATED_READ_SECRET_ACCESS_KEY` | secret (optional) | read-back and verify steps |
| `DPL_MIRROR_BUCKET` | variable | research-refresh |
| `DPL_MIRROR_ACCESS_KEY_ID`, `DPL_MIRROR_SECRET_ACCESS_KEY` | secret | research-refresh `apply` |
| `DPL_CURATED_ENDPOINT`, `DPL_MIRROR_ENDPOINT` | secret (optional) | only for a non-default jurisdiction |
| `TIDB_HOST`, `TIDB_READER_USER`, `TIDB_READER_PASSWORD` | secret | tidb-verification, tidb-publication |
| `TIDB_WRITER_USER`, `TIDB_WRITER_PASSWORD` | secret | tidb-publication publish job only |
| `TIDB_PORT`, `TIDB_DATABASE` | variable | tidb-verification, tidb-publication |
| `MONGODB_USERNAME`, `MONGODB_PASSWORD` | secret | mongodb-atlas `atlas` job only |
| `MONGODB_ATLAS_CLIENT_ID`, `MONGODB_ATLAS_CLIENT_SECRET` | secret | mongodb-atlas `atlas` job only |
| `MONGODB_HOST`, `MONGODB_DATABASE`, `MONGODB_CLUSTER`, `MONGODB_ATLAS_PROJECT_ID` | variable | mongodb-atlas |
| `MOTHERDUCK_TOKEN` | secret | motherduck `motherduck` job only |
| `MOTHERDUCK_ORGANIZATION`, `MOTHERDUCK_DATABASE`, `MOTHERDUCK_SCHEMA` | variable | motherduck |
| `DPL_MOTHERDUCK_MONITORING_ENABLED` | variable (optional) | motherduck weekly quota check |
| `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_PROJECT_NUMBER`, `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT` | variable | gcp-integration |
| `BIGQUERY_DATASET`, `BIGQUERY_LOCATION`, `BIGQUERY_MODE`, `BIGQUERY_MAX_BYTES_BILLED` | variable | gcp-integration |
| `FIRESTORE_DATABASE`, `FIRESTORE_LOCATION`, `GCP_ALLOW_BILLING` | variable | gcp-integration |

The TiDB administrator (`TIDB_USER`, `TIDB_PASSWORD`) is never uploaded. See
[tidb.md](tidb.md) for its roles and workflows.

MongoDB uses one database user, so there is no reader or writer copy. The connection
string is built at runtime from its parts and is never uploaded, not even the
`${...}` template in `.env.mongodb`. See [mongodb-atlas.md](mongodb-atlas.md).

MotherDuck uses one access token. The `md:` URI is built at runtime and never carries
the token, which goes only into the DuckDB connection configuration. Upload the token
itself, never its name or a URI. See [motherduck.md](motherduck.md).

Google Cloud has no secrets at all. Locally, credentials come from Application Default
Credentials (`gcloud auth application-default login`), which gcloud keeps outside the
repository. In GitHub Actions, Workload Identity Federation exchanges the job's OIDC
token for a short-lived credential. Only the repository, its owner, `main`, manual
dispatch and the `gcp-integration` workflow are accepted, matched by immutable ID or
exact path. `.env.gcp` holds identifiers and policy only: `gcp check` exits 4 if it
contains a credential-looking name, and service-account key files are refused at
runtime. See [google-cloud.md](google-cloud.md).

How the workflows use them:

- **Pull requests** run previews only and never reference a secret.
- **Publication** runs only on `main`:
  - registry-ingestion publishes on a push to `main`, or on a manual run from `main`
    with `publish` ticked;
  - research-refresh `apply` runs from `main` only.
- **One writer.** Every publishing run shares the concurrency group
  `r2-curated-archive-writer`.
- **Read-back before acceptance.** After publishing, a separate process with an empty
  cache resolves every table by exact pins and checks its SHA-256. Only then is the
  job reported as accepted.

GitHub secret scanning and push protection are enabled on the repository. The
[secret-scan workflow](../.github/workflows/secret-scan.yml) runs a pinned,
checksum-verified gitleaks over each change's commits. The pre-commit hook does the same
locally. `python/tests/test_env_templates.py` fails if any env file other than a template
is tracked, or if a template holds a value.

## Providers, capabilities and free-tier quotas

`config providers` lists each supplier's service with evidence for every capability:

| Evidence | Meaning |
| --- | --- |
| `documented` | the supplier documents it; not yet exercised here |
| `verified` | a live check in this repository exercised it |
| `unsupported` or `unknown` | asking for it fails explicitly |

Quotas are the documented free-tier limits, each with its source URL. Where a supplier
writes "GB" without saying decimal or binary, the smaller decimal value is used.

`config quota --measurements usage.json` compares measured use with the limits. The
measurements file is a JSON list of
`{"provider", "metric", "value", "unit", "method", "measured_at", "basis"}` objects.

`basis` records how a figure was obtained:

| Basis | Meaning | Example |
| --- | --- | --- |
| `measured` | the provider's figure for the whole quota scope | `cf r2 buckets metrics list` for R2 storage |
| `lower-bound` | a measured part of the scope; true use may be higher | `pg_database_size` on one Neon branch |
| `estimated` | derived, not observed | |

| Measured use | Action |
| --- | --- |
| below 70% of the limit | `ok` |
| 70% or more | `info` |
| 85% or more | `restrict-large`: no large or optional publications |
| 95% or more | `stop-non-essential`: no non-essential publications |
| not measured | `unknown`: never treated as zero |

A large publication also needs every relevant quota to be `measured` below 85%. An
unknown, lower-bound or estimated figure does not establish that capacity exists, so
such a publication is restricted until the figure is measured.
