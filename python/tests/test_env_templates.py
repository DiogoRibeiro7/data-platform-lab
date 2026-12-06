"""Tracked environment templates carry names and safe defaults only, never values."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from data_platform_lab.config.dotenv import read_dotenv

ROOT = Path(__file__).resolve().parents[2]
SENSITIVE = re.compile(
    r"(KEY|SECRET|PASSWORD|TOKEN|DSN|DATABASE_URL|USER|ACCOUNT_ID|ENDPOINT|HOST)"
)
SAFE_DEFAULTS = {
    "DPL_CURATED_BUCKET": "data-platform-lab-raw",
    "DPL_MIRROR_BUCKET": "diogoribeiro7-data",
    "TIDB_PORT": "4000",
    "TIDB_DATABASE": "data_platform_lab",
    "TIDB_SSL_VERIFY_CERT": "true",
    "TIDB_SSL_VERIFY_IDENTITY": "true",
    "MONGODB_CLUSTER": "dpl-mongodb",
    "MONGODB_DATABASE": "data_platform_lab",
    "MONGODB_CONNECT_TIMEOUT_MS": "10000",
    "MONGODB_SOCKET_TIMEOUT_MS": "30000",
    "MONGODB_MAX_POOL_SIZE": "10",
    "MOTHERDUCK_DATABASE": "data_platform_lab",
    "MOTHERDUCK_SCHEMA": "main",
    "GCP_AUTH_MODE": "adc",
    "BIGQUERY_DATASET": "data_platform_lab",
    "BIGQUERY_LOCATION": "EU",
    "BIGQUERY_MODE": "sandbox",
    "BIGQUERY_MAX_BYTES_BILLED": "10485760",
    "FIRESTORE_DATABASE": "(default)",
    "FIRESTORE_LOCATION": "eur3",
    "GCS_LOCATION": "us-east1",
    "GCP_ALLOW_BILLING": "false",
}
TEMPLATES = sorted(ROOT.glob(".env*.example"))


def test_templates_exist() -> None:
    names = {path.name for path in TEMPLATES}
    assert {".env.example", ".env.r2.example", ".env.neon.example"} <= names


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda path: path.name)
def test_templates_hold_no_values(template: Path) -> None:
    for name, value in read_dotenv(template).items():
        if not value:
            continue
        assert SAFE_DEFAULTS.get(name) == value, f"{template.name}: {name} must be empty"
        assert SENSITIVE.search(name) is None or name in SAFE_DEFAULTS


def test_only_templates_are_tracked() -> None:
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("Not a git checkout.")
    listed = subprocess.run(
        [git, "-C", str(ROOT), "ls-files", "-z"], check=True, capture_output=True
    ).stdout.split(b"\0")
    tracked = [Path(item.decode("utf-8")).name for item in listed if item]
    env_files = [name for name in tracked if name == ".env" or name.startswith(".env.")]
    assert all(name.endswith(".example") for name in env_files), env_files
