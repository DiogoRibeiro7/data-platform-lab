# Deprecations

Lab modules that re-exported a platform package ([ADR 0004](adr/0004-compatibility-layer.md)),
and their removal.

## Current state: the alias paths are removed (2026-12-09)

Every deprecated `data_platform_lab` path below is gone. Importing one raises
`ModuleNotFoundError`; import the replacement named in the tables instead. It is the same module
the path was an alias of, so its classes, functions and module globals are the objects the old
path gave. The `data-platform-lab` command keeps every command, and `python -m
data_platform_lab.cli.main <command>` runs one without the console script. A `python -m` run of an
old CLI path becomes `data-platform-lab <command>` with the same arguments.

Removed:

- the 151 alias modules in the tables below, and `data_platform_lab._deprecation` with its
  `LabAliasDeprecationWarning`;
- the packages `data_platform_lab.validation` and `data_platform_lab.observability`, which only
  re-exported core once their submodules were aliases;
- the packages that held only aliases and an empty `__init__` module: `.analytical`, `.curation`,
  `.documents`, `.gcp`, `.mongodb`, `.motherduck`, `.mysql`, `.publishing` and `.tidb`;
- the lab's copies of the pipelines SQL (`curation/sql/*.sql` and
  `serving/sql/0001_curated_dataset_service.sql`), which no lab code loaded and which matched
  data-platform-pipelines v0.4.0 byte for byte;
- the seven tests that checked the alias layer (`python/tests/test_*_compatibility.py` and
  `test_lab_alias_deprecation.py`): 782 tests that compared the alias paths with output frozen
  from the pre-shim code. The packages test their own modules; the drift test of the v1 model
  definitions is data-platform-pipelines' `tests/test_archive_definitions.py`.

Kept: the lab modules that were never aliases, among them `config.providers` (the names it takes
from core and connectors are the objects its providers use), `research.definitions`,
`research.contracts_cli`, `research.raw_contracts_cli`, `serving.economic_dashboard`, the
storage, broker, metadata and Iceberg command lines, the ingestion and orchestration exercises,
and the package roots `data_platform_lab.config` and `.storage` with the names they re-export.

Why it was safe:

- `Medium-Blog`, the only repository that imported lab paths
  ([consumer-inventory.md](consumer-inventory.md)), imports the resolver from data-platform-access
  and data-platform-lakehouse v0.3.0 since its pull request #995 (2026-12-09), and its study
  workflows reproduced their committed outputs through the packages.
- A code search across the owner's repositories found no other import of a `data_platform_lab`
  path. The lab's own code and scripts already imported the packages directly; only the tests of
  the alias layer used the old paths.
- Research pinned to an earlier lab commit keeps working, because nothing at that commit changes
  (ADR 0004).

## History: the alias layer, extraction by extraction

The sections below record each extraction as it was made. They describe the lab before the
removal: no "Lab path" in their tables exists any more, nor do the packages they list as staying
only because they held aliases.

### data-platform-core v0.1.0

The lab depends on `data-platform-core` at tag `v0.1.0` (commit `aca511f`) with the `manifest`
extra, which brings DataExcept 1.2.0, the version the lab already pins. Core was extracted from
lab commit `725758d`; its `PROVENANCE.md` records the source of every file.

Kinds of re-export:

- **alias**: the lab module replaces itself in `sys.modules` with the core module, so both paths
  name one module object: the same classes, functions, private helpers and module globals, and an
  attribute patched through either path reaches the code that reads it.
- **package**: the lab package stays a lab package, because it has lab submodules, and re-exports
  the core package's names.
- **partial**: core took part of the module; the lab module re-exports those names and keeps the
  rest.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.arguments` | `data_platform_core.arguments` | alias | Phase 9 |
| `data_platform_lab.errors` | `data_platform_core.errors` | alias | Phase 9 |
| `data_platform_lab.manifest` | `data_platform_core.manifest` (`manifest` extra) | alias | Phase 9 |
| `data_platform_lab.config.dotenv` | `data_platform_core.config.dotenv` | alias | Phase 9 |
| `data_platform_lab.config.environment` | `data_platform_core.config.environment` | alias | Phase 9 |
| `data_platform_lab.config.errors` | `data_platform_core.config.errors` | alias | Phase 9 |
| `data_platform_lab.config.secrets` | `data_platform_core.config.secrets` | alias | Phase 9 |
| `data_platform_lab.config.hosts` | `data_platform_core.config.hosts` | alias | Phase 9 |
| `data_platform_lab.config.pipeline` | `data_platform_core.config.pipeline` | alias | Phase 9 |
| `data_platform_lab.validation` | `data_platform_core.validation` | package | Phase 9 |
| `data_platform_lab.validation.rules` | `data_platform_core.validation.rules` | alias | Phase 9 |
| `data_platform_lab.validation.runner` | `data_platform_core.validation.runner` | alias | Phase 9 |
| `data_platform_lab.observability` (`RunMetadata`, `RunTracker`, `Timer`, `format_run_metadata`, `generate_run_id`, `metadata_to_dict`) | `data_platform_core.observability` | package | Phase 9 |
| `data_platform_lab.observability.tracker` | `data_platform_core.observability.tracker` | alias | Phase 9 |
| `data_platform_lab.observability.textfile` | `data_platform_core.observability.textfile` | alias | Phase 9 |
| `data_platform_lab.metadata.store` | `data_platform_core.metadata.store` | alias | Phase 9 |
| `data_platform_lab.broker.store` | `data_platform_core.broker.store` | alias | Phase 9 |
| `data_platform_lab.config.providers`: `GB`, `GIB`, `INFO_RATIO`, `RESTRICT_RATIO`, `STOP_RATIO`, `Capability`, `Evidence`, `ProviderStatus`, `Action`, `Quota`, `Provider`, `UnsupportedCapabilityError`, `Basis`, `Measurement`, `Assessment`, `gate` | `data_platform_core.config.providers` | partial | Phase 9 |
| `data_platform_lab.storage.local`: `BlobStore`, `StoredObject`, `StorageKeyError` | `data_platform_core.storage.store` | partial | Phase 9 |

Not deprecated by this release, because core does not have them:

- `data_platform_lab.config.providers`: the documentation URL constants, `PROVIDERS` and its
  provider instances, `provider`, `providers_for` and `assess`. They describe this deployment's
  providers.
- `data_platform_lab.storage.local`: `normalize_key` and `LocalBlobStore`, a connector.
- The lab submodules of `data_platform_lab.observability` (the ONS pay monitors and audits), and
  the packages `data_platform_lab.config`, `.metadata`, `.broker` and `.storage`, which also export
  lab connectors. Their names that come from core are core objects.

### data-platform-core v0.2.0

The lab now depends on `data-platform-core` at tag `v0.2.0` (commit `c10ae71`), still with the
`manifest` extra. Core 0.2.0 adds three modules taken from lab commit `d8ad4d5`. They differ from
the lab's copies at `48d94c8` only in one import (`documents.contracts` takes `tables` from
core). The 0.1.0 modules above are unchanged, so their rows still hold.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.tables` | `data_platform_core.tables` | alias | Phase 9 |
| `data_platform_lab.config.extensions` | `data_platform_core.config.extensions` | alias | Phase 9 |
| `data_platform_lab.documents.contracts` | `data_platform_core.documents.contracts` | alias | Phase 9 |

