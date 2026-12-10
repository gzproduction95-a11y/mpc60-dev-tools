from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


class RomPreparationTests(TestCase):
    def test_combines_input_lanes_and_refuses_swapped_dumps_or_overwrite(self):
        from tools.romprep import combine

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            parts = {}
            for chip, value in (("ic2", 1), ("ic3", 2), ("ic4", 3), ("ic5", 4)):
                parts[chip] = root / f"{chip}.bin"
                parts[chip].write_bytes(bytes([value]) * 65536)
            expected = bytes((1, 2)) * 65536 + bytes((3, 4)) * 65536
            digest = sha256(expected).hexdigest()
            output = root / "stock.bin"
            with patch("tools.build.B5_SHA256", digest):
                self.assertEqual(combine(parts, output), {"bytes": 262144, "sha256": digest})
                self.assertEqual(output.read_bytes(), expected)
                with self.assertRaises(FileExistsError):
                    combine(parts, output)
                swapped = {**parts, "ic2": parts["ic3"], "ic3": parts["ic2"]}
                with self.assertRaisesRegex(ValueError, "original combined"):
                    combine(swapped, root / "wrong.bin")
                self.assertFalse((root / "wrong.bin").exists())

    def test_short_chip_is_reported_and_no_output_is_published(self):
        from tools.romprep import combine

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            parts = {label: root / label for label in ("ic2", "ic3", "ic4", "ic5")}
            for part in parts.values():
                part.write_bytes(bytes(65536))
            parts["ic4"].write_bytes(b"short")
            output = root / "stock.bin"
            with self.assertRaisesRegex(ValueError, "IC4.*65536"):
                combine(parts, output)
            self.assertFalse(output.exists())
