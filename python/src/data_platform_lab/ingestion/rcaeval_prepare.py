"""Prepare reusable, leakage-aware RCAEval service/window data from verified local bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory
from typing import Any

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.compute as pc  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]

from data_platform_lab.ingestion.rcaeval_probe import (
    INDEX,
    REGISTRY_COMMIT,
    REVISION,
    Case,
    Pin,
    SourceError,
    select_tree,
    validate_cases,
    verified_file,
)

WINDOW = 30
KEYWORDS = r"(?i)\b(error|exception|fatal|timeout|failed|failure|panic)\b"
ID = ("case_id", pa.string())
SERVICE = ("service", pa.string())
BIN = ("window_start_s", pa.int64())
SCHEMAS = {
    "cases": pa.schema(
        [
            ID,
            ("metrics_first_s", pa.int64()),
            ("metrics_last_s", pa.int64()),
            ("logs_first_s", pa.int64()),
            ("logs_last_s", pa.int64()),
            ("spans_first_s", pa.int64()),
            ("spans_last_s", pa.int64()),
            ("log_rows", pa.int64()),
            ("log_unknown_service", pa.int64()),
            ("span_rows", pa.int64()),
            ("duplicate_spans", pa.int64()),
            ("span_unknown_service", pa.int64()),
            ("unmatched_parents", pa.int64()),
        ]
    ),
    "labels": pa.schema(
        [ID, ("root_service", pa.string()), ("fault", pa.string()), ("repetition", pa.int64())]
    ),
    "metric_windows": pa.schema(
        [
            ID,
            SERVICE,
            ("metric", pa.string()),
            BIN,
            ("row_count", pa.int64()),
            ("valid_count", pa.int64()),
            ("mean", pa.float64()),
            ("min", pa.float64()),
            ("max", pa.float64()),
        ]
    ),
    "log_windows": pa.schema(
        [
            ID,
            SERVICE,
            BIN,
            ("events", pa.int64()),
            ("messages", pa.int64()),
            ("keyword_events", pa.int64()),
        ]
    ),
    "span_windows": pa.schema(
        [
            ID,
            SERVICE,
            BIN,
            ("spans", pa.int64()),
            ("status_count", pa.int64()),
            ("errors", pa.int64()),
            ("mean_duration_us", pa.float64()),
            ("max_duration_us", pa.int64()),
        ]
    ),
    "trace_edges": pa.schema(
        [ID, ("caller", pa.string()), ("callee", pa.string()), BIN, ("links", pa.int64())]
    ),
}
GRAINS = {
    "cases": ["case_id"],
    "labels": ["case_id"],
    "metric_windows": ["case_id", "service", "metric", "window_start_s"],
    "log_windows": ["case_id", "service", "window_start_s"],
    "span_windows": ["case_id", "service", "window_start_s"],
    "trace_edges": ["case_id", "caller", "callee", "window_start_s"],
}


def case_id(path: str) -> str:
    """Return a stable opaque identifier; source paths themselves encode labels."""
    return hashlib.sha256(f"{REVISION}:{path}".encode()).hexdigest()[:24]


def window_start(offset: int) -> int:
    """Floor signed relative seconds onto the injection-aligned grid."""
    return (offset // WINDOW) * WINDOW


def bins(offset_us: Any) -> Any:
    """Floor relative integer microseconds; negative timestamps must round down."""
    scaled = pc.divide(pc.cast(offset_us, pa.float64()), float(WINDOW * 1_000_000))
    return pc.multiply(pc.cast(pc.floor(scaled), pa.int64()), WINDOW)


def bounds(values: Any, prefix: str, divisor: int = 1) -> dict[str, int | None]:
    """Record actual first and last observed offsets in whole seconds."""
    extrema = pc.min_max(values).as_py()
    return {
        f"{prefix}_first_s": None if extrema["min"] is None else extrema["min"] // divisor,
        f"{prefix}_last_s": None if extrema["max"] is None else extrema["max"] // divisor,
    }


def output_table(name: str, rows: list[dict[str, Any]]) -> Any:
    """Enforce the physical schema and deterministic row order."""
    table = pa.Table.from_pylist(rows, schema=SCHEMAS[name])
    return table.sort_by([(key, "ascending") for key in GRAINS[name]])


def metric_rows(path: Path, case: Case) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Summarise native numeric observations without interpolation or imputation."""
    table = pq.read_table(path)
    times = table["time"]
    if times.null_count or pc.count_distinct(times).as_py() != table.num_rows:
        raise SourceError("Null or duplicate metric time")
    offsets = pc.subtract(times, case.inject_time)
    windows = [window_start(value) for value in offsets.to_pylist()]
    result: list[dict[str, Any]] = []
    for field in table.schema:
        if field.name == "time":
            continue
        service, separator, metric = field.name.partition("_")
        if (
            not service
            or not separator
            or not metric
            or not (pa.types.is_floating(field.type) or pa.types.is_integer(field.type))
        ):
            raise SourceError("Unrecognised metric field")
        grouped: dict[int, list[float]] = defaultdict(list)
        counts: dict[int, int] = defaultdict(int)
        for window, value in zip(windows, table[field.name].to_pylist(), strict=True):
            counts[window] += 1
            if value is not None and math.isfinite(value):
                grouped[window].append(float(value))
        for window, count in sorted(counts.items()):
            valid = grouped[window]
            result.append(
                {
                    "case_id": case_id(case.path),
                    "service": service,
                    "metric": metric,
                    "window_start_s": window,
                    "row_count": count,
                    "valid_count": len(valid),
                    "mean": fmean(valid) if valid else None,
                    "min": min(valid) if valid else None,
                    "max": max(valid) if valid else None,
                }
            )
    return result, bounds(offsets, "metrics")