Not deprecated: the package `data_platform_lab.documents`, which also holds the lab's document
publication code, and the lab's extension-point instances (the research registries and the raw
contract resolvers), which are lab objects of core's `ExtensionPoint` class.

### data-platform-connectors v0.1.0

The lab depends on `data-platform-connectors` at tag `v0.1.0` (commit `f745c2e`) with the `s3`,
`kafka` and `postgresql` extras, which bring the drivers the lab already pins. Connectors 0.1.0
requires core `v0.2.0`, the version the lab already uses. Connectors was extracted from lab commit
`d8ad4d5`; its `PROVENANCE.md` records the source of every file. At `333d61c` the lab copies
differed from the connectors modules only in their imports and in the differences listed below.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.storage.local` | `data_platform_connectors.object_storage.local` | alias | Phase 9 |
| `data_platform_lab.storage.s3` | `data_platform_connectors.object_storage.s3` | alias | Phase 9 |
| `data_platform_lab.storage.config` | `data_platform_connectors.object_storage.selection` | alias | Phase 9 |
| `data_platform_lab.config.object_storage` | `data_platform_connectors.object_storage.roles` | alias | Phase 9 |
| `data_platform_lab.config.cloudflare` | `data_platform_connectors.object_storage.r2` | alias | Phase 9 |
| `data_platform_lab.broker.kafka` | `data_platform_connectors.streaming.kafka` | alias | Phase 9 |
| `data_platform_lab.metadata.postgres` | `data_platform_connectors.relational.postgresql.run_metadata` | alias | Phase 9 |
| `data_platform_lab.config.tidb` | `data_platform_connectors.relational.tidb.settings` | alias | Phase 9 |
| `data_platform_lab.config.neon` | `data_platform_connectors.relational.postgresql.neon` | alias | Phase 9 |
| `data_platform_lab.config.mongodb` | `data_platform_connectors.document.mongodb.settings` | alias | Phase 9 |
| `data_platform_lab.config.motherduck` | `data_platform_connectors.analytical.motherduck.settings` | alias | Phase 9 |
| `data_platform_lab.config.gcp` | `data_platform_connectors.google.settings` | alias | Phase 9 |
| `data_platform_lab.vector` | `data_platform_connectors.vector` | alias | Phase 9 |

`data_platform_lab.storage.local` was a partial re-export of core 0.1.0. It is now an alias of the
connectors module, which itself re-exports `BlobStore`, `StoredObject` and `StorageKeyError` from
core, so those names are still core's objects.

Differences from the lab copies:

- **TiDB default database.** The connectors module's `DEFAULT_DATABASE` is `None`. The lab's
  package root sets it to `data_platform_lab` on the connectors module when `data_platform_lab` is
  imported. The module reads it on every call, so every lab path keeps the lab's default.
- **Docstrings.** The R2 (`config.cloudflare`) and Neon (`config.neon`) docstrings no longer name
  the lab's bucket or command-line tools, and `storage.local` has the connectors docstring.
- **Client identifiers.** The MongoDB `appname` fallback and the MotherDuck user agent are still
  `data-platform-lab`.

Not deprecated:
- the packages `data_platform_lab.storage`, `.broker`, `.metadata` and `.config`, which also hold
  lab code;
- the lab command-line tools that use these modules.

`__module__` of the moved classes is now `data_platform_connectors...`. These modules have no
loggers. `python/tests/test_connectors_compatibility.py` compares object keys, S3 locations, the
serialised S3 selection, the storage-role report and the TiDB settings report with output frozen
from the pre-shim code.

### data-platform-connectors v0.2.0

The lab now depends on `data-platform-connectors` at tag `v0.2.0` (commit `7f64358`) with the
`s3`, `kafka`, `postgresql` and `parquet` extras. The new `parquet` extra names pyarrow, which the
lab always installs (pyiceberg requires it too). The drivers that are optional in the lab (DuckDB,
PyMongo, PyMySQL and the Google client libraries) stay behind the lab's own extras, so the
installed distributions are the same as before, with or without extras. Connectors 0.2.0 still
requires core `v0.2.0`. Its modules were extracted from lab commit `d8ad4d5`; at `41d96ff` the
lab copies differed from them only in their imports, in docstring cross-references and in the
differences listed below. The 0.1.0 rows above are unchanged.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.mysql.client` | `data_platform_connectors.relational.mysql.client` | alias | Phase 9 |
| `data_platform_lab.mysql.types` | `data_platform_connectors.relational.mysql.types` | alias | Phase 9 |
| `data_platform_lab.mysql.publication` | `data_platform_connectors.relational.mysql.publication` | alias | Phase 9 |
| `data_platform_lab.parquet_rows` | `data_platform_connectors.parquet` | alias | Phase 9 |
| `data_platform_lab.tidb.vector` | `data_platform_connectors.relational.tidb.vector` | alias | Phase 9 |
| `data_platform_lab.tidb.identities` | `data_platform_connectors.relational.tidb.identities` | alias | Phase 9 |
| `data_platform_lab.tidb.capabilities` | `data_platform_connectors.relational.tidb.capabilities` | alias | Phase 9 |
| `data_platform_lab.tidb.quota` | `data_platform_connectors.relational.tidb.quota` | alias | Phase 9 |
| `data_platform_lab.tidb.cli` | `data_platform_connectors.cli.tidb` | alias | Phase 9 |
| `data_platform_lab.publishing.cli_support` | `data_platform_connectors.cli.support` | alias | Phase 9 |
| `data_platform_lab.config.cli` | `data_platform_connectors.cli.config` | alias | Phase 9 |
| `data_platform_lab.config.providers`: `provider`, `providers_for`, `assess` | `data_platform_connectors.providers.registry` | partial | Phase 9 |
| `data_platform_lab.documents.publication` | `data_platform_connectors.document.publication` | alias | Phase 9 |
| `data_platform_lab.mongodb.store` | `data_platform_connectors.document.mongodb.store` | alias | Phase 9 |
| `data_platform_lab.mongodb.atlas` | `data_platform_connectors.document.mongodb.atlas` | alias | Phase 9 |
| `data_platform_lab.mongodb.capabilities` | `data_platform_connectors.document.mongodb.capabilities` | alias | Phase 9 |
| `data_platform_lab.mongodb.quota` | `data_platform_connectors.document.mongodb.quota` | alias | Phase 9 |
| `data_platform_lab.mongodb.cli` | `data_platform_connectors.cli.mongodb` | alias | Phase 9 |
| `data_platform_lab.analytical.engine` | `data_platform_connectors.analytical.engine` | alias | Phase 9 |
| `data_platform_lab.motherduck.account` | `data_platform_connectors.analytical.motherduck.account` | alias | Phase 9 |
| `data_platform_lab.motherduck.publication` | `data_platform_connectors.analytical.motherduck.publication` | alias | Phase 9 |
| `data_platform_lab.motherduck.capabilities` | `data_platform_connectors.analytical.motherduck.capabilities` | alias | Phase 9 |
| `data_platform_lab.motherduck.quota` | `data_platform_connectors.analytical.motherduck.quota` | alias | Phase 9 |
| `data_platform_lab.motherduck.cli` | `data_platform_connectors.cli.motherduck` | alias | Phase 9 |
| `data_platform_lab.gcp.errors` | `data_platform_connectors.google.errors` | alias | Phase 9 |
| `data_platform_lab.gcp.auth` | `data_platform_connectors.google.auth` | alias | Phase 9 |
| `data_platform_lab.gcp.project` | `data_platform_connectors.google.project` | alias | Phase 9 |
| `data_platform_lab.gcp.bigquery` | `data_platform_connectors.google.bigquery` | alias | Phase 9 |
| `data_platform_lab.gcp.storage` | `data_platform_connectors.google.storage` | alias | Phase 9 |
| `data_platform_lab.gcp.pubsub` | `data_platform_connectors.google.pubsub` | alias | Phase 9 |
| `data_platform_lab.gcp.firestore` | `data_platform_connectors.google.firestore` | alias | Phase 9 |
| `data_platform_lab.gcp.publication` | `data_platform_connectors.google.publication` | alias | Phase 9 |
| `data_platform_lab.gcp.capabilities` | `data_platform_connectors.google.capabilities` | alias | Phase 9 |
| `data_platform_lab.gcp.quota` | `data_platform_connectors.google.quota` | alias | Phase 9 |
| `data_platform_lab.gcp.cli` | `data_platform_connectors.cli.google` | alias | Phase 9 |
| `data_platform_lab.gcp.runtime` | `data_platform_connectors.cli.google_runtime` | alias | Phase 9 |

