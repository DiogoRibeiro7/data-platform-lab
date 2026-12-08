"""Strict dotenv parsing, deterministic precedence and secret redaction."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from data_platform_core.config.dotenv import MAX_FILE_BYTES, parse_dotenv, read_dotenv
from data_platform_core.config.environment import (
    PROCESS,
    default_root,
    environment_files,
    find_environment_root,
    load_settings,
    present_names,
)
from data_platform_core.config.errors import ConfigurationError
from data_platform_core.config.secrets import REDACTED, Secret, redact

SECRET = "s3cr3t-value-that-must-not-leak"


def test_parser_accepts_the_documented_grammar() -> None:
    text = (
        "﻿# comment\r\n"
        "\r\n"
        "PLAIN=value\r\n"
        "export EXPORTED = spaced value   # trailing comment\r\n"
        "SINGLE='literal $HOME \\n # not a comment'\r\n"
        'DOUBLE="quote \\" and backslash \\\\" # comment\r\n'
        "EMPTY=\r\n"
        "HASH_INSIDE=abc#def\r\n"
    )
    assert parse_dotenv(text) == {
        "PLAIN": "value",
        "EXPORTED": "spaced value",
        "SINGLE": "literal $HOME \\n # not a comment",
        "DOUBLE": 'quote " and backslash \\',
        "EMPTY": "",
        "HASH_INSIDE": "abc#def",
    }


def test_parser_never_interpolates_or_executes() -> None:
    parsed = parse_dotenv("A=$(whoami)\nB=${A}\nC=`id`\n")
    assert parsed == {"A": "$(whoami)", "B": "${A}", "C": "`id`"}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (f"KEY={SECRET}\nKEY={SECRET}\n", "duplicate setting KEY"),
        (f"{SECRET}\n", "expected KEY=VALUE"),
        (f"1KEY={SECRET}\n", "expected KEY=VALUE"),
        (f'KEY="{SECRET}\n', "unterminated quoted value"),
        (f"KEY='{SECRET}' trailing\n", "unexpected text after a quoted value"),
        (f"KEY=ab'{SECRET}\n", "quote characters require a quoted value"),
        (f"KEY=#{SECRET}\n", "quote a value that starts with '#'"),
        (f"KEY={SECRET}\x00\n", "control characters"),
    ],
)
def test_parser_errors_name_line_but_never_value(text: str, message: str) -> None:
    with pytest.raises(ConfigurationError) as error:
        parse_dotenv(text, label=".env.r2")
    assert message in str(error.value)
    assert str(error.value).startswith(".env.r2:")
    assert SECRET not in str(error.value)
    assert SECRET not in repr(error.value.describe())


def test_reader_bounds_size_and_encoding(tmp_path: Path) -> None:
    large = tmp_path / ".env"
    large.write_bytes(b"A=" + b"x" * MAX_FILE_BYTES)
    with pytest.raises(ConfigurationError, match="exceeds"):
        read_dotenv(large)
    binary = tmp_path / ".env.r2"
    binary.write_bytes(b"A=\xff\xfe")
    with pytest.raises(ConfigurationError, match="not valid UTF-8"):
        read_dotenv(binary)
    with pytest.raises(ConfigurationError) as error:
        read_dotenv(tmp_path / "missing" / ".env.local")
    assert str(tmp_path) not in str(error.value)


def _root(tmp_path: Path, files: dict[str, str]) -> Path:
    (tmp_path / ".env.example").write_text("NAME=\n", encoding="utf-8")
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_precedence_is_shared_then_provider_then_local_then_process(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {
            ".env": "A=shared\nB=shared\nC=shared\nD=shared\nE=shared\n",
            ".env.r2": "B=r2\nC=r2\nD=r2\nE=\n",
            ".env.neon": "B=neon\n",
            ".env.local": "C=local\nD=local\n",
        },
    )
    resolved = load_settings(
        ("A", "B", "C", "D", "E"), providers=("r2",), environ={"D": "process"}, root=root
    )
    assert dict(resolved.values) == {
        "A": "shared",
        "B": "r2",
        "C": "local",
        "D": "process",
        "E": "shared",  # An empty value never hides a lower layer.
    }
    assert resolved.describe() == {
        "A": ".env",
        "B": ".env.r2",
        "C": ".env.local",
        "D": PROCESS,
        "E": ".env",
    }


def test_provider_order_is_request_order(tmp_path: Path) -> None:
    root = _root(tmp_path, {".env.r2": "X=r2\n", ".env.neon": "X=neon\n"})
    assert load_settings(["X"], providers=("r2", "neon"), environ={}, root=root).get("X") == "neon"
    assert load_settings(["X"], providers=("neon", "r2"), environ={}, root=root).get("X") == "r2"
    assert load_settings(["X"], providers=(), environ={}, root=root).get("X") is None


def test_only_selected_names_are_loaded_and_process_is_untouched(tmp_path: Path) -> None:
    root = _root(tmp_path, {".env.local": f"WANTED=yes\nUNRELATED_TOKEN={SECRET}\n"})
    before = dict(os.environ)
    resolved = load_settings(["WANTED"], environ={}, root=root)
    assert dict(resolved.values) == {"WANTED": "yes"}
    assert dict(os.environ) == before
    assert SECRET not in repr(resolved)
    assert "yes" not in repr(resolved)


def test_no_root_reads_process_only(tmp_path: Path) -> None:
    _root(tmp_path, {".env.local": "A=file\n"})
    assert load_settings(["A"], environ={"A": "process"}).get("A") == "process"
    assert load_settings(["A"], environ={}).get("A") is None


def test_malformed_file_fails_even_for_unselected_names(tmp_path: Path) -> None:
    root = _root(tmp_path, {".env.local": f"OTHER='{SECRET}\n"})
    with pytest.raises(ConfigurationError) as error:
        load_settings(["A"], environ={}, root=root)
    assert SECRET not in str(error.value)


def test_root_discovery(tmp_path: Path) -> None:
    root = _root(tmp_path, {})
    nested = root / "python" / "src"
    nested.mkdir(parents=True)
    assert find_environment_root(nested, environ={}) == root.resolve()
    other = tmp_path / "elsewhere"
    other.mkdir()
    assert find_environment_root(nested, environ={"DPL_ENV_DIR": str(other)}) == other.resolve()
    with pytest.raises(ConfigurationError, match="DPL_ENV_DIR"):
        find_environment_root(nested, environ={"DPL_ENV_DIR": str(tmp_path / "missing")})


def test_injected_environment_reads_files_only_when_asked(tmp_path: Path) -> None:
    assert default_root({}) is None
    assert default_root({"DPL_ENV_DIR": str(tmp_path)}) == tmp_path.resolve()


@pytest.mark.parametrize("providers", [("R2",), ("local",), ("example",), ("r2", "r2"), ("../x",)])
def test_provider_names_are_restricted(tmp_path: Path, providers: tuple[str, ...]) -> None:
    with pytest.raises(ConfigurationError):
        environment_files(tmp_path, providers)


def test_present_names_lists_names_only(tmp_path: Path) -> None:
    root = _root(tmp_path, {".env.r2": f"B={SECRET}\nA=\n", ".env.local": "C=1\n"})
    listing = present_names(root, ("r2",))
    assert listing == {".env.r2": ("B",), ".env.local": ("C",)}
    assert SECRET not in repr(listing)


def test_secret_never_formats_its_value() -> None:
    secret = Secret(SECRET)
    for rendered in (repr(secret), str(secret), f"{secret}", f"{secret!r}", f"{secret:>40}"):
        assert SECRET not in rendered
    assert secret.reveal() == SECRET
    with pytest.raises(ValueError):
        Secret("")


def test_redact_hides_longest_first() -> None:
    text = f"error near {SECRET} and {SECRET[:6]}"
    assert redact(text, [SECRET[:6], Secret(SECRET), ""]) == f"error near {REDACTED} and {REDACTED}"
