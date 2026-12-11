# Generic Silver curation

The reusable raw resolver and independent registry inventory now feed a
declarative typed Parquet pipeline. Existing GDP and ONS models are unchanged.
The generic pipeline does not fetch original providers or publish to Neon/R2.
Publish its local success manifests through the [shared generic archive](generic-research-archive.md)
when the batch is ready for reuse. The existing GDP/ONS catalogue remains compatible.

## Prepare and run

Use the trusted registry checkout and expected inventory described in
[mirror reconciliation](raw-mirror-inventory.md). Install the existing
analytics extra from the platform's Python directory:

```bash
poetry sync --extras analytics
```

The [pilot recipe](../configs/generic-silver-pilot.json) models two real
canonical files: the Detroit/Chicago city population table (16 rows) and
the NYPD annual historical table (79 rows). The latter retains the published
rates as printed, including source inconsistencies; curation never
recalculates them. Use a reviewed registry vintage containing both files.

```bash
common=(
  --recipe ../configs/generic-silver-pilot.json
  --manifest /path/to/private-work/expected-mirror.json
  --catalog /path/to/data/datasets/catalog.json
  --commit "$COMMIT"
)
poetry run data-platform-lab generic-curate "${common[@]}" --plan
poetry run data-platform-lab generic-curate "${common[@]}" \
  --backend r2 --output-root /path/to/private-silver
poetry run data-platform-lab generic-curate "${common[@]}" \
  --backend offline --output-root /path/to/private-silver
```

Use the read-only mirror credentials documented in
[raw registry mirror](raw-registry-mirror.md). The default backend is offline.
Plan mode validates the entire recipe against the selected inventory without
constructing a storage or DuckDB client or writing files.

## Recipe v1

A recipe contains a schema version and a nonempty array of table models.
Each table supplies a unique namespaced dataset ID, one or more exact
canonical registry paths, one input format, ordered columns with allowlisted
types and explicit nullability, a nonnullable natural grain, optional nullable
columns whose rows are omitted when all of them are empty (lakehouse v0.5.0,
`omit_rows_without`) and an optional positive expected row count of the rows
kept. Multiple files of the same model are appended.
No arbitrary SQL, remote URLs, extensions to install or implicit source
discovery are accepted.

Supported formats: UTF-8 comma-separated CSV (including gzip-compressed
CSV), flat JSON record arrays, newline-delimited JSON and Parquet.
CSV headers and Parquet schemas must match the declared columns exactly.
JSON uses the declared fields as a projection; unselected fields are not
retained and absent fields are null subject to nullability checks.
DuckDB's explicit typed readers handle conversions; recipe authors must
review types and source-specific missing-value semantics. Empty CSV fields
are interpreted according to DuckDB's default null handling.

Reviewed adapters flatten provider responses into typed rows before
the same reader and quality gates run:

- `jsonstat`: a JSON-stat 2.0 dataset (Eurostat API). Columns are the
  dimension ids in order, then `value` and `status`. One row per cell that
  has a value or a status, cells addressed row-major as the format defines.
- `worldbank-json`: one complete World Bank API v2 page. Columns are fixed:
  `indicator_id, indicator, country_id, country, countryiso3code, date,
  value, unit, obs_status, decimal`. Multi-page responses are refused.
- `sdmx-csv`: SDMX-CSV with labels (OECD Data Explorer). The rule is the
  header's spelling: every column whose name is an upper-case identifier is
  kept (`REF_AREA`, `TIME_PERIOD`, `OBS_VALUE`, and also `STRUCTURE_NAME`,
  which holds text), and every other column ("Reference area", "Measure")
  is dropped. The recipe must declare every kept column, in file order.