Differences from the lab copies, and how the lab keeps its behaviour:

- **Provider registry.** The connectors registry (`providers.registry`) starts empty, and the
  configuration CLI, the provider CLIs, the capability reports' `describe()`, every quota
  assessment and the quota gate of every `publish --apply` read it. The lab's package root adds a
  `REGISTRATIONS` loader that registers `data_platform_lab.config.providers.PROVIDERS` there, in
  the same order, before the first lookup. `config.providers` keeps `PROVIDERS` and the
  documentation URLs, and re-exports `provider`, `providers_for` and `assess`, whose code is the
  lab's, unchanged; they read the registry instead of the module's dictionary.
- **Source cache.** The connectors `cli.support.DEFAULT_CACHE` is
  `~/.cache/data-platform-connectors/sources`. The lab's package root sets it to the lab's research
  cache, `~/.cache/data-platform-lab/research`, on the connectors module when `data_platform_lab`
  is imported. `add_pin_arguments` reads it every time it adds the pin arguments, so every
  publishing command keeps the lab's default `--cache-root`.
- **MotherDuck `query --cache-root`.** The connectors MotherDuck CLI reads `support.DEFAULT_CACHE`
  each time `main` builds its parser; the lab module bound the value once, when it was imported,
  and exposed it as `data_platform_lab.motherduck.cli.DEFAULT_CACHE`. The connectors module has
  no such name, so importing the lab path sets it there, from the CLI support, with the lab's
  value.
- **Probe-vector seeds.** The connectors `document.mongodb.capabilities.VECTOR_SEED` and
  `analytical.motherduck.capabilities.VECTOR_SEED` are `dpl-probe`. The lab's package root sets
  them to the lab's own, `dpl-mongodb` and `dpl-motherduck`; both are read on every probe run.
- **Resolver and exporter.** The pinned-source resolver and the Parquet exporter are module state
  of `cli.support` and `cli.motherduck`. `data_platform_lab.cli.main` still installs the lab's
  `publishing.source.resolve_pinned_source` and `analytical.export.export_parquet` there.
- **Docstrings.** Cross-references to lab modules name the connectors or core modules, and
  `DEFAULT_CACHE` and the two `VECTOR_SEED`s have docstrings.
- **Lab strings.** The `prog` strings (`data-platform-lab config`, `tidb`, `mongodb`,
  `motherduck`, `gcp`, `bigquery` and `firestore`), the errors when no resolver or exporter is
  installed, the client and label values that name the lab (the PyMySQL `program_name`, the
  BigQuery `dpl` job label, the `publisher` and `enforced_by` fields and the Atlas access-list
  comment) and the messages that name lab extras or commands are unchanged.

Not deprecated:
- the packages `data_platform_lab.mysql`, `.tidb`, `.mongodb`, `.motherduck`, `.gcp`,
  `.analytical`, `.publishing` and `.documents`, whose `__init__` modules stay in the lab;
- `data_platform_lab.analytical.export` (the verified Parquet export) and
  `data_platform_lab.publishing.source` (the pinned-source resolver), which stay in the lab;
- `data_platform_lab.config.providers` itself: `PROVIDERS`, its providers and the documentation
  URLs describe the lab's deployment;
- `data_platform_lab.cli.main`, which dispatches `config`, `tidb`, `mongodb`, `motherduck`, `gcp`,
  `bigquery` and `firestore` to the connectors CLIs.

`__module__` of the moved classes and functions is now `data_platform_connectors...`. These
modules have no loggers. `python -m data_platform_lab.config.cli` still runs the configuration
CLI. `python/tests/test_connectors_020_compatibility.py` compares the help of the seven CLIs and
their subcommands, the configuration CLI's reports and errors, the provider lookups and quota gate,
the capability reports, the probe vectors and the default source cache with output frozen from
the pre-shim code.

