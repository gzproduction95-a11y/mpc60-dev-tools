import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import pack_into, unpack_from

from tools.media import SECTOR, SYS_NAME, fat12_image, mz_file, read_fat12


class MediaTests(unittest.TestCase):
    def test_config_name_rejects_paths_device_names_and_sys_extensions(self):
        from tools.media import config_dos_name

        for name in ("/A.BIN", "CON.BIN", "CONFIG.SYS", "CONFIG", "A.1234", "A.B.C", "À.BIN"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                config_dos_name(name)

    def test_mz_cold_loader_header(self):
        body = bytes(range(256)) * 2
        result = mz_file(body)
        header = unpack_from("<2s13H", result)
        self.assertEqual(header[:5], (b"MZ", 32, 2, 0, 2))
        self.assertEqual(header[7:13], (0, 0, 0, 0, 0, 0x20))
        self.assertEqual(result[32:], body)

    def test_mz_does_not_exceed_reviewed_ram_window(self):
        for body in (b"", bytes(1025)):
            with self.subTest(size=len(body)), self.assertRaises(ValueError):
                mz_file(body)

    def test_cold_sys_rejects_nonzero_relocation_count(self):
        from tools.media import cold_sys_body

        sys_file = mz_file(b"body")
        self.assertEqual(cold_sys_body(sys_file), b"body")
        incompatible = bytearray(sys_file)
        pack_into("<H", incompatible, 6, 1)
        with self.assertRaisesRegex(ValueError, "cold MZ header"):
            cold_sys_body(incompatible)

    def test_720k_sys_only_and_extension_for_private_test_data(self):
        files = {SYS_NAME: bytes(range(256)) * 3}
        image = fat12_image(files)
        self.assertEqual(len(image), 1440 * SECTOR)
        self.assertEqual(read_fat12(image), files)
        files[b"NATIVE  ALL"] = bytes(3073)
        self.assertEqual(read_fat12(fat12_image(files)), files)

    def test_reader_rejects_disagreeing_fat_and_broken_chain(self):
        image = bytearray(fat12_image({SYS_NAME: bytes(1025)}))
        image[SECTOR + 3] ^= 1
        with self.assertRaises(ValueError):
            read_fat12(image)
        image[4 * SECTOR + 3] ^= 1
        with self.assertRaises(ValueError):
            read_fat12(image)


class HfeBitstreamTests(unittest.TestCase):
    def test_deinterleaving_keeps_lsb_first_bit_order_for_each_side(self):
        from tools.verify_hfe_roundtrip import side_bitstream

        hfe = bytearray(1536)
        pack_into("<HH", hfe, 512, 2, 512)
        hfe[1024] = 0b10010110
        hfe[1280] = 0b01100001
        self.assertEqual(tuple(side_bitstream(hfe, 1, 0, 0)[:8]), (0, 1, 1, 0, 1, 0, 0, 1))
        self.assertEqual(tuple(side_bitstream(hfe, 1, 0, 1)[:8]), (1, 0, 0, 0, 0, 1, 1, 0))

    def test_syncs_skip_overlapping_and_truncated_marks(self):
        from tools.verify_hfe_roundtrip import find_syncs

        word = bytes(map(int, "0100010010001001"))
        data = bytes(3) + word * 4 + bytes(5) + word * 3 + word[:-1]
        self.assertEqual(find_syncs(data), [3, 72])
        self.assertEqual(find_syncs(list(data)), [3, 72])


class InspectMediaTests(unittest.TestCase):
    def test_reports_sys_body_and_disk_entries(self):
        from tools.inspect_media import inspect

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            sys_file = root / "HELLO.SYS"
            sys_file.write_bytes(mz_file(b"body"))
            report = inspect(sys_file)
            self.assertEqual((report["format"], report["body_bytes"]), ("sys", 4))

            disk = root / "HELLO.IMG"
            disk.write_bytes(fat12_image({SYS_NAME: sys_file.read_bytes(), b"TOOLDATABIN": b"data"}))
            report = inspect(disk)
            self.assertEqual(report["format"], "img")
            self.assertEqual(report["img_sha256"], report["sha256"])
            self.assertEqual([file["name"] for file in report["files"]], ["HELLO.SYS", "TOOLDATA.BIN"])
            self.assertEqual(report["files"][0]["sha256"], inspect(sys_file)["sha256"])

    def test_rejects_corrupt_headers_without_creating_output(self):
        from tools.inspect_media import inspect

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for filename, payload in (("BAD.SYS", b"MZ"), ("BAD.IMG", b"wrong BPB"),
                                      ("BAD.HFE", b"HXCPICFE"), ("BAD.zip", b"unknown")):
                with self.subTest(file=filename), self.assertRaises(ValueError):
                    path = root / filename
                    path.write_bytes(payload)
                    inspect(path)
            self.assertEqual(len(list(root.iterdir())), 4)


class SmokeMediaTests(unittest.TestCase):

    def test_foreground_stack_report_requires_two_observation_marks(self):
        from tools.smoke import foreground_stack_observation

        debug = "HELLO PAGE sp=26BAHELLO NATIVE_CONTINUATION end=FFFE"
        note = "HELLO FOREGROUND_STACK_OBSERVED ss=144D minsp=2670 lowest=16B40"
        report = foreground_stack_observation(note, debug)
        self.assertEqual(report["entry_sp"], 0x26BA)
        self.assertEqual(report["minimum_observed_sp"], 0x2670)
        self.assertEqual(report["maximum_observed_sp_drop"], 0x4A)
        self.assertIsNone(foreground_stack_observation("", debug))
        self.assertIsNone(foreground_stack_observation(note, ""))
    def test_rejects_a_nonmatching_hfe_before_starting_mame(self):
        from tools import smoke

        with TemporaryDirectory() as temporary:
            build = Path(temporary)
            sys_file = mz_file(b"body")
            image = fat12_image({SYS_NAME: sys_file})
            other_image = fat12_image({SYS_NAME: mz_file(b"other body")})
            (build / "HELLO.SYS").write_bytes(sys_file)
            (build / "HELLO.IMG").write_bytes(image)
            (build / "HELLO.HFE").write_bytes(b"HFE fixture")
            out = build / "run"
            args = Namespace(rom=build / "stock.bin", mame="mame",
                             build=build, out=out, audition=False, support_roms=build, stem="HELLO",
                             data_file=None, native_all=None)
            with (
                patch.object(smoke, "stock_rom", return_value=b"test ROM"),
                patch.object(smoke, "resolve_mame", return_value="mame"),
                patch.object(smoke, "decode_hfe", return_value=other_image, create=True),
                patch.object(smoke, "write_roms") as write_roms,
                patch.object(smoke.subprocess, "run") as run,
                self.assertRaisesRegex(ValueError, "HFE does not match"),
            ):
                smoke.verify(args)
            self.assertFalse(out.exists())
            write_roms.assert_not_called()
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
