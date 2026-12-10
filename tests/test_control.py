from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools.control import Owner, startup_lease


class OwnerTests(TestCase):
    def test_wrong_media_identity_stops_before_creating_a_run(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            media = root / "app.hfe"
            media.write_bytes(b"replacement")
            runs = root / "runs"
            owner = Owner(SimpleNamespace(rom=root / "rom.bin", mame="mame",
                                          media=media, runs=runs))
            with (
                patch("tools.control.stock_rom", return_value=b"fixture"),
                patch("tools.control.resolve_mame"),
                patch("tools.control.subprocess.Popen") as launch,
                self.assertRaisesRegex(ValueError, "media SHA-256 differs"),
            ):
                owner.start(expected_media_sha256="0" * 64)
            launch.assert_not_called()
            self.assertFalse(runs.exists())

    def test_existing_shared_lease_is_preserved(self):
        with TemporaryDirectory() as temporary:
            lease = Path(temporary) / "lease.json"
            with startup_lease(lease):
                prior = lease.read_bytes()
                with self.assertRaises(FileExistsError):
                    with startup_lease(lease):
                        self.fail("existing lease was acquired")
                self.assertEqual(lease.read_bytes(), prior)
            self.assertFalse(lease.exists())

    def test_read_log_uses_only_owned_files_and_returns_bounded_tail(self):
        with TemporaryDirectory() as temporary:
            owner = Owner(SimpleNamespace())
            self.assertTrue(owner.read_log("error", 2)["pending"])
            owner.directory = Path(temporary)
            self.assertTrue(owner.read_log("error", 2)["pending"])
            (owner.directory / "error.log").write_text("x" * 10000 + "\nprevious\nlast\n")
            report = owner.read_log("error", 2)
            self.assertFalse(report["pending"])
            self.assertEqual(report["lines"], ["previous", "last"])
            with self.assertRaises(ValueError):
                owner.read_log("../rom", 2)
            with self.assertRaises(ValueError):
                owner.read_log("error", 101)

    def test_missing_acknowledgement_reaps_child(self):
        with TemporaryDirectory() as temporary:
            owner = Owner(SimpleNamespace())
            owner.directory = Path(temporary)
            owner.sequence = 1
            process = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(30)"])
            owner.process = process
            self.addCleanup(owner.close)
            with self.assertRaises(TimeoutError):
                owner.request("observe", timeout=0.05)
            self.assertIsNotNone(process.poll())
            self.assertFalse(owner.status()["running"])