### data-platform-lakehouse v0.2.0

The lab now depends on `data-platform-lakehouse` at tag `v0.2.0` (commit `5acef0c`) with the
`pyarrow` and `iceberg` extras. They name only drivers the lab always installs: pyarrow, and
pyiceberg 0.11.1 (with its `pyarrow`, `s3fs` and `sql-postgres` extras) with psycopg 3, under the
lab's own constraints. DuckDB, the lakehouse's third driver, stays behind the lab's own extras, so
the installed distributions are the same as before, with or without extras; the only addition is
`data-platform-lakehouse` itself. Lakehouse 0.2.0 requires the same core and connectors tags as
the lab (`v0.2.0`, connectors with its `s3` extra). Its modules were extracted from lab commit
`d8ad4d5`; at `f3e6bb3` the lab copies differed from them only in their imports, in docstring
cross-references and in the differences listed below.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.research.raw` | `data_platform_lakehouse.raw.mirror` | alias | Phase 9 |
| `data_platform_lab.research.raw_extensions` | `data_platform_lakehouse.raw.extensions` | alias | Phase 9 |
| `data_platform_lab.research.raw_cli` | `data_platform_lakehouse.raw.cli` | alias | Phase 9 |
| `data_platform_lab.research.inventory` | `data_platform_lakehouse.raw.inventory` | alias | Phase 9 |
| `data_platform_lab.research.inventory_cli` | `data_platform_lakehouse.raw.inventory_cli` | alias | Phase 9 |
| `data_platform_lab.research.registry` | `data_platform_lakehouse.archive.registry` | alias | Phase 9 |
| `data_platform_lab.research.catalog` | `data_platform_lakehouse.archive.catalogue` | alias | Phase 9 |
| `data_platform_lab.curation.generic` | `data_platform_lakehouse.curation.generic` | alias | Phase 9 |
| `data_platform_lab.curation.generic_cli` | `data_platform_lakehouse.curation.cli` | alias | Phase 9 |
| `data_platform_lab.research.generic_archive` | `data_platform_lakehouse.archive.generic` | alias | Phase 9 |
| `data_platform_lab.research.cli` | `data_platform_lakehouse.archive.cli` | alias | Phase 9 |
| `data_platform_lab.research.partitioned` | `data_platform_lakehouse.archive.partitioned` | alias | Phase 9 |
| `data_platform_lab.research.partitioned_cli` | `data_platform_lakehouse.archive.partitioned_cli` | alias | Phase 9 |
| `data_platform_lab.iceberg.catalog` | `data_platform_lakehouse.iceberg.catalog` | alias | Phase 9 |
| `data_platform_lab.iceberg.store` | `data_platform_lakehouse.iceberg.store` | alias | Phase 9 |
| `data_platform_lab.analytical.export` | `data_platform_lakehouse.parquet.export` | alias | Phase 9 |
| `data_platform_lab.publishing.source` | `data_platform_lakehouse.archive.source` | alias | Phase 9 |
| `data_platform_lab.research.definitions`: `DEFINITIONS`, `unit`, `register` | `data_platform_lakehouse.archive.models_v1` | partial | Phase 9 |

Differences from the lab copies, and how the lab keeps its behaviour:

- **One set of registries.** The research registries (`MODELS`, `MANIFEST_PARSERS` and
  `COMMANDS` in `archive.registry`) and the raw contract resolvers (`CONTRACT_RESOLVERS` in
  `raw.extensions`) are now the lakehouse's extension points, and the CLI operation tables, the
  manifest-parser table and the registered contract resolver are module state of the lakehouse
  modules. Every lab path names the same objects, so they exist once. The lab's package root
  adds its loaders to them, as it added them to its own: the model definitions, the schema
  version 2 manifest parser, the research-data operations (`models`, `archive-gdp`,
  `archive-ons` and `resolve`) and the Medium-Blog contract resolver.
- **Automatic registrations.** Importing `data_platform_lakehouse.archive` adds two loaders of
  its own, which run before the lab's: they register the frozen v1 model definitions
  (`archive.models_v1`) and the schema version 2 manifest parser (`archive.generic`). The lab's
  loaders register the same objects, so whichever runs second is a no-op. The archive registry
  refuses a different definition or unit resolver under a registered dataset ID, and a different
  parser for a registered schema version.
- **v1 definitions.** `research.definitions` re-exports `DEFINITIONS`, `unit` and `register` from
  `archive.models_v1` (and `Definition` and `register_definitions` from the archive registry), and
  keeps `ONS`, `columns` and `describe_models`, which the lab's adapters and the `models` report
  use. It no longer builds the table: the builders, which derived it from the GDP curation and
  serving code and the ONS schemas, are a drift test in
  `python/tests/test_lakehouse_compatibility.py`, which checks that they still build exactly the
  lakehouse's table and unit resolver. The names the module bound only to build the table (`A10`,
  `A64`, `CWON`, `WDI`, `EUROSTAT_COLUMNS`, `EUROSTAT_KEY`, `WORLD_BANK_COLUMNS`,
  `WORLD_BANK_KEY` and `TABLES`) are gone from it; nothing imported them from there, and their
  own modules still define them.
- **Script mode.** Run with `python -m`, each CLI path (`research.raw_cli`,
  `research.inventory_cli`, `curation.generic_cli`, `research.cli` and
  `research.partitioned_cli`) is `__main__` and runs the lakehouse module's `main`, which reads
  the registrations the lab's package root adds. Imported, the path is the lakehouse module.
- **Docstrings.** Cross-references to lab modules name the core, connectors or lakehouse modules,
  and the docstrings of `archive.registry` and `raw.extensions` say that a composition root (here
  the lab's package root) adds their loaders.
- **Lab strings.** The `prog` strings (`data-platform-lab raw-data`, `raw-inventory`,
  `generic-curate` and `partitioned-data`), the research-data description, the default cache
  roots under `~/.cache/dpl/raw` and `~/.cache/data-platform-lab/research`, the
  `DiogoRibeiro7/data` registry repository and every message are unchanged.

Not deprecated:
- the packages `data_platform_lab.research`, `.curation`, `.iceberg`, `.analytical` and
  `.publishing`, whose `__init__` modules stay in the lab;
- `data_platform_lab.research.definitions` itself (`ONS`, `columns` and `describe_models`), the
  research adapters (`adapters`, `adapters_cli`), article contracts (`contracts`,
  `contracts_cli`), raw contracts (`raw_contracts`, `raw_contracts_cli`), the GDP and ONS
  curation and serving code, and `data_platform_lab.iceberg.cli`, which stay in the lab;
- `data_platform_lab.cli.main`, which dispatches `raw-data`, `raw-inventory`, `generic-curate`,
  `research-data` and `partitioned-data` to the lakehouse CLIs and still installs
  `publishing.source.resolve_pinned_source` and `analytical.export.export_parquet` in the
  connectors CLI support.

The connectors v0.2.0 section lists `analytical.export` and `publishing.source` as staying in the
lab, and the core v0.2.0 section the research registries and raw contract resolvers as lab
objects: both were true at that tag, and the rows above supersede them. `__module__` of the moved
classes and functions is now `data_platform_lakehouse...`. These modules have no loggers.
`python/tests/test_lakehouse_compatibility.py` compares the help, usage errors and JSON output of
the raw-data, raw-inventory, generic-curate, research-data and partitioned-data commands over a
temporary cache and archive, catalogue identities and `describe()` outputs from synthetic
fixtures, the registrations and the Iceberg catalogue's PyIceberg arguments with output frozen
from the pre-shim code; the part whose bytes depend on the Parquet writers is compared under
DuckDB 2.0.1 and pyarrow 26.0.1, the lock's versions.

### data-platform-pipelines v0.3.0

The lab now depends on `data-platform-pipelines` at tag `v0.3.0` (commit `f78c4a5`) with the
`postgresql` and `s3` extras. They name only drivers the lab always installs: psycopg 3 and
boto3, under the lab's own constraints. DuckDB, FastAPI, uvicorn and PyMongo, the pipelines'
other drivers, stay behind the lab's own extras (`analytics`, `serving` and `mongodb`). The lab
requests none of the extras that 0.3.0 adds for its composed CLI (`mysql`, `tidb`, `motherduck`,
`bigquery`, `firestore`, `gcp` and `parquet`): PyMySQL and the Google clients stay behind the
lab's own extras, and pyarrow comes, as before, with the lakehouse. So the installed
distributions are the same as before, with or without extras; the only addition is
`data-platform-pipelines` itself. Pipelines 0.3.0 requires the same core, connectors and
lakehouse tags as the lab (`v0.2.0`). The modules the lab aliases are those of 0.2.0,
unchanged; 0.3.0 adds only the composed CLI (`data_platform_pipelines.cli.composed`), which the
lab does not use, and its extras. The modules were copied from lab commit `3c77d31`; at
`25de60c` the lab copies differed from them only in their imports, in docstring
cross-references and in the differences listed below.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.ingestion.registry_handoff` | `data_platform_pipelines.registry.handoff` | alias | Phase 9 |
| `data_platform_lab.ingestion.registry_fetch` | `data_platform_pipelines.registry.fetch` | alias | Phase 9 |
| `data_platform_lab.ingestion.registry_cli` | `data_platform_pipelines.registry.cli` | alias | Phase 9 |
| `data_platform_lab.orchestration.local_run_guard` | `data_platform_pipelines.orchestration.run_guard` | alias | Phase 9 |
| `data_platform_lab.serving.postgres_service` | `data_platform_pipelines.serving.postgres_service` | alias | Phase 9 |
| `data_platform_lab.serving.postgres_service_cli` | `data_platform_pipelines.serving.postgres_service_cli` | alias | Phase 9 |
| `data_platform_lab.ingestion.gdp_resilience_batch` | `data_platform_pipelines.gdp_resilience.bronze` | alias | Phase 9 |
| `data_platform_lab.curation.gdp_silver_decode` | `data_platform_pipelines.gdp_resilience.decode` | alias | Phase 9 |
| `data_platform_lab.curation.gdp_silver` | `data_platform_pipelines.gdp_resilience.silver` | alias | Phase 9 |
| `data_platform_lab.curation.gdp_silver_cli` | `data_platform_pipelines.gdp_resilience.silver_cli` | alias | Phase 9 |
| `data_platform_lab.curation.gdp_gold` | `data_platform_pipelines.gdp_resilience.gold` | alias | Phase 9 |
| `data_platform_lab.curation.gdp_gold_cli` | `data_platform_pipelines.gdp_resilience.gold_cli` | alias | Phase 9 |
| `data_platform_lab.serving.gdp_postgres` | `data_platform_pipelines.gdp_resilience.postgres` | alias | Phase 9 |
| `data_platform_lab.serving.gdp_postgres_cli` | `data_platform_pipelines.gdp_resilience.postgres_cli` | alias | Phase 9 |
| `data_platform_lab.serving.gdp_reader` | `data_platform_pipelines.gdp_resilience.reader` | alias | Phase 9 |
| `data_platform_lab.serving.gdp_reader_api` | `data_platform_pipelines.gdp_resilience.reader_api` | alias | Phase 9 |
| `data_platform_lab.serving.gdp_reader_cli` | `data_platform_pipelines.gdp_resilience.reader_cli` | alias | Phase 9 |
| `data_platform_lab.orchestration.gdp_deploy` | `data_platform_pipelines.gdp_resilience.deploy` | alias | Phase 9 |
| `data_platform_lab.orchestration.gdp_deploy_cli` | `data_platform_pipelines.gdp_resilience.deploy_cli` | alias | Phase 9 |
| `data_platform_lab.curation.ons_pay` | `data_platform_pipelines.ons_pay.curation` | alias | Phase 9 |
| `data_platform_lab.curation.ons_pay_cli` | `data_platform_pipelines.ons_pay.curation_cli` | alias | Phase 9 |
| `data_platform_lab.serving.catalog` | `data_platform_pipelines.ons_pay.catalog` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_refresh` | `data_platform_pipelines.ons_pay.refresh` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_refresh_job` | `data_platform_pipelines.ons_pay.refresh_job` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_job_preparation` | `data_platform_pipelines.ons_pay.job_preparation` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_refresh_cli` | `data_platform_pipelines.ons_pay.refresh_cli` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_transform` | `data_platform_pipelines.ons_pay.transform` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_transform_cli` | `data_platform_pipelines.ons_pay.transform_cli` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_batch_audit` | `data_platform_pipelines.ons_pay.monitoring.batch_audit` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_transform_audits` | `data_platform_pipelines.ons_pay.monitoring.transform_audits` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_monitor` | `data_platform_pipelines.ons_pay.monitoring.monitor` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_monitor_cli` | `data_platform_pipelines.ons_pay.monitoring.monitor_cli` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_job_status` | `data_platform_pipelines.ons_pay.monitoring.job_status` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_job_status_cli` | `data_platform_pipelines.ons_pay.monitoring.job_status_cli` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_load_verification` | `data_platform_pipelines.ons_pay.monitoring.load_verification` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_load_verification_cli` | `data_platform_pipelines.ons_pay.monitoring.load_verification_cli` | alias | Phase 9 |
| `data_platform_lab.serving.publish_plan` | `data_platform_pipelines.ons_pay.publish_plan` | alias | Phase 9 |
| `data_platform_lab.serving.publish_plan_cli` | `data_platform_pipelines.ons_pay.publish_plan_cli` | alias | Phase 9 |
| `data_platform_lab.serving.publish_sinks` | `data_platform_pipelines.ons_pay.publish_sinks` | alias | Phase 9 |
| `data_platform_lab.serving.publish_reconcile` | `data_platform_pipelines.ons_pay.publish_reconcile` | alias | Phase 9 |
| `data_platform_lab.serving.publish_gate` | `data_platform_pipelines.ons_pay.publish_gate` | alias | Phase 9 |
| `data_platform_lab.serving.publish_evidence` | `data_platform_pipelines.ons_pay.publish_evidence` | alias | Phase 9 |
| `data_platform_lab.serving.publish_evidence_cli` | `data_platform_pipelines.ons_pay.publish_evidence_cli` | alias | Phase 9 |
| `data_platform_lab.serving.publish_cli` | `data_platform_pipelines.ons_pay.publish_cli` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_publication_status` | `data_platform_pipelines.ons_pay.monitoring.publication_status` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_publication_status_cli` | `data_platform_pipelines.ons_pay.monitoring.publication_status_cli` | alias | Phase 9 |
| `data_platform_lab.serving.postgres_catalog` | `data_platform_pipelines.ons_pay.postgres_catalog` | alias | Phase 9 |
| `data_platform_lab.serving.api` | `data_platform_pipelines.ons_pay.api` | alias | Phase 9 |
| `data_platform_lab.serving.cli` | `data_platform_pipelines.ons_pay.serving_cli` | alias | Phase 9 |
| `data_platform_lab.serving.ons_pay_compare` | `data_platform_pipelines.ons_pay.compare` | alias | Phase 9 |
| `data_platform_lab.serving.ons_pay_compare_cli` | `data_platform_pipelines.ons_pay.compare_cli` | alias | Phase 9 |
| `data_platform_lab.serving.release_store` | `data_platform_pipelines.ons_pay.release_store` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_release_health` | `data_platform_pipelines.ons_pay.monitoring.release_health` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_release_history` | `data_platform_pipelines.ons_pay.monitoring.release_history` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_alert_policy` | `data_platform_pipelines.ons_pay.monitoring.alert_policy` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_history_alerts` | `data_platform_pipelines.ons_pay.monitoring.history_alerts` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_history_replay` | `data_platform_pipelines.ons_pay.monitoring.history_replay` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_alert_comparison` | `data_platform_pipelines.ons_pay.monitoring.alert_comparison` | alias | Phase 9 |
| `data_platform_lab.observability.ons_pay_alert_comparison_gate` | `data_platform_pipelines.ons_pay.monitoring.alert_comparison_gate` | alias | Phase 9 |
| `data_platform_lab.serving.release_cli` | `data_platform_pipelines.ons_pay.release_cli` | alias | Phase 9 |
| `data_platform_lab.orchestration.neon_production` | `data_platform_pipelines.promotion.neon` | alias | Phase 9 |
| `data_platform_lab.orchestration.ons_pay_postgres_cli` | `data_platform_pipelines.ons_pay.postgres_cli` | alias | Phase 9 |
| `data_platform_lab.orchestration.research_refresh` | `data_platform_pipelines.research_refresh.refresh` | alias | Phase 9 |
| `data_platform_lab.orchestration.research_refresh_cli` | `data_platform_pipelines.research_refresh.cli` | alias | Phase 9 |
| `data_platform_lab.research.adapters` | `data_platform_pipelines.archive.adapters` | alias | Phase 9 |
| `data_platform_lab.research.adapters_cli` | `data_platform_pipelines.archive.adapters_cli` | alias | Phase 9 |

