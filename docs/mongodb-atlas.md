# MongoDB Atlas (Free/M0)

The lab uses one existing Atlas cluster, `dpl-mongodb`, on the Free (M0) tier, with
database `data_platform_lab` and one database user. It publishes pinned tables from the
curated archive as validated documents. It also probes what the Free tier offers and
reports free-tier consumption. The code is in
[`python/src/data_platform_lab/mongodb/`](../python/src/data_platform_lab/mongodb/) and
[`documents/`](../python/src/data_platform_lab/documents/).

The local, disposable MongoDB used by the ONS pay serving demo is separate and unchanged:
see [ons-pay-portable-publishing.md](ons-pay-portable-publishing.md) and the
`mongodb-integration` workflow. That workflow's test guard still accepts only
credential-free loopback URIs, so no local test suite can reach Atlas.

## Status (2026-12-06)

| Check | Result |
| --- | --- |
| Settings resolve (`mongodb check`) | passed: SRV host, TLS, database `data_platform_lab` |
| DNS, TLS and network access to the cluster | passed: the server answered the authentication step |
| Authentication (`mongodb connect`) | **failed: Atlas code 8000, authentication failed** |
| Pilot plan from the pinned Parquet (`mongodb publish`, preview) | passed: 1,023 documents, content `057996b8…` |
| BSON round trip of every pilot document, offline | passed: 0 schema violations; read-back SHA-256 equals the plan |
| Capabilities, publication, reconciliation, quota on the hosted cluster | not run (blocked by authentication) |

No capability is marked *verified* in the registry until it has been tested against the
hosted cluster. [Remaining setup](#remaining-setup) lists the steps.

## Spending guard

M0 is free and has no billing. Never upgrade the tier, enable backup, or add search
nodes. Hosted writes (`capabilities` and `publish --apply`) first read the cluster through
the Atlas Administration API. They refuse to run unless the API reports instance size `M0`
for the host they are about to connect to, and the cluster is not paused. The database
driver alone cannot prove the tier, so writes are refused when the API is not configured.

## Configuration

`.env.mongodb` (git-ignored; template [`.env.mongodb.example`](../.env.mongodb.example)):

| Name | Purpose |
| --- | --- |
| `MONGODB_HOST` | SRV host, `<cluster>.<id>.mongodb.net` (no scheme or credentials) |
| `MONGODB_USERNAME`, `MONGODB_PASSWORD` | the one database user; URL-encoded at runtime |
| `MONGODB_DATABASE` | required; `admin`, `local` and `config` are refused |
| `MONGODB_CLUSTER` | cluster name; sent as `appName` and used for the API |
| `MONGODB_CONNECT_TIMEOUT_MS`, `MONGODB_SOCKET_TIMEOUT_MS`, `MONGODB_MAX_POOL_SIZE` | driver limits |
| `MONGODB_URI` | optional. A `${...}` template is documentation only and never used |
| `MONGODB_ATLAS_PROJECT_ID`, `MONGODB_ATLAS_CLIENT_ID`, `MONGODB_ATLAS_CLIENT_SECRET` | Administration API service account |

The connection string is built in memory, `mongodb+srv://<user>:<password>@<host>/`, with
both credentials URL-encoded. It is never stored, uploaded or printed.

Precedence is fixed:

1. `MONGODB_HOST` + `MONGODB_USERNAME` + `MONGODB_PASSWORD`;
2. a literal (non-template) `MONGODB_URI`;
3. the legacy `ONS_PAY_MONGODB_URI`.

`ONS_PAY_MONGODB_DATABASE` is accepted as a legacy database name.

Every source that is set must agree on the host, the user and the database. A
disagreement is rejected and names the settings involved; nothing is chosen silently.
Atlas hosts must use TLS (`mongodb+srv`, or `tls=true`). Hosts that are neither Atlas nor
loopback are refused.

## Local setup

1. Copy the template and fill in the values. Never commit the copy.
   - PowerShell: `Copy-Item .env.mongodb.example .env.mongodb`
   - CMD: `copy .env.mongodb.example .env.mongodb`
   - WSL: `cp .env.mongodb.example .env.mongodb`
2. Install the driver: `poetry -C python install --extras mongodb`.
3. Check the settings without connecting, then connect:

   ```text
   poetry -C python run data-platform-lab mongodb check
   poetry -C python run data-platform-lab mongodb connect
   ```

Shell notes:

- **PowerShell:** run `Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue` first
  when a Conda or other environment is active.
- **CMD:** run `set VIRTUAL_ENV=` first.
- **WSL:** work in a clone on the Linux filesystem, and copy `.env.mongodb` there or point
  `DPL_ENV_DIR` at its directory.

Your own address must be in the project's IP access list (Atlas UI → Network Access).
Prefer a temporary entry. `mongodb access grant --ip <your address> --minutes 60` adds one
when the service account is configured.

## Commands

Every command prints one JSON document with no host, user, password or connection
string.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | success |
| 2 | configuration |
| 3 | database or Atlas API error (a code and a fixed category, never server text) |
| 4 | rejected: tier or quota gate, acceptance gate, or an unsafe request |

| Command | Writes | Purpose |
| --- | --- | --- |
| `mongodb check` | no | validate settings; no connection |
| `mongodb connect` | no | ping, server version, replica set, roles (`role@db`), round trip |
| `mongodb tier` | no | API: instance size, state, version, host match, access-list counts |
| `mongodb access grant\|revoke --ip A [--minutes N]` | network | one public address, expiring after 5 to 360 minutes |
| `mongodb capabilities [--search]` | probes | documented versus verified capabilities |
| `mongodb inspect` | no | collections, counts, sizes, indexes, validators, publications |
| `mongodb quota` | no | free-tier figures a database login can observe |
| `mongodb publish --dataset --catalog --parquet [--apply]` | yes | preview, or publish one pinned table |
| `mongodb reconcile --dataset --catalog --parquet` | no | re-verify an accepted publication |

## Document contracts and publication

A *document contract* is derived from the pinned table's columns and key (see
[`documents/contracts.py`](../python/src/data_platform_lab/documents/contracts.py)):

