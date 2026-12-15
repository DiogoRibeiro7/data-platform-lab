# Migration inventory

Generated from an AST import analysis of `python/src/data_platform_lab` at the commit named in
[README.md](README.md). Every module, test, workflow, configuration file and documentation page has
one destination. A module that must be split names its second destination in the note.

Destinations: `core`, `connectors`, `lakehouse`, `access`, `pipelines` (public packages),
`data-platform` (private control plane) and `lab` (stays in this repository).

## Summary

| Destination | Modules | Lines |
|---|---|---|
| core | 19 | 2616 |
| connectors | 57 | 12168 |
| lakehouse | 17 | 3448 |
| access | 2 | 350 |
| pipelines | 70 | 18448 |
| lab | 31 | 5229 |

| Destination | Tests | Docs | Workflows |
|---|---|---|---|
| core | 6 | 1 | 0 |
| connectors | 24 | 9 | 4 |
| lakehouse | 7 | 6 | 1 |
| access | 2 | 1 | 0 |
| pipelines | 64 | 65 | 1 |
| data-platform | 0 | 2 | 8 |
| lab | 19 | 27 | 4 |
| all | 1 | 0 | 2 |

## Python modules

Classification follows the specification: shared infrastructure, generic, provider-specific,
domain-specific, operational configuration, educational, compatibility. SDKs marked *lazy* are
imported inside functions.