Kept in the lab for now, although pipelines copied them:

- `data_platform_lab.serving.economic_dashboard` (pipelines:
  `data_platform_pipelines.economic_dashboard.bundle`): deferred until LAB-3a. Pipelines'
  `inventory`, `publish` and `retrieve` take the dashboard repository as the keyword-only
  `source_repository`, with no default, and its command requires `--source-repository`, where
  the lab's code names the repository itself.
- `data_platform_lab.research.definitions` (pipelines:
  `data_platform_pipelines.archive.definitions`): pipelines' module defines a `register()` of
  its own, which registers the same lakehouse objects, where the lab's re-exports
  `data_platform_lakehouse.archive.models_v1.register` (the lakehouse v0.2.0 section above), and
  the lab's lakehouse compatibility tests check that identity. `DEFINITIONS`, `unit` and
  `Definition` are the same lakehouse objects through both modules; `ONS`, `columns` and
  `describe_models` are equal copies. The aliased `research.adapters` and `research.adapters_cli`
  use pipelines' copies.

Differences from the lab copies, and how the lab keeps its behaviour:

- **One set of registrations.** Pipelines adds no loaders of its own. The lab's package root
  still adds its loaders to the lakehouse registries; the research-data operations it registers
  (`models`, `archive-gdp` and `archive-ons`) are now the functions of
  `data_platform_pipelines.archive.adapters_cli`, reached through the lab path, and `resolve` is
  still the lab's. `data_platform_lab.cli.main` keeps its command table under the lab names and
  lab paths; each of its 24 pipeline commands (`registry-ingest`, `postgres-service`, the six
  `gdp-resilience-*` commands, the fourteen `ons-pay-*` commands, `research-refresh` and
  `neon-production`) now runs the pipelines module's `main`.
