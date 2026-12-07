"""Structured configuration errors that never carry configuration values."""

from __future__ import annotations


class ConfigurationError(ValueError):
    """Invalid or incomplete configuration.

    Messages, ``missing`` and ``invalid`` contain setting *names*, file names and line
    numbers only. Values may be credentials or connection strings, so they are never
    included, not even in a truncated or masked form.
    """

    def __init__(
        self,
        message: str,
        *,
        missing: tuple[str, ...] = (),
        invalid: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.missing = missing
        self.invalid = invalid

    def summary(self) -> str:
        """One operator-facing line naming the settings to fix (no values)."""
        parts = [str(self)]
        if self.missing:
            parts.append("missing: " + ", ".join(self.missing))
        if self.invalid:
            parts.append("invalid: " + ", ".join(self.invalid))
        return "; ".join(parts) + "\n"

    def describe(self) -> dict[str, object]:
        """Return a JSON-serialisable, value-free description for CLI output."""
        return {
            "error": str(self),
            "missing": list(self.missing),
            "invalid": list(self.invalid),
        }
