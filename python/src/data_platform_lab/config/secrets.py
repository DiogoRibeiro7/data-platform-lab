"""Secret values that cannot leak through ``repr``, ``str``, logging or formatting."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

REDACTED = "***"


@dataclass(frozen=True, slots=True)
class Secret:
    """Wrap a credential so accidental printing shows ``Secret(***)``.

    Call :meth:`reveal` only at the point where a driver needs the raw value.
    """

    _value: str = field(repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self._value, str) or not self._value:
            raise ValueError("A secret must be a non-empty string.")

    def reveal(self) -> str:
        """Return the raw value for a driver call; never log the result."""
        return self._value

    def __repr__(self) -> str:
        return f"Secret({REDACTED})"

    def __str__(self) -> str:
        return REDACTED

    def __format__(self, format_spec: str) -> str:
        return REDACTED


def redact(text: str, secrets: Iterable[Secret | str]) -> str:
    """Replace every occurrence of each secret in ``text`` with ``***``.

    Longer secrets are replaced first so a secret that contains another is fully hidden.
    Empty strings are ignored.
    """
    values = sorted(
        {item.reveal() if isinstance(item, Secret) else item for item in secrets} - {""},
        key=len,
        reverse=True,
    )
    for value in values:
        text = text.replace(value, REDACTED)
    return text
