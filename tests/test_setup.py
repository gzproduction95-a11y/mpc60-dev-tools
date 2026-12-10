from argparse import Namespace
from hashlib import sha1, sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from tools.setup import bootstrap


class BootstrapTests(TestCase):
    @patch("tools.setup.subprocess.run")
    @patch("tools.setup.shutil.which")
    def test_check_lists_missing_converter_without_installing(self, which, run):
        which.side_effect = {"nasm": "/opt/bin/nasm", "mame": "/opt/bin/mame",
                             "hxcfe": None}.get
        args = Namespace(nasm="nasm", mame="mame", hxcfe="hxcfe",
                         venv=Path("test-venv"), install=False, wheelhouse=None)
        report = bootstrap(args)
        self.assertEqual(report["missing"], ["hxcfe", "MCP environment"])
        run.assert_not_called()

    @patch("tools.setup.verify_mcp")
    @patch("tools.setup.subprocess.run")
    @patch("tools.setup.shutil.which")
    def test_explicit_install_targets_local_venv_and_offline_wheelhouse(
        self, which, run, verify
    ):
        which.side_effect = lambda name: "/opt/bin/" + Path(name).name
        verify.side_effect = [False, True]
        args = Namespace(nasm="nasm", mame="mame", hxcfe="hxcfe",
                         venv=Path("test-venv"), install=True,
                         wheelhouse=Path("wheels"))
        with patch("tools.setup.sys.version_info", (3, 12)):
            report = bootstrap(args)
        venv_command, install_command = [call.args[0] for call in run.call_args_list]
        self.assertTrue(all(call.kwargs.get("stdout") is sys.stderr for call in run.call_args_list))
        self.assertEqual(venv_command[1:3], ["-m", "venv"])
        self.assertEqual(venv_command[-1], str(args.venv.resolve()))
        self.assertEqual(install_command[1:4], ["-m", "pip", "install"])
        self.assertIn("--no-index", install_command)
        self.assertIn(str(args.wheelhouse.resolve()), install_command)
        self.assertEqual(report["missing"], [])

    def test_rom_preflight_reports_missing_wrong_size_and_wrong_identity(self):
        from tools.setup import check_rom_inputs

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            pcm = root / "voice.bin"
            pcm.write_bytes(b"good")
            for filename, data in (("wrong.bin", b"fail"), ("short.bin", b"x")):
                (root / filename).write_bytes(data)
            fake = {
                filename: (4, sha1(b"good").hexdigest())
                for filename in ("voice.bin", "wrong.bin", "short.bin", "missing.bin")
            }
            with patch("tools.emulator.SUPPORT_ROM_IDENTITIES", fake):
                report = check_rom_inputs(None, root)
            self.assertEqual(
                [item["status"] for item in report],
                ["valid", "wrong_sha1", "wrong_size", "missing"],
            )

    def test_hxc_disallows_an_unverified_archive(self):
        from tools.hxc_setup import install_hxc

        with TemporaryDirectory() as temporary:
            host = Path(temporary)
            archive = host / "archive.zip"
            archive.write_bytes(b"not the pinned release")
            with patch("tools.hxc_setup.sys.platform", "darwin"):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    install_hxc(host / "hxc", archive)
            self.assertFalse((host / "hxc").exists())

    def test_hxc_preserves_upstream_license_files_beside_cli(self):
        from tools import hxc_setup

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "release.zip"
            upstream = Path(hxc_setup.DMG_MEMBER).parents[1]
            notices = {"COPYING": b"upstream terms", "COPYING_FULL": b"combined notices"}
            with ZipFile(archive, "w") as package:
                package.writestr(hxc_setup.DMG_MEMBER, b"test image")
                for name, data in notices.items():
                    package.writestr((upstream / name).as_posix(), data)
            archive_data = archive.read_bytes()
            destination = root / "hxc"

            def fake_mount(arguments, **_):
                if arguments[1] == "attach":
                    mounted = Path(arguments[-1]) / "hxcfe_cmdline"
                    for name in hxc_setup.CLI_FILES:
                        path = mounted / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(b"test executable")

            with (
                patch.object(hxc_setup.sys, "platform", "darwin"),
                patch.object(hxc_setup, "ARCHIVE_SHA256", sha256(archive_data).hexdigest()),
                patch.object(hxc_setup, "ARCHIVE_SIZE", len(archive_data)),
                patch.object(hxc_setup.subprocess, "run", side_effect=fake_mount),
                patch.object(hxc_setup, "hxc_installed", return_value="test converter"),
            ):
                hxc_setup.install_hxc(destination, archive)
            for name, data in notices.items():
                self.assertEqual((destination / name).read_bytes(), data)