| Module | Lines | Destination | Class | Target | SDKs | Note |
|---|---|---|---|---|---|---|
| (package root) | 8 | lab | compatibility | data_platform_lab |  | package root keeps re-exports during migration |
| analytical | 1 | lab | compatibility | data_platform_lab |  | package root keeps re-exports during migration |
| analytical.engine | 392 | connectors | provider-specific | analytical.duckdb, analytical.motherduck | duckdb (lazy) | split local DuckDB from MotherDuck attach; keep policies |
| analytical.export | 75 | lakehouse | generic | parquet.export | arrow (lazy) | query result to verified Parquet |
| analytics | 357 | lab | educational |  | sqlite | SQLite e-commerce demo |
| benchmark | 19 | lab | educational |  |  | ingestion benchmark exercise |
| benchmark.cli | 128 | lab | educational |  |  | ingestion benchmark exercise |
| benchmark.runner | 334 | lab | educational |  |  | ingestion benchmark exercise |
| broker | 6 | connectors | provider-specific | streaming |  |  |
| broker.cli | 52 | connectors | provider-specific | cli.kafka |  | local smoke command |
| broker.kafka | 164 | connectors | provider-specific | streaming.kafka | dataexcept, kafka (lazy) |  |
| broker.store | 39 | core | shared infrastructure | protocols.EventBroker |  | protocol to core; in-memory broker to connectors.streaming.memory |
| cli | 5 | lab | compatibility |  |  | umbrella CLI dispatches to package CLIs |
| cli.main | 138 | lab | compatibility |  |  | umbrella CLI dispatches to package CLIs |
| config | 21 | core | shared infrastructure | config |  |  |
| config.cli | 175 | connectors | generic | cli.config |  | inspects names and roles across providers, never values |
| config.cloudflare | 82 | connectors | provider-specific | object_storage.r2 |  |  |
| config.dotenv | 145 | core | shared infrastructure | config.dotenv |  |  |
| config.environment | 153 | core | shared infrastructure | config.environment |  | process environment keeps precedence |
| config.errors | 40 | core | shared infrastructure | errors |  |  |
| config.gcp | 389 | connectors | provider-specific | google.settings |  |  |
| config.mongodb | 375 | connectors | provider-specific | document.mongodb.settings |  | is_loopback from config.tidb moves to core |
| config.motherduck | 216 | connectors | provider-specific | analytical.motherduck.settings |  |  |
| config.object_storage | 362 | connectors | generic | object_storage.roles |  | least-privilege S3 roles |
| config.pipeline | 100 | core | generic | config.jobs |  | JSON job parameters |
| config.providers | 807 | core | shared infrastructure | providers |  | split: capability/evidence/quota model to core; documented capabilities to each connector; deployed identities, tiers and regions to data-platform |
| config.secrets | 51 | core | shared infrastructure | config.secrets |  | redaction utilities |
| config.tidb | 244 | connectors | provider-specific | relational.tidb.settings |  |  |
| curation | 1 | pipelines | domain-specific |  |  |  |
| curation.gdp_gold | 389 | pipelines | domain-specific | gdp_resilience.gold |  |  |
| curation.gdp_gold_cli | 54 | pipelines | domain-specific | gdp_resilience.gold_cli |  |  |
| curation.gdp_silver | 428 | pipelines | domain-specific | gdp_resilience.silver | duckdb (lazy) |  |
| curation.gdp_silver_cli | 90 | pipelines | domain-specific | gdp_resilience.silver_cli |  |  |
| curation.gdp_silver_decode | 328 | pipelines | domain-specific | gdp_resilience.decode |  |  |
| curation.generic | 635 | lakehouse | generic | curation | duckdb (lazy) | declarative Silver curation |
| curation.generic_cli | 71 | lakehouse | generic | curation.cli |  |  |
| curation.ons_pay | 439 | pipelines | domain-specific | ons_pay.curation | dataexcept, duckdb (lazy) |  |
| curation.ons_pay_cli | 51 | pipelines | domain-specific | ons_pay.curation_cli |  |  |
| demo | 416 | lab | educational |  |  | e-commerce demo |
| documents | 1 | core | generic | documents |  |  |
| documents.contracts | 129 | core | generic | documents |  | table-to-document contract |
| documents.publication | 188 | connectors | generic | document.publication |  | DocumentSink protocol to core |
| gcp | 1 | connectors | provider-specific | google |  | shared auth, errors, project and settings for the Google adapters |
| gcp.auth | 190 | connectors | provider-specific | google | google-cloud (lazy) | shared auth, errors, project and settings for the Google adapters |
| gcp.bigquery | 571 | connectors | provider-specific | analytical.bigquery | google-cloud (lazy) |  |
| gcp.capabilities | 336 | connectors | provider-specific | cli.google.capabilities |  | probes BigQuery and Firestore together |
| gcp.cli | 545 | connectors | provider-specific | cli.google |  |  |
| gcp.errors | 220 | connectors | provider-specific | google |  | shared auth, errors, project and settings for the Google adapters |
| gcp.firestore | 499 | connectors | provider-specific | document.firestore | google-cloud (lazy) |  |
| gcp.project | 99 | connectors | provider-specific | google |  | shared auth, errors, project and settings for the Google adapters |
| gcp.publication | 351 | connectors | provider-specific | cli.google.publication | arrow (lazy) | publishes to BigQuery and Firestore |
| gcp.pubsub | 174 | connectors | provider-specific | streaming.pubsub | google-cloud (lazy) | inactive provider |
| gcp.quota | 315 | connectors | provider-specific | cli.google.quota |  |  |
| gcp.runtime | 132 | connectors | provider-specific | cli.google.runtime |  | take a resolved source table instead of importing research.catalog |
| gcp.storage | 152 | connectors | provider-specific | object_storage.gcs | dataexcept, google-cloud (lazy) | inactive provider |
| iceberg | 6 | lakehouse | generic | iceberg |  | PostgreSQL-backed SQL catalogue |
| iceberg.catalog | 55 | lakehouse | generic | iceberg | iceberg (lazy) | PostgreSQL-backed SQL catalogue |
| iceberg.cli | 89 | lakehouse | generic | iceberg | arrow (lazy) | PostgreSQL-backed SQL catalogue |
| iceberg.store | 81 | lakehouse | generic | iceberg |  | PostgreSQL-backed SQL catalogue |
| ingestion | 10 | lab | compatibility |  |  |  |
| ingestion.__main__ | 5 | lab | educational |  |  |  |
| ingestion.api_cli | 100 | lab | educational |  |  | exercise 02 |
| ingestion.api_pipeline | 292 | lab | educational |  | dataexcept | exercise 02 |
| ingestion.cli | 64 | lab | educational |  |  | exercise 01 |
| ingestion.csv_pipeline | 177 | lab | educational |  |  | exercise 01 |
| ingestion.gdp_resilience_batch | 258 | pipelines | domain-specific | gdp_resilience.bronze |  |  |
| ingestion.registry_cli | 199 | pipelines | generic | registry.cli |  | uses private parser helpers of serving.publish_cli; move them to a shared CLI module |
| ingestion.registry_fetch | 320 | pipelines | generic | registry.fetch |  | duplicates data_registry.fetch |
| ingestion.registry_handoff | 458 | pipelines | generic | registry.handoff |  | duplicates data_registry.handoff_verification |
| manifest | 111 | core | generic | manifest | dataexcept | pipeline output manifests |
| metadata | 6 | connectors | provider-specific | relational.postgresql.run_metadata |  |  |
| metadata.cli | 52 | connectors | provider-specific | cli.run_metadata |  | local smoke command |
| metadata.postgres | 221 | connectors | provider-specific | relational.postgresql.run_metadata | dataexcept, postgresql (lazy) |  |
| metadata.store | 27 | core | shared infrastructure | protocols.RunStore |  |  |
| mongodb | 1 | connectors | provider-specific | document.mongodb |  |  |
| mongodb.atlas | 300 | connectors | provider-specific | document.mongodb.atlas |  | Atlas Administration API |
| mongodb.capabilities | 522 | connectors | provider-specific | document.mongodb.capabilities |  | move tidb.vector import to connectors.vector |
| mongodb.cli | 312 | connectors | provider-specific | cli.mongodb |  |  |
| mongodb.quota | 87 | connectors | provider-specific | document.mongodb |  |  |
| mongodb.store | 287 | connectors | provider-specific | document.mongodb | mongodb (lazy) |  |
| motherduck | 1 | connectors | provider-specific | analytical.motherduck |  |  |
| motherduck.account | 71 | connectors | provider-specific | analytical.motherduck |  |  |
| motherduck.capabilities | 337 | connectors | provider-specific | analytical.motherduck.capabilities | arrow (lazy) | move tidb.vector import to connectors.vector |
| motherduck.cli | 504 | connectors | provider-specific | cli.motherduck |  |  |
| motherduck.publication | 311 | connectors | provider-specific | analytical.motherduck | arrow (lazy) |  |
| motherduck.quota | 105 | connectors | provider-specific | analytical.motherduck |  |  |
| mysql | 1 | connectors | provider-specific | relational.mysql |  | engine layer reused by TiDB |
| mysql.client | 458 | connectors | provider-specific | relational.mysql | mysql (lazy) | engine layer reused by TiDB |
| mysql.publication | 372 | connectors | provider-specific | relational.mysql |  | engine layer reused by TiDB |
| mysql.types | 65 | connectors | provider-specific | relational.mysql |  | engine layer reused by TiDB |
| observability | 23 | core | shared infrastructure | observability |  |  |
| observability.ons_pay_alert_comparison | 297 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_alert_comparison_gate | 203 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_alert_policy | 193 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_history_alerts | 398 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_history_replay | 223 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_job_status | 327 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_job_status_cli | 38 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_load_verification | 293 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_load_verification_cli | 59 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_monitor | 638 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_monitor_cli | 83 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_publication_status | 228 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_publication_status_cli | 95 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_release_health | 242 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_release_history | 646 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.ons_pay_transform_audits | 285 | pipelines | domain-specific | ons_pay.monitoring |  | thresholds and schedules to data-platform |
| observability.textfile | 68 | core | shared infrastructure | observability.textfile |  | Prometheus textfile export |
| observability.tracker | 297 | core | shared infrastructure | observability.tracker |  | run metadata and timing |
| ons_pay_demo | 488 | lab | educational |  | mongodb (lazy), postgresql | isolated Docker demo |
| orchestration | 21 | pipelines | generic | orchestration |  |  |
| orchestration.customer_etl | 172 | lab | educational |  |  | orchestrated exercise |
| orchestration.gdp_deploy | 474 | pipelines | domain-specific | gdp_resilience.deploy | postgresql | schedule and credentials to data-platform |
| orchestration.gdp_deploy_cli | 121 | pipelines | domain-specific | gdp_resilience.deploy_cli |  |  |
| orchestration.local_run_guard | 95 | pipelines | generic | orchestration.run_guard |  |  |
| orchestration.neon_production | 397 | pipelines | domain-specific | promotion | postgresql | promotes GDP and ONS artifacts; production targets to data-platform |
| orchestration.ons_pay_job_preparation | 193 | pipelines | domain-specific | ons_pay.refresh |  |  |
| orchestration.ons_pay_postgres_cli | 300 | pipelines | domain-specific | ons_pay.refresh | postgresql |  |
| orchestration.ons_pay_refresh | 565 | pipelines | domain-specific | ons_pay.refresh |  |  |
| orchestration.ons_pay_refresh_cli | 334 | pipelines | domain-specific | ons_pay.refresh |  |  |
| orchestration.ons_pay_refresh_job | 194 | pipelines | domain-specific | ons_pay.refresh |  |  |
| orchestration.ons_pay_transform | 355 | pipelines | domain-specific | ons_pay.refresh |  |  |
| orchestration.ons_pay_transform_cli | 125 | pipelines | domain-specific | ons_pay.refresh |  |  |
| orchestration.research_refresh | 256 | pipelines | generic | research_refresh |  | schedule to data-platform |
| orchestration.research_refresh_cli | 104 | pipelines | generic | research_refresh.cli |  |  |
| orchestration.runner | 254 | pipelines | generic | orchestration.runner |  |  |
| publishing | 1 | connectors | generic | publication |  |  |
| publishing.cli_support | 62 | connectors | generic | cli.support |  |  |
| publishing.source | 167 | core | generic | tables | arrow (lazy) | split: SourceTable and content hashing to core; source_from_catalog to lakehouse |
| recovery | 5 | lab | educational |  |  | local Kafka to Garage to Iceberg recovery drill |
| recovery.cli | 184 | lab | educational |  |  | local Kafka to Garage to Iceberg recovery drill |
| recovery.pipeline | 229 | lab | educational |  | arrow (lazy), dataexcept | local Kafka to Garage to Iceberg recovery drill |
| research | 1 | lakehouse | generic | archive |  |  |
| research.adapters | 227 | pipelines | domain-specific | archive_adapters | duckdb (lazy) | adapts GDP and ONS models into the archive |
| research.catalog | 552 | lakehouse | generic | archive.catalogue |  | split: archive format and publish_catalogue to lakehouse; DataCatalog read path and verified cache to access |
| research.cli | 233 | lakehouse | generic | archive.cli |  |  |
| research.contracts | 97 | access | generic | contracts |  | article dependency contracts |
| research.definitions | 230 | pipelines | domain-specific | definitions |  | registered into the lakehouse through a definitions registry |
| research.generic_archive | 427 | lakehouse | generic | archive.generic | duckdb (lazy) | break catalog <-> generic_archive cycle with a manifest-parser registry |
| research.inventory | 243 | lakehouse | generic | raw.inventory | dataexcept | parses the registry's unversioned key_format |
| research.inventory_cli | 44 | lakehouse | generic | raw.inventory_cli |  |  |
| research.partitioned | 566 | lakehouse | generic | archive.partitioned | duckdb (lazy) |  |
| research.partitioned_cli | 139 | lakehouse | generic | archive.partitioned_cli |  |  |
| research.raw | 139 | lakehouse | generic | raw.mirror |  | Bronze raw mirror |
| research.raw_cli | 92 | lakehouse | generic | raw.cli |  |  |
| research.raw_contracts | 253 | access | generic | compat.medium_blog |  | consumer contract adapter |
| sensor_demo | 368 | lab | educational |  |  | sensor demo |
| serving | 1 | pipelines | domain-specific | ons_pay.serving |  |  |
| serving.api | 287 | pipelines | domain-specific | ons_pay.api | fastapi | FastAPI over pinned Gold |
| serving.catalog | 456 | pipelines | domain-specific | ons_pay.catalog | duckdb | superseded by access discovery |
| serving.cli | 120 | pipelines | domain-specific | ons_pay.serving_cli | fastapi (lazy) |  |
| serving.economic_dashboard | 139 | pipelines | domain-specific | economic_dashboard |  | schedule and bucket to data-platform |
| serving.gdp_postgres | 555 | pipelines | domain-specific | gdp_resilience.postgres | duckdb (lazy), postgresql |  |
| serving.gdp_postgres_cli | 115 | pipelines | domain-specific | gdp_resilience.postgres_cli | postgresql |  |
| serving.gdp_reader | 261 | pipelines | domain-specific | gdp_resilience.reader | postgresql | read path superseded by access |
| serving.gdp_reader_api | 81 | pipelines | domain-specific | gdp_resilience.reader_api | fastapi |  |
| serving.gdp_reader_cli | 76 | pipelines | domain-specific | gdp_resilience.reader_cli | fastapi | drop the orchestration.gdp_deploy import |
| serving.ons_pay_compare | 398 | pipelines | domain-specific | ons_pay.compare | duckdb |  |
| serving.ons_pay_compare_cli | 67 | pipelines | domain-specific | ons_pay.compare_cli |  |  |
| serving.postgres_catalog | 387 | pipelines | domain-specific | ons_pay.postgres_catalog | postgresql |  |
| serving.postgres_service | 307 | pipelines | domain-specific | serving.postgres_service | postgresql | shared by GDP and ONS publication; reads private ONS table definitions |
| serving.postgres_service_cli | 71 | pipelines | domain-specific | serving.postgres_service_cli | postgresql |  |
| serving.publish_cli | 560 | pipelines | domain-specific | ons_pay.publish_cli |  |  |
| serving.publish_evidence | 750 | pipelines | domain-specific | ons_pay.publish_evidence |  | acceptance receipt model to core |
| serving.publish_evidence_cli | 76 | pipelines | domain-specific | ons_pay.publish_evidence_cli |  |  |
| serving.publish_gate | 150 | pipelines | domain-specific | ons_pay.publish_gate |  |  |
| serving.publish_plan | 442 | pipelines | domain-specific | ons_pay.publish_plan | duckdb |  |
| serving.publish_plan_cli | 58 | pipelines | domain-specific | ons_pay.publish_plan_cli |  |  |
| serving.publish_reconcile | 327 | pipelines | domain-specific | ons_pay.publish_reconcile |  | duplicates connector read-back verification |
| serving.publish_sinks | 248 | pipelines | domain-specific | ons_pay.publish_sinks |  | duplicates connector publication; converge on connectors |
| serving.release_cli | 362 | pipelines | domain-specific | ons_pay.release_cli |  | drop observability alert imports into a pipeline module |
| serving.release_store | 646 | pipelines | domain-specific | ons_pay.release_store |  |  |
| storage | 19 | connectors | provider-specific | object_storage |  |  |
| storage.cli | 80 | connectors | provider-specific | cli.object_storage |  | local smoke command |
| storage.config | 118 | connectors | generic | object_storage.selection |  |  |
| storage.local | 128 | connectors | provider-specific | object_storage.local |  | BlobStore protocol and StorageError to core |
| storage.s3 | 304 | connectors | provider-specific | object_storage.s3 | dataexcept, s3 (lazy) | reused by R2 and Garage |
| streaming | 28 | lab | educational |  |  | streaming exercise |
| streaming.cli | 147 | lab | educational |  |  | streaming exercise |
| streaming.processor | 316 | lab | educational |  | dataexcept | streaming exercise |
| tidb | 1 | connectors | provider-specific | relational.tidb |  |  |
| tidb.capabilities | 471 | connectors | provider-specific | relational.tidb |  |  |
| tidb.cli | 330 | connectors | provider-specific | cli.tidb |  |  |
| tidb.identities | 168 | connectors | provider-specific | relational.tidb.identities |  | operator-run; identity names to data-platform |
| tidb.quota | 100 | connectors | provider-specific | relational.tidb |  |  |
| tidb.vector | 143 | connectors | generic | vector |  | split: literals and synthetic vectors to connectors.vector; distance SQL stays TiDB |
| transform | 45 | lab | educational |  |  | exercises 04-05 |
| transform.incremental_etl | 284 | lab | educational |  |  | exercises 04-05 |
| transform.snapshot_diff | 349 | lab | educational |  |  | exercises 04-05 |
| utils | 5 | lab | compatibility |  |  | empty |
| validation | 35 | core | generic | validation |  |  |
| validation.rules | 292 | core | generic | validation |  |  |
| validation.runner | 110 | core | generic | validation |  |  |
| warehouse | 21 | lab | educational |  |  | SQLite warehouse exercise |
| warehouse.cli | 148 | lab | educational |  |  | SQLite warehouse exercise |
| warehouse.loader | 386 | lab | educational |  | sqlite | SQLite warehouse exercise |

