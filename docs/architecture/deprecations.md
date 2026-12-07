# Deprecations

Lab modules that now re-export a platform package ([ADR 0004](adr/0004-compatibility-layer.md)).
Each one keeps working, with no logic of its own and a docstring that names its replacement. New
code imports the replacement. No path here is removed before Phase 9, and then only after the
consumers in [consumer-inventory.md](consumer-inventory.md) have been migrated and verified.

## data-platform-core v0.1.0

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

## data-platform-core v0.2.0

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

## data-platform-connectors v0.1.0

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

## What changes for callers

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
