# Module dependency graph

An AST import analysis of `python/src/data_platform_lab`: 196 modules, 42,259
lines. Imports inside functions count. SDK names are grouped (for example `google-cloud`, `s3`).

## Packages

| Package | Modules | Lines | Imports packages | SDKs |
|---|---|---|---|---|
| serving | 25 | 6940 | config, curation, manifest, observability, orchestration, storage | duckdb, fastapi, postgresql |
| observability | 19 | 4636 | curation, orchestration, serving, storage | - |
| orchestration | 16 | 3960 | config, curation, ingestion, research, serving, storage, validation | postgresql |
| gcp | 13 | 3585 | broker, config, documents, publishing, research, storage | arrow, dataexcept, google-cloud |
| research | 14 | 3243 | config, curation, orchestration, serving, storage | dataexcept, duckdb |
| config | 14 | 3160 | storage | - |
| curation | 10 | 2486 | config, ingestion, research, storage | dataexcept, duckdb |
| ingestion | 10 | 1883 | manifest, serving, storage | dataexcept |
| mongodb | 6 | 1509 | config, documents, publishing, research, tidb | mongodb |
| motherduck | 6 | 1329 | analytical, config, publishing, research, tidb | arrow |
| tidb | 6 | 1213 | config, mysql, publishing, research | - |
| mysql | 4 | 896 | config, publishing | mysql |
| transform | 3 | 678 | manifest | - |
| storage | 5 | 649 | - | dataexcept, s3 |
| warehouse | 3 | 555 | config, manifest | sqlite |
| streaming | 3 | 491 | config, manifest | dataexcept |
| ons_pay_demo | 1 | 488 | curation, ingestion, serving, storage | mongodb, postgresql |
| benchmark | 3 | 481 | config | - |
| analytical | 3 | 468 | config, publishing | arrow, duckdb |
| validation | 3 | 437 | - | - |
| recovery | 3 | 418 | broker, iceberg, metadata, observability, storage, streaming | arrow, dataexcept |
| demo | 1 | 416 | ingestion, manifest, observability, validation | - |
| sensor_demo | 1 | 368 | manifest, observability, orchestration | - |
| analytics | 1 | 357 | - | sqlite |
| documents | 3 | 318 | publishing | - |
| metadata | 4 | 306 | observability | dataexcept, postgresql |
| broker | 4 | 261 | - | dataexcept, kafka |
| iceberg | 4 | 231 | - | arrow, iceberg |
| publishing | 3 | 230 | config, research | arrow |
| cli | 2 | 143 | benchmark, broker, config, curation, gcp, iceberg, ingestion, metadata, mongodb, motherduck, observability, orchestration, recovery, research, serving, storage, streaming, tidb, warehouse | - |
| manifest | 1 | 111 | - | dataexcept |
| (root) | 1 | 8 | - | - |
| utils | 1 | 5 | - | - |

## Cycles

### Package level

One strongly connected component of six packages: `curation`, `ingestion`, `observability`, `orchestration`, `research`, `serving`.
It exists because domain code (ONS pay, GDP resilience) lives inside packages that are otherwise
generic, so each package reaches into the others' domain modules. The edges inside the component:

