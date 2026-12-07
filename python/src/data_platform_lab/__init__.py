"""Data Platform Lab — hands-on data engineering exercises in Python.

This package contains structured modules for practicing data engineering
patterns: ingestion, transformation, validation, storage, orchestration,
observability, streaming, warehouse queries, and CLI tooling.
"""

from data_platform_connectors.relational.tidb import settings as _tidb_settings

from data_platform_lab.research import raw_extensions as _raw_extensions
from data_platform_lab.research import registry as _research_registry

__version__ = "0.1.0"

# data-platform-connectors has no default TiDB database. The lab keeps its own, as before the
# TiDB settings moved there; the connectors module reads it on every call
# (docs/architecture/deprecations.md).
_tidb_settings.DEFAULT_DATABASE = "data_platform_lab"

# The package root is the lab's composition root for the research archive. The archive
# modules look up model definitions, manifest parsers and higher-layer commands in
# registries instead of importing them. Python imports this module before any submodule,
# so these loaders are in place before the first lookup, and each lookup runs its group's
# loaders on first use. Modules that never look anything up keep their import cost.


def _register_model_definitions() -> None:
    """Register the GDP and ONS model definitions with the research archive."""
    from data_platform_lab.research import definitions

    definitions.register()


def _register_manifest_parsers() -> None:
    """Register the generic Silver (schema version 2) catalogue manifest parser."""
    from data_platform_lab.research import generic_archive

    generic_archive.register()


def _register_research_commands() -> None:
    """Register the research-data operations that need domain models or article contracts."""
    from data_platform_lab.research import adapters_cli, contracts_cli

    adapters_cli.register()
    contracts_cli.register()


def _register_raw_commands() -> None:
    """Register the raw-data resolver for Medium-Blog source contracts."""
    from data_platform_lab.research import raw_contracts_cli

    raw_contracts_cli.register()


_research_registry.MODELS.add_loader(_register_model_definitions)
_research_registry.MANIFEST_PARSERS.add_loader(_register_manifest_parsers)
_research_registry.COMMANDS.add_loader(_register_research_commands)
_raw_extensions.CONTRACT_RESOLVERS.add_loader(_register_raw_commands)
