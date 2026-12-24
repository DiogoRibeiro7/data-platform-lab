"""Offline checks for telemetry alignment, missingness and observable graph edges."""

from __future__ import annotations

import hashlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq
from test_rcaeval_probe import fixture as cohort_fixture

from data_platform_lab.ingestion.rcaeval_prepare import (
    case_id,
    curate_case,
    prepare,
    span_rows,
    window_start,
)
from data_platform_lab.ingestion.rcaeval_probe import (
    REGISTRY_COMMIT,
    REVISION,
    Case,
    SourceError,
    acquire,
)

T0 = 1700000000
CASE = Case("re2ob_checkoutservice_cpu_1", "checkoutservice", "cpu", 1, T0, 4, 3, 5, True, True)


def fixture(root: Path) -> Path:
    folder = root / CASE.path
    folder.mkdir()
    pq.write_table(
        pa.table(
            {"time": [T0 - 31, T0 - 1, T0, T0 + 1], "frontend_cpu": [1.0, None, 2.0, float("nan")]}
        ),
        folder / "metrics.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "timestamp": [T0 - 1, T0, T0 + 1],
                "container_name": ["frontend", "frontend", None],
                "message": ["ok", "request FAILED", None],
            }
        ),
        folder / "logs.parquet",
    )
    # A child completes before injection, but its parent only completes afterwards.
    starts = [
        (T0 - 2) * 1_000_000,
        (T0 - 1) * 1_000_000,
        T0 * 1_000_000,
        T0 * 1_000_000,
        T0 * 1_000_000,
    ]
    pq.write_table(
        pa.table(
            {
                "traceID": ["a", "a", "b", "b", "b"],
                "spanID": ["001", "002", "003", "003", "004"],
                "parentSpanID": ["0", "001", "missing", "missing", "003"],
                "serviceName": ["frontend", "checkoutservice", "frontend", "frontend", "frontend"],
                "startTimeMillis": [value // 1000 for value in starts],
                "startTime": starts,
                "duration": [3_000_000, 10, 100, 100, 200],
                "statusCode": [0, 2, 0, 0, None],
            }
        ),
        folder / "traces.parquet",
    )
    return folder


class PreparationTests(unittest.TestCase):
    def test_signed_windows(self) -> None:
        self.assertEqual(
            [window_start(n) for n in (-31, -30, -1, 0, 29, 30)], [-60, -30, -30, 0, 0, 30]
        )

    def test_coverage_missingness_and_label_separation(self) -> None:
        with TemporaryDirectory() as work:
            root = Path(work)
            fixture(root)
            tables = curate_case(root, CASE)
            coverage = tables["cases"].to_pylist()[0]
            self.assertEqual(coverage["log_unknown_service"], 1)
            self.assertEqual(coverage["duplicate_spans"], 1)
            self.assertEqual(coverage["unmatched_parents"], 1)
            metrics = {row["window_start_s"]: row for row in tables["metric_windows"].to_pylist()}
            self.assertEqual(metrics[-30]["valid_count"], 0)
            self.assertIsNone(metrics[-30]["mean"])
            self.assertEqual(metrics[0]["row_count"], 2)
            self.assertEqual(metrics[0]["valid_count"], 1)
            logs = {row["window_start_s"]: row for row in tables["log_windows"].to_pylist()}
            self.assertEqual(logs[0]["keyword_events"], 1)
            self.assertEqual(tables["labels"].to_pylist()[0]["root_service"], "checkoutservice")
            for name, table in tables.items():
                if name != "labels":
                    self.assertNotIn("root_service", table.column_names)
                    self.assertNotIn("fault", table.column_names)
                    self.assertNotIn(CASE.path, str(table.to_pylist()))
                self.assertEqual(set(table["case_id"].to_pylist()), {case_id(CASE.path)})
            self.assertNotIn("request FAILED", str(tables["log_windows"]))

    def test_edges_wait_for_both_completed_spans(self) -> None:
        with TemporaryDirectory() as work:
            folder = fixture(Path(work))
            spans, edges, _ = span_rows(folder / "traces.parquet", CASE)
            self.assertEqual(
                edges,
                [
                    {
                        "case_id": case_id(CASE.path),
                        "caller": "frontend",
                        "callee": "checkoutservice",
                        "window_start_s": 0,
                        "links": 1,
                    }
                ],
            )
            child = next(row for row in spans if row["service"] == "checkoutservice")
            self.assertEqual(child["window_start_s"], -30)
            self.assertEqual(child["errors"], 1)

    def test_full_fixture_prepares_offline_and_preserves_cohort(self) -> None:
        entries, data = cohort_fixture()
        for entry in entries:
            path = str(entry["path"])
            if not path.endswith("/traces.parquet"):
                continue
            table = pq.read_table(io.BytesIO(data[path]))
            table = table.append_column("startTimeMillis", pa.array([T0 * 1000]))
            table = table.append_column("startTime", pa.array([T0 * 1_000_000]))
            sink = pa.BufferOutputStream()
            pq.write_table(table, sink)
            body = bytes(sink.getvalue())
            data[path] = body
            entry["size"] = len(body)
            entry["lfs"] = {"size": len(body), "oid": hashlib.sha256(body).hexdigest()}
        with TemporaryDirectory() as work:
            folder = Path(work)
            raw = folder / "raw"
            receipt = acquire(raw, "all", entries, lambda pin: [data[pin.path]])
            receipt.update(revision=REVISION, registry_commit=REGISTRY_COMMIT)
            report = folder / "acquisition.json"
            report.write_text(json.dumps(receipt), encoding="utf-8")
            output = folder / "prepared"
            manifest = prepare(raw, report, output)
            self.assertEqual(manifest["case_count"], 90)
            self.assertEqual(pq.read_table(output / "labels.parquet").num_rows, 90)
            self.assertEqual(pq.read_table(output / "cases.parquet").num_rows, 90)
            self.assertEqual(pq.read_table(output / "trace_edges.parquet").num_rows, 0)
            with self.assertRaisesRegex(SourceError, "overwrite"):
                prepare(raw, report, output)

    def test_conflicting_span_key_is_blocked(self) -> None:
        with TemporaryDirectory() as work:
            folder = fixture(Path(work))
            path = folder / "traces.parquet"
            table = pq.read_table(path)
            table = table.set_column(
                table.schema.get_field_index("duration"),
                "duration",
                pa.array([3_000_000, 10, 100, 101, 200]),
            )
            pq.write_table(table, path)
            with self.assertRaisesRegex(SourceError, "Conflicting"):
                span_rows(path, CASE)


if __name__ == "__main__":
    unittest.main()
