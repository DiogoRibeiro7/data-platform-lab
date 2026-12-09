"""The tidb CLI, identity provisioning and capability reports, without a live cluster."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from data_platform_connectors.cli.tidb import main
from data_platform_connectors.relational.mysql.client import MySQLError
from data_platform_connectors.relational.tidb import identities
from data_platform_connectors.relational.tidb.capabilities import (
    CapabilityReport,
    ProbeResult,
    probe_read_only,
)
from data_platform_connectors.relational.tidb.settings import TidbRole, TidbSettings, resolve_tidb
from data_platform_core.config.dotenv import read_dotenv, set_dotenv_values
from data_platform_core.config.environment import default_root
from data_platform_core.config.errors import ConfigurationError
from data_platform_core.config.providers import Capability

from data_platform_lab.cli.main import _COMMANDS

HOST = "gateway01.example-region-1.prod.aws.tidbcloud.com"
PREFIX = "Ab12Cd34Ef56Gh7"
WRITER_PASSWORD = "WriterSecretValue2"


def _resolve(role: TidbRole, *, environ: dict[str, str]) -> TidbSettings:
    return resolve_tidb(role, environ=environ, root=default_root(environ))


def _env(tmp_path: Path, extra: str = "") -> dict[str, str]:
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    (tmp_path / ".env.tidb").write_text(
        f"TIDB_HOST={HOST}\nTIDB_USER={PREFIX}.root\nTIDB_PASSWORD=AdminSecret1\n"
        f"TIDB_WRITER_USER={PREFIX}.dpl_writer\nTIDB_WRITER_PASSWORD={WRITER_PASSWORD}\n" + extra,
        encoding="utf-8",
    )
    return {"DPL_ENV_DIR": str(tmp_path)}


def test_tidb_is_a_unified_command() -> None:
    assert _COMMANDS["tidb"] is main


def test_check_prints_no_values(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main(["check", "--role", "writer"], environ=_env(tmp_path))
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["status"] == "valid" and report["user"] == "***.dpl_writer"
    for value in (HOST, PREFIX, WRITER_PASSWORD, "AdminSecret1"):
        assert value not in output


def test_missing_role_exits_2_naming_settings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["check", "--role", "reader"], environ=_env(tmp_path))
    assert exit_info.value.code == 2
    report = json.loads(capsys.readouterr().out)
    assert report["missing"] == ["TIDB_READER_USER", "TIDB_READER_PASSWORD"]


@pytest.mark.parametrize(
    "argv", [["identities", "--apply"], ["connect", "--role", "admin"], ["identities"]]
)
def test_administrator_is_refused_in_github_actions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    environ = {**_env(tmp_path), "GITHUB_ACTIONS": "true"}
    with pytest.raises(SystemExit) as exit_info:
        main(argv, environ=environ)
    assert exit_info.value.code == 4
    error = json.loads(capsys.readouterr().out)["error"]
    assert "never used in GitHub Actions" in error or "provisioned locally" in error


def test_publish_requires_exact_pins(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(
            [
                "publish",
                "--dataset",
                "gdp-resilience.wdi_observations",
                "--catalog",
                "latest",
                "--parquet",
                "0" * 64,
                "--cache-root",
                str(tmp_path),
            ],
            environ=_env(tmp_path),
        )
    assert exit_info.value.code == 4


class FakeAdmin:
    """Answers SHOW GRANTS and records statements; mimics MySQLClient's surface."""

    read_only = False

    def __init__(self, users: dict[str, list[str]]) -> None:
        self.users = users
        self.statements: list[tuple[str, tuple[object, ...] | None]] = []

    def query(self, sql: str, params: tuple[object, ...] | None = None) -> list[tuple[object]]:
        assert sql.startswith("SHOW GRANTS FOR")
        assert params is not None
        user = str(params[0])
        if user not in self.users:
            raise MySQLError("query", "no such grant", 1141)
        return [(grant,) for grant in self.users[user]]

    def execute(self, sql: str, params: tuple[object, ...] | None = None) -> int:
        self.statements.append((sql, params))
        if sql.startswith("CREATE USER"):
            assert params is not None
            self.users[str(params[0])] = ["GRANT USAGE ON *.* TO 'x'@'%'"]
        if sql.startswith("GRANT"):
            assert params is not None
            privileges = sql.split("GRANT ", 1)[1].split(" ON ")[0]
            self.users[str(params[0])].append(
                f"GRANT {privileges} ON `data_platform_lab`.* TO 'x'@'%'"
            )
        return 0