def known_service(column: Any) -> Any:
    """Observe exact nonempty service names; do not infer aliases from labels."""
    return pc.fill_null(pc.not_equal(pc.utf8_trim_whitespace(column), ""), False)


def log_rows(path: Path, case: Case) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Count events and a clearly labelled text-keyword heuristic; emit no messages."""
    table = pq.read_table(path, columns=["timestamp", "container_name", "message"])
    if table["timestamp"].null_count:
        raise SourceError("Null log timestamp")
    offsets = pc.subtract(table["timestamp"], case.inject_time)
    service = pc.cast(table["container_name"], pa.string())
    messages = table["message"]
    events = pa.table(
        {
            "service": service,
            "window_start_s": bins(pc.multiply(offsets, 1_000_000)),
            "events": pc.cast(pc.is_valid(table["timestamp"]), pa.int64()),
            "messages": pc.cast(pc.is_valid(messages), pa.int64()),
            "keyword_events": pc.cast(
                pc.fill_null(pc.match_substring_regex(messages, KEYWORDS), False), pa.int64()
            ),
        }
    )
    observed = events.filter(known_service(events["service"]))
    groups = observed.group_by(["service", "window_start_s"]).aggregate(
        [(name, "sum") for name in ("events", "messages", "keyword_events")]
    )
    rows = [
        {
            "case_id": case_id(case.path),
            "service": row["service"],
            "window_start_s": row["window_start_s"],
            **{name: row[name + "_sum"] for name in ("events", "messages", "keyword_events")},
        }
        for row in groups.to_pylist()
    ]
    return rows, {
        **bounds(offsets, "logs"),
        "log_rows": table.num_rows,
        "log_unknown_service": table.num_rows - observed.num_rows,
    }


def span_rows(
    path: Path, case: Case
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Aggregate completed spans and parent-child links, never using display-clock text."""
    names = [
        "traceID",
        "spanID",
        "parentSpanID",
        "serviceName",
        "startTimeMillis",
        "startTime",
        "duration",
        "statusCode",
    ]
    raw = pq.read_table(path, columns=names)
    for name in ("traceID", "spanID", "parentSpanID", "serviceName"):
        raw = raw.set_column(
            raw.schema.get_field_index(name), name, pc.cast(raw[name], pa.string())
        )
    for name in ("traceID", "spanID", "startTimeMillis", "startTime", "duration"):
        if raw[name].null_count:
            raise SourceError(f"Null required span field: {name}")
    if (
        not pc.all(known_service(raw["traceID"])).as_py()
        or not pc.all(known_service(raw["spanID"])).as_py()
    ):
        raise SourceError("Empty span key")
    if pc.min(raw["duration"]).as_py() < 0:
        raise SourceError("Negative span duration")
    # The publisher specifies microseconds and milliseconds; verify their relation.
    delta = pc.abs(pc.subtract(pc.divide(raw["startTime"], 1000), raw["startTimeMillis"]))
    if pc.max(delta).as_py() > 1:
        raise SourceError("Span epoch units disagree")
    count = raw.num_rows
    keys = ["traceID", "spanID"]
    unique = raw.group_by(keys).aggregate([]).num_rows
    if unique != count:
        raw = raw.group_by(names).aggregate([])
        if raw.num_rows != unique:
            raise SourceError("Conflicting records for a trace/span key")
    end = pc.subtract(
        pc.add_checked(raw["startTime"], raw["duration"]), case.inject_time * 1_000_000
    )
    spans = pa.table(
        {
            "service": raw["serviceName"],
            "window_start_s": bins(end),
            "spans": pc.cast(pc.is_valid(raw["spanID"]), pa.int64()),
            "status_count": pc.cast(pc.is_valid(raw["statusCode"]), pa.int64()),
            "errors": pc.cast(pc.fill_null(pc.not_equal(raw["statusCode"], 0), False), pa.int64()),
            "duration": raw["duration"],
        }
    )
    observed = spans.filter(known_service(spans["service"]))
    groups = observed.group_by(["service", "window_start_s"]).aggregate(
        [
            ("spans", "sum"),
            ("status_count", "sum"),
            ("errors", "sum"),
            ("duration", "mean"),
            ("duration", "max"),
        ]
    )
    identifier = case_id(case.path)
    rows = [
        {
            "case_id": identifier,
            "service": row["service"],
            "window_start_s": row["window_start_s"],
            "spans": row["spans_sum"],
            "status_count": row["status_count_sum"],
            "errors": row["errors_sum"],
            "mean_duration_us": row["duration_mean"],
            "max_duration_us": row["duration_max"],
        }
        for row in groups.to_pylist()
    ]
    children = pa.table(
        {
            "traceID": raw["traceID"],
            "parentSpanID": raw["parentSpanID"],
            "callee": raw["serviceName"],
            "child_end": end,
        }
    )
    # Empty/null/zero parent IDs denote roots; keep missing non-root parents as evidence.
    nonroot = pc.and_(
        known_service(children["parentSpanID"]),
        pc.fill_null(pc.not_equal(children["parentSpanID"], "0"), False),
    )
    children = children.filter(nonroot)
    parents = pa.table(
        {
            "traceID": raw["traceID"],
            "parentSpanID": raw["spanID"],
            "caller": raw["serviceName"],
            "parent_end": end,
        }
    )
    links = children.join(parents, keys=["traceID", "parentSpanID"], join_type="left outer")
    missing = links["parent_end"].null_count
    links = links.filter(
        pc.and_(
            pc.is_valid(links["parent_end"]),
            pc.and_(known_service(links["caller"]), known_service(links["callee"])),
        )
    )
    links = links.filter(pc.not_equal(links["caller"], links["callee"]))
    edges = (
        pa.table(
            {
                "caller": links["caller"],
                "callee": links["callee"],
                # A link becomes observable only when both endpoint spans have completed.
                "window_start_s": bins(
                    pc.max_element_wise(links["child_end"], links["parent_end"])
                ),
                "links": pc.cast(pc.is_valid(links["child_end"]), pa.int64()),
            }
        )
        .group_by(["caller", "callee", "window_start_s"])
        .aggregate([("links", "sum")])
    )
    edge_rows = [
        {
            "case_id": identifier,
            "caller": row["caller"],
            "callee": row["callee"],
            "window_start_s": row["window_start_s"],
            "links": row["links_sum"],
        }
        for row in edges.to_pylist()
    ]
    return (
        rows,
        edge_rows,
        {
            **bounds(end, "spans", 1_000_000),
            "span_rows": count,
            "duplicate_spans": count - unique,
            "span_unknown_service": unique - observed.num_rows,
            "unmatched_parents": missing,
        },
    )