- **Script mode.** Run with `python -m`, each lab path that ran as a script is `__main__` and runs
  the pipelines module's `main`; imported, the path is the pipelines module.
  `serving.postgres_service_cli` and `orchestration.ons_pay_postgres_cli` never ran as scripts
  and still do not.
- **Drivers imported where they are used.** The pipelines modules import DuckDB, psycopg, FastAPI
  and pydantic inside the functions that use them, so that each imports without its extra. The
  names those imports bound at module level are gone from the lab paths: `duckdb` from
  `serving.catalog`, `serving.publish_plan` and `serving.ons_pay_compare`; `psycopg` and
  `Connection` from `serving.postgres_catalog`; `FastAPI`, `HTTPException`, `Query` and the
  query types `Vintage`, `Year`, `Limit` and `Offset` from `serving.gdp_reader_api`; and from
  `serving.api` the FastAPI and pydantic names, the query types and the response and row models
  (`create_app` builds them). Nothing in the lab imported them from these paths; the routes,
  responses and OpenAPI documents are unchanged. `serving.gdp_reader_cli` imports FastAPI with
  uvicorn before it loads the reader API, so that a missing `serving` extra is still refused
  with the lab's message, and `serving.publish_cli` names `psycopg` and `pymongo` literally
  when it loads a sink's driver, still through `importlib.import_module`, which the lab's
  tests patch.