- `_id` is the JSON array of the key values, for example `["AUT",1995]`. It is stable,
  unique and reversible, so a replay replaces documents rather than duplicating them.
- Each column becomes a field with its BSON type:
  - `VARCHAR` → string;
  - `SMALLINT` → int;
  - `INTEGER` and `BIGINT` → int or long;
  - `DOUBLE` → double;
  - `BOOLEAN` → bool;
  - `DATE` and `TIMESTAMP` → date. A `DATE` is stored at midnight UTC.
- Non-key fields may be null. Extra fields are refused.
- The collection is created with a `$jsonSchema` validator, `validationLevel: strict` and
  `validationAction: error`.

Publication (see [`documents/publication.py`](../python/src/data_platform_lab/documents/publication.py))
works in four steps:

1. **Content-addressed collection.** Data goes to `<table>__<parquet sha256[:12]>`, so a new
   vintage is a new collection. An existing collection must carry an identical validator.
2. **Idempotent writes.** Unordered bulk `ReplaceOne` upserts by `_id`, in batches of at
   most 1,000. A replay, or a resumed partial run, converges on the same documents.
   Nothing is deleted: a collection that holds documents outside the source is refused,
   not cleaned.
3. **Verification by a separate client.** Three gates must pass: the validator equals the
   contract, the document count equals the source, and a canonical SHA-256 of every
   document read back equals the source's.
4. **Ledger.** Only then is `dpl_publications` written (`_id = <dataset>@<parquet sha256>`).
   The verifying client must also see that entry. A replay of accepted content
   re-verifies and reports `reused`.

The receipt (`--receipt`) records:

