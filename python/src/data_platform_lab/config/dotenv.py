"""A strict dotenv parser: files are data, never shell scripts.

Supported grammar, one assignment per line (LF or CRLF, optional UTF-8 BOM):

* blank lines and lines whose first non-blank character is ``#`` are ignored;
* ``KEY=VALUE`` or ``export KEY=VALUE``, where ``KEY`` matches ``[A-Za-z_][A-Za-z0-9_]*``;
* unquoted values end at the first ``#`` preceded by whitespace; surrounding whitespace is
  removed; an unquoted value may not start with ``#`` or contain quote characters;
* ``'single quoted'`` values are literal;
* ``"double quoted"`` values accept only the escapes ``\\"`` and ``\\\\``;
* after a closing quote only whitespace or a ``#`` comment may follow.

There is no variable interpolation, command substitution, multi-line value or include.
Duplicate keys and malformed lines are errors. Error messages give the file name and line
number only, because values may be credentials.
"""

from __future__ import annotations

import re
from pathlib import Path

from data_platform_lab.config.errors import ConfigurationError

MAX_FILE_BYTES = 256 * 1024
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_ASSIGNMENT = re.compile(r"(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*(.*)")


def _quoted(raw: str, label: str, number: int) -> str:
    """Parse a quoted value and validate what follows its closing quote."""
    quote = raw[0]
    value: list[str] = []
    index = 1
    while index < len(raw):
        char = raw[index]
        if quote == '"' and char == "\\" and index + 1 < len(raw) and raw[index + 1] in '"\\':
            value.append(raw[index + 1])
            index += 2
            continue
        if char == quote:
            rest = raw[index + 1 :].strip()
            if rest and not rest.startswith("#"):
                raise ConfigurationError(f"{label}:{number}: unexpected text after a quoted value.")
            return "".join(value)
        value.append(char)
        index += 1
    raise ConfigurationError(f"{label}:{number}: unterminated quoted value.")


def _unquoted(raw: str, label: str, number: int) -> str:
    """Parse an unquoted value, removing a trailing whitespace-separated comment."""
    if raw.startswith("#"):
        # ``KEY=#...`` is ambiguous (comment or value); a password starting with ``#`` must be
        # quoted instead of silently becoming empty.
        raise ConfigurationError(f"{label}:{number}: quote a value that starts with '#'.")
    match = re.search(r"[ \t]#", raw)
    value = (raw[: match.start()] if match else raw).strip()
    if any(char in value for char in "\"'"):
        raise ConfigurationError(f"{label}:{number}: quote characters require a quoted value.")
    return value


def parse_dotenv(text: str, *, label: str = "<dotenv>") -> dict[str, str]:
    """Parse dotenv text into an ordered mapping, rejecting anything ambiguous."""
    if text.startswith("﻿"):
        text = text[1:]
    result: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _ASSIGNMENT.fullmatch(stripped)
        if match is None:
            raise ConfigurationError(f"{label}:{number}: expected KEY=VALUE.")
        key, raw = match.group(1), match.group(2)
        if key in result:
            raise ConfigurationError(f"{label}:{number}: duplicate setting {key}.", invalid=(key,))
        if any(ord(char) < 32 and char != "\t" for char in raw):
            raise ConfigurationError(f"{label}:{number}: control characters are not allowed.")
        if raw[:1] in {"'", '"'}:
            result[key] = _quoted(raw, label, number)
        else:
            result[key] = _unquoted(raw, label, number)
    return result


def read_dotenv(path: Path) -> dict[str, str]:
    """Read and parse one dotenv file with a strict size bound."""
    label = path.name
    try:
        with path.open("rb") as stream:
            payload = stream.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise ConfigurationError(f"Cannot read {label}.") from None
    if len(payload) > MAX_FILE_BYTES:
        raise ConfigurationError(f"{label} exceeds {MAX_FILE_BYTES} bytes.")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        raise ConfigurationError(f"{label} is not valid UTF-8.") from None
    return parse_dotenv(text, label=label)


def is_valid_key(name: str) -> bool:
    """Return whether ``name`` is a valid environment variable name for these files."""
    return _KEY.fullmatch(name) is not None


def _serialise(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_./:@+-]*", value):
        return value
    if "'" not in value:
        return f"'{value}'"
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def set_dotenv_values(path: Path, updates: dict[str, str]) -> None:
    """Set ``KEY=VALUE`` lines in place (or append them), keeping every other byte.

    The file must parse before and after the change. It is replaced atomically, so a failure
    leaves the previous content. Values are never echoed in errors.
    """
    for key, value in updates.items():
        if not is_valid_key(key) or not value or any(ord(char) < 32 for char in value):
            raise ConfigurationError("Invalid setting to write.", invalid=(key,))
    existing = path.read_bytes() if path.exists() else b""
    text = existing.decode("utf-8")
    parse_dotenv(text, label=path.name)
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    pending = dict(updates)
    for index, line in enumerate(lines):
        match = _ASSIGNMENT.fullmatch(line.strip())
        if match and match.group(1) in pending:
            key = match.group(1)
            lines[index] = f"{key}={_serialise(pending.pop(key))}"
    lines.extend(f"{key}={_serialise(value)}" for key, value in pending.items())
    result = newline.join(lines) + newline
    parsed = parse_dotenv(result, label=path.name)
    if any(parsed.get(key) != value for key, value in updates.items()):
        raise ConfigurationError(f"{path.name} would not round-trip the new settings.")
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(result.encode("utf-8"))
    temporary.replace(path)