- **Without DuckDB.** Because of that, `ons-pay-monitor`, `ons-pay-compare`,
  `ons-pay-publish-plan` and `ons-pay-release`, run without the lab's `analytics` or `serving`
  extra, no longer refuse at once with "install the serving extra first: poetry install
  --extras serving". What queries nothing runs: a missing data root or an uncurated vintage is
  reported or refused as it is with DuckDB (for example, `ons-pay-release status` prints
  `{"active": null}`); a command that queries a curated vintage raises `ModuleNotFoundError`
  for `duckdb` when it starts. With either extra installed nothing changes. Without the extras,
  `ons-pay-serve` and `gdp-resilience-serve` still refuse with the lab's messages, and every
  command's `--help` is unchanged.
- **SQL.** The Gold SQL (`curation/sql/gdp_gold_*.sql`), the ONS pay SQL
  (`curation/sql/ons_pay_*.sql`) and the dataset-service migration
  (`serving/sql/0001_curated_dataset_service.sql`) are now read from the pipelines packages
  (`gdp_resilience/sql`, `ons_pay/sql` and `serving/sql`), whose files hold the same text. The
  lab copies stay in the source tree and the wheel, but no lab code loads them any more, so
  nothing is loaded twice.
- **Docstrings.** Cross-references to lab modules name the core, connectors, lakehouse or
  pipelines modules.
- **Lab strings.** The `prog` strings, descriptions, defaults, environment variable names and
  every message are unchanged.

Not deprecated:
- the packages `data_platform_lab.ingestion`, `.curation`, `.observability`, `.orchestration`,
  `.serving` and `.research`, whose `__init__` modules stay in the lab;
- `data_platform_lab.serving.economic_dashboard` and `data_platform_lab.research.definitions`
  (above), and every lab module pipelines did not copy;
- `data_platform_lab.cli.main` and the lab's package root, which keep the command table and the
  registry loaders;
- the lab's SQL files, which stay in the source tree.

`__module__` of the moved classes and functions is now `data_platform_pipelines...`. These modules
have no loggers. `python/tests/test_pipelines_compatibility.py` checks that each lab path is the
pipelines module, that every public name the lab modules exposed is still exposed (but for the
names above), that patching a module global through a lab path reaches the pipelines code, that
the lab's SQL copies are the SQL the pipelines load, and that the registrations hold whichever
module a process imports first. It compares the help and usage errors of the 24 commands and the
JSON output of the commands that run offline (registry ingest, the dataset-service preview, the
GDP decoder and refusals, the ONS refresh, transform, monitor, job-status, load-verification,
publication, comparison and release commands, research refresh and the Neon production plans)
over temporary local fixtures with output frozen from the pre-shim code; the part whose bytes
depend on the Parquet writers is compared under DuckDB 2.0.1 and pyarrow 26.0.1, the lock's
versions.

### data-platform-access v0.2.0

The lab now depends on `data-platform-access` at tag `v0.2.0` (commit `fee8b35`) with no extras.
Access requires the core, connectors (with its `s3` extra) and lakehouse tags the lab already
pins (`v0.2.0`), DataExcept 1.2.0 and pyarrow, which the lab already installs. Its extras
(`pandas`, `polars`, `mysql`, `duckdb` and `mongodb`) serve access modules the lab does not use,
so the lab requests none of them: pandas and polars stay out of the lab's environment, and
PyMySQL, DuckDB and PyMongo stay behind the lab's own extras. So the installed distributions are
the same as before, with or without extras; the only addition is `data-platform-access` itself.
Access copied the two modules below from lab commit `3c77d31`; at `4175cd4` the lab files were
unchanged, and they differed from the access modules only in their imports and in the
differences listed below.

| Lab path (deprecated) | Replacement | Kind | Removed no earlier than |
|---|---|---|---|
| `data_platform_lab.research.contracts` | `data_platform_access.contracts.article` | alias | Phase 9 |
| `data_platform_lab.research.raw_contracts` | `data_platform_access.contracts.raw` | alias | Phase 9 |

No module access copied is kept in the lab: the only difference access's `PROVENANCE.md` records
for them (A3) is a docstring, below, and no behaviour.

Differences from the lab copies, and how the lab keeps its behaviour:

- **Imports.** `contracts.article` imports the catalogue names from
  `data_platform_lakehouse.archive.catalogue`, and `contracts.raw` the raw-mirror names from
  `data_platform_lakehouse.raw.mirror`: the modules that `research.catalog` and `research.raw`
  already are (the lakehouse v0.2.0 section). Classes, exceptions and functions are therefore the
  same objects through every path.
- **Docstring.** The module docstring of `contracts.raw` reads "Resolve existing canonical source
  contracts of consumers through the raw mirror." instead of naming the Medium-Blog repository.
  No command takes its help from it. The public registry's name (`DiogoRibeiro7/data`), the URL
  checks, every error message and the report keys and their order are unchanged.
- **Registrations.** Access registers nothing, and its package `__init__` modules import
  nothing. The lab's package root still registers its own glue: the research-data `resolve`
  operation (`research.contracts_cli.resolve`) and the raw-data contract resolver
  (`research.raw_contracts_cli.resolve_contract_files`), which now run the access functions
  through the lab paths. Importing `data_platform_lab` still imports neither module; they load
  when a command first looks the glue up, as before.
- **Schema and example.** `schemas/article-data-v1.schema.json` and
  `docs/examples/article-data.example.json` stay in the lab. Access ships the same schema as
  package data (`data_platform_access/contracts/schemas/`) and the same example in its
  repository. Neither the lab nor access loads the schema, through `importlib.resources` or a
  path: the code checks each contract itself. Nothing is loaded twice.
- **Script mode.** Neither module had a `__main__` branch. Run with `python -m`, each path still
  prints nothing and exits 0.

