from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import onboard


class OnboardingTests(TestCase):
    def args(self, parent):
        return onboard.parse_args([
            "--rom", str(parent / "stock.bin"),
            "--support-roms", str(parent / "support"),
            "--out", str(parent / "run"),
        ])

    def test_invalid_rom_stops_before_installing_or_creating_output(self):
        with TemporaryDirectory() as temporary:
            parent = Path(temporary)
            args = self.args(parent)
            with (
                patch("tools.setup.check_rom_inputs", return_value=[
                    {"name": "combined Vimana 3.15B5", "status": "missing"}
                ]),
                patch("tools.onboard.bootstrap") as install,
            ):
                with self.assertRaisesRegex(ValueError, "combined Vimana 3.15B5: missing"):
                    onboard.run(args)
            install.assert_not_called()
            self.assertFalse(args.out.exists())

    def test_existing_output_stops_before_installing(self):
        with TemporaryDirectory() as temporary:
            args = self.args(Path(temporary))
            args.out.mkdir()
            marker = args.out / "previous"
            marker.write_text("keep")
            with patch("tools.onboard.bootstrap") as install:
                with self.assertRaises(FileExistsError):
                    onboard.run(args)
            install.assert_not_called()
            self.assertEqual(marker.read_text(), "keep")

    def test_version_policy_rejects_mame_drift(self):
        paths = {name: name for name in ("mame", "nasm", "hxcfe")}
        responses = {
            "mame": "0.290 (unknown)",
            "nasm": "NASM version 3.02 compiled on date",
            "hxcfe": "libhxcfe version : 2.16.13.1",
        }
        with patch("tools.onboard.probe", side_effect=lambda *command: responses[command[0]]):
            with self.assertRaisesRegex(ValueError, r"mame.*0\.289.*0\.290"):
                onboard.check_tool_versions(paths)
