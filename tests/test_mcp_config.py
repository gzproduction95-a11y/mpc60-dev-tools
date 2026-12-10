from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

try:
    import tomllib
except ModuleNotFoundError:
    tomllib = None


class CodexConfigTests(TestCase):
    def test_preserves_venv_launcher_and_quotes_local_paths(self):
        from tools.mcp_config import codex_config

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            rom = root / 'quoted "B5" ROM.bin'
            media = root / "Local disc.HFE"
            rom.touch()
            media.touch()
            venv = root / "MCP environment" / "bin" / "python"
            venv.parent.mkdir(parents=True)
            venv.symlink_to(sys.executable)
            mame = root / "Custom MAME"
            with patch("tools.mcp_config.shutil.which", side_effect=lambda name: name):
                text = codex_config(rom, root, media, root / "future runs", venv, mame)
            self.assertEqual(venv.resolve(), Path(sys.executable).resolve())
            self.assertIn(f'command = "{venv}"', text)
            self.assertIn(r'quoted \"B5\" ROM.bin', text)
            self.assertFalse((root / "future runs").exists())
            if tomllib is not None:
                config = tomllib.loads(text)["mcp_servers"]["mpc60_tools"]
                self.assertEqual(config["command"], str(venv))
                self.assertEqual(config["args"][config["args"].index("--rom") + 1], str(rom.resolve()))
                self.assertEqual(config["args"][config["args"].index("--mame") + 1], str(mame))

    def test_optional_base_driver_reaches_the_generated_stdio_command(self):
        from tools.mcp_config import codex_config

        with TemporaryDirectory() as temporary, patch(
            "tools.mcp_config.shutil.which", side_effect=lambda name: name
        ):
            root = Path(temporary)
            rom, media = root / "stock.bin", root / "boot.HFE"
            rom.touch()
            media.touch()
            text = codex_config(rom, root, media, root / "runs", "python", "mame",
                                driver="mpc60")
            self.assertIn('"--driver",', text)
            self.assertIn('"mpc60",', text)
            with self.assertRaisesRegex(ValueError, "driver"):
                codex_config(rom, root, media, root / "runs", "python", "mame",
                             driver="unvalidated-machine")

    def test_reports_invalid_media_and_missing_tool(self):
        from tools.mcp_config import codex_config

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            rom = root / "stock.bin"
            rom.touch()
            with self.assertRaisesRegex(ValueError, "existing IMG or HFE"):
                codex_config(rom, root, root / "missing.HFE", root, "python", "mame")
            media = root / "test.HFE"
            media.touch()
            with patch("tools.mcp_config.shutil.which", return_value=None):
                with self.assertRaisesRegex(ValueError, "executable"):
                    codex_config(rom, root, media, root, "python", "mame")