Not deprecated:
- the package `data_platform_lab.research`, whose `__init__` module stays in the lab;
- `research.contracts_cli` and `research.raw_contracts_cli`, which register the contracts with
  the lab's research-data and raw-data commands (access has no command line), and
  `docs/research-data-reuse.md`, which documents the contracts through those commands;
- the lab's `schemas/article-data-v1.schema.json` and `docs/examples/article-data.example.json`.

The lakehouse v0.2.0 section lists `contracts` and `raw_contracts` among the modules that stay in
the lab: that was true at that change, and the rows above supersede it. `__module__` of the moved
classes and functions is now `data_platform_access.contracts...`. These modules have no loggers.
`python/tests/test_access_compatibility.py` checks that each lab path is the access module, that
the glue stays the lab's code and runs the access functions, that every public name the lab
modules exposed is still exposed, that patching a module global through a lab path reaches the
access code, also through the glue, that the registrations hold whichever module a process
imports first, and that the lab's schema is the one access ships. It compares the help and the
contract usage errors of the raw-data and research-data commands, and, over temporary synthetic
fixtures, `RawContract.contract_sha256` and the parsed fields of raw contracts, the errors of
refused ones, the `resolve_raw_contracts` reports, the `read_contract` and `resolve_contract`
JSON of article contracts, through the archive and offline, and the output of
`raw-data --contract` and `research-data resolve`, with output frozen from the pre-shim code.

### What changes for callers

- Object identity does not change: a class, enum member or exception imported through either path
  is the same object, so `isinstance`, `except` and `is` comparisons agree.
- Module loggers are named after the core module, for example `data_platform_core.manifest`
  instead of `data_platform_lab.manifest`, and so are run-tracker loggers
  (`data_platform_core.observability.tracker.<pipeline>`). A logging filter or level set on a
  `data_platform_lab` logger name no longer applies to them; nothing in this repository sets one.
  The lab CLIs that log with `%(name)s` (for example `demo`, `sensor_demo` and `analytics`) print
  the new name on those lines.
- `__module__` of the moved classes and functions is `data_platform_core...`. Nothing in this
  repository pickles them or records their module path.
- The manifest, dotenv, storage-key, provider-report and run-report bytes, and the table
  digests, document ids and validators, are unchanged:
  `python/tests/test_core_compatibility.py` compares them with output frozen from the pre-shim
  code.

### XLSX curation dependency update (2026-12-08)

The lab advances the lakehouse and both dependent packages together:

| Package | Tag | Commit |
| --- | --- | --- |
| data-platform-lakehouse | v0.3.0 | `268caddba8e01b06124a5506d66053c356ec2871` |
| data-platform-access | v0.3.0 | `8e4cd99eb463f722e52be3a1a42aa999a38bc033` |
| data-platform-pipelines | v0.4.0 | `85653b73762acc3ed00da364e1a9da396018d7f6` |

Core and connectors stay at v0.2.0; the locked drivers and other dependencies
are unchanged. Earlier alias sections describe their original migration.
The lakehouse's new flat XLSX adapter is available through the existing generic
curation CLI and generic archive. All current aliases and recipes remain in place.

### Licence tags (2026-12-10)

Every package now has a tag released under the PolyForm Noncommercial License 1.0.0. The lab
moves all five packages together, because two tags of one package cannot be installed side by
side:

| Package | Tag | Commit |
| --- | --- | --- |
| data-platform-core | v0.2.1 | `11ea047d36dc5c1bc38b3950cd68f2c1568b94e3` |
| data-platform-connectors | v0.2.1 | `ceb498c094f7d2774f17a18a996bdffe5f55c9ce` |
| data-platform-lakehouse | v0.3.1 | `e439c525d1b8a321114a0c059e672a52075465ed` |
| data-platform-access | v0.3.1 | `ea8136b1fb19979952d5310d1588f9f18e97454b` |
| data-platform-pipelines | v0.4.2 | `ac4e32f4a19ceb5c7fb0fb1bc859fc911b480e73` |

These tags change the licence and the pins between the packages, and nothing else: core and
connectors carry the code of v0.2.0, lakehouse and access the code of v0.3.0, and pipelines the
code of v0.4.1, whose only change from v0.4.0, the lab's previous pin, is
`scripts/registry_ingest_inputs.py`; that script is not part of the installed package. The
earlier tags stay under the MIT licence they were released with.

### Oil Bulletin and AMECO adapters (2026-12-10)

Lakehouse v0.4.0 adds reviewed adapters for the Weekly Oil Bulletin workbooks and the AMECO bulk
download (`ec-oil-bulletin-prices`, `ec-oil-bulletin-rates`, `ameco-zip`). Access and pipelines
were released with that pin, and the lab moves the three together; core and connectors stay at
v0.2.1:

| Package | Tag | Commit |
| --- | --- | --- |
| data-platform-lakehouse | v0.4.0 | `e2b1b3cdceb9ce7f1ee166262569ff41329cbe2f` |
| data-platform-access | v0.4.0 | `37d1ebfebd54295a8bd84d6fca9132738fee8ad4` |
| data-platform-pipelines | v0.5.0 | `0e2923645e76af39ac704da22c7cd6c7b99fce87` |

Existing formats, recipes, Parquet bytes and catalogues are unchanged: the published
`eu-tax-incidence` catalogue and the Maddison catalogue rebuild with the same hashes. Clients
need access v0.4.0 or newer to read catalogues that contain the new formats.

### Omitting rows without values (2026-12-11)

Lakehouse v0.5.0 adds the optional recipe field `omit_rows_without`: a list of nullable columns,
and a row in which all of them are null is left out before the quality gates. Access v0.5.0 and
pipelines v0.6.0 were released with that pin, and the lab moves the three together; core and
connectors stay at v0.2.1:

| Package | Tag | Commit |
| --- | --- | --- |
| data-platform-lakehouse | v0.5.0 | `cb2440187e3562dea4f16d768259884d35e8377c` |
| data-platform-access | v0.5.0 | `1a7cb7b4dd6e7fb37d3375b0454d4aa72913b6c0` |
| data-platform-pipelines | v0.6.0 | `f398cf6302a31e156431f6e8db0bb94a2dec22ad` |

A recipe without the field curates the same bytes as before: the published Maddison Parquet
(`377f8dca`) rebuilds byte for byte from its earlier recipe. The catalogue keeps its fields, and
access v0.4.0 reads a catalogue curated with the rule. The Maddison recipe now omits the 107,864
country-years with neither measure (23,280 rows remain), so its next curation publishes a new
version; the earlier version, with the full grid, stays published.
