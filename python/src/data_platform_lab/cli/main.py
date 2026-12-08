"""Unified command-line entry point for Data Platform Lab.

Importing this module also installs the lakehouse services the provider CLIs use but sit
below: the research catalogue's pinned-source resolver and the verified Parquet export.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable

from data_platform_connectors.cli.config import main as config_main
from data_platform_connectors.cli.google import bigquery_main, firestore_main, gcp_main
from data_platform_connectors.cli.mongodb import main as mongodb_main
from data_platform_connectors.cli.motherduck import install_parquet_exporter
from data_platform_connectors.cli.motherduck import main as motherduck_main
from data_platform_connectors.cli.support import install_source_resolver
from data_platform_connectors.cli.tidb import main as tidb_main
from data_platform_lakehouse.archive.cli import main as research_data_main
from data_platform_lakehouse.archive.partitioned_cli import main as partitioned_data_main
from data_platform_lakehouse.archive.source import resolve_pinned_source
from data_platform_lakehouse.curation.cli import main as generic_curate_main
from data_platform_lakehouse.parquet.export import export_parquet
from data_platform_lakehouse.raw.cli import main as raw_data_main
from data_platform_lakehouse.raw.inventory_cli import main as raw_inventory_main
from data_platform_pipelines.gdp_resilience.bronze import main as gdp_resilience_ingest_main
from data_platform_pipelines.gdp_resilience.deploy_cli import main as gdp_resilience_deploy_main
from data_platform_pipelines.gdp_resilience.gold_cli import main as gdp_resilience_gold_main
from data_platform_pipelines.gdp_resilience.postgres_cli import main as gdp_resilience_postgres_main
from data_platform_pipelines.gdp_resilience.reader_cli import main as gdp_resilience_serve_main
from data_platform_pipelines.gdp_resilience.silver_cli import main as gdp_resilience_silver_main
from data_platform_pipelines.ons_pay.compare_cli import main as ons_pay_compare_main
from data_platform_pipelines.ons_pay.curation_cli import main as ons_pay_curate_main
from data_platform_pipelines.ons_pay.monitoring.job_status_cli import (
    main as ons_pay_job_status_main,
)
from data_platform_pipelines.ons_pay.monitoring.load_verification_cli import (
    main as ons_pay_load_verify_main,
)
from data_platform_pipelines.ons_pay.monitoring.monitor_cli import main as ons_pay_monitor_main
from data_platform_pipelines.ons_pay.monitoring.publication_status_cli import (
    main as ons_pay_publication_status_main,
)
from data_platform_pipelines.ons_pay.postgres_cli import main as ons_pay_postgres_main
from data_platform_pipelines.ons_pay.publish_cli import main as ons_pay_publish_main
from data_platform_pipelines.ons_pay.publish_evidence_cli import (
    main as ons_pay_publication_history_main,
)
from data_platform_pipelines.ons_pay.publish_plan_cli import main as ons_pay_publish_plan_main
from data_platform_pipelines.ons_pay.refresh_cli import main as ons_pay_refresh_main
from data_platform_pipelines.ons_pay.release_cli import main as ons_pay_release_main
from data_platform_pipelines.ons_pay.serving_cli import main as ons_pay_serve_main
from data_platform_pipelines.ons_pay.transform_cli import main as ons_pay_transform_main
from data_platform_pipelines.promotion.neon import main as neon_production_main
from data_platform_pipelines.registry.cli import main as registry_ingest_main
from data_platform_pipelines.research_refresh.cli import main as research_refresh_main
from data_platform_pipelines.serving.postgres_service_cli import main as postgres_service_main

from data_platform_lab.benchmark.cli import main as benchmark_main
from data_platform_lab.broker.cli import main as broker_main
from data_platform_lab.iceberg.cli import main as iceberg_main
from data_platform_lab.metadata.cli import main as metadata_main
from data_platform_lab.recovery.cli import main as recovery_main
from data_platform_lab.storage.cli import main as storage_main
from data_platform_lab.streaming.cli import main as streaming_main
from data_platform_lab.warehouse.cli import main as warehouse_main

CommandHandler = Callable[[list[str] | None], None]

# The provider CLIs (gcp, bigquery, firestore, mongodb, motherduck, tidb) are dispatched as
# they are, so the services they need from the layer above are installed here, once.
install_source_resolver(resolve_pinned_source)
install_parquet_exporter(export_parquet)

_COMMANDS: dict[str, CommandHandler] = {
    "benchmark": benchmark_main,
    "bigquery": bigquery_main,
    "broker": broker_main,
    "config": config_main,
    "firestore": firestore_main,
    "gcp": gcp_main,
    "gdp-resilience-deploy": gdp_resilience_deploy_main,
    "gdp-resilience-gold": gdp_resilience_gold_main,
    "gdp-resilience-ingest": gdp_resilience_ingest_main,
    "gdp-resilience-postgres": gdp_resilience_postgres_main,
    "gdp-resilience-serve": gdp_resilience_serve_main,
    "gdp-resilience-silver": gdp_resilience_silver_main,
    "generic-curate": generic_curate_main,
    "iceberg": iceberg_main,
    "metadata": metadata_main,
    "mongodb": mongodb_main,
    "motherduck": motherduck_main,
    "neon-production": neon_production_main,
    "postgres-service": postgres_service_main,
    "ons-pay-compare": ons_pay_compare_main,
    "ons-pay-curate": ons_pay_curate_main,
    "ons-pay-job-status": ons_pay_job_status_main,
    "ons-pay-load-verify": ons_pay_load_verify_main,
    "ons-pay-monitor": ons_pay_monitor_main,
    "ons-pay-publish": ons_pay_publish_main,
    "ons-pay-postgres": ons_pay_postgres_main,
    "ons-pay-publication-history": ons_pay_publication_history_main,
    "ons-pay-publication-status": ons_pay_publication_status_main,
    "ons-pay-publish-plan": ons_pay_publish_plan_main,
    "ons-pay-refresh": ons_pay_refresh_main,
    "ons-pay-release": ons_pay_release_main,
    "ons-pay-serve": ons_pay_serve_main,
    "ons-pay-transform": ons_pay_transform_main,
    "partitioned-data": partitioned_data_main,
    "raw-data": raw_data_main,
    "raw-inventory": raw_inventory_main,
    "recovery": recovery_main,
    "registry-ingest": registry_ingest_main,
    "research-data": research_data_main,
    "research-refresh": research_refresh_main,
    "storage": storage_main,
    "stream": streaming_main,
    "tidb": tidb_main,
    "warehouse": warehouse_main,
}


def _build_parser() -> argparse.ArgumentParser:
    """Build the top-level parser without duplicating child command options."""
    parser = argparse.ArgumentParser(
        prog="data-platform-lab",
        description="Unified entry point for Data Platform Lab workflows.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=sorted(_COMMANDS),
        help="Workflow to run. Remaining arguments are passed to that workflow.",
    )
    parser.add_argument(
        "arguments",
        nargs=argparse.REMAINDER,
        help=argparse.SUPPRESS,
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    """Dispatch to a workflow CLI while preserving its existing arguments."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return

    _COMMANDS[args.command](args.arguments)


if __name__ == "__main__":
    main()
