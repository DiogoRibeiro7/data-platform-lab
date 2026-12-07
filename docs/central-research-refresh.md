# Central research refresh jobs

A single reviewed job binds the registry commit, expected raw inventory,
source attribution catalogue and typed Silver recipe by exact SHA-256.
The platform resolves input bytes from its verified cache or private R2
mirror, curates once, publishes immutable Parquet and reads it back.
It never requests an upstream provider, changes article pins or writes Neon.

The [pilot job](../configs/research-refresh-pilot.json) uses the reviewed
registry commit `88f2ad2f49eacf2d27eb0627075eb2de01dbee02` and the existing
city population and NYPD annual observations recipe. Its two JSON input
documents contain a **scoped inventory**, not a full registry audit:
all seven files listed by the two selected canonical datasets and the
corresponding catalogue records at that commit. File SHA-256 values come
from the committed dataset metadata; byte sizes come from the Git tree.
The runtime reads and verifies the two selected raw objects; it does not
clone the registry. The selected city-population vintage is newer than
the article's earlier pin; the article contract is unchanged.

## Configure and run

From the platform Python directory, install the locked analytics extra:

```bash
poetry sync --extras analytics
job=../configs/research-refresh-pilot.json

# Metadata-only validation; no network, credentials or filesystem writes.
poetry run data-platform-lab research-refresh plan --job "$job"

# Explicitly publish to a local archive using previously verified raw cache.
poetry run data-platform-lab research-refresh apply --job "$job" \
  --archive-backend local --archive-root "$ARCHIVE" \
  --cache-root "$RAW_CACHE" --work-root "$PRIVATE_SCRATCH"
```

For R2 use `--archive-backend r2 --raw-backend r2` and omit the local
archive root. Credentials come from `.env.r2` or the process environment as
separate roles ([configuration](configuration.md)):

| Role | Settings |
| --- | --- |
| `raw-mirror-read` (apply only) | `DPL_MIRROR_BUCKET`, `DPL_MIRROR_ENDPOINT`, `DPL_MIRROR_ACCESS_KEY_ID`, `DPL_MIRROR_SECRET_ACCESS_KEY` |
| `curated-publish` (apply) | `DPL_CURATED_BUCKET`, `DPL_CURATED_ENDPOINT`, `DPL_CURATED_ACCESS_KEY_ID`, `DPL_CURATED_SECRET_ACCESS_KEY` |
| `curated-read` (verify) | as above, preferring `DPL_CURATED_READ_ACCESS_KEY_ID` / `DPL_CURATED_READ_SECRET_ACCESS_KEY` |

`R2_ACCOUNT_ID` derives either endpoint when it is not set. The legacy
`DPL_S3_BUCKET` and `DPL_S3_ENDPOINT_URL` still locate the archive when the
canonical names are unset. The archive uses the existing `research/curated`
prefix. Ambient AWS keys and provider fallback are never used. Raw access is
lazy: a successful replay or verify does not need the raw credentials.

The hosted [workflow](../.github/workflows/research-refresh.yml) validates the
roles before work (`config check --no-legacy`), runs only from `main`, shares
the `r2-curated-archive-writer` concurrency group with registry ingestion,
and follows every apply with an independent `verify`.

```bash
poetry run data-platform-lab research-refresh verify --job "$job" --archive-backend r2
```

## Acceptance and replay

An immutable acceptance record at `refresh/v1/<job_sha256>.json` binds
the exact job bytes to the published v2 catalogue. It is written only
after publication and independent read-back of the catalogue and every
selected Parquet object. Subsequent apply checks the accepted version
directly in the archive and returns `reused` without resolving raw
objects or repeating curation. Verify is read-only and bypasses local
curated caches. Drift, missing objects and malformed acceptance fail
closed; no silent repair or upstream fallback.

Use one controlled archive writer. Interrupted jobs may leave valid
unreferenced objects, but do not produce a new acceptance record before
the complete batch is verified. Scratch data are removed after the
operation. Keep reviewed job inputs and catalogue identities for
reproducibility. The current workflow publishes v2 generic batches
(up to 64 MiB per artifact); partitioned refresh is a follow-up.

## Hosted schedule

The workflow **Central research refresh** supports manual plan, apply
and verify on main only. Set the repository Actions secrets with the
names above, then dispatch plan and apply explicitly. Enable the weekly
Monday 05:17 UTC execution by setting the repository variable
`DPL_RESEARCH_REFRESH_ENABLED=true`. No pull request can run the
secret-bearing workflow. The schedule rechecks the approved publication
and does not automatically discover or authorize new provider vintages.

To refresh a new vintage, review the canonical registry snapshot and
its licensing, generate the expected inventory and catalogue for that
selection, and update the job's commit and three document SHA-256 pins
in a pull request. Never change an existing accepted receipt or use
`manifests/latest.json` as independent expected evidence. Existing
article pins continue resolving their old versions. A new approved job
identity publishes a new immutable catalogue; old versions remain.

This PR does not configure hosted credentials or enable the schedule.
A successful CI test is not evidence that the private mirror and
curated archive have been reached.
