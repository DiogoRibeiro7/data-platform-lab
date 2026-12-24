"""Offline source-contract tests using small, labelled Parquet fixtures."""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from data_platform_lab.ingestion.rcaeval_probe import (
    FAULTS,
    INDEX,
    Pin,
    SourceError,
    acquire,
    select_tree,
    verified_file,
)


def parquet(columns: dict[str, list[object]]) -> bytes:
    """Serialize a small in-memory Parquet file."""
    sink = pa.BufferOutputStream()
    pq.write_table(pa.table(columns), sink)
    return bytes(sink.getvalue())


def fixture() -> tuple[list[dict[str, object]], dict[str, bytes]]:
    """Construct the full design, with one explicitly unobserved log modality."""
    rows: list[dict[str, object]] = []
    data: dict[str, bytes] = {}
    for service in ("a", "b", "c", "d", "e"):
        for fault in FAULTS:
            for repetition in (1, 2, 3):
                path = f"re2ob_{service}_{fault}_{repetition}"
                logs = path != "re2ob_a_cpu_2"
                rows.append(
                    {
                        "case": path,
                        "dataset": "RE2-OB",
                        "root_cause_service": service,
                        "fault": fault,
                        "repetition": repetition,
                        "inject_time": 1700000000,
                        "n_timesteps": 2,
                        "n_logs": int(logs),
                        "n_traces": 1,
                        "has_logs": logs,
                        "has_traces": True,
                    }
                )
                data[f"{path}/metrics.parquet"] = parquet(
                    {"time": [1699999999, 1700000000], f"{service}_cpu": [0.0, 1.0]}
                )
                if logs:
                    data[f"{path}/logs.parquet"] = parquet(
                        {
                            "timestamp": [1700000000],
                            "container_name": [service],
                            "message": ["synthetic fixture"],
                        }
                    )
                data[f"{path}/traces.parquet"] = parquet(
                    {
                        "time": [1700000000],
                        "traceID": ["001"],
                        "spanID": ["002"],
                        "serviceName": [service],
                        "parentSpanID": [""],
                        "duration": [20],
                        "statusCode": [0],
                    }
                )
                data[f"{path}/inject_time.txt"] = b"1700000000\n"
    data[INDEX] = parquet({key: [row[key] for row in rows] for key in rows[0]})
    entries: list[dict[str, object]] = []
    for path, body in data.items():
        entry: dict[str, object] = {"type": "file", "path": path, "size": len(body)}
        if path.endswith(".txt"):
            entry["oid"] = hashlib.sha1(
                f"blob {len(body)}\0".encode() + body, usedforsecurity=False
            ).hexdigest()
        else:
            entry["lfs"] = {"size": len(body), "oid": hashlib.sha256(body).hexdigest()}
        entries.append(entry)
    return entries, data


class SourceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.entries, cls.data = fixture()

    def test_plan_and_probe_reuse_index(self) -> None:
        with TemporaryDirectory() as work:
            calls: list[str] = []

            def fetch(pin: Pin) -> list[bytes]:
                calls.append(pin.path)
                return [self.data[pin.path]]

            plan = acquire(Path(work), "plan", self.entries, fetch)
            self.assertEqual(calls, [INDEX])
            self.assertEqual(plan["indexed_cases"], 90)
            self.assertEqual(plan["cases_with_logs"], 89)
            probe = acquire(Path(work), "probe", self.entries, fetch)
            self.assertEqual(probe["downloaded_or_reused_cases"], 1)
            self.assertEqual(len(calls), 5)
            self.assertNotIn("synthetic fixture", str(probe))
            acquire(Path(work), "probe", self.entries, fetch)
            self.assertEqual(len(calls), 5)

    def test_missing_indexed_file_is_not_silently_excluded(self) -> None:
        entries = [
            entry for entry in self.entries if entry["path"] != "re2ob_a_cpu_1/metrics.parquet"
        ]
        with TemporaryDirectory() as work, self.assertRaisesRegex(SourceError, "inventory"):
            acquire(Path(work), "plan", entries, lambda pin: [self.data[pin.path]])

    def test_excludes_unrelated_suites_and_label_files(self) -> None:
        extra = [
            {"type": "file", "path": "re1ob_a_cpu_1/metrics.parquet"},
            {"type": "file", "path": "re2ob_a_cpu_1/root_cause.txt"},
        ]
        selected = select_tree([*self.entries, *extra])
        self.assertEqual(len(selected), len(self.entries))
        self.assertNotIn("re2ob_a_cpu_1/root_cause.txt", selected)

    def test_full_cohort_acquisition_and_missing_modality(self) -> None:
        with TemporaryDirectory() as work:
            result = acquire(Path(work), "all", self.entries, lambda pin: [self.data[pin.path]])
            self.assertEqual(result["downloaded_or_reused_cases"], 90)
            self.assertFalse((Path(work) / "re2ob_a_cpu_2/logs.parquet").exists())

    def test_corrupt_download_and_cache_fail_closed(self) -> None:
        pin = select_tree(self.entries)[INDEX]
        with TemporaryDirectory() as work:
            root = Path(work)
            with self.assertRaisesRegex(SourceError, "digest"):
                verified_file(pin, root, lambda _: [b"x" * pin.size])
            self.assertFalse((root / INDEX).exists())
            path, _ = verified_file(pin, root, lambda _: [self.data[INDEX]])
            path.write_bytes(b"bad")
            with self.assertRaisesRegex(SourceError, "digest"):
                verified_file(pin, root, lambda _: [self.data[INDEX]])

    def test_invalid_provider_digest_rejected(self) -> None:
        with self.assertRaisesRegex(SourceError, "digest"):
            select_tree([{"type": "file", "path": INDEX, "size": 1, "oid": "bad"}])


if __name__ == "__main__":
    unittest.main()
