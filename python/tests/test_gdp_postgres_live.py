"""Opt-in transaction and reconciliation proof using only a disposable local database."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from data_platform_lab.serving.gdp_postgres import (
    SCHEMA,
    TABLES,
    PublicationError,
    initialize_schema,
    load_gold,
    prepare_publication,
    publish,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("DPL_GDP_POSTGRES_LIVE") != "1",
    reason="Requires a fresh disposable loopback PostgreSQL test database.",
)


def test_four_table_publication_is_atomic_and_refuses_drift() -> None:
    import psycopg
    from psycopg.conninfo import conninfo_to_dict

    evidence = Path(os.environ["DPL_GDP_TEST_EVIDENCE"])
    gold_root = Path(os.environ["DPL_GDP_TEST_GOLD_ROOT"])
    silver_root = Path(os.environ["DPL_GDP_TEST_SILVER_ROOT"])
    sources = Path(__file__).resolve().parents[2] / "configs/gdp-resilience-sources.json"
    silver = json.loads((evidence / "silver-replay.json").read_text())
    gold = json.loads((evidence / "gold-replay.json").read_text())
    plan = prepare_publication(
        sources,
        evidence / "handoffs",
        evidence / "silver-receipts" / Path(silver["receipt_path"]).name,
        silver_root,
        evidence / "gold-receipts" / Path(gold["receipt_path"]).name,
        gold_root,
        gold["vintage_sha256"],
    )
    tables = load_gold(plan)
    assert sum(len(item.rows) for item in tables) == 34_865
    dsns = [os.environ[f"DPL_GDP_TEST_{role}_DSN"] for role in ("ADMIN", "WRITER", "READER")]
    for dsn in dsns:
        info = conninfo_to_dict(dsn)
        # Never run intentionally destructive fault tests on hosted or existing databases.
        assert info.get("host") in {"localhost", "127.0.0.1"}
        assert info.get("dbname") == "dpl_gdp_ci"
    target = "local-ci-gdp"
    with (
        psycopg.connect(dsns[0], connect_timeout=10) as admin,
        psycopg.connect(dsns[1], connect_timeout=10) as writer,
        psycopg.connect(dsns[2], connect_timeout=10) as reader,
    ):
        assert admin.execute("SELECT to_regnamespace(%s)", (SCHEMA,)).fetchone() == (None,)
        admin.rollback()
        assert initialize_schema(admin)["created"] is True
        assert initialize_schema(admin)["created"] is False
        with pytest.raises(PublicationError, match="not accepted"):
            publish(reader, plan, tables, target_id=target, verify_only=True)

        # Fail during the last COPY, after the ledger and first three tables were inserted.
        admin.execute(
            f"ALTER TABLE {SCHEMA}.eurostat_concentration_year "
            "ADD CONSTRAINT ci_force_rollback CHECK (year < 0)"
        )
        admin.commit()
        with pytest.raises(psycopg.errors.CheckViolation):
            publish(writer, plan, tables, target_id=target, verify_only=False)
        for name in ("vintages", *TABLES):
            assert admin.execute(f"SELECT count(*) FROM {SCHEMA}.{name}").fetchone() == (0,)
        admin.execute(
            f"ALTER TABLE {SCHEMA}.eurostat_concentration_year DROP CONSTRAINT ci_force_rollback"
        )
        admin.commit()

        first = publish(writer, plan, tables, target_id=target, verify_only=False)
        assert first["created"] is True and first["status"] == "accepted"
        replay = publish(writer, plan, tables, target_id=target, verify_only=False)
        assert replay["created"] is False and replay["tables"] == first["tables"]
        checked = publish(reader, plan, tables, target_id=target, verify_only=True)
        assert checked["status"] == "verified" and checked["tables"] == first["tables"]
        assert admin.execute(f"SELECT count(*) FROM {SCHEMA}.vintages").fetchone() == (1,)
        admin.rollback()

        # Both operational logins lack update privileges; verify never repairs drift.
        for connection in (writer, reader):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                connection.execute(f"UPDATE {SCHEMA}.country_economy_year SET population=0")
            connection.rollback()
        original = admin.execute(
            f"SELECT nominal_gdp_usd FROM {SCHEMA}.country_economy_year "
            "WHERE country_iso3='USA' AND year=2025 AND vintage_sha256=%s",
            (plan.vintage,),
        ).fetchone()
        assert original is not None
        admin.execute(
            f"UPDATE {SCHEMA}.country_economy_year SET nominal_gdp_usd=1 "
            "WHERE country_iso3='USA' AND year=2025 AND vintage_sha256=%s",
            (plan.vintage,),
        )
        admin.commit()
        for connection, verify_only in ((reader, True), (writer, False)):
            with pytest.raises(PublicationError, match="read-back differs"):
                publish(connection, plan, tables, target_id=target, verify_only=verify_only)
        admin.execute(
            f"UPDATE {SCHEMA}.country_economy_year SET nominal_gdp_usd=%s "
            "WHERE country_iso3='USA' AND year=2025 AND vintage_sha256=%s",
            (original[0], plan.vintage),
        )
        admin.commit()
        assert (
            publish(reader, plan, tables, target_id=target, verify_only=True)["status"]
            == "verified"
        )
    output = evidence / "postgres-validation.json"
    output.write_text(
        json.dumps(
            {
                "vintage_sha256": plan.vintage,
                "target_id": target,
                "rollback_proven": True,
                "read_only_verified": True,
                "immutable_replay": True,
                "altered_row_rejected": True,
                "tables": first["tables"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