## Tests

A test that imports modules bound for several destinations belongs to the highest layer it touches;
the lower layers get their own contract tests during extraction. Live tests need local services.

| Test file | Destination | Note |
|---|---|---|
| conftest.py | all | shared fixtures, split per package |
| gcp_fakes.py | connectors | Google Cloud client fakes |
| test_analytical_engine.py | lakehouse | also exercises connectors, core; through the umbrella CLI |
| test_analytics.py | lab | educational |
| test_api_pipeline.py | lab | educational |
| test_benchmark.py | lab | educational |
| test_broker_kafka.py | connectors |  |
| test_cli_main.py | lab | umbrella CLI only |
| test_config.py | core |  |
| test_config_environment.py | core |  |
| test_config_gcp.py | connectors | also exercises core |
| test_config_mongodb.py | connectors | also exercises core |
| test_config_motherduck.py | connectors | also exercises core |
| test_config_object_storage.py | connectors | also exercises core |
| test_config_providers.py | connectors | also exercises core; through the umbrella CLI |
| test_config_tidb.py | connectors | also exercises core |
| test_csv_pipeline.py | lab | educational |
| test_customer_etl.py | lab | educational; also uses pipelines |
| test_demo.py | lab | educational; also uses core |
| test_documents_publication.py | connectors | also exercises core |
| test_economic_dashboard.py | pipelines | also exercises connectors |
| test_env_templates.py | core |  |
| test_gcp_auth_project.py | connectors |  |
| test_gcp_bigquery.py | connectors |  |
| test_gcp_cli.py | connectors | also exercises core |
| test_gcp_firestore.py | connectors | also exercises core |
| test_gcp_inactive_services.py | connectors | also exercises core |
| test_gcp_publication.py | connectors | also exercises core |
| test_gdp_deploy.py | pipelines |  |
| test_gdp_deploy_live.py | pipelines | also exercises lakehouse (live: needs services) |
| test_gdp_gold.py | pipelines |  |
| test_gdp_postgres.py | pipelines |  |
| test_gdp_postgres_live.py | pipelines |  (live: needs services) |
| test_gdp_reader.py | pipelines |  |
| test_gdp_resilience_batch.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_gdp_silver.py | pipelines | also exercises connectors |
| test_generic_adapters.py | lakehouse |  |
| test_generic_archive.py | access | also exercises connectors, lakehouse |
| test_generic_curation.py | lakehouse |  |
| test_iceberg_store.py | lakehouse |  |
| test_incremental_etl.py | lab | educational |
| test_local_run_guard.py | pipelines |  |
| test_manifest.py | lab | educational; also uses core |
| test_manifest_dataexcept.py | core |  |
| test_metadata_postgres.py | connectors | also exercises core |
| test_mongodb_atlas.py | connectors | also exercises core; through the umbrella CLI |
| test_motherduck_cli.py | connectors | also exercises core; through the umbrella CLI |
| test_mysql_client.py | connectors | also exercises core |
| test_mysql_publication.py | connectors |  |
| test_neon_environment.py | pipelines |  |
| test_neon_production.py | pipelines |  |
| test_observability.py | core |  |
| test_ons_pay_alert_comparison_gate.py | pipelines | through the umbrella CLI |
| test_ons_pay_alert_policy.py | pipelines | through the umbrella CLI |
| test_ons_pay_alert_policy_comparison.py | pipelines | through the umbrella CLI |
| test_ons_pay_compare.py | pipelines | through the umbrella CLI |
| test_ons_pay_curation.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_demo.py | lab | educational; also uses connectors, pipelines |
| test_ons_pay_demo_launcher.py | lab | tests the demo launcher script |
| test_ons_pay_demo_live.py | lab | tests the demo container (live: needs services) |
| test_ons_pay_history_alerts.py | pipelines | through the umbrella CLI |
| test_ons_pay_history_replay.py | pipelines | through the umbrella CLI |
| test_ons_pay_job_preparation.py | pipelines | through the umbrella CLI |
| test_ons_pay_job_status.py | pipelines | also exercises connectors, core; through the umbrella CLI |
| test_ons_pay_load_only.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_load_verification.py | pipelines | also exercises connectors, core; through the umbrella CLI |
| test_ons_pay_monitor.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_observability_export.py | pipelines | also exercises core |
| test_ons_pay_postgres_serving.py | pipelines |  |
| test_ons_pay_postgres_serving_live.py | pipelines |  (live: needs services) |
| test_ons_pay_postgres_workflow.py | pipelines | through the umbrella CLI |
| test_ons_pay_postgres_workflow_live.py | pipelines |  (live: needs services) |
| test_ons_pay_publication_metrics.py | pipelines | also exercises core; through the umbrella CLI |
| test_ons_pay_publication_status.py | pipelines | also exercises core; through the umbrella CLI |
| test_ons_pay_publish_baseline.py | pipelines |  |
| test_ons_pay_publish_cli.py | pipelines | through the umbrella CLI |
| test_ons_pay_publish_evidence.py | pipelines | also exercises core; through the umbrella CLI |
| test_ons_pay_publish_gate.py | pipelines |  |
| test_ons_pay_publish_mongodb_live.py | pipelines |  (live: needs services) |
| test_ons_pay_publish_plan.py | pipelines | through the umbrella CLI |
| test_ons_pay_publish_postgres_live.py | pipelines |  (live: needs services) |
| test_ons_pay_publish_reconcile.py | pipelines |  |
| test_ons_pay_publish_sinks.py | pipelines |  |
| test_ons_pay_refresh.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_refresh_guard.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_refresh_job.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_release.py | pipelines | through the umbrella CLI |
| test_ons_pay_release_health.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_release_history.py | pipelines | through the umbrella CLI |
| test_ons_pay_remote_refresh.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_s3_live.py | pipelines | also exercises connectors; through the umbrella CLI (live: needs services) |
| test_ons_pay_s3_storage.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_s3_verification.py | pipelines | also exercises connectors, core; through the umbrella CLI |
| test_ons_pay_serving.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_transform.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_ons_pay_transform_monitor.py | pipelines | also exercises connectors, core; through the umbrella CLI |
| test_partitioned_archive.py | lakehouse | also exercises connectors |
| test_pipeline_manifests.py | lab | educational; also uses core |
| test_postgres_dataset_service.py | pipelines | through the umbrella CLI |
| test_postgres_dataset_service_live.py | pipelines | also exercises connectors, core (live: needs services) |
| test_raw_contracts.py | access | also exercises lakehouse |
| test_raw_inventory.py | lakehouse | also exercises connectors |
| test_raw_resolver.py | lakehouse |  |
| test_recovery_pipeline.py | lab | educational; also uses connectors, core |
| test_registry_fetch.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_registry_fetch_retries.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_registry_handoff_ingestion.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_registry_ingest_inputs.py | pipelines | tests scripts/registry_ingest_inputs.py |
| test_registry_verified_reuse.py | pipelines | also exercises connectors; through the umbrella CLI |
| test_research_catalog.py | pipelines | also exercises access, connectors, lakehouse |
| test_research_catalog_s3_live.py | pipelines | also exercises connectors, lakehouse (live: needs services) |
| test_research_refresh.py | pipelines | also exercises connectors, lakehouse |
| test_runner.py | pipelines |  |
| test_sensor_demo.py | lab | educational |
| test_snapshot_diff.py | lab | educational |
| test_storage_local.py | connectors |  |
| test_storage_s3.py | connectors |  |
| test_streaming.py | lab | educational |
| test_streaming_io.py | lab | educational |
| test_tidb_cli.py | connectors | also exercises core; through the umbrella CLI |
| test_tidb_vector.py | connectors |  |
| test_validation.py | core |  |
| test_warehouse.py | lab | educational |

