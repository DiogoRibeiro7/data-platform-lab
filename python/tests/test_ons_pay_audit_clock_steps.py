"""Run audits and evidence stay valid when the wall clock steps backwards mid-run.

NTP corrections and WSL host time sync can step the wall clock back between
two readings. Readers reject a run that ends before it starts, so writers
anchor the end at the wall clock and derive the start from elapsed time.
"""

from __future__ import annotations

import itertools
import os
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

import pytest
from test_ons_pay_job_status import _execute
from test_ons_pay_monitor import _check
from test_ons_pay_refresh_job import _job, _write
from test_ons_pay_transform import _json, _loaded, _transform
from test_registry_fetch import Response

from data_platform_lab import ons_pay_demo as demo
from data_platform_lab.curation import ons_pay as curation
from data_platform_lab.observability import ons_pay_job_status as status
from data_platform_lab.observability.ons_pay_monitor import monitor_ons_pay
from data_platform_lab.orchestration import ons_pay_refresh as refresh
from data_platform_lab.orchestration import ons_pay_transform as transform
from data_platform_lab.serving.catalog import VintageKey
from data_platform_lab.serving.publish_evidence import PublicationArchive


def _stepping_back() -> type[datetime]:
    """A wall clock that reads one second earlier on every call."""
    steps = itertools.count()

    class SteppingBack(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
            return datetime.now(tz) - timedelta(seconds=next(steps))  # type: ignore[arg-type]

    return SteppingBack


@contextmanager
def _one_step_back(before_first_read_by: ModuleType, *modules: ModuleType) -> Iterator[None]:
    """Step every patched wall clock back 15 seconds once, just before a module reads it."""
    stepped = False

    def clock(module: ModuleType) -> type[datetime]:
        class OneStepBack(datetime):
            @classmethod
            def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
                nonlocal stepped
                stepped = stepped or module is before_first_read_by
                real = datetime.now(tz)  # type: ignore[arg-type]
                return real - timedelta(seconds=15) if stepped else real

        return OneStepBack

    with ExitStack() as stack:
        for module in modules:
            stack.enter_context(patch.object(module, "datetime", clock(module)))
        yield


def _assert_ordered(audit: dict[str, object]) -> None:
    started = datetime.fromisoformat(str(audit["started_at"]))
    created = datetime.fromisoformat(str(audit["created_at"]))
    assert started <= created
    assert audit["duration_seconds"] == (created - started).total_seconds()


@pytest.mark.parametrize("load_only", [False, True])
def test_refresh_audit_stays_valid_when_the_wall_clock_steps_back(
    tmp_path: Path, load_only: bool
) -> None:
    path, document, manifest = _job(tmp_path)
    document["load_only"] = load_only
    _write(path, document)
    with patch.object(refresh, "datetime", _stepping_back()):
        result = _execute(path, [Response(manifest["objects"][0])])
    report = status.inspect_ons_pay_job(job_path=path, now=datetime.now(UTC) + timedelta(minutes=1))
    assert report.status == "success"
    assert report.latest_run is not None and report.latest_run.run_id == result.run_id
    _assert_ordered(_json(result.receipt_path))


def test_transform_audit_and_curation_window_survive_a_wall_clock_step_back(
    tmp_path: Path,
) -> None:
    loaded = _loaded(tmp_path)
    # The step lands after the transformation starts and before curation writes.
    with _one_step_back(curation, transform, curation):
        result = _transform(tmp_path, loaded)
    source = result.sources[0].planned.source
    report = monitor_ons_pay(
        data_root=tmp_path / "transformed",
        key=VintageKey(1, source.registry_commit, source.source_sha256),
        workflow="transform",
        now=datetime.now(UTC) + timedelta(minutes=1),
    )
    assert _check(report, "transform_audit_integrity").state == "pass"
    assert report.latest_vintage_success_run_id == result.run_id
    _assert_ordered(_json(result.receipt_path))


@pytest.mark.skipif(os.name != "posix", reason="the demo runner uses Linux evidence persistence")
def test_demo_failure_evidence_is_recorded_when_the_wall_clock_steps_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(demo, "_open_demo_sink", Mock(side_effect=OSError("unavailable")))
    monkeypatch.setattr(demo, "datetime", _stepping_back())
    report = demo.run_demo(tmp_path, exercise_recovery=True)
    assert report["stages"][-1]["stage"] == "publish"
    history = PublicationArchive(tmp_path / "work/curated").history()
    assert [item.to_dict()["outcome"] for item in history] == ["failed"]
