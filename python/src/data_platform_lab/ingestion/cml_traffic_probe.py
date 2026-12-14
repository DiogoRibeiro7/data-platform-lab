"""Probe Lisbon's public historical traffic resources before canonical ingestion."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

PACKAGE = "9954113c-3f2c-44ea-a59c-5b989da83156"
HOST = "dados.cm-lisboa.pt"
CATALOG = (
    "https://dados.gov.pt/pt/datasets/"
    "monitorizacao-de-parametros-ambientais-da-cidade-de-lisboa-historico-15-07-2021-a-15-01-2024/"
)
LICENSE = "CC-BY-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"


@dataclass(frozen=True)
class Resource:
    """One exact public resource and maximum accepted response size."""

    resource_id: str
    filename: str
    max_bytes: int

    @property
    def url(self) -> str:
        """Return the publisher's resource URL."""
        return (
            f"https://{HOST}/dataset/{PACKAGE}/resource/"
            f"{self.resource_id}/download/{self.filename}"
        )


TRAFFIC = Resource("b44629de-9c06-4ed3-ae52-1f4a8dd0e45a", "trafegoall.csv", 256 * 1024**2)
METADATA = Resource(
    "ee75110d-8344-4ced-aa71-d500a03be834",
    "daemetainformacaofinalrevisto05-04-24.pdf",
    8 * 1024**2,
)


@dataclass(frozen=True)
class SchemaPreview:
    """A bounded structural preview, without exposing record contents."""

    encoding: str
    delimiter: str
    columns: tuple[str, ...]
    sample_record_widths: tuple[int, ...]


def download(resource: Resource) -> bytes:
    """Read only the named publisher resource, with a bounded byte budget."""
    with urlopen(resource.url, timeout=60) as response:
        destination = urlsplit(response.geturl())
        if destination.scheme != "https" or destination.hostname != HOST:
            raise ValueError("Unexpected publisher response host")
        raw: bytes = response.read(resource.max_bytes + 1)
    if not raw or len(raw) > resource.max_bytes:
        raise ValueError("Empty response or response exceeds byte budget")
    return raw


def preview_csv(raw: bytes) -> SchemaPreview:
    """Inspect complete lines from a small prefix; do not assume column names."""
    prefix = raw[:65536]
    if len(raw) > len(prefix):
        prefix = prefix[: prefix.rfind(b"\n") + 1]
    if not prefix or prefix.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"<"):
        raise ValueError("Response is not a recognizable CSV")
    try:
        text = prefix.decode("utf-8-sig")
        encoding = "utf-8-sig"
    except UnicodeDecodeError:
        text = prefix.decode("cp1252")
        encoding = "cp1252"
    if "\x00" in text:
        raise ValueError("Unexpected binary CSV content")
    lines = text.splitlines(keepends=True)
    sample = "".join(lines[:8])
    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    reader = csv.reader(io.StringIO(sample, newline=""), dialect, strict=True)
    columns = tuple(next(reader))
    records = tuple(len(row) for row in reader if row)
    if (
        len(columns) < 2
        or any(not name.strip() for name in columns)
        or len(set(columns)) != len(columns)
        or not records
        or any(width != len(columns) for width in records)
    ):
        raise ValueError("Unrecognized CSV header or inconsistent sample width")
    return SchemaPreview(encoding, dialect.delimiter, columns, records)


def inspect_resource(
    resource: Resource,
    fetch: Callable[[Resource], bytes] = download,
) -> dict[str, object]:
    """Record actual retrieved bytes and schema evidence, or explicit failure."""
    receipt: dict[str, object] = {
        "resource_id": resource.resource_id,
        "filename": resource.filename,
        "source_url": resource.url,
        "retrieved_at": datetime.now(UTC).isoformat(),
    }
    try:
        raw = fetch(resource)
        if not raw or len(raw) > resource.max_bytes:
            raise ValueError("Empty response or response exceeds byte budget")
    except (OSError, ValueError) as exc:
        receipt.update(status="download_failed", error_type=type(exc).__name__, error=str(exc))
        return receipt

    # Hash the original publisher response before interpretation or normalization.
    receipt.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    try:
        if resource == TRAFFIC:
            receipt["schema"] = asdict(preview_csv(raw))
        elif resource == METADATA and not raw.startswith(b"%PDF-"):
            raise ValueError("Metadata response is not a PDF")
    except (ValueError, csv.Error, StopIteration) as exc:
        receipt.update(status="unrecognized_payload", error_type=type(exc).__name__, error=str(exc))
        return receipt
    receipt["status"] = "retrieved"
    return receipt


def probe(fetch: Callable[[Resource], bytes] = download) -> dict[str, object]:
    """Produce a receipt for both inputs without publishing raw bytes."""
    resources = [inspect_resource(resource, fetch) for resource in (TRAFFIC, METADATA)]
    return {
        "schema_version": 1,
        "publisher": "Município de Lisboa",
        "catalog_url": CATALOG,
        "declared_license": LICENSE,
        "license_url": LICENSE_URL,
        "nominal_coverage": ["2021-07-15", "2024-01-15"],
        "status": (
            "retrieved" if all(row["status"] == "retrieved" for row in resources) else "blocked"
        ),
        "resources": resources,
    }


def main() -> None:
    """Write a compact machine-readable receipt; a blocked probe is not a test failure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = json.dumps(probe(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report, encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
