"""Platform configuration: JSON job parameters and provider settings.

* :mod:`~data_platform_core.config.pipeline` - JSON job files for config-driven CLIs
  (``defaults < config file < CLI flags``);
* :mod:`~data_platform_core.config.dotenv` and :mod:`~data_platform_core.config.environment` -
  strict dotenv parsing and provider-scoped, deterministic settings precedence;
* :mod:`~data_platform_connectors.object_storage.roles` - least-privilege object-storage roles;
* :mod:`~data_platform_lab.config.providers` - provider capabilities and free-tier quotas.

The JSON loader names are re-exported here for the existing ``from data_platform_lab.config
import load_config`` callers.
"""

from data_platform_core.config.pipeline import (
    ConfigError,
    load_config,
    merge_config,
    validate_config,
)

__all__ = ["ConfigError", "load_config", "merge_config", "validate_config"]