def curate_case(root: Path, case: Case) -> dict[str, Any]:
    """Return one case's six typed tables; labels never enter signal transformations."""
    root = root / case.path
    metrics, coverage = metric_rows(root / "metrics.parquet", case)
    logs: list[dict[str, Any]] = []
    spans: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    if case.has_logs:
        logs, log_coverage = log_rows(root / "logs.parquet", case)
        coverage.update(log_coverage)
    else:
        coverage.update(log_rows=0, log_unknown_service=0)
    if case.has_traces:
        spans, edges, trace_coverage = span_rows(root / "traces.parquet", case)
        coverage.update(trace_coverage)
    else:
        coverage.update(span_rows=0, duplicate_spans=0, span_unknown_service=0, unmatched_parents=0)
    # All available signal clocks must overlap the metric acquisition interval.
    for prefix in ("logs", "spans"):
        first, last = coverage.get(f"{prefix}_first_s"), coverage.get(f"{prefix}_last_s")
        if first is not None and (
            last < coverage["metrics_first_s"] or first > coverage["metrics_last_s"]
        ):
            raise SourceError(f"{prefix} and metric time ranges do not overlap")
    identifier = case_id(case.path)
    return {
        "cases": output_table("cases", [{"case_id": identifier, **coverage}]),
        "labels": output_table(
            "labels",
            [
                {
                    "case_id": identifier,
                    "root_service": case.service,
                    "fault": case.fault,
                    "repetition": case.repetition,
                }
            ],
        ),
        "metric_windows": output_table("metric_windows", metrics),
        "log_windows": output_table("log_windows", logs),
        "span_windows": output_table("span_windows", spans),
        "trace_edges": output_table("trace_edges", edges),
    }