| From | To | Module edges | Examples |
|---|---|---|---|
| curation | ingestion | 4 | `curation.gdp_gold` -> `ingestion.gdp_resilience_batch`; `curation.gdp_silver` -> `ingestion.gdp_resilience_batch`; `curation.gdp_silver` -> `ingestion.registry_handoff` (+1) |
| curation | research | 5 | `curation.generic` -> `research.inventory`; `curation.generic` -> `research.raw`; `curation.generic_cli` -> `research.inventory` (+2) |
| ingestion | serving | 1 | `ingestion.registry_cli` -> `serving.publish_cli` |
| observability | curation | 4 | `observability.ons_pay_job_status` -> `curation.ons_pay`; `observability.ons_pay_monitor` -> `curation.ons_pay`; `observability.ons_pay_release_history` -> `curation.ons_pay` (+1) |
| observability | orchestration | 6 | `observability.ons_pay_job_status` -> `orchestration.ons_pay_refresh`; `observability.ons_pay_job_status` -> `orchestration.ons_pay_refresh_job`; `observability.ons_pay_load_verification` -> `orchestration.ons_pay_refresh` (+3) |
| observability | serving | 18 | `observability.ons_pay_alert_comparison` -> `serving.catalog`; `observability.ons_pay_alert_comparison` -> `serving.release_store`; `observability.ons_pay_history_alerts` -> `serving.catalog` (+15) |
| orchestration | curation | 10 | `orchestration.gdp_deploy` -> `curation.gdp_gold`; `orchestration.gdp_deploy` -> `curation.gdp_silver`; `orchestration.gdp_deploy` -> `curation.gdp_silver_decode` (+7) |
| orchestration | ingestion | 8 | `orchestration.customer_etl` -> `ingestion.csv_pipeline`; `orchestration.gdp_deploy` -> `ingestion.gdp_resilience_batch`; `orchestration.ons_pay_postgres_cli` -> `ingestion.registry_fetch` (+5) |
| orchestration | research | 8 | `orchestration.research_refresh` -> `research.catalog`; `orchestration.research_refresh` -> `research.generic_archive`; `orchestration.research_refresh` -> `research.inventory` (+5) |
| orchestration | serving | 20 | `orchestration.gdp_deploy` -> `serving.gdp_postgres`; `orchestration.gdp_deploy` -> `serving.gdp_reader`; `orchestration.gdp_deploy_cli` -> `serving.gdp_postgres` (+17) |
| research | curation | 6 | `research.adapters` -> `curation.gdp_gold`; `research.adapters` -> `curation.gdp_silver`; `research.definitions` -> `curation.gdp_silver` (+3) |
| research | orchestration | 2 | `research.adapters` -> `orchestration.gdp_deploy`; `research.cli` -> `orchestration.gdp_deploy` |
| research | serving | 3 | `research.adapters` -> `serving.catalog`; `research.adapters` -> `serving.gdp_postgres`; `research.definitions` -> `serving.gdp_postgres` |
| serving | curation | 7 | `serving.catalog` -> `curation.ons_pay`; `serving.gdp_postgres` -> `curation.gdp_gold`; `serving.gdp_postgres` -> `curation.gdp_silver` (+4) |
| serving | observability | 9 | `serving.release_cli` -> `observability.ons_pay_alert_comparison`; `serving.release_cli` -> `observability.ons_pay_alert_comparison_gate`; `serving.release_cli` -> `observability.ons_pay_alert_policy` (+6) |
| serving | orchestration | 1 | `serving.gdp_reader_cli` -> `orchestration.gdp_deploy` |

Moving the domain modules into `data-platform-pipelines` removes the component: every edge above
then starts or ends inside pipelines, which may import everything below it.

### Module level

- `research.catalog` <-> `research.generic_archive`
- `observability.ons_pay_monitor` <-> `observability.ons_pay_transform_audits`

The first is a deferred import: `research.catalog.parse_manifest` imports
`research.generic_archive.parse_generic_manifest` inside the function. A manifest-parser registry
in the lakehouse breaks it. The second is ONS monitoring code; it moves to pipelines and is cut
there (see the last table).

## Provider coupling

- `mongodb.capabilities` and `motherduck.capabilities` import `tidb.vector` for validated vector
  literals and deterministic synthetic vectors. Those move to `connectors.vector`.
- `tidb.*` builds on `mysql.client`, and `motherduck.*` on `analytical.engine`: engine-level reuse
  the specification asks for, kept inside connectors.
- `gcp.pubsub` implements `broker.store.EventBroker`; `gcp.storage` implements
  `storage.local.BlobStore`. Both protocols move to core.
