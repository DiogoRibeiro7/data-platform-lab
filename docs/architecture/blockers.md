# Blockers and open decisions

Found during the Phase 0 audit on 2026-12-06. Owner decisions are the repository owner's to make;
nothing here is changed without that decision.

## Blocking a migration phase

| # | Blocker | Blocks | Resolution |
|---|---|---|---|
| B1 | The six new repositories do not exist, and creating a repository on the owner's account needs the owner's explicit yes for each one. | Phases 1–7 | Ask before each creation, naming owner, name, visibility and the first push. |
| B2 | Six packages form one import cycle (`curation`, `ingestion`, `observability`, `orchestration`, `research`, `serving`) and 14 module edges point from a lower target layer to a higher one. | Phase 1 onwards | Cut list in [dependency-graph.md](dependency-graph.md); done inside this repository first, with no behaviour change. |
| B3 | No read-only R2 credentials: `DPL_CURATED_READ_*` are referenced but not configured, so readers use the writer key or cannot run. | Phase 5 hosted verification, Phase 8 public consumers | Owner creates a read-only R2 token scoped to the curated bucket. |
| B4 | The registry package `diogo-data-registry` requires Python 3.12+; this repository supports 3.11–3.14. | Phase 6 reuse of the registry's handoff and fetch code | The registry's sources parse with the Python 3.11 grammar and use no 3.12-only typing or standard-library names found by search, so lowering its floor is likely; a 3.11 CI run there confirms it. Otherwise `data-platform-pipelines` requires 3.12 and the lab's pipeline shims drop 3.11. |
| B5 | Public research CI cannot receive private credentials, and the curated R2 bucket is private. | Phase 8 for public consumers | Public consumers resolve registry raw files through pinned `raw.githubusercontent.com` URLs (already public), or an owner-approved public export of accepted curated tables. |
| B6 | `motherduck`, `tidb-publication`, `research-refresh` and `economic-dashboard-handoff` have never run hosted from `main`. | Phase 3 cannot move what was never verified | Run each once here before its control-plane copy replaces it; the last two need missing credentials (`DPL_MIRROR_*`, `DPL_DASHBOARD_READ_TOKEN`). |

## Defects found

| # | Finding | Fix |
|---|---|---|
| D1 | `config/providers.py` marks `mongodb-atlas` as `unverified` although every capability is verified locally and hosted (#171). | #172 |
| D2 | Handoff verification and raw fetch are implemented twice: `ingestion/registry_handoff.py` and `registry_fetch.py` here, `handoff_verification.py` and `fetch.py` in the registry. | Phase 6: pipelines import the registry package. |
| D3 | `scripts/registry_ingest_inputs.py` loads the registry's `scripts/mirror_to_r2.py` by path; `research/inventory.py` parses the registry mirror's unversioned `key_format` string. | Registry adds a schema version to its mirror manifest; the platform reads the versioned contract. |
| D4 | Canonical JSON and SHA-256 helpers are re-implemented in about 30 modules (`research.catalog.canonical`, `publishing.source.canonical_sha256`, `serving.release_store._canonical` and others). | Phase 1: one implementation in core; existing outputs must hash identically, so each caller moves only after a byte-equality test. |
| D5 | Two publication frameworks: `serving.publish_*` (ONS pay to PostgreSQL and MongoDB) and the provider publications (`mysql`, `documents`, `motherduck`, `gcp`). | Phase 6: ONS pay publication moves onto connector publication after its receipts are shown equivalent. |
| D6 | Deployment identifiers are in public files: cluster and service names in `config/providers.py`, project details and run links in provider docs. | Phase 3 moves them to `data-platform`; history is not rewritten. |
| D7 | The lab installs `boto3`, `confluent-kafka`, `psycopg` and `pyiceberg` unconditionally. | New packages make every driver an optional extra. |
| D8 | The registry's `src/data_registry/schemas/external-metadata-v1.schema.json` lacks the `availability` block of `schemas/`; schema `$id` values use two base URLs. | Raise in the registry repository. |

## Owner decisions still open (from earlier work)

- MongoDB Atlas: remove the `0.0.0.0/0` access entry, narrow the database user from `atlasAdmin`
  to `readWrite`, decide whether to keep the `sample_mflix` sample database (about 30% of storage
  and one of three search-index slots), rotate the Atlas service-account secret.
- Google Cloud: grant write roles for hosted publication of new pins, or keep publication local.
- MotherDuck: keep or drop the duplicate table `eurostat_sector_year__072e2dc407bd`.
- R2: the read-only token in B3.

## Constraints that shape the plan

- No new paid infrastructure; Google Cloud billing stays disabled (verified through the Billing
  API, not an environment variable). GCS, BigLake and Pub/Sub stay inactive.
- No new Neon databases, branches or projects; no new MongoDB clusters, MotherDuck organisations,
  TiDB instances or Google Cloud projects.
- No PyPI publication without explicit approval; packages are consumed by Git tag.
- No pull request is merged automatically.
