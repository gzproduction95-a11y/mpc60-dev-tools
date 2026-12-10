from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import debug_mame


class DebugMameTests(TestCase):
    def test_headless_probe_runs_with_isolated_paths(self):
        with TemporaryDirectory() as temporary:
            out = Path(temporary)
            disk = out / "working disk.HFE"
            script = out / "reset.mame"
            command = debug_mame.debug_command("/fake/mame", out, disk, "mpc60scsi", script, headless=True)
            self.assertIn("-noreadconfig", command)
            self.assertIn("-nowriteconfig", command)
            self.assertEqual(command[command.index("-rompath") + 1], str(out / "roms"))
            self.assertEqual(command[command.index("-flop") + 1], str(disk))
            self.assertEqual(command[command.index("-debugger") + 1], "none")
            self.assertTrue(command[command.index("-autoboot_script") + 1].endswith("tools/debug_headless.lua"))
            self.assertNotIn("-debugscript", command)
            interactive = debug_mame.debug_command("/fake/mame", out, disk, "mpc60scsi", script)
            self.assertEqual(interactive[interactive.index("-debugscript") + 1], str(script))

    def test_rejects_wrong_rom_before_creating_a_run(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = debug_mame.parse_args([
                "--rom", str(root / "stock.bin"), "--support-roms", str(root / "support"),
                "--media", str(root / "hello.hfe"), "--out", str(root / "debug"),
            ])
            with patch("tools.setup.check_rom_inputs", return_value=[
                {"name": "combined Vimana 3.15B5", "status": "wrong_sha256"}
            ]):
                with self.assertRaisesRegex(ValueError, "wrong_sha256"):
                    debug_mame.run(args)
            self.assertFalse(args.out.exists())