- `gcp`, `mongodb`, `motherduck` and `tidb` CLIs import `research.catalog` to resolve a catalogue
  pin before publishing; `publishing.source` does the same. Connectors should accept a resolved
  `SourceTable`, and the pin resolution moves up to the lakehouse.

## Edges that break the target layering

Target order, lowest first: core, connectors, lakehouse, access, pipelines, data-platform, lab. An
import from a lower layer into a higher one must be cut or inverted before extraction. With the
destinations in [migration-inventory.md](migration-inventory.md), 14 module edges do:

| From layer | To layer | Module | Imports |
|---|---|---|---|
| core | connectors | `publishing.source` | `config.object_storage` |
| core | lakehouse | `publishing.source` | `research.catalog` |
| connectors | lakehouse | `gcp.runtime` | `research.catalog` |
| connectors | lakehouse | `mongodb.cli` | `research.catalog` |
| connectors | lakehouse | `motherduck.cli` | `analytical.export` |
| connectors | lakehouse | `motherduck.cli` | `research.catalog` |
| connectors | lakehouse | `tidb.cli` | `research.catalog` |
| lakehouse | access | `research.cli` | `research.contracts` |
| lakehouse | access | `research.raw_cli` | `research.raw_contracts` |
| lakehouse | pipelines | `research.catalog` | `research.definitions` |
| lakehouse | pipelines | `research.cli` | `orchestration.gdp_deploy` |
| lakehouse | pipelines | `research.cli` | `research.adapters` |
| lakehouse | pipelines | `research.cli` | `research.definitions` |
| lakehouse | pipelines | `research.generic_archive` | `research.definitions` |

How each is cut:

- `publishing.source`: split. `SourceTable`, `canonical_value` and `canonical_sha256` have no
  platform imports and go to core; `source_from_catalog` goes to the lakehouse.
- `research.*` -> `research.definitions` / `research.adapters`: the lakehouse defines a definitions
  registry; pipelines register the GDP and ONS definitions into it.
- `research.cli` -> `orchestration.gdp_deploy`, `research.contracts`; `research.raw_cli` ->
  `research.raw_contracts`: the commands that need higher layers move with them (access CLI,
  pipelines CLI). The lakehouse CLI keeps archive operations only.
- Provider CLIs -> `research.catalog`, `analytical.export`: publish commands take a resolved table;
  catalogue-pin resolution happens in the pipelines publish command.

## Edges cut inside a destination

Inside a destination the target subpackages must be acyclic too. These 11 further
module edges are cut:

| Module | Imports | Cut |
|---|---|---|
| `config.mongodb` | `config.tidb` | is_loopback moves to core |
| `tidb.vector` | `mysql.client` | distance SQL stays in relational.tidb; literals and synthetic vectors go to connectors.vector |
| `mongodb.capabilities` | `tidb.vector` | use connectors.vector |
| `motherduck.capabilities` | `tidb.vector` | use connectors.vector |
| `ingestion.registry_cli` | `serving.publish_cli` | shared parser helpers move to a pipelines CLI module |
| `observability.ons_pay_transform_audits` | `observability.ons_pay_monitor` | module cycle: shared monitor records move to their own module |
| `research.catalog` | `research.generic_archive` | manifest-parser registry |
| `motherduck.account` | `publishing.cli_support` | output helper moves below the CLI layer |
| `serving.postgres_service` | `serving.publish_plan` | table definitions are passed in, not imported |
| `serving.postgres_service` | `serving.publish_sinks` | column types are passed in, not imported |
| `serving.postgres_service_cli` | `serving.publish_cli` | shared parser helpers move to a pipelines CLI module |

With all 25 cuts made, the graph of target subpackages (for
example `connectors:document`, `lakehouse:archive`, `pipelines:ons_pay`) has no cycle. The check
removes the cut edges and runs Tarjan's algorithm over what remains.
