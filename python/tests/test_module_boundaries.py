"""Import edges cut for the package split stay cut, including imports inside functions."""

from __future__ import annotations

import ast
from importlib.util import find_spec
from pathlib import Path

import pytest


def _imports(module: str) -> set[str]:
    """Every absolute module a source file imports, at any nesting level."""
    spec = find_spec(module)
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


@pytest.mark.parametrize(
    ("module", "forbidden"),
    [
        (
            "data_platform_pipelines.serving.postgres_service",
            "data_platform_pipelines.ons_pay.publish_",
        ),
        (
            "data_platform_pipelines.serving.postgres_service_cli",
            "data_platform_pipelines.ons_pay.publish_",
        ),
        (
            "data_platform_pipelines.ons_pay.monitoring.transform_audits",
            "data_platform_pipelines.ons_pay.monitoring.monitor",
        ),
    ],
)
def test_cut_edges_are_absent(module: str, forbidden: str) -> None:
    assert not {name for name in _imports(module) if name.startswith(forbidden)}
