"""Verify the pinned RCAEval RE2-OB source inventory and acquire bounded telemetry."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

import pyarrow.compute as pc  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]

REPO = "phamquiluan/RCAEval"
REVISION = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
REGISTRY_COMMIT = "4ff32aaf1c260a22d3cbee9c7e56b839f2be7c29"
ROOT = f"https://huggingface.co/datasets/{REPO}"
TREE = f"https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}"
MIB = 1024**2
MAX_FILE = 128 * MIB
MAX_TOTAL = 2 * 1024 * MIB
MAX_PROBE = 128 * MIB
INDEX = "cases.parquet"
FILES = ("metrics.parquet", "logs.parquet", "traces.parquet", "inject_time.txt")
FAULTS = ("cpu", "mem", "disk", "delay", "loss", "socket")
CASE_RE = re.compile(r"re2ob_[a-z0-9-]+_(cpu|mem|disk|delay|loss|socket)_[123]")
INDEX_COLUMNS = (
    "case",
    "dataset",
    "root_cause_service",
    "fault",
    "repetition",
    "inject_time",
    "n_timesteps",
    "n_logs",
    "n_traces",
    "has_logs",
    "has_traces",
)
REQUIRED_COLUMNS = {
    "metrics.parquet": {"time"},
    "logs.parquet": {"timestamp", "container_name", "message"},
    "traces.parquet": {
        "time",
        "traceID",
        "spanID",
        "serviceName",
        "parentSpanID",
        "duration",
        "statusCode",
    },
}


class SourceError(ValueError):
    """The source or cached content differs from the reviewed contract."""


@dataclass(frozen=True)
class Pin:
    """A provider tree object identity, not a locally measured file hash."""

    path: str
    size: int
    algorithm: str
    digest: str

    @property
    def url(self) -> str:
        """Construct only immutable, publisher-owned source URLs."""
        return f"{ROOT}/resolve/{REVISION}/{quote(self.path, safe='/')}"


@dataclass(frozen=True)
class Case:
    """Publisher-reported inventory fields; never pass labels into a ranker."""

    path: str
    service: str
    fault: str
    repetition: int
    inject_time: int
    n_timesteps: int
    n_logs: int
    n_traces: int
    has_logs: bool
    has_traces: bool

    def files(self) -> tuple[str, ...]:
        """Retain missing modalities explicitly instead of dropping a case."""
        return tuple(
            f"{self.path}/{name}"
            for name in FILES
            if (name != "logs.parquet" or self.has_logs)
            and (name != "traces.parquet" or self.has_traces)
        )


def provider_entries() -> Iterator[dict[str, object]]:
    """Read bounded, paginated tree metadata without downloading unrelated data."""
    url = f"{TREE}?recursive=true&expand=false"
    seen: set[str] = set()
    for _ in range(20):
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.netloc != "huggingface.co"
            or parsed.path != urlsplit(TREE).path
            or url in seen
        ):
            raise SourceError("Unexpected or cyclic repository-tree pagination")
        seen.add(url)
        with urlopen(url, timeout=30) as response:
            if response.geturl() != url:
                raise SourceError("Unexpected repository-tree redirect")
            raw = response.read(4 * MIB + 1)
            link = response.headers.get("Link", "")
        if len(raw) > 4 * MIB:
            raise SourceError("Repository-tree page exceeds budget")
        page: object = json.loads(raw)
        if not isinstance(page, list) or any(not isinstance(item, dict) for item in page):
            raise SourceError("Unexpected repository-tree page")
        yield from cast(list[dict[str, object]], page)
        next_page = re.search(r'<([^>]+)>;\s*rel="?next"?', link)
        if next_page is None:
            return
        url = next_page.group(1)
    raise SourceError("Repository-tree page limit exceeded")


def parse_pin(entry: dict[str, object]) -> Pin:
    """Interpret a Git LFS SHA-256 or standard Git blob SHA-1 object identity."""
    path, size = entry.get("path"), entry.get("size")
    lfs = entry.get("lfs")
    if not isinstance(path, str) or type(size) is not int or not 0 < size <= MAX_FILE:
        raise SourceError("Invalid source object path or byte count")
    if path == INDEX and size > 4 * MIB:
        raise SourceError("Case index exceeds budget")
    if isinstance(lfs, dict):
        digest = lfs.get("oid")
        if lfs.get("size") != size:
            raise SourceError(f"LFS size mismatch: {path}")
        algorithm, pattern = "sha256", r"[0-9a-f]{64}"
    else:
        digest = entry.get("oid")
        algorithm, pattern = "git-blob-sha1", r"[0-9a-f]{40}"
    if not isinstance(digest, str) or not re.fullmatch(pattern, digest):
        raise SourceError(f"Missing provider object digest: {path}")
    return Pin(path, size, algorithm, digest)


def select_tree(entries: Iterable[dict[str, object]]) -> dict[str, Pin]:
    """Keep only the index and required files of the RE2-OB source folders."""
    pins: dict[str, Pin] = {}
    for entry in entries:
        path = entry.get("path")
        if entry.get("type") != "file" or not isinstance(path, str):
            continue
        parts = path.split("/")
        if path != INDEX and not (
            len(parts) == 2 and CASE_RE.fullmatch(parts[0]) and parts[1] in FILES
        ):
            continue
        if path in pins:
            raise SourceError(f"Duplicate tree path: {path}")
        pins[path] = parse_pin(entry)
    if INDEX not in pins:
        raise SourceError("Case index was not present at the pinned revision")
    return pins


def case_from_row(row: dict[str, object]) -> Case:
    """Validate labels, presence markers and publisher-declared record counts."""
    path, service, fault = (row.get(key) for key in ("case", "root_cause_service", "fault"))
    repetition = row.get("repetition")
    if (
        not isinstance(path, str)
        or not CASE_RE.fullmatch(path)
        or not isinstance(service, str)
        or not isinstance(fault, str)
        or fault not in FAULTS
        or type(repetition) is not int
        or path != f"re2ob_{service}_{fault}_{repetition}"
    ):
        raise SourceError("Invalid RE2-OB case identity")
    counts = [row.get(k) for k in ("inject_time", "n_timesteps", "n_logs", "n_traces")]
    if any(type(n) is not int or n < 0 for n in counts):
        raise SourceError("Invalid case timestamp or count")
    timestamp, metrics, logs, traces = cast(list[int], counts)
    has_logs, has_traces = row.get("has_logs"), row.get("has_traces")
    if (
        timestamp <= 0
        or metrics <= 0
        or type(has_logs) is not bool
        or type(has_traces) is not bool
        or has_logs != (logs > 0)
        or has_traces != (traces > 0)
    ):
        raise SourceError("Inconsistent modality coverage")
    return Case(
        path, service, fault, repetition, timestamp, metrics, logs, traces, has_logs, has_traces
    )


def validate_cases(index: Path, pins: dict[str, Pin]) -> list[Case]:
    """Reconcile the case index and tree with the complete published RE2-OB design."""
    parquet = pq.ParquetFile(index)
    if parquet.metadata.num_rows > 1000:
        raise SourceError("Case index exceeds row budget")
    rows = cast(list[dict[str, object]], parquet.read(columns=list(INDEX_COLUMNS)).to_pylist())
    cases = sorted(
        (case_from_row(row) for row in rows if row.get("dataset") == "RE2-OB"),
        key=lambda case: case.path,
    )
    services = {case.service for case in cases}
    observed = {(case.service, case.fault, case.repetition) for case in cases}
    expected = {
        (service, fault, rep) for service in services for fault in FAULTS for rep in (1, 2, 3)
    }
    if len(cases) != 90 or len(services) != 5 or observed != expected:
        raise SourceError("Incomplete, duplicated or unexpected RE2-OB factorial cohort")
    if set(pins) != {INDEX, *(path for case in cases for path in case.files())}:
        raise SourceError("Repository tree differs from the indexed RE2-OB modality inventory")
    if sum(pin.size for pin in pins.values()) > MAX_TOTAL:
        raise SourceError("Selected cohort exceeds the total download budget")
    return cases


def chunks(pin: Pin) -> Iterator[bytes]:
    """Stream bytes over HTTPS; no credentials or signed URLs are retained."""
    with urlopen(pin.url, timeout=45) as response:
        destination = urlsplit(response.geturl())
        host = destination.hostname or ""
        if destination.scheme != "https" or not (
            host == "huggingface.co" or host.endswith((".huggingface.co", ".hf.co"))
        ):
            raise SourceError("Unexpected source download host")
        while block := response.read(MIB):
            yield block


def verified_file(
    pin: Pin, root: Path, fetch: Callable[[Pin], Iterable[bytes]] = chunks
) -> tuple[Path, str]:
    """Check exact byte count and upstream digest, then return measured SHA-256."""
    path = root / pin.path
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    upstream = (
        hashlib.sha1(f"blob {pin.size}\0".encode(), usedforsecurity=False)
        if pin.algorithm == "git-blob-sha1"
        else hashlib.sha256()
    )

    def verify(blocks: Iterable[bytes], output: Path | None = None) -> str:
        total = 0

        def update(block: bytes) -> None:
            nonlocal total
            total += len(block)
            if total > pin.size:
                raise SourceError(f"Source bytes exceed provider size: {pin.path}")
            digest.update(block)
            upstream.update(block)

        if output is None:
            for block in blocks:
                update(block)
        else:
            with output.open("wb") as stream:
                for block in blocks:
                    update(block)
                    stream.write(block)
        if total != pin.size or upstream.hexdigest() != pin.digest:
            raise SourceError(f"Provider digest or size mismatch: {pin.path}")
        return digest.hexdigest()

    if path.is_symlink():
        raise SourceError(f"Unexpected cached symlink: {pin.path}")
    if path.is_file():
        with path.open("rb") as stream:
            return path, verify(iter(lambda: stream.read(MIB), b""))
    with NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        temp = Path(staged.name)
    try:
        measured = verify(fetch(pin), temp)
        temp.replace(path)
        return path, measured
    finally:
        temp.unlink(missing_ok=True)


def inspect_case_file(path: Path, case: Case) -> dict[str, object]:
    """Check row counts and required columns, retaining types but no raw values."""
    if path.name == "inject_time.txt":
        if path.stat().st_size > 64 or path.read_text().strip() != str(case.inject_time):
            raise SourceError("Injection timestamp differs from the case index")
        return {"injection_time_matches_index": True}
    parquet = pq.ParquetFile(path)
    schema = parquet.schema_arrow
    names = schema.names
    count = parquet.metadata.num_rows
    expected = {
        "metrics.parquet": case.n_timesteps,
        "logs.parquet": case.n_logs,
        "traces.parquet": case.n_traces,
    }[path.name]
    if count != expected or len(set(names)) != len(names):
        raise SourceError(f"Case row count or column identity mismatch: {path.name}")
    if not REQUIRED_COLUMNS[path.name].issubset(names):
        raise SourceError(f"Missing required columns: {path.name}")
    range_columns = {
        "metrics.parquet": ("time",),
        "logs.parquet": ("timestamp",),
        "traces.parquet": ("time", "duration"),
    }[path.name]
    time_fields = parquet.read(columns=list(range_columns))
    ranges = {
        name: {key: str(value) for key, value in pc.min_max(time_fields[name]).as_py().items()}
        for name in range_columns
    }
    return {
        "rows": count,
        "fields": [{"name": field.name, "type": str(field.type)} for field in schema],
        "time_and_duration_ranges": ranges,
    }


def acquire(
    root: Path,
    mode: str,
    entries: Iterable[dict[str, object]],
    fetch: Callable[[Pin], Iterable[bytes]] = chunks,
) -> dict[str, object]:
    """Produce a source inventory and optionally acquire one or all cases."""
    if mode not in {"plan", "probe", "all"}:
        raise SourceError("Unknown acquisition mode")
    pins = select_tree(entries)
    index, index_hash = verified_file(pins[INDEX], root, fetch)
    cases = validate_cases(index, pins)
    selected: list[Case] = []
    if mode == "probe":
        # Prefer a complete case for schema review, without changing the cohort.
        selected = [next((case for case in cases if case.has_logs and case.has_traces), cases[0])]
    elif mode == "all":
        selected = cases
    size = pins[INDEX].size + sum(pins[path].size for case in selected for path in case.files())
    if size > (MAX_PROBE if mode == "probe" else MAX_TOTAL):
        raise SourceError("Selected download exceeds mode budget")
    verified: list[dict[str, object]] = [{"path": INDEX, "sha256": index_hash}]
    for case in selected:
        for name in case.files():
            path, digest = verified_file(pins[name], root, fetch)
            verified.append({"path": name, "sha256": digest, **inspect_case_file(path, case)})
    return {
        "status": "verified",
        "mode": mode,
        "expected_cases": 90,
        "indexed_cases": len(cases),
        "downloaded_or_reused_cases": len(selected),
        "cases_with_logs": sum(case.has_logs for case in cases),
        "cases_with_traces": sum(case.has_traces for case in cases),
        "selected_cohort_bytes": sum(pin.size for pin in pins.values()),
        "inventory": [asdict(pins[name]) for name in sorted(pins)],
        "verified_files": verified,
    }


def main() -> None:
    """Write a receipt outside Git; do not print raw telemetry or provider exceptions."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("plan", "probe", "all"), default="probe")
    parser.add_argument("--work-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    root = args.work_root.resolve()
    if any((parent / ".git").exists() for parent in (root, *root.parents)):
        parser.error("--work-root must be outside a Git working tree")
    root.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {
        "schema_version": 1,
        "source": ROOT,
        "revision": REVISION,
        "registry_commit": REGISTRY_COMMIT,
        "mode": args.mode,
    }
    try:
        report.update(acquire(root, args.mode, provider_entries()))
    except SourceError as exc:
        report.update(status="blocked", reason=str(exc))
    except Exception as exc:
        # HTTP exceptions may contain temporary signed URLs; report only the type.
        report.update(status="blocked", reason=type(exc).__name__)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"RCAEval {args.mode}: {report['status']}")
    if report["status"] != "verified":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
