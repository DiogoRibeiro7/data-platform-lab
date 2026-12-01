"""Exercise the actual deployment CLI against a disposable, isolated local target."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from data_platform_lab.orchestration.gdp_deploy_cli import main

pytestmark = pytest.mark.skipif(
    os.environ.get("DPL_GDP_DEPLOY_TEST") != "1",
    reason="Requires explicit opt-in and disposable loopback PostgreSQL.",
)


def test_staged_deployment(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Prepare, publish, independently verify and replay the real four-table vintage."""
    from psycopg.conninfo import conninfo_to_dict

    settings = {
        f"DPL_GDP_POSTGRES_{role}_DSN": os.environ[f"DPL_GDP_DEPLOY_{role}_DSN"]
        for role in ("ADMIN", "WRITER", "READER")
    }
    for value in settings.values():
        dsn = conninfo_to_dict(value)
        assert dsn["host"] == "127.0.0.1" and dsn["dbname"] == "dpl_gdp_deploy_ci"
        assert dsn["port"] == "5432"

    sources = Path(__file__).resolve().parents[2] / "configs/gdp-resilience-sources.json"
    handoffs = Path(os.environ["DPL_GDP_DEPLOY_HANDOFFS"])
    root = tmp_path / "work"
    common = [
        "--sources",
        str(sources),
        "--handoff-dir",
        str(handoffs),
        "--work-root",
        str(root),
    ]
    storage = ["--backend", "local"]
    existing = os.environ.get("DPL_GDP_DEPLOY_OBJECT_ROOT")
    if existing:
        storage += ["--object-root", existing]
    target = [
        "--target-id",
        "local-ci-gdp-deployment",
        "--db-host",
        "127.0.0.1",
        "--db-name",
        "dpl_gdp_deploy_ci",
    ]

    def run(args: list[str], *, credentials: bool = False) -> dict[str, object]:
        main(args, environ=settings if credentials else {})
        result = json.loads(capsys.readouterr().out)
        assert isinstance(result, dict)
        return result

    preview = run(["plan", *common, *storage])
    assert preview["writes"] is False and preview["objects"] == 53
    assert not root.exists()
    prepared = run(["prepare", *common, *storage])
    assert prepared["status"] == "prepared"
    assert prepared["bronze_objects"] == 53 and prepared["bronze_bytes"] == 8_518_600
    receipt = Path(str(prepared["prepared_path"]))
    assert receipt.is_file()
    pins = [
        "--prepared-receipt",
        str(receipt),
        "--vintage-sha256",
        str(prepared["vintage_sha256"]),
    ]
    projected = run(["preview", *common, *pins])
    assert projected["tables"] == prepared["tables"]
    assert run(["init-schema", *target], credentials=True)["created"] is True

    # No ledger is created by a verify-only request.
    with pytest.raises(SystemExit) as missing:
        main(["verify", *common, *pins, *target], environ=settings)
    assert missing.value.code == 1
    capsys.readouterr()
    first = run(["publish", *common, *pins, *target], credentials=True)
    assert first["status"] == "verified" and first["tables"] == prepared["tables"]
    publication = json.loads(Path(str(first["publication_receipt"])).read_text())
    assert publication["created"] is True
    second = run(["publish", *common, *pins, *target], credentials=True)
    replay = json.loads(Path(str(second["publication_receipt"])).read_text())
    assert replay["created"] is False
    assert first["tables"] == second["tables"]
    checked = run(["verify", *common, *pins, *target], credentials=True)
    assert checked["status"] == "verified" and checked["publication_receipt"] is None
    assert checked["tables"] == first["tables"]
    evidence = Path(os.environ["DPL_GDP_DEPLOY_TEST_EVIDENCE"])
    evidence.write_text(
        json.dumps(
            {
                "prepared": prepared,
                "published": publication,
                "replay": replay,
                "verified": checked,
                "test_target": "disposable_local",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
