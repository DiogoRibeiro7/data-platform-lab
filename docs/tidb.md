# TiDB Cloud Starter

TiDB Cloud Starter is a MySQL-compatible, distributed SQL service. The platform uses it
for relational serving, its TiFlash columnar replicas, JSON, vector search and full-text
search. Neon stays the primary PostgreSQL service. TiDB holds only content-addressed
copies of tables that are already verified in the curated R2 archive.

The code is in data-platform-connectors (v0.2.1), which the lab installs:

- [`relational/tidb/settings.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/relational/tidb/settings.py): settings and roles;
- [`relational/mysql/`](https://github.com/DiogoRibeiro7/data-platform-connectors/tree/v0.2.1/src/data_platform_connectors/relational/mysql): the PyMySQL client and Parquet
  publication;
- [`relational/tidb/`](https://github.com/DiogoRibeiro7/data-platform-connectors/tree/v0.2.1/src/data_platform_connectors/relational/tidb) and [`cli/tidb.py`](https://github.com/DiogoRibeiro7/data-platform-connectors/blob/v0.2.1/src/data_platform_connectors/cli/tidb.py): probes,
  vectors, quota, identities and the CLI.

## Spending guard ($0)

The instance runs on the free allowance. Its monthly spending limit is **$0**, set in the
TiDB Cloud console.

- Keep the limit at $0, and do not add a payment method.
- Do not create more instances without explicit approval.
- When the free request units run out, TiDB refuses new connections; it does not bill.
  Nothing in this repository raises the limit.

| Fact | Value |
| --- | --- |
| Region | an AWS region, recorded only in the private deployment inventory |
| Version | `8.0.11-TiDB-v8.5.3-serverless` |
| Database | `data_platform_lab` |
| TLS | TLS 1.3, certificate and host name verified against the system trust store |

## Identities

| Role | User | Privileges on `data_platform_lab.*` | Used by | Stored |
| --- | --- | --- | --- | --- |
| admin | `<prefix>.root` | cluster administrator | `tidb identities` only, locally | `.env.tidb` only, never GitHub |
| writer | `<prefix>.dpl_writer` | `SELECT, INSERT, CREATE, ALTER, INDEX` | publication | `.env.tidb`, GitHub secrets |
| reader | `<prefix>.dpl_reader` | `SELECT` | verification, consumers | `.env.tidb`, GitHub secrets |

The writer has no `UPDATE`, `DELETE` or `DROP`, so it cannot rewrite or remove accepted
data. TiDB does not enforce `START TRANSACTION READ ONLY`. The reader is therefore
read-only through its privileges; the client's statement allow-list is a second guard. The
`reader-cannot-write` probe confirms that the server refuses a reader write (MySQL error
1142).

Roles never fall back to one another. A job without the writer pair fails; it never borrows
the administrator.

## Local setup

1. Copy the template and fill in the host and the administrator. Never commit the copy.
   - PowerShell: `Copy-Item .env.tidb.example .env.tidb`
   - CMD: `copy .env.tidb.example .env.tidb`
   - WSL: `cp .env.tidb.example .env.tidb`

   Use the public endpoint (`gateway01.<region>.prod.aws.tidbcloud.com`), port 4000,
   `TIDB_DATABASE=data_platform_lab` and both TLS flags `true`. Leave `TIDB_CA_PATH` empty
   to use the system trust store. On Linux and WSL that store is
   `/etc/ssl/certs/ca-certificates.crt`; on Windows, Python loads the Windows certificate
   store.
2. Install the driver: `poetry -C python install --extras tidb`.
3. Plan the identities, then create them:

   ```text
   poetry -C python run data-platform-lab tidb identities
   poetry -C python run data-platform-lab tidb identities --apply
   ```

   This creates the database if it is missing, then creates `dpl_writer` and `dpl_reader`
   with the prefix taken from the administrator. Their generated passwords are written to
   `.env.tidb` before the users are created, and are never printed. Then it logs in as each
   identity and checks its exact privileges. A rerun changes nothing. `--rotate writer`
   (or `reader`) sets a new password.

Shell notes:

- **PowerShell:** run `Remove-Item Env:VIRTUAL_ENV -ErrorAction SilentlyContinue` first
  when a Conda or other environment is active.
- **CMD:** run `set VIRTUAL_ENV=` first.
- **WSL:** work in a clone on the Linux filesystem, not under `/mnt/<drive>`. Copy
  `.env.tidb` there, or point `DPL_ENV_DIR` at the directory that holds it.

## Commands

Every command prints one JSON document with no host, user prefix, password or connection
string. Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | success |
| 2 | configuration |
| 3 | database error (an error number and category, never server text) |
| 4 | rejected: an acceptance gate, the quota gate or an unsafe request |

| Command | Identity | Purpose |
| --- | --- | --- |
| `tidb check --role R` | none | validate settings; no connection |
| `tidb connect --role R` | R | TLS version, server version, privileges, round trip |
| `tidb identities [--apply] [--rotate R]` | admin | database and job identities (local only) |
| `tidb capabilities [--writer] [--tiflash]` | reader, plus writer | documented versus verified capabilities |
| `tidb publish --dataset --catalog --parquet [--apply]` | writer and reader | preview, or publish one pinned table |
| `tidb verify --dataset --catalog --parquet` | reader | re-verify an accepted table against its Parquet |
| `tidb tiflash ... [--apply]` | writer and reader | TiFlash pilot on an accepted table |
| `tidb quota` | reader | free-tier figures that SQL can see |

## Capabilities: documented and verified

`config providers` gives the registry's evidence, and `tidb capabilities` runs the probes.
These probes verified each capability against the instance on 2026-12-06:

| Capability | Probe | Result |
| --- | --- | --- |
| relational SQL | `SELECT`; reader write refused (1142) | verified |
| transactions | rollback hides a write; commit; a failing statement leaves nothing | verified |
| JSON documents | JSON functions; `JSON` column, `->>` paths, `JSON_CONTAINS` | verified |
| vector storage | 64 synthetic `VECTOR(8)` rows round-trip exactly (float32) | verified |
| vector similarity | `VEC_COSINE_DISTANCE` and `VEC_L2_DISTANCE` within 1e-5 of exact values; k-NN matches brute force | verified |
| vector index | HNSW cosine index; the k-NN plan uses `annIndex` | verified |
| columnar analytics | TiFlash replica available; a hinted aggregate runs on TiFlash | verified |
| full-text search | `FULLTEXT ... WITH PARSER STANDARD`; `fts_match_word` returns the expected rows | verified |
| distributed transactions | not separately observable | documented |

No embedding model is called. Vectors come from `tidb.vector.synthetic_vectors`, whose
components are multiples of 1/1024 and so are exact in float32. TiDB prints the shortest
text that round-trips to float32, so read-back values are rounded to float32 before they
are compared.

The writer probes use small permanent tables, `dpl_probe_*`. The writer cannot drop them,
so they are reused: two event rows and three JSON documents per run, while the vectors and
texts are written once.

## Publication (Parquet to TiDB)

Sources come only from the curated R2 archive, resolved by exact pins. The Parquet
SHA-256 is checked on load, and nothing is fetched again from the original providers.

- **Immutable, content-addressed tables.** Each table is named
  `<name>__<parquet sha256[:12]>`. Publication never updates, truncates or drops one.
- **Acceptance ledger.** `dpl_publications` records a table only after the reader has
  verified its schema, row count and canonical SHA-256 over every row.
- **Replay.** Publishing content that is already accepted re-verifies it and reports
  `reused`. A complete table that was never accepted is verified and accepted
  (`recovered`).
- **Incomplete tables.** An incomplete table is left in place and reported as an orphan,
  and the next attempt uses `_r2`, `_r3` and so on. Only an administrator removes orphans.
- **Quota gate.** Publication is refused when any TiDB quota is at or above 95%, unless
  `--essential` is given. A large publication (over 64 MiB or 1 million rows) also needs
  measured capacity.

The pilot was published on 2026-12-06:

| Item | Value |
| --- | --- |
| Dataset | `gdp-resilience.wdi_observations` |
| Catalogue | `a015be95b133b5e9015c6add818d174011d5e9da0535a1816c18839895b2382a` |
| Parquet | `9d4190098c7539e3f4f08d21226ff45f1e0e06ec53511d178234d91fdaeb8bf3` |
| Table | `wdi_observations__9d4190098c75` (8,184 rows) |
| Content SHA-256 | `e631cfb36610b2470579aa59305244187c62bbf947e20abce319a35e6415b373` |
| Gates | schema, row count, content SHA-256 and ledger all passed; the replay reported `reused` |

```text
poetry -C python run data-platform-lab tidb publish --backend r2 \
  --dataset gdp-resilience.wdi_observations \
  --catalog a015be95b133b5e9015c6add818d174011d5e9da0535a1816c18839895b2382a \
  --parquet 9d4190098c7539e3f4f08d21226ff45f1e0e06ec53511d178234d91fdaeb8bf3 \
  --apply --receipt receipt.json
```

In PowerShell, end each line with a backtick instead of `\`; in CMD, use `^`.

## TiFlash pilot

`tidb tiflash ... --apply` asks for one TiFlash replica of the accepted table, waits until
it is available, then runs the same grouped aggregate on TiKV and on TiFlash.

On the pilot (8,184 rows), TiFlash ran as MPP and both engines returned the same groups.
TiFlash was slower: about 300 ms against about 250 ms on TiKV, because at this size
start-up dominates. TiFlash is for large scans, not small lookups.

## Free-tier quotas

| Metric | Limit | How it is measured | Basis |
| --- | --- | --- | --- |
| row storage | 5 GiB | `information_schema.TABLES` data plus index length | estimated (statistics) |
| columnar storage | 5 GiB | row estimate of replicated tables times replica count | estimated |
| request units | 50 M / month | not exposed through SQL; read the console | unknown |
| connections | 400 | `PROCESSLIST` (this identity's sessions) | lower bound |

Thresholds: 70% `info`, 85% `restrict-large`, 95% `stop-non-essential`. A figure that is
not measured stays `unknown`; it is never treated as zero (see
[configuration.md](configuration.md)).

## GitHub Actions

Set the values from a prompt, through standard input, never as command arguments. Upload
only the reader and writer identities:

```text
gh secret set TIDB_HOST
gh secret set TIDB_WRITER_USER
gh secret set TIDB_WRITER_PASSWORD
gh secret set TIDB_READER_USER
gh secret set TIDB_READER_PASSWORD
gh variable set TIDB_PORT --body 4000
gh variable set TIDB_DATABASE --body data_platform_lab
```

| Workflow | Trigger | Identities | What it does |
| --- | --- | --- | --- |
| [tidb-verification](../.github/workflows/tidb-verification.yml) | manual from `main`; weekly when `DPL_TIDB_VERIFICATION_ENABLED=true` | reader | settings, TLS connection, reader probes, accepted table against its Parquet, quota figures |
| [tidb-publication](../.github/workflows/tidb-publication.yml) | manual; `apply` from `main` only | writer and reader | a preview job without TiDB credentials, then publish with the quota gate and a separate reader-only acceptance |

Neither workflow runs for pull requests, and neither ever receives the administrator.
Reports contain no values and are uploaded as artifacts.
