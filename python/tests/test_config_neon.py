"""The shared Neon URL reader and the errors each CLI reports from it."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from data_platform_connectors.relational.postgresql.neon import (
    NeonEnvironmentError,
    neon_connection_urls,
)
from data_platform_pipelines.ons_pay import publish_cli
from data_platform_pipelines.serving.postgres_service_cli import main as service_main

SECRET = "postgresql://user:private-password@private.example.org/database"


def test_reads_only_database_urls(tmp_path: Path) -> None:
    path = tmp_path / ".env.local"
    path.write_text(
        f"DATABASE_URL=pooled\nDATABASE_URL_UNPOOLED='{SECRET}'\nNEON_AUTH_BASE_URL=other\n",
        encoding="utf-8",
    )
    assert neon_connection_urls(path) == {"DATABASE_URL_UNPOOLED": SECRET, "DATABASE_URL": "pooled"}


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        (None, "Cannot read the selected Neon environment file."),
        ('DATABASE_URL="unterminated', "Invalid Neon environment file: "),
    ],
)
def test_publish_cli_reports_the_shared_message_as_its_own_error(
    tmp_path: Path, contents: str | None, message: str
) -> None:
    path = tmp_path / ".env.local"
    if contents is not None:
        path.write_text(contents + SECRET, encoding="utf-8")
    with pytest.raises(NeonEnvironmentError) as shared:
        neon_connection_urls(path)
    with pytest.raises(publish_cli._ConfigurationError) as reported:
        publish_cli._neon_connection_urls(path)
    assert str(reported.value) == str(shared.value)
    assert str(reported.value).startswith(message)
    assert SECRET not in str(reported.value) and reported.value.__cause__ is None


def test_service_cli_rejects_an_unreadable_file_without_connecting(
    tmp_path: Path, capsys: Any
) -> None:
    with patch("psycopg.connect") as connect, pytest.raises(SystemExit) as error:
        service_main(["--verify", "--env-file", str(tmp_path / ".env.local")], environ={})
    assert error.value.code == 2
    assert capsys.readouterr().err == "Cannot read the Neon PostgreSQL environment file.\n"
    connect.assert_not_called()
