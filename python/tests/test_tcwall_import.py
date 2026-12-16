"""Offline synthetic tests for TCWall cache acquisition and schema checks."""

from __future__ import annotations

import csv
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data_platform_access.cache import Cache, CacheConfig, EntryKind
from data_platform_access.errors import NotInCache, ResolutionError, VerificationFailed

from data_platform_lab.ingestion import tcwall_import as tcwall


def fixture() -> bytes:
    """Generate synthetic rows with the documented structure, not the actual observations."""
    with io.StringIO(newline="") as stream:
        writer = csv.writer(stream)
        writer.writerows(tcwall.HEADERS)
        for index in range(tcwall.ROW_COUNT):
            stamp = tcwall.FIRST + tcwall.INTERVAL * index
            writer.writerow([stamp.isoformat(sep=" "), "1", "2", "20", "10"])
        return stream.getvalue().encode("utf-8")


class TCWallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.cache = Cache(CacheConfig(self.root / "raw", self.root / "curated"))
        self.payload = fixture()
        self.digest = hashlib.sha256(self.payload).hexdigest()
        pin = patch.multiple(tcwall, SHA256=self.digest, SIZE_BYTES=len(self.payload))
        pin.start()
        self.addCleanup(pin.stop)

    def test_import_and_offline_replay(self) -> None:
        source = self.root / "source.csv"
        source.write_bytes(self.payload)
        first = tcwall.prepare(self.cache, source=source)
        self.assertEqual(first["transport"], "local-file")
        cached = self.cache.path(EntryKind.RAW, self.digest)
        self.assertEqual(cached.read_bytes(), self.payload)
        source.unlink()
        with patch.object(tcwall, "acquire") as acquire:
            self.assertEqual(tcwall.prepare(self.cache)["transport"], "cache")
            self.assertEqual(tcwall.prepare(self.cache, fetch=True)["transport"], "cache")
            acquire.assert_not_called()

    def test_offline_miss_does_not_fetch(self) -> None:
        with patch.object(tcwall, "acquire") as acquire, self.assertRaises(NotInCache):
            tcwall.prepare(self.cache)
        acquire.assert_not_called()

    def test_explicit_acquisition(self) -> None:
        with patch.object(tcwall, "acquire", return_value=self.payload) as acquire:
            receipt = tcwall.prepare(self.cache, fetch=True)
            self.assertEqual(receipt["transport"], "upstream")
            acquire.assert_called_once_with()

    def test_digest_mismatch_is_not_cached(self) -> None:
        # A same-size, schema-valid but different observation must fail the pin.
        changed = self.payload.replace(b",1,2,20,10", b",3,2,20,10", 1)
        self.assertNotEqual(changed, self.payload)
        with (
            patch.object(tcwall, "acquire", return_value=changed),
            self.assertRaises(VerificationFailed),
        ):
            tcwall.prepare(self.cache, fetch=True)
        self.assertFalse(self.cache.path(EntryKind.RAW, self.digest).exists())

    def test_invalid_schema_is_not_cached(self) -> None:
        changed = self.payload.replace(b"Q_in", b"FAIL", 1)
        with (
            patch.object(tcwall, "acquire", return_value=changed),
            self.assertRaises(ResolutionError),
        ):
            tcwall.prepare(self.cache, fetch=True)
        self.assertFalse(self.cache.path(EntryKind.RAW, self.digest).exists())

    def test_corrupt_cached_entry_fails_closed(self) -> None:
        path = self.cache.path(EntryKind.RAW, self.digest)
        path.parent.mkdir(parents=True)
        path.write_bytes(b"corrupt")
        with patch.object(tcwall, "acquire") as acquire, self.assertRaises(VerificationFailed):
            tcwall.prepare(self.cache, fetch=True)
        acquire.assert_not_called()
        self.assertEqual(path.read_bytes(), b"corrupt")

    def test_invalid_timestamps_and_non_finite_values(self) -> None:
        changed = self.payload.replace(b"2012-04-20 16:45:00", b"2012-04-20 16:46:00", 1)
        with self.assertRaisesRegex(ValueError, "timestamp"):
            tcwall.validate_csv(changed)
        changed = self.payload.replace(b",1,2,20,10", b",1,2,nan,1", 1)
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            tcwall.validate_csv(changed)

    def test_reject_ambiguous_acquisition(self) -> None:
        with self.assertRaisesRegex(ValueError, "one acquisition source"):
            tcwall.prepare(self.cache, source=self.root / "data.csv", fetch=True)