def digest(path: Path) -> str:
    """Stream a file fingerprint."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def offline_pins(receipt: dict[str, Any]) -> dict[str, Pin]:
    """Reconstruct and validate source object identities from a full acquisition receipt."""
    if (
        receipt.get("status") != "verified"
        or receipt.get("mode") != "all"
        or receipt.get("revision") != REVISION
        or receipt.get("registry_commit") != REGISTRY_COMMIT
        or receipt.get("downloaded_or_reused_cases") != 90
    ):
        raise SourceError("A verified full-cohort receipt at the reviewed revision is required")
    entries = []
    for item in receipt["inventory"]:
        entry = {"path": item["path"], "type": "file", "size": item["size"]}
        if item["algorithm"] == "sha256":
            entry["lfs"] = {"size": item["size"], "oid": item["digest"]}
        elif item["algorithm"] == "git-blob-sha1":
            entry["oid"] = item["digest"]
        else:
            raise SourceError("Unknown source digest algorithm")
        entries.append(entry)
    pins = select_tree(entries)
    if len(pins) != len(receipt["inventory"]):
        raise SourceError("Unexpected inventory object")
    return pins


def prepare(root: Path, receipt_path: Path, output: Path) -> dict[str, Any]:
    """Verify every local input and publish only complete compact output tables."""
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    pins = offline_pins(receipt)
    measured = {row["path"]: row["sha256"] for row in receipt["verified_files"]}
    if len(measured) != len(receipt["verified_files"]) or set(measured) != set(pins):
        raise SourceError("Incomplete or duplicated acquired file evidence")

    def no_network(pin: Pin) -> list[bytes]:
        raise SourceError(f"Missing offline source file: {pin.path}")

    for name, pin in pins.items():
        _, actual = verified_file(pin, root, no_network)
        if measured[name] != actual:
            raise SourceError(f"Acquired SHA-256 differs: {name}")
    cases = validate_cases(root / INDEX, pins)
    if len({case_id(case.path) for case in cases}) != len(cases):
        raise SourceError("Opaque case ID collision")
    if output.exists():
        raise SourceError("Refusing to overwrite an existing output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "prepared"
        stage.mkdir()
        writers: dict[str, Any] = {}
        counts = dict.fromkeys(SCHEMAS, 0)
        try:
            for name, schema in SCHEMAS.items():
                writers[name] = pq.ParquetWriter(
                    stage / f"{name}.parquet", schema, compression="zstd"
                )
            for case in sorted(cases, key=lambda value: case_id(value.path)):
                try:
                    tables = curate_case(root, case)
                except SourceError as exc:
                    raise SourceError(f"{case_id(case.path)}: {exc}") from None
                except Exception as exc:
                    raise SourceError(f"{case_id(case.path)}: {type(exc).__name__}") from None
                for name, table in tables.items():
                    writers[name].write_table(table)
                    counts[name] += table.num_rows
        finally:
            for writer in writers.values():
                writer.close()
        files = []
        for name, count in sorted(counts.items()):
            path = stage / f"{name}.parquet"
            if pq.ParquetFile(path).metadata.num_rows != count:
                raise SourceError(f"Written count differs: {name}")
            files.append(
                {
                    "path": path.name,
                    "rows": count,
                    "bytes": path.stat().st_size,
                    "sha256": digest(path),
                    "grain": GRAINS[name],
                }
            )
        manifest = {
            "schema_version": 1,
            "source_revision": REVISION,
            "registry_commit": REGISTRY_COMMIT,
            "acquisition_sha256": digest(receipt_path),
            "case_count": len(cases),
            "window_seconds": WINDOW,
            "pyarrow_version": pa.__version__,
            "implementation_sha256": digest(Path(__file__)),
            "files": files,
            "case_source_mapping": {case_id(case.path): case.path for case in cases},
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        stage.rename(output)
    return manifest


def main() -> None:
    """Run offline preparation with no provider credentials or writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--acquisition", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = prepare(args.raw_root, args.acquisition, args.output_dir)
    except SourceError as exc:
        # Source errors contain only reviewed field/path names, not record contents.
        raise SystemExit(f"Preparation blocked: {exc}") from None
    except Exception as exc:
        raise SystemExit(f"Preparation blocked: {type(exc).__name__}") from None
    print(json.dumps({row["path"]: row["rows"] for row in manifest["files"]}, sort_keys=True))


if __name__ == "__main__":
    main()