- `xlsx-flat`: a flat, literal Excel worksheet, supported by lakehouse v0.3.0.
  The recipe adds an exact visible `sheet` name and declares the ordered
  first-row header. Empty cells stay null. Formulas, merged cells and date
  conversions are refused; no spreadsheet extension or network access is needed.
  See the [lakehouse adapter contract](https://github.com/DiogoRibeiro7/data-platform-lakehouse/blob/v0.5.0/docs/generic-silver-curation.md).
- `ec-oil-bulletin-prices`, `ec-oil-bulletin-rates` and `ameco-zip`: reviewed
  provider adapters, supported by lakehouse v0.4.0, for the European Commission's
  Weekly Oil Bulletin workbooks (the weekly price history, unpivoted to
  `date, geo, series, value`, and the duties and taxes sheets, as
  `tax, geo, since, product, value`) and the AMECO bulk download (one row per
  series and year with a value). Each has a fixed schema and checks its layout;
  the two Oil Bulletin formats take a `sheet` among those they read.

Adapters convert each field to its declared type and fail on anything
ambiguous: integer text is parsed exactly, non-finite numbers are refused,
JSON objects with repeated keys are refused, JSON-stat category positions
must be exactly `0..size-1` and sparse cell keys canonical positions, and a
World Bank page must be page 1 of 1 with every record present (page counts
may be integers or decimal text). Other wide or pivoted XLSX, other ZIP archives,
nested structures and domain-specific joins or reshaping still require
separate reviewed adapters.

## Evidence and quality

All selected bytes resolve through the existing SHA-256 verified raw cache.
Quality gates require the declared output schema, nonempty rows, optional
expected row count, nonnull required fields, finite floating-point values
and unique natural grain, and, for a table that omits rows without values,
that no such row remains. Every Parquet output is checked for row counts
and two-way multiset equality against the typed source table.

Each batch stages files before publication. Successful artifacts are
content-addressed under `parquet/<sha256>.parquet`. A complete manifest under
`manifests/<sha256>.json` records the exact registry commit, inventory and
recipe hashes, engine version, source paths and hashes, output schema,
grain, counts and artifact identity. No credentials or absolute paths are
recorded. Matching immutable files are reused; conflicting bytes fail.
Use a trusted private filesystem supporting hard links. Batch manifests
are published last; orphaned valid artifacts after a failed publication
are safe to retain. The pipeline is local; use the separate explicit archive command for hosted
publication. Partitioned output, distributed transactions and storage quotas
remain outside this version.

Same-engine replays are checked for byte identity in tests. Different
DuckDB versions can emit different Parquet bytes and therefore different
manifest identities. Keep the exact recipe, inventory and registry catalogue
with results to retain licensing and provenance.

## Maddison Project Database 2023

The [job](/configs/research-ingest/maddison-project-2023.job.json) and
[recipe](/configs/research-ingest/maddison-project-2023.recipe.json) select the canonical
`mpd2023_web.xlsx` workbook at registry commit `08e51ec633d79577852962ed1989b991617bc931`.
The workbook SHA-256 is `ecc5916ca12789b983fc4be437f8a354bbf4291323605324ac3e0aea4c57cbb6`.

`historical-economics.gdp_population` preserves the six original `Full data`
columns and its natural grain `countrycode, year`. The sheet is a complete grid
of 131,144 rows: its 169 country codes for every one of the 776 years that any
country has, with blank cells where nothing was estimated. Since lakehouse
v0.5.0 the recipe's `omit_rows_without: ["gdppc", "pop"]` leaves out the
107,864 country-years with neither measure, so the table holds 23,280 rows,
each unchanged: 15,961 with both measures, 5,405 with GDP per capita only and
1,914 with population only. An absent country-year was not estimated. The
earlier version, curated before the rule, keeps the full grid. `gdppc` is GDP
per capita at 2011 prices, and `pop` is midyear population in thousands.
Country codes retain the source's spelling
and historical definitions, rather than assuming every code is a current ISO code.
The original Notes, Sources and Maddison original sources sheets remain in the
canonical workbook. Follow its attribution rules when plotting data or analysing
fewer than twelve countries; cite Bolt and van Zanden and the relevant original
sources. No values are imputed, converted to persons, or joined to wealth data.

The job uses the existing registry ingestion workflow after the deployment
runtime and job configuration are synchronised. Local and PR previews do not
publish to the hosted archive. MotherDuck serving copies require the accepted
catalogue and Parquet identities. No hosted availability is implied by this recipe.