## GitHub Actions workflows

Hosted workflows (those reading secrets) move to the private control plane only after their
replacement has passed there; until then they keep running here.

| Workflow | Destination | Note |
|---|---|---|
| economic-dashboard-handoff.yml | data-platform | hosted publication with secrets |
| gcp-integration.yml | data-platform | hosted, Workload Identity Federation |
| gdp-resilience-ingestion.yml | pipelines | offline fixture run; hosted variant to data-platform |
| iceberg-integration.yml | lakehouse | local Docker PostgreSQL catalogue |
| javascript.yml | lab |  |
| kafka-integration.yml | connectors | local Docker Kafka; lab keeps the exercise |
| mongodb-atlas.yml | data-platform | hosted, scheduled |
| mongodb-integration.yml | connectors | local Docker MongoDB |
| motherduck.yml | data-platform | hosted, scheduled |
| ons-pay-demo.yml | lab | isolated Docker demo |
| platform-recovery.yml | lab | local recovery drill |
| postgres-integration.yml | connectors | local Docker PostgreSQL |
| prune-merged-branches.yml | all | repository hygiene, copied where wanted |
| python.yml | lab | every new repo gets its own lint, type and unit workflow |
| registry-ingestion.yml | data-platform | hosted R2 writes; offline checks to pipelines |
| research-refresh.yml | data-platform | hosted, scheduled |
| s3-integration.yml | connectors | local Docker Garage |
| secret-scan.yml | all | copied to every new repository |
| tidb-publication.yml | data-platform | hosted publication |
| tidb-verification.yml | data-platform | hosted, scheduled |

