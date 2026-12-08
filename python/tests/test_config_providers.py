"""Provider capability evidence, quota thresholds and the config CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from data_platform_connectors.cli.config import main
from data_platform_connectors.providers.registry import assess, provider, providers_for
from data_platform_core.config.providers import (
    Action,
    Assessment,
    Basis,
    Capability,
    Evidence,
    Measurement,
    ProviderStatus,
    UnsupportedCapabilityError,
    gate,
)

from data_platform_lab.cli.main import _COMMANDS
from data_platform_lab.config.providers import PROVIDERS

ACCOUNT = "0123456789abcdef0123456789abcdef"
KEY, SECRET = "1" * 32, "2" * 64


def _r2_storage(value: float | None) -> Measurement:
    return Measurement("cloudflare-r2", "storage", value, "bytes", "test")


@pytest.mark.parametrize(
    ("used", "action"),
    [
        (None, Action.UNKNOWN),
        (0, Action.OK),
        (6.99e9, Action.OK),
        (7.0e9, Action.INFO),
        (8.5e9, Action.RESTRICT_LARGE),
        (9.5e9, Action.STOP_NON_ESSENTIAL),
        (12e9, Action.STOP_NON_ESSENTIAL),
    ],
)
def test_threshold_policy(used: float | None, action: Action) -> None:
    (assessment,) = [
        item
        for item in assess([_r2_storage(used)])
        if item.quota.metric == "storage" and item.provider_id == "cloudflare-r2"
    ]
    assert assessment.action is action


def test_unmeasured_quotas_are_unknown_not_zero() -> None:
    assessments = assess([])
    assert assessments
    for item in assessments:
        described = item.describe()
        assert described["action"] == "unknown"
        assert described["used"] is None
        assert described["ratio"] is None


@pytest.mark.parametrize(
    ("measurement", "error"),
    [
        (Measurement("nowhere", "storage", 1, "bytes", "test"), KeyError),
        (Measurement("cloudflare-r2", "nothing", 1, "bytes", "test"), KeyError),
        (Measurement("cloudflare-r2", "storage", 1, "gigabytes", "test"), ValueError),
        (Measurement("cloudflare-r2", "storage", -1, "bytes", "test"), ValueError),
    ],
)
def test_measurements_are_validated(measurement: Measurement, error: type[Exception]) -> None:
    with pytest.raises(error):
        assess([measurement])


def test_duplicate_measurements_are_rejected() -> None:
    with pytest.raises(ValueError, match="Duplicate"):
        assess([_r2_storage(1), _r2_storage(2)])


def _r2_storage_only(value: float | None, basis: Basis = Basis.MEASURED) -> list[Assessment]:
    measurement = Measurement("cloudflare-r2", "storage", value, "bytes", "test", basis=basis)
    return [
        item
        for item in assess([measurement])
        if item.quota.metric == "storage" and item.provider_id == "cloudflare-r2"
    ]


def test_gate() -> None:
    restricted = _r2_storage_only(8.6e9)
    assert gate(restricted, essential=False, large=False) is Action.OK
    assert gate(restricted, essential=False, large=True) is Action.RESTRICT_LARGE
    stopped = _r2_storage_only(9.6e9)
    assert gate(stopped, essential=False, large=False) is Action.STOP_NON_ESSENTIAL
    assert gate(stopped, essential=True, large=False) is Action.OK
    assert gate(stopped, essential=True, large=True) is Action.RESTRICT_LARGE
    roomy = _r2_storage_only(1e9)
    assert gate(roomy, essential=False, large=True) is Action.OK


@pytest.mark.parametrize(
    "assessments",
    [
        _r2_storage_only(None),
        _r2_storage_only(1e9, Basis.LOWER_BOUND),
        _r2_storage_only(1e9, Basis.ESTIMATED),
    ],
)
def test_large_publications_need_measured_capacity(assessments: list[Assessment]) -> None:
    assert gate(assessments, essential=False, large=True) is Action.RESTRICT_LARGE
    assert gate(assessments, essential=False, large=False) is Action.OK


def test_lower_bound_at_stop_level_still_stops() -> None:
    assessments = _r2_storage_only(9.9e9, Basis.LOWER_BOUND)
    assert gate(assessments, essential=False, large=False) is Action.STOP_NON_ESSENTIAL
    assert assessments[0].describe()["basis"] == "lower-bound"


def test_capabilities_fail_explicitly_unless_offered() -> None:
    tidb = provider("tidb-starter")
    tidb.require(Capability.VECTOR_INDEX)
    with pytest.raises(UnsupportedCapabilityError) as error:
        tidb.require(Capability.DOCUMENT_STORE)
    assert error.value.evidence is Evidence.UNKNOWN
    with pytest.raises(UnsupportedCapabilityError):
        provider("cloudflare-r2").require(Capability.RELATIONAL_SQL)
    with pytest.raises(KeyError, match="known"):
        provider("nowhere")


def test_capability_index_ranks_verified_first() -> None:
    offered = providers_for(Capability.JSON_DOCUMENTS)
    evidence = [item for _, item in offered]
    assert evidence == sorted(evidence, key=lambda item: item is not Evidence.VERIFIED)
    assert {name for name, item in offered if item is Evidence.VERIFIED} == {
        "bigquery",
        "firestore",
        "mongodb-atlas",
        "motherduck",
        "tidb-starter",
    }
    assert ("neon", Evidence.DOCUMENTED) in offered
    assert all(name != "cloudflare-r2" for name, _ in offered)


def test_a_provider_with_verified_capabilities_is_not_marked_unverified() -> None:
    # A capability is only ever marked verified after a probe passed against the real
    # service, so the provider itself has been verified.
    for entry in PROVIDERS.values():
        if Evidence.VERIFIED in entry.capabilities.values():
            assert entry.status is not ProviderStatus.UNVERIFIED, entry.provider_id
    assert provider("mongodb-atlas").status is ProviderStatus.OPERATIONAL


def test_inactive_google_services_are_registered_but_never_offered() -> None:
    for name, capability in (
        ("gcs", Capability.OBJECT_STORAGE),
        ("biglake", Capability.ICEBERG_TABLES),
        ("pubsub", Capability.EVENT_BROKER),
    ):
        entry = provider(name)
        assert entry.status is ProviderStatus.INACTIVE
        assert entry.describe()["status"] == "inactive"
        with pytest.raises(UnsupportedCapabilityError, match="inactive"):
            entry.require(capability)
        assert all(found != name for found, _ in providers_for(capability))
    with pytest.raises(UnsupportedCapabilityError):
        provider("bigquery").require(Capability.TRANSACTIONS)  # The Sandbox has no DML.
    provider("firestore").require(Capability.TRANSACTIONS)


def test_credential_references_are_names_never_values() -> None:
    for item in PROVIDERS.values():
        for reference in item.credential_references:
            assert reference.isupper() and reference.replace("_", "").isalnum()


def test_every_quota_cites_a_source() -> None:
    for item in PROVIDERS.values():
        for quota in item.quotas:
            assert quota.source.startswith("https://")
            assert quota.limit > 0


def _env_dir(tmp_path: Path, text: str) -> dict[str, str]:
    (tmp_path / ".env.example").write_text("", encoding="utf-8")
    (tmp_path / ".env.r2").write_text(text, encoding="utf-8")
    return {"DPL_ENV_DIR": str(tmp_path)}


def test_cli_check_valid_role_prints_no_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    environ = _env_dir(
        tmp_path,
        f"R2_ACCOUNT_ID={ACCOUNT}\nDPL_CURATED_BUCKET=example-curated-bucket\n"
        f"DPL_CURATED_ACCESS_KEY_ID={KEY}\nDPL_CURATED_SECRET_ACCESS_KEY={SECRET}\n",
    )
    main(["check", "--role", "curated-publish", "--no-legacy"], environ=environ)
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["status"] == "valid"
    assert report["sources"]["credentials"] == "DPL_CURATED_ACCESS_KEY_ID (.env.r2)"
    for value in (ACCOUNT, KEY, SECRET):
        assert value not in output
    with pytest.raises(SystemExit) as exit_info:
        main(["check", "--role", "curated-read", "--require-least-privilege"], environ=environ)
    assert exit_info.value.code == 2
    assert json.loads(capsys.readouterr().out)["invalid"] == [
        "DPL_CURATED_ACCESS_KEY_ID",
        "DPL_CURATED_SECRET_ACCESS_KEY",
    ]


def test_cli_check_missing_names(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["check", "--role", "raw-mirror-read"], environ={})
    assert exit_info.value.code == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "invalid"
    assert "DPL_MIRROR_BUCKET" in report["missing"]
    environ = _env_dir(tmp_path, "PRESENT=1\n")
    main(["check", "--names", "PRESENT", "--provider", "r2"], environ=environ)
    assert json.loads(capsys.readouterr().out)["sources"] == {"PRESENT": ".env.r2"}
    with pytest.raises(SystemExit):
        main(["check", "--names", "PRESENT", "ABSENT", "--provider", "r2"], environ=environ)
    assert json.loads(capsys.readouterr().out)["missing"] == ["ABSENT"]


def test_cli_catalogues(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main(["roles"], environ={})
    assert len(json.loads(capsys.readouterr().out)["roles"]) == 3
    main(["providers", "--capability", "vector-index"], environ={})
    assert json.loads(capsys.readouterr().out)["providers"] == [
        {"provider": "mongodb-atlas", "evidence": "verified"},
        {"provider": "tidb-starter", "evidence": "verified"},
    ]
    measurements = tmp_path / "usage.json"
    measurements.write_text(
        json.dumps(
            [
                {
                    "provider": "neon",
                    "metric": "storage",
                    "value": 9.0e8,
                    "unit": "bytes",
                    "method": "pg_database_size",
                    "measured_at": "2026-12-06T00:00:00Z",
                }
            ]
        ),
        encoding="utf-8",
    )
    main(["quota", "--measurements", str(measurements), "--provider", "neon"], environ={})
    assessments = json.loads(capsys.readouterr().out)["assessments"]
    by_metric = {item["metric"]: item["action"] for item in assessments}
    assert by_metric == {
        "storage": "restrict-large",
        "compute": "unknown",
        "network-transfer": "unknown",
        "branches": "unknown",
    }


def test_config_is_a_unified_command() -> None:
    assert _COMMANDS["config"] is main
