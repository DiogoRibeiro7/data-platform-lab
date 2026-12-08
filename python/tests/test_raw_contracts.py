"""Tests for pinned canonical research contracts and workspace materialization."""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO
from unittest.mock import patch

import pytest
from data_platform_access.contracts.raw import read_raw_contract, resolve_raw_contracts
from data_platform_lakehouse.raw.cli import main
from data_platform_lakehouse.raw.mirror import RawDataError, RawPin, RawResolver

import data_platform_lab  # noqa: F401 - composition root: registers the lab's raw contract resolver

_COMMIT = "a" * 40
_BASE = f"https://raw.githubusercontent.com/DiogoRibeiro7/data/{_COMMIT}/datasets/example/"


def _entry(path: str = "raw/file.csv", payload: bytes = b"x,y\n1,2\n") -> dict[str, object]:
    return {
        "path": path,
        "url": _BASE + "raw/file.csv",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
    }


def _contract(
    target: str = "article/data/example", entries: list[dict[str, object]] | None = None
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "dataset": "example",
        "layer": "canonical",
        "repository": "DiogoRibeiro7/data",
        "commit": _COMMIT,
        "record": "datasets/example/metadata.yaml",
        "target": target,
        "files": [_entry()] if entries is None else entries,
    }


def _write(path: Path, payload: dict[str, object]) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class Mirror:
    """In-memory registry mirror recording every remote GET."""

    def __init__(self) -> None:
        self.keys: list[str] = []
        self.payload = b"x,y\n1,2\n"

    @contextmanager
    def open_reader(self, key: str) -> Iterator[tuple[int, BinaryIO]]:
        self.keys.append(key)
        with io.BytesIO(self.payload) as stream:
            yield len(self.payload), stream


def test_batch_preserves_aliases_and_reuses_bytes(tmp_path: Path) -> None:
    a = read_raw_contract(_write(tmp_path / "a.json", _contract()))
    b = read_raw_contract(
        _write(tmp_path / "b.json", _contract("another/data", [_entry("external/file.csv")]))
    )
    mirror = Mirror()
    cache = tmp_path / "cache"
    resolver = RawResolver(cache, mirror_factory=lambda: mirror)
    result = resolve_raw_contracts(resolver, (a, b), tmp_path)
    assert result["r2_downloads"] == 1
    assert result["cache_hits"] == 1
    assert mirror.keys == [a.files[0].pin.key]
    assert (tmp_path / "article/data/example/raw/file.csv").read_bytes() == mirror.payload
    alias = tmp_path / "another/data/external/file.csv"
    assert alias.read_bytes() == mirror.payload
    assert b.files[0].source_path.as_posix() == "datasets/example/raw/file.csv"
    replay = resolve_raw_contracts(RawResolver(cache), (a, b), tmp_path)
    assert replay["workspace_reused"] == 2
    # Mutating research input must never mutate the shared cache.
    alias.write_bytes(b"changed")
    assert (cache / a.files[0].pin.key).read_bytes() == mirror.payload


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("layer", "external"),
        ("commit", "main"),
        ("repository", "other/data"),
        ("target", "../escape"),
        ("target", "C:/escape"),
        ("record", "datasets/other/metadata.yaml"),
        ("schema_version", True),
    ],
)
def test_invalid_contract_header(tmp_path: Path, field: str, value: object) -> None:
    contract = _contract()
    contract[field] = value
    with pytest.raises(RawDataError):
        read_raw_contract(_write(tmp_path / "bad.json", contract))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("path", "../escape"),
        ("path", "raw/../escape"),
        ("path", "raw\\file.csv"),
        ("path", "NUL.csv"),
        ("bytes", True),
        ("bytes", -1),
        ("sha256", "bad"),
        ("url", "https://example.com/data.csv"),
        ("url", _BASE + "../other/raw/file.csv"),
        ("url", _BASE + "raw/file.csv?token=x"),
    ],
)
def test_invalid_file_pin(tmp_path: Path, field: str, value: object) -> None:
    entry = _entry()
    entry[field] = value
    with pytest.raises(RawDataError):
        read_raw_contract(_write(tmp_path / "bad.json", _contract(entries=[entry])))


def test_destination_conflict_fails_before_network(tmp_path: Path) -> None:
    a = read_raw_contract(_write(tmp_path / "a.json", _contract()))
    b = read_raw_contract(
        _write(tmp_path / "b.json", _contract(entries=[_entry(payload=b"other")]))
    )
    mirror = Mirror()
    with pytest.raises(RawDataError, match="Conflicting"):
        resolve_raw_contracts(
            RawResolver(tmp_path / "cache", mirror_factory=lambda: mirror), (a, b), tmp_path
        )
    assert mirror.keys == []
    assert not (tmp_path / "article").exists()


def test_file_directory_conflict(tmp_path: Path) -> None:
    a = read_raw_contract(_write(tmp_path / "a.json", _contract("article", [_entry("data")])))
    b = read_raw_contract(_write(tmp_path / "b.json", _contract("article/data")))
    with pytest.raises(RawDataError, match="overlap"):
        resolve_raw_contracts(RawResolver(tmp_path / "cache"), (a, b), tmp_path)


def test_existing_corrupt_destination_fails_before_remote_access(tmp_path: Path) -> None:
    a = read_raw_contract(_write(tmp_path / "a.json", _contract()))
    b = read_raw_contract(_write(tmp_path / "b.json", _contract("other")))
    dest = tmp_path / b.files[0].destination
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"corrupt")
    mirror = Mirror()
    with pytest.raises(RawDataError):
        resolve_raw_contracts(
            RawResolver(tmp_path / "cache", mirror_factory=lambda: mirror), (a, b), tmp_path
        )
    assert mirror.keys == []
    assert dest.read_bytes() == b"corrupt"
    assert not (tmp_path / a.files[0].destination).exists()


def test_cli_batch_offline_and_credential_free(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    a = _write(tmp_path / "a.json", _contract())
    b = _write(tmp_path / "b.json", _contract("another/data"))
    cache = tmp_path / "cache"
    mirror = Mirror()
    pin = RawPin(hashlib.sha256(mirror.payload).hexdigest(), len(mirror.payload))
    RawResolver(cache, mirror_factory=lambda: mirror).resolve(pin)
    with patch("data_platform_lakehouse.raw.cli.S3BlobStore.from_boto3") as constructor:
        main(
            [
                "--contract",
                str(a),
                "--contract",
                str(b),
                "--workspace",
                str(tmp_path),
                "--cache-root",
                str(cache),
                "--backend",
                "r2",
            ],
            environ={},
        )
        constructor.assert_not_called()
    report = json.loads(capsys.readouterr().out)
    assert report["unique_destinations"] == 2
    assert report["cache_hits"] == 2
    assert report["contracts"][0]["contract_sha256"] == hashlib.sha256(a.read_bytes()).hexdigest()


def test_cli_invalid_later_contract_does_not_resolve(tmp_path: Path) -> None:
    a = _write(tmp_path / "a.json", _contract())
    bad = _contract()
    bad["layer"] = "external"
    b = _write(tmp_path / "bad.json", bad)
    with (
        patch("data_platform_lakehouse.raw.cli.S3BlobStore.from_boto3") as constructor,
        pytest.raises(SystemExit) as exc,
    ):
        main(
            [
                "--contract",
                str(a),
                "--contract",
                str(b),
                "--workspace",
                str(tmp_path),
                "--backend",
                "r2",
            ],
            environ={},
        )
    assert exc.value.code == 1
    constructor.assert_not_called()
    assert not (tmp_path / "article").exists()