- the pins and content SHA-256;
- the gates;
- the tier evidence;
- the quota-gate assessments;
- the server version.

`mongodb reconcile` repeats the gates from a fresh process and fails with exit 4 on any
drift.

The same contract and publication code work with any store that implements `DocumentSink`.
`MongoDocumentStore` is the PyMongo implementation.

### Pilot

The pilot is `gdp-resilience.country_economy_year`, read from the curated archive with
exact pins. No new external data is fetched.

| Item | Value |
| --- | --- |
| Catalogue | `a015be95b133b5e9015c6add818d174011d5e9da0535a1816c18839895b2382a` |
| Parquet | `0c70515b85fc1d1535afeeae452cc4f67bf649c73b93c942c63453b085e7d1a4` |
| Key | `country_iso3`, `year` |
| Documents | 1,023 (28 fields) |
| Content SHA-256 | `057996b83c211852ffab3f0a684dcdc6f7103dfed74b6a065b51189c2ab1d353` |
| Collection | `country_economy_year__0c70515b85fc` |
| Size | about 0.92 MB of BSON (about 0.2% of the 0.5 GB allowance) |

```text
poetry -C python run data-platform-lab mongodb publish ^
  --dataset gdp-resilience.country_economy_year ^
  --catalog a015be95b133b5e9015c6add818d174011d5e9da0535a1816c18839895b2382a ^
  --parquet 0c70515b85fc1d1535afeeae452cc4f67bf649c73b93c942c63453b085e7d1a4 ^
  --backend r2 --apply --receipt reports/mongodb-receipt.json
```