## Documentation

| Page | Destination | Note |
|---|---|---|
| 01-csv-ingestion-pipeline.md | lab |  |
| 02-api-ingestion-pipeline.md | lab |  |
| 03-validation-framework.md | lab |  |
| 04-incremental-etl-pipeline.md | lab |  |
| 05-snapshot-diff.md | lab |  |
| 06-orchestration-runner.md | lab |  |
| 07-observability.md | lab |  |
| benchmark-exercise.md | lab |  |
| central-research-refresh.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| cloudflare-r2.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| config-driven-workflows.md | lab |  |
| configuration.md | core |  |
| current-state-review.md | lab |  |
| debt-adjustment-incidence-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| detroit-berlin-techno-heritage-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| economic-dashboard-handoff.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| economic-dashboard-refresh.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| end-to-end-demo.md | lab |  |
| eu-engel-basic-needs-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| eu-funds-absorption-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| eu-government-finance-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| europe-pay-productivity-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| europe-quality-of-life-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| european-football-club-control-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| exercise-index.md | lab |  |
| gdp-resilience-deployment.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| gdp-resilience-gold.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| gdp-resilience-ingestion.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| gdp-resilience-postgres.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| gdp-resilience-reader.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| gdp-resilience-silver.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| generic-research-archive.md | lakehouse |  |
| generic-silver-curation.md | lakehouse |  |
| google-cloud.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| house-techno-origins-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| household-wealth-debt-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ibiza-tourism-clubs-history-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| iceberg-analytical-tables.md | lakehouse |  |
| ine-rents-registry-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| kafka-event-broker.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| llm-political-reference-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| local-development.md | lab |  |
| milestone-m1.md | lab |  |
| milestone-m2.md | lab |  |
| milestone-m3.md | lab |  |
| mongodb-atlas.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| motherduck.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| neon-integration.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| neon-ons-pay-runbook.md | data-platform | operational runbook |
| neon-production-promotion.md | data-platform | operational runbook |
| new-york-dance-clubs-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| oecd-health-systems-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-alert-comparison-gates.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-alert-policy-comparison.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-alerting.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-analytics.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-history-alerting.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-history-replay.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-job-status.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-load-verification.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-monitoring.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-offline-transform.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-portable-publishing.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-postgres-research.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-postgres-workflow.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-publishing-demo.md | lab |  |
| ons-pay-publishing-readiness.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-publishing-release-notes.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-refresh-jobs.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-refresh.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-release-comparison.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-release-health-history.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-release-health.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-release-lifecycle.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-s3-storage.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| ons-pay-serving.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| orchestrated-workflow.md | lab |  |
| partitioned-research-archive.md | lakehouse |  |
| persistent-postgres-datasets.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| platform-conventions.md | lab |  |
| platform-recovery.md | lab |  |
| portugal-electronic-music-1990s-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| portugal-gdp-population-revision-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| portugal-public-contracts-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| postgres-run-metadata.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| postwar-settlement-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| raw-mirror-inventory.md | lakehouse |  |
| raw-registry-mirror.md | lakehouse |  |
| rdatasets-glmm-benchmarks-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| registry-handoff-ingestion.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| registry-ingestion.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| repo-audit.md | lab |  |
| research-data-reuse.md | access |  |
| roadmap.md | lab |  |
| s3-object-storage.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| san-francisco-dance-floor-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| sec-edgar-buyback-events-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| sensor-pipeline-demo.md | lab |  |
| skab-pump-testbed-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| snap-arxiv-citation-networks-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| sp500-buybacks-ceo-pay-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| spending-line-multipliers-panel-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| sports-franchise-relocation-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| sqlite-analytics-demo.md | lab |  |
| streaming-exercise.md | lab |  |
| structural-break-benchmark-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| testing-strategy.md | lab |  |
| tidb.md | connectors | generic usage; deployment identifiers, setup state and run links to data-platform |
| uci-feature-selection-benchmarks-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| us-germany-gdp-gap-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| us-house-votes-seats-proposal.md | pipelines | pipeline definition; schedules and production targets to data-platform |
| warehouse-cli.md | lab |  |

