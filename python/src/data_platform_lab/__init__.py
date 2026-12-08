"""Data Platform Lab — hands-on data engineering exercises in Python.

This package contains structured modules for practicing data engineering
patterns: ingestion, transformation, validation, storage, orchestration,
observability, streaming, warehouse queries, and CLI tooling.
"""

from pathlib import Path as _Path

from data_platform_connectors.analytical.motherduck import (
    capabilities as _motherduck_capabilities,
)
from data_platform_connectors.cli import support as _cli_support
from data_platform_connectors.document.mongodb import capabilities as _mongodb_capabilities
from data_platform_connectors.providers import registry as _provider_registry
from data_platform_connectors.relational.tidb import settings as _tidb_settings
from data_platform_lakehouse.archive import registry as _archive_registry
from data_platform_lakehouse.raw import extensions as _raw_extensions

__version__ = "0.1.0"

# data-platform-connectors has no default TiDB database. The lab keeps its own, as before the
# TiDB settings moved there; the connectors module reads it on every call
# (docs/architecture/deprecations.md).
_tidb_settings.DEFAULT_DATABASE = "data_platform_lab"

# Connectors 0.2.0 gives these neutral defaults too, and the lab keeps its own, as before the
# modules moved there: the seeds of the MongoDB and MotherDuck probe vectors, and the research
# cache that the provider CLIs pass to the pinned-source resolver as their default
# --cache-root. Each is read when it is used, so every lab path sees the lab's value
# (docs/architecture/deprecations.md).
_mongodb_capabilities.VECTOR_SEED = "dpl-mongodb"
_motherduck_capabilities.VECTOR_SEED = "dpl-motherduck"
_cli_support.DEFAULT_CACHE = _Path.home() / ".cache/data-platform-lab/research"

# The package root is the lab's composition root for the research archive. The archive
# modules, now data-platform-lakehouse's, look up model definitions, manifest parsers and
# higher-layer commands in its registries instead of importing them. Python imports this
# module before any submodule, so these loaders are in place before the first lookup, and
# each lookup runs its group's loaders on first use. Modules that never look anything up
# keep their import cost. The connectors provider registry is filled the same way.
#
# The lakehouse's archive package adds loaders of its own, which run first: they register
# its frozen v1 model definitions (archive.models_v1) and the schema version 2 manifest
# parser. The lab's loaders register the same objects, because research.definitions
# re-exports the frozen table and research.generic_archive is the lakehouse module, so
# whichever runs second is a no-op; the registry refuses different definitions or another
# parser (docs/architecture/deprecations.md).


def _register_model_definitions() -> None:
    """Register the GDP and ONS model definitions with the research archive.

    They are the lakehouse's frozen v1 definitions and unit resolver, re-exported by
    ``data_platform_lab.research.definitions``.
    """
    from data_platform_lab.research import definitions

    definitions.register()


def _register_manifest_parsers() -> None:
    """Register the generic Silver (schema version 2) catalogue manifest parser."""
    from data_platform_lakehouse.archive import generic as generic_archive

    generic_archive.register()


def _register_research_commands() -> None:
    """Register the research-data operations that need domain models or article contracts."""
    from data_platform_pipelines.archive import adapters_cli

    from data_platform_lab.research import contracts_cli

    adapters_cli.register()
    contracts_cli.register()


def _register_raw_commands() -> None:
    """Register the raw-data resolver for Medium-Blog source contracts."""
    from data_platform_lab.research import raw_contracts_cli

    raw_contracts_cli.register()


def _register_providers() -> None:
    """Register the lab's providers in the data-platform-connectors provider registry.

    The registry starts empty. The configuration CLI, the provider CLIs, their capability
    reports and every quota assessment read it, so they see the lab's providers in the order
    of ``data_platform_lab.config.providers.PROVIDERS``.
    """
    from data_platform_lab.config import providers

    _provider_registry.install_providers(providers.PROVIDERS)


_archive_registry.MODELS.add_loader(_register_model_definitions)
_archive_registry.MANIFEST_PARSERS.add_loader(_register_manifest_parsers)
_archive_registry.COMMANDS.add_loader(_register_research_commands)
_raw_extensions.CONTRACT_RESOLVERS.add_loader(_register_raw_commands)
_provider_registry.REGISTRATIONS.add_loader(_register_providers)
