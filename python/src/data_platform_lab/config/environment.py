"""Deterministic, provider-scoped loading of selected settings.

Precedence, lowest to highest, for each *name*:

1. ``.env`` - shared, non-sensitive defaults;
2. ``.env.<provider>`` - one file per selected provider, in the order requested
   (for example ``.env.r2``, ``.env.neon``, ``.env.tidb``);
3. ``.env.local`` - machine-local overrides;
4. the process environment.

Only the names an operation asks for are retained; every other assignment in the files is
discarded and never reaches ``os.environ``. Empty values count as unset, so blank
placeholders never hide a value from a lower layer. Files are found in the directory named
by ``DPL_ENV_DIR`` or, failing that, the nearest ancestor of the working directory that
contains ``.env.example`` (the repository root). Values are read, never executed.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from data_platform_lab.config.dotenv import is_valid_key, read_dotenv
from data_platform_lab.config.errors import ConfigurationError

ENV_DIRECTORY_VARIABLE = "DPL_ENV_DIR"
ROOT_MARKER = ".env.example"
SHARED_FILE = ".env"
LOCAL_FILE = ".env.local"
PROCESS = "process environment"
_PROVIDER = re.compile(r"[a-z][a-z0-9]{0,31}")


def find_environment_root(
    start: Path | None = None, *, environ: Mapping[str, str] | None = None
) -> Path | None:
    """Return the directory that holds the environment files, or ``None`` if there is none."""
    settings = os.environ if environ is None else environ
    explicit = settings.get(ENV_DIRECTORY_VARIABLE, "").strip()
    if explicit:
        root = Path(explicit).expanduser()
        if not root.is_dir():
            raise ConfigurationError(
                f"{ENV_DIRECTORY_VARIABLE} does not name a directory.",
                invalid=(ENV_DIRECTORY_VARIABLE,),
            )
        return root.resolve()
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / ROOT_MARKER).is_file():
            return candidate
    return None


def default_root(environ: Mapping[str, str] | None) -> Path | None:
    """Return the file root for a command.

    A real run (``environ is None``) discovers the repository's files. An injected
    environment, as tests use, reads no files unless it names ``DPL_ENV_DIR`` itself.
    """
    if environ is None:
        return find_environment_root()
    if environ.get(ENV_DIRECTORY_VARIABLE, "").strip():
        return find_environment_root(environ=environ)
    return None


def environment_files(root: Path, providers: Sequence[str]) -> tuple[Path, ...]:
    """Return candidate files in increasing precedence; missing files are skipped later."""
    for provider in providers:
        if _PROVIDER.fullmatch(provider) is None or provider in {"local", "example"}:
            raise ConfigurationError(f"Invalid provider environment name {provider!r}.")
    if len(set(providers)) != len(providers):
        raise ConfigurationError("Each provider environment may be selected only once.")
    return (
        root / SHARED_FILE,
        *(root / f".env.{provider}" for provider in providers),
        root / LOCAL_FILE,
    )


@dataclass(frozen=True, slots=True)
class ResolvedSettings:
    """Selected setting values and, separately, where each one came from.

    ``repr`` shows names and sources only.
    """

    values: Mapping[str, str] = field(repr=False)
    sources: Mapping[str, str]

    def get(self, name: str) -> str | None:
        """Return the resolved value, or ``None`` when unset in every layer."""
        return self.values.get(name)

    def source(self, name: str) -> str | None:
        """Return the label of the layer that supplied ``name``."""
        return self.sources.get(name)

    def describe(self) -> dict[str, str]:
        """Map each resolved name to its source label; never includes values."""
        return dict(sorted(self.sources.items()))


def load_settings(
    names: Iterable[str],
    *,
    providers: Sequence[str] = (),
    environ: Mapping[str, str] | None = None,
    root: Path | None = None,
) -> ResolvedSettings:
    """Resolve only ``names`` from the selected files and the process environment.

    ``root=None`` reads no files (the process environment alone); pass the result of
    :func:`find_environment_root` to include files. ``environ`` defaults to ``os.environ``.
    """
    selected = tuple(dict.fromkeys(names))
    invalid = tuple(name for name in selected if not is_valid_key(name))
    if invalid:
        raise ConfigurationError("Invalid setting names requested.", invalid=invalid)
    process = os.environ if environ is None else environ
    values: dict[str, str] = {}
    sources: dict[str, str] = {}
    if root is not None:
        for path in environment_files(root, providers):
            if not path.is_file():
                continue
            layer = read_dotenv(path)
            for name in selected:
                value = layer.get(name, "")
                if value:
                    values[name] = value
                    sources[name] = path.name
    for name in selected:
        value = process.get(name, "")
        if value:
            values[name] = value
            sources[name] = PROCESS
    return ResolvedSettings(values, sources)


def present_names(root: Path, providers: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """List the non-empty setting *names* defined by each existing file (for diagnostics)."""
    result: dict[str, tuple[str, ...]] = {}
    for path in environment_files(root, providers):
        if path.is_file():
            result[path.name] = tuple(
                sorted(name for name, value in read_dotenv(path).items() if value)
            )
    return result