The example uses CMD line continuations. Use a backtick in PowerShell and `\` in WSL.

## Capabilities: documented and verified

`config providers` gives the registry's evidence (`mongodb-atlas`). `mongodb capabilities`
runs the probes.

Probes write only to `dpl_probe_*` collections and drop them when the run ends. Every
vector is synthetic, and no embedding service is called.

| Capability | Probe | What it checks |
| --- | --- | --- |
| document-store | `crud`, `json-schema-validation` | insert, find, update and delete; a `$jsonSchema` validator refuses an invalid document (code 121) |
| json-documents | `aggregation` | `$match`, `$group` and `$sort` |
| transactions | `multi-document` | a committed two-document transaction; an aborted one leaves nothing |
| change-streams | `change-stream` | an insert yields an event with a resume token |
| full-text-search | `text-index`, `atlas-search` (opt-in) | a classic text index; an Atlas Search index serving `$search` |
| vector-storage | `double-arrays` | 32 synthetic 8-dimensional vectors round-trip exactly |
| vector-similarity | `aggregation-cosine` | exact cosine top-5 in an aggregation pipeline, equal to Python's to 1e-9 |
| vector-index | `atlas-vector-search` (opt-in) | `$vectorSearch` through a vector index, top-1 exact |

Investigation notes:

- **Full-text search.** Classic text indexes cost no search-index slot. Atlas Search gives
  relevance-ranked `$search`, but on M0 it shares a limit of **three** search and vector
  indexes. `--search` checks the count first. Each search probe creates one index, uses
  it, and drops it.
- **Vector search.** Atlas Vector Search counts against the same three slots. For small
  collections, an exact cosine in an aggregation pipeline needs no index. M0 allows at
  most 50 aggregation stages; the pipeline uses three.
- **Change streams.** These are available because every Atlas cluster is a replica set.
  The probe opens a stream, inserts one document and reads the event within 15 seconds.
- **Not available on M0:** server-side JavaScript, `serverStatus`, and paid backup or
  search nodes. The relational SQL capability is recorded as *unsupported*.

## Free-tier quotas

Source: [Atlas Free and shared limits](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/),
[Atlas Search limits](https://www.mongodb.com/docs/atlas/atlas-search/limitations/).

| Metric | Limit | How `mongodb quota` measures it |
| --- | --- | --- |
| storage | 0.5 GB | `dbStats` `dataSize + indexSize` over listable databases (*estimated*: Atlas uses its own accounting) |
| databases / collections | 100 / 500 | counted (*measured* with a cluster-wide role, otherwise a *lower bound*) |
| search-indexes | 3 | `$listSearchIndexes` over listable collections |
| connections | 500 | *unknown*: `serverStatus` is unavailable on M0 (see the Atlas UI) |
| operations-per-second | 100 | *unknown* |
| data transfer in / out | 10 GB each per rolling 7 days | *unknown* (Atlas UI only) |

Thresholds are the platform's: 70% info, 85% refuse large or optional publications, 95%
refuse non-essential publications. Unknown is never treated as zero. A large
publication needs *measured* capacity, so the estimated storage figure never authorises
one.

## GitHub Actions

Workflow [`mongodb-atlas.yml`](../.github/workflows/mongodb-atlas.yml) is manual. It can
also run a weekly quota report when the variable `DPL_MONGODB_MONITORING_ENABLED` is
`true`. It never runs for pull requests.

**Jobs:**

- The `plan` job previews a publication with no MongoDB or Atlas credentials.
- The `atlas` job holds the credentials and runs only from `main`, in one concurrency
  group. In order, it:
  1. checks the settings and the tier;
  2. adds the runner's single public address with a 30-minute Atlas-side expiry;
  3. waits for the entry to apply;
  4. runs the operation: `connectivity`, `capabilities`, `inspect`, `quota`, `publish`
     (then an independent `reconcile`) or `reconcile`;
  5. removes the address again, even after a failure.
- Without the service-account secrets, the job stops before any network change. It never
  creates `0.0.0.0/0`.

**Repository configuration:**

- Secrets: `MONGODB_USERNAME`, `MONGODB_PASSWORD`, `MONGODB_ATLAS_CLIENT_ID` and
  `MONGODB_ATLAS_CLIENT_SECRET`.
- Variables: `MONGODB_HOST`, `MONGODB_DATABASE`, `MONGODB_CLUSTER` and
  `MONGODB_ATLAS_PROJECT_ID`.
- No URI is uploaded. Set each secret from standard input, never as a command-line
  argument and never with `--env-file`:

  ```text
  gh secret set MONGODB_PASSWORD < file-holding-only-that-value
  ```

## Remaining setup

1. **Fix database authentication.** The cluster rejects the user name and password in
   `.env.mongodb` (code 8000). In the Atlas UI, open Database Access, then the user named
   in `MONGODB_USERNAME`, then *Edit*:
   - confirm the authentication database is `admin`;
   - confirm the user may access `dpl-mongodb` (or all clusters);
   - set the password to the value already in `.env.mongodb`, which keeps the local value.

   If the file holds the wrong value instead, correct the file and upload the secret again.
   Then run `mongodb connect`.
2. **Create the Administration API service account.** In Atlas, open Organization, then
   Access Manager, then Applications, then *Service Accounts*, then *Create*. Then:
   - add it to the project with only *Project Read Only* and *Project Network Access
     Manager*;
   - store the client ID and secret in `.env.mongodb`, and the 24-character project ID
     (Project Settings) as `MONGODB_ATLAS_PROJECT_ID`.

   If the organization requires an IP access list for the Administration API, GitHub
   runners (which change address) cannot use it. Leave that requirement off, or run hosted
   writes locally. Then run `mongodb tier`.
3. Upload `MONGODB_ATLAS_CLIENT_ID` and `MONGODB_ATLAS_CLIENT_SECRET` as secrets and
   `MONGODB_ATLAS_PROJECT_ID` as a variable.
4. Run, in order:
   1. `mongodb capabilities --search`;
   2. the pilot `publish --apply`;
   3. `mongodb reconcile`;
   4. `mongodb quota`.

   Then record each passing probe as *verified* in the registry.