def test_provisioning_writes_passwords_before_creating_users(tmp_path: Path) -> None:
    environ = _env(tmp_path)
    env_file = tmp_path / ".env.tidb"
    env_file.write_text(f"TIDB_HOST={HOST}\nTIDB_USER={PREFIX}.root\nTIDB_PASSWORD=Admin1\n")
    settings = _resolve(TidbRole.ADMIN, environ=environ)
    admin = FakeAdmin({})
    plan = identities.provision(admin, settings, env_file, apply=False)  # type: ignore[arg-type]
    assert [item.action for item in plan] == ["create", "create"]
    assert admin.statements == []
    outcomes = identities.provision(admin, settings, env_file, apply=True)  # type: ignore[arg-type]
    stored = read_dotenv(env_file)
    assert stored["TIDB_WRITER_USER"] == f"{PREFIX}.dpl_writer"
    assert len(stored["TIDB_READER_PASSWORD"]) == 32
    created = [params for sql, params in admin.statements if sql.startswith("CREATE USER")]
    assert created[0] == (f"{PREFIX}.dpl_writer", stored["TIDB_WRITER_PASSWORD"])
    grants = [sql for sql, _ in admin.statements if sql.startswith("GRANT")]
    assert grants == [
        "GRANT SELECT, INSERT, CREATE, ALTER, INDEX ON `data_platform_lab`.* TO %s@'%%'",
        "GRANT SELECT ON `data_platform_lab`.* TO %s@'%%'",
    ]
    assert all(stored["TIDB_WRITER_PASSWORD"] not in str(item.describe()) for item in outcomes)
    rerun = identities.provision(admin, settings, env_file, apply=True)  # type: ignore[arg-type]
    assert [item.action for item in rerun] == ["unchanged", "unchanged"]


def test_existing_user_without_stored_password_needs_rotation(tmp_path: Path) -> None:
    environ = _env(tmp_path)
    env_file = tmp_path / ".env.tidb"
    env_file.write_text(f"TIDB_HOST={HOST}\nTIDB_USER={PREFIX}.root\nTIDB_PASSWORD=Admin1\n")
    settings = _resolve(TidbRole.ADMIN, environ=environ)
    admin = FakeAdmin({f"{PREFIX}.dpl_writer": ["GRANT USAGE ON *.* TO 'x'@'%'"]})
    with pytest.raises(identities.ProvisioningError, match="--rotate writer"):
        identities.provision(admin, settings, env_file, apply=True)  # type: ignore[arg-type]
    outcomes = identities.provision(
        admin,  # type: ignore[arg-type]
        settings,
        env_file,
        apply=True,
        rotate=frozenset({TidbRole.WRITER}),
    )
    assert outcomes[0].action == "rotate"
    assert any(sql.startswith("ALTER USER") for sql, _ in admin.statements)


def test_extra_privileges_are_refused(tmp_path: Path) -> None:
    environ = _env(tmp_path)
    settings = _resolve(TidbRole.ADMIN, environ=environ)
    admin = FakeAdmin(
        {f"{PREFIX}.dpl_writer": ["GRANT SELECT,INSERT,DELETE ON `data_platform_lab`.* TO 'x'@'%'"]}
    )
    with pytest.raises(identities.ProvisioningError, match="DELETE"):
        identities.provision(admin, settings, tmp_path / ".env.tidb", apply=True)  # type: ignore[arg-type]


def test_granted_privileges_and_passwords() -> None:
    grants = [
        "GRANT USAGE ON *.* TO 'u'@'%'",
        "GRANT SELECT,INSERT ON `data_platform_lab`.* TO 'u'@'%'",
        "GRANT SELECT ON `other`.* TO 'u'@'%'",
    ]
    assert identities.granted_privileges(grants, "data_platform_lab") == {"SELECT", "INSERT"}
    password = identities.generate_password()
    assert len(password) == 32 and password.isalnum()
    assert password != identities.generate_password()


def test_dotenv_updates_preserve_other_lines(tmp_path: Path) -> None:
    path = tmp_path / ".env.tidb"
    path.write_bytes(b"# comment\r\nTIDB_HOST=h\r\nTIDB_WRITER_USER=old\r\n")
    set_dotenv_values(path, {"TIDB_WRITER_USER": "new.user", "TIDB_WRITER_PASSWORD": "p w#d"})
    assert path.read_bytes().startswith(b"# comment\r\nTIDB_HOST=h\r\nTIDB_WRITER_USER=new.user")
    assert read_dotenv(path)["TIDB_WRITER_PASSWORD"] == "p w#d"
    with pytest.raises(ConfigurationError):
        set_dotenv_values(path, {"BAD KEY": "x"})


class _Refusing:
    read_only = True

    def __init__(self, code: int | None) -> None:
        self.code = code

    def without_statement_check(self) -> _Refusing:
        return self

    def execute(self, sql: str) -> int:
        if self.code is not None:
            raise MySQLError("statement", "permission denied", self.code)
        return 0

    def close(self) -> None:
        return None


def test_reader_write_probe() -> None:
    refused = probe_read_only(_Refusing(1142))  # type: ignore[arg-type]
    assert refused.status == "verified" and "1142" in refused.detail
    allowed = probe_read_only(_Refusing(None))  # type: ignore[arg-type]
    assert allowed.status == "failed"


def test_report_keeps_documented_and_observed_apart() -> None:
    report = CapabilityReport(
        (
            ProbeResult(Capability.VECTOR_INDEX, "hnsw-index", "verified", "ok"),
            ProbeResult(Capability.FULL_TEXT_SEARCH, "fulltext-index", "failed", "x", 1105),
            ProbeResult(Capability.FULL_TEXT_SEARCH, "other", "verified", "ok"),
        )
    )
    described = report.describe()["capabilities"]
    assert isinstance(described, dict)
    assert described["vector-index"] == {"documented": "verified", "observed": "verified"}
    assert described["full-text-search"]["observed"] == "failed"
    assert described["transactions"]["observed"] == "skipped"
