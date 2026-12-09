# Reuse shared research data

Acquire once, curate once, reuse immutable data across articles. The canonical
[registry](https://github.com/DiogoRibeiro7/data) remains authoritative for
source identity, redistribution and licensing. This is not a new downloader.
For raw canonical inputs (including datasets without curated models), use the
[verified registry mirror resolver](raw-registry-mirror.md) before acquiring
anything from upstream.

The v1 catalogue defines 13 tables across GDP/wealth (six Silver and four
Gold tables) and ONS pay (one Silver and two Gold tables). Model definitions
do not assert availability. Only explicit archival of a verified vintage
exposes actual data. Generic Silver tables can now be published without a
hard-coded model definition; see [generic archive](generic-research-archive.md).
Both catalogue versions share the same archive, search and article contracts.

## Publish an existing verified vintage once

From `data-platform-lab/python`, install the locked runtime:
`poetry sync --extras serving`. Reuse the private bucket and credentials from
[Cloudflare setup](cloudflare-r2.md). The archive uses `research/curated`,
separate from Bronze's `research/raw`.

After [GDP preparation](gdp-resilience-deployment.md), retain the exact
preparation receipt, vintage and all local artifacts. In the WSL2 shell where
`common`, `PREPARED` and `VINTAGE` are set:

```bash
# Preview verifies local tables and computes the archive identity; no writes.
poetry run data-platform-lab research-data archive-gdp \
  "${common[@]}" --prepared-receipt "$PREPARED" --vintage-sha256 "$VINTAGE"

# Explicitly publish all ten files and their complete manifest.
poetry run data-platform-lab research-data archive-gdp \
  "${common[@]}" --prepared-receipt "$PREPARED" --vintage-sha256 "$VINTAGE" \
  --backend r2 --apply
```

For ONS, use `research-data archive-ons --work-root CURATED_ROOT
--registry-commit COMMIT_SHA40 --source-sha256 SOURCE_SHA256`, selecting the
actual successful local curation vintage described in the
[ONS analytical walkthrough](ons-pay-analytics.md). Add
`--backend r2 --apply` after preview. Use
`--backend local --archive-root /path/to/private/archive --apply` for local tests.

Archival binds existing successful receipts, schemas, full source inventories,
attribution, file hashes, unique natural grain and actual grid coverage.
The complete JSON catalogue is published last; partial writes cannot advertise
a new incomplete catalogue. Retrying verifies and reuses matching objects;
corrupt existing bytes fail closed. Use one controlled writer and retain
original local evidence. This is not a signed catalogue or distributed transaction.

Manifest SHA-256 identities are independent of receipt timestamps and machine
paths. Parquet objects are deduplicated by their byte hash. There is no mutable
latest pointer. V1 permits 64 MiB per artifact, 1 MiB per manifest and at most
1000 catalogues per discovery; larger datasets need a partitioned adapter.
PostgreSQL relation metadata is not evidence that a vintage is hosted in Neon.

## Discover and pin data before analysis

```bash
poetry run data-platform-lab research-data models

poetry run data-platform-lab research-data search \
  --backend r2 --query "GDP per capita"
```

Search returns namespaced IDs, model versions, units, columns, natural grain,
year range, geographical grid codes, source citations, canonical commit and
source hashes, analytical vintage, catalogue SHA and Parquet SHA. Grid coverage
includes missing observations, not necessarily reported values.

Choose one explicit version. Store the dependency in the article's source
directory as `article-data.json`. The [schema](../schemas/article-data-v1.schema.json)
and [example](examples/article-data.example.json) describe the contract; the
all-zero example hashes are placeholders, not actual versions.

```json
{
  "schema_version": 1,
  "article_id": "housing-affordability",
  "datasets": [
    {
      "name": "gdp",
      "dataset_id": "gdp-resilience.country_economy_year",
      "catalog_sha256": "<full catalogue SHA-256>",
      "parquet_sha256": "<full Parquet SHA-256>",
      "columns": ["country_iso3", "year", "population", "real_gdp_per_capita_2015_usd"]
    }
  ]
}
```

The dependency alias is unique per article. Multiple explicitly selected
vintages can coexist under different aliases. Do not put credentials, machine
paths or arbitrary SQL in the contract.

## Resolve the same contract from any article

Install the platform package at a reviewed commit in the article environment
or invoke the installed CLI from the platform Poetry environment. For
consumers, prefer a bucket-scoped read-only R2 token. The private cache is
shared across articles; override `--cache-root` to choose another native filesystem.

```bash
# First resolution obtains only the pinned manifests and required files.
data-platform-lab research-data resolve \
  --backend r2 --contract article-data.json

# Subsequent runs need no cloud access or credentials.
data-platform-lab research-data resolve \
  --backend offline --contract article-data.json
```

Keep the returned local paths and complete provenance per dependency alias,
plus the exact article contract SHA, with analytical results. The resolver
verifies cache bytes on every load; corruption fails instead of falling back
to a different vintage. Files are staged then linked without overwriting.
Only the explicitly selected archive is contacted on a cache miss.

### Python

```python
from pathlib import Path

import duckdb
from data_platform_lakehouse.archive.catalogue import DataCatalog
from data_platform_access.contracts.article import read_contract

catalog = DataCatalog(Path.home() / ".cache/data-platform-lab/research")
contract = read_contract(Path("article-data.json"))
gdp_pin = next(item.pin for item in contract.dependencies if item.name == "gdp")
resolved = catalog.load(gdp_pin)  # Cached exact version; no network.

with duckdb.connect(":memory:") as connection:
    gdp = connection.execute(
        """
        SELECT country_iso3, year, population, real_gdp_per_capita_2015_usd
        FROM read_parquet(?)
        WHERE country_iso3 = ? AND year BETWEEN ? AND ?
        ORDER BY year
        """,
        [str(resolved.path), "PRT", 2000, 2024],
    ).fetch_arrow_table()
```

Keep `resolved.entry.describe()` with the research evidence. Declared columns
are the requested projection, not an access-control boundary; the cached
file remains the complete immutable table.

### R

```r
source("/path/to/data-platform-lab/scripts/research_data.R")
resolved <- resolve_research_data(
  "article-data.json", "~/.cache/data-platform-lab/research", backend = "offline"
)
gdp <- read_research_parquet(resolved, "gdp")
```

The R wrapper uses the installed platform CLI and jsonlite, plus optional
Arrow for loading selected columns. It does not duplicate cloud/integrity
logic or require a database login. Integration tests exercise R resolution
against the same pinned cache.

## Research and infrastructure policy

- Check the canonical registry and archived catalogue before acquiring new data.
- Prefer cache/Parquet/DuckDB for bulk analytical joins and repeated experiments.
- Use the existing [GDP reader](gdp-resilience-reader.md) or
  [ONS reader](ons-pay-postgres-research.md) for accepted database queries.
  The shared v1 resolver does not automatically connect to Neon.
- Pin exact article dependencies and retain attribution; acquire new snapshots
  only for justified gaps in coverage, units or methodology.
- Register actual canonical consumers centrally; don't register a proposal as deployed.
- Keep article-specific statistical transformations and results in the research
  companion. Do not create a warehouse schema per article.

The integration workflows exercise real GDP preparation, all ten archive
files, repeat archive reuse, article selection, DuckDB analysis and offline
Python/R resolution; the ONS suite exercises its three actual curated
fixture tables and the disposable Garage S3 service. No hosted R2 or Neon
writes occur in CI. Hosted curated archival remains an explicit operator action.
