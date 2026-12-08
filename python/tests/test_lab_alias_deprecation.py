"""Importing a deprecated lab path from outside the lab warns; the lab's own code never does.

Each pure-alias module listed in ``docs/architecture/deprecations.md`` calls
``data_platform_lab._deprecation.warn_moved`` just before it binds its package module through
``sys.modules``. These tests import alias paths afresh: the ``sys.modules`` entry and the parent
package attribute are removed for the test and put back afterwards, so the alias module runs again
whatever other tests imported before, and they see what they saw before.
"""

from __future__ import annotations

import ast
import importlib
import sys
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import data_platform_core.arguments
import pytest

import data_platform_lab
from data_platform_lab._deprecation import LabAliasDeprecationWarning

_PACKAGE = Path(data_platform_lab.__file__).parent
_HERE = Path(__file__).resolve()
_MISSING = object()


def _aliases() -> list[str]:
    """The lab modules whose source binds ``sys.modules[__name__]``: the pure aliases."""
    found = []
    for path in sorted(_PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if any(
            isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "sys.modules[__name__]"
            for node in ast.walk(tree)
        ):
            found.append(".".join(path.relative_to(_PACKAGE.parent).with_suffix("").parts))
    return found


ALIASES = _aliases()


@contextmanager
def _fresh(name: str) -> Iterator[None]:
    """Let ``name`` be imported afresh inside the block; restore the previous state after it."""
    parent_name, _, leaf = name.rpartition(".")
    parent = importlib.import_module(parent_name)
    module = sys.modules.pop(name, _MISSING)
    attribute = parent.__dict__.pop(leaf, _MISSING)
    try:
        yield
    finally:
        sys.modules.pop(name, None)
        parent.__dict__.pop(leaf, None)
        if isinstance(module, ModuleType):
            sys.modules[name] = module
        if attribute is not _MISSING:
            setattr(parent, leaf, attribute)


def _message(old: str, new: str) -> str:
    return (
        f"{old} is deprecated: import {new} instead. The lab path is removed in a later Phase 9 "
        "step; see docs/architecture/deprecations.md."
    )


def _alias_warnings(caught: list[warnings.WarningMessage]) -> list[warnings.WarningMessage]:
    return [w for w in caught if issubclass(w.category, LabAliasDeprecationWarning)]


def test_the_aliases_are_found() -> None:
    assert len(ALIASES) > 100
    assert "data_platform_lab.arguments" in ALIASES
    assert "data_platform_lab._deprecation" not in ALIASES


@pytest.mark.parametrize("name", ALIASES)
def test_importing_an_alias_path_from_outside_the_lab_warns(name: str) -> None:
    with _fresh(name), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        module = importlib.import_module(name)
        # The alias still binds the package module object, under both names.
        assert module.__name__ != name
        assert sys.modules[name] is module is sys.modules[module.__name__]
    [warning] = _alias_warnings(caught)
    assert issubclass(warning.category, DeprecationWarning)
    assert str(warning.message) == _message(name, module.__name__)
    # Attributed to the importing code (this test), past importlib and the alias module.
    assert Path(warning.filename).resolve() == _HERE


def test_an_import_statement_is_attributed_to_its_line() -> None:
    with _fresh("data_platform_lab.arguments"), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        line = sys._getframe().f_lineno + 1
        import data_platform_lab.arguments as arguments
    [warning] = _alias_warnings(caught)
    assert (Path(warning.filename).resolve(), warning.lineno) == (_HERE, line)
    assert arguments is data_platform_core.arguments


def test_a_from_import_of_the_submodule_warns() -> None:
    with _fresh("data_platform_lab.arguments"), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        from data_platform_lab import arguments
    [warning] = _alias_warnings(caught)
    assert str(warning.message) == _message(
        "data_platform_lab.arguments", "data_platform_core.arguments"
    )
    assert arguments is data_platform_core.arguments


def test_pytest_sees_a_deprecation_warning() -> None:
    with (
        _fresh("data_platform_lab.arguments"),
        pytest.warns(DeprecationWarning, match=r"^data_platform_lab\.arguments is deprecated"),
    ):
        importlib.import_module("data_platform_lab.arguments")


_LAB_CODE = {
    "statement": "import data_platform_lab.arguments as module\n",
    "import_module": "import importlib\nmodule = importlib.import_module(NAME)\n",
}


@pytest.mark.parametrize("code", sorted(_LAB_CODE))
@pytest.mark.parametrize(
    "lab_globals",
    [
        {"__name__": "data_platform_lab.example"},
        {"__name__": "__main__", "__spec__": SimpleNamespace(name="data_platform_lab.example")},
    ],
    ids=["imported", "run-with-python-m"],
)
def test_lab_code_importing_an_alias_path_does_not_warn(
    code: str, lab_globals: dict[str, Any]
) -> None:
    namespace = {**lab_globals, "NAME": "data_platform_lab.arguments"}
    with _fresh("data_platform_lab.arguments"), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        exec(compile(_LAB_CODE[code], "<lab module>", "exec"), namespace)
        assert sys.modules["data_platform_lab.arguments"] is data_platform_core.arguments
    assert _alias_warnings(caught) == []
    assert namespace["module"] is data_platform_core.arguments


def test_fresh_imports_leave_the_module_table_as_it_was() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", LabAliasDeprecationWarning)
        before = importlib.import_module("data_platform_lab.arguments")
        with _fresh("data_platform_lab.arguments"):
            assert "data_platform_lab.arguments" not in sys.modules
            importlib.import_module("data_platform_lab.arguments")
    assert sys.modules["data_platform_lab.arguments"] is before is data_platform_core.arguments
    assert vars(data_platform_lab)["arguments"] is before