## Configuration, SQL, infrastructure and other assets

| Path | Destination | Note |
|---|---|---|
| python/pyproject.toml, poetry.lock | all | each package gets its own; lab pins packages by tag |
| python/src/data_platform_lab/curation/sql/*.sql | pipelines | ONS pay and GDP Gold SQL |
| python/src/data_platform_lab/serving/sql/0001_curated_dataset_service.sql | pipelines | ONS pay dataset service schema |
| sql/platform/001_pipeline_runs.sql | connectors | run-metadata schema |
| sql/analytics, sql/ddl, sql/dml, sql/warehouse | lab | exercise SQL |
| configs/benchmark.json, streaming.json, warehouse.json | lab | exercise parameters |
| configs/gdp-resilience-sources.json | pipelines | source pins; also recorded in the registry's consumer records |
| configs/generic-silver-pilot.json | lakehouse | curation fixture |
| configs/ons-pay-alert-*.example.json | pipelines | sanitised examples |
| configs/research-ingest/* | pipelines | research ingestion recipes |
| configs/research-refresh-pilot* | data-platform | accepted pins for the hosted refresh |
| schemas/article-data-v1.schema.json | access | consumer dependency contract |
| docs/examples/article-data.example.json | access |  |
| docs/examples/ons-pay-* | pipelines | monitoring examples |
| infra/garage | connectors | local S3 test service; lab keeps a copy for demos |
| infra/postgres-datasets-test | connectors | local PostgreSQL test service |
| infra/ons-pay-demo | lab | demo image |
| docker-compose (postgres, mongodb, kafka, garage) | lab | connectors CI starts its own services |
| scripts/gdp_reader.{py,R}, ons_pay_reader.{py,R}, research_data.R | access | reader examples become SDK examples |
| scripts/economic_dashboard_bundle.mjs | pipelines | dashboard bundle |
| scripts/ons_pay_publishing_demo.py | lab |  |
| scripts/registry_ingest_inputs.py | pipelines | loads the registry's mirror_to_r2.py by path |
| javascript/ (package.json, yarn.lock, src, tests) | lab | JavaScript examples |
| package.json (root, @neon/config, @neon/env) | data-platform | Neon tooling |
| data/sample/* | lab | redistributable sample data |
| .env.example and .env.*.example | core | sanitised examples per package; populated files stay local |
| .env, .env.local, .env.r2, .env.neon, .env.tidb, .env.mongodb, .env.motherduck, .env.gcp | local | never committed; data-platform documents names only |
