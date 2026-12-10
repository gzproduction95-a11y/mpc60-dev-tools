import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools import build
from tools.build import assemble_sys, DEFAULT_PAGE, sha256


@skipUnless(shutil.which("nasm"), "requires NASM")
class PageInputTests(TestCase):
    def test_default_and_custom_page_use_same_bootstrap(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            default = assemble_sys(DEFAULT_PAGE, shutil.which("nasm"), work)
            self.assertEqual(sha256(default),
                             "11e6e16ad88b86c1744467e9018da2dfa8e11e944e4cb311dc9efb00c15da0bb")
            custom = work / "custom.asm"
            custom.write_text(DEFAULT_PAGE.read_text().replace("HELLO MPC60", "OTHER MPC60"))
            result = assemble_sys(custom, shutil.which("nasm"), work)
            self.assertEqual(result, default.replace(b"HELLO MPC60", b"OTHER MPC60"))

    def test_assembler_ignores_ambient_nasm_options(self):
        with TemporaryDirectory() as temporary:
            work = Path(temporary)
            source = work / "page.asm"
            source.write_text(
                "bits 16\norg 0\n%ifdef MPC60_AMBIENT_FLAG\ndb 0x91\n%else\ndb 0x90\n%endif\n"
            )
            nasm = shutil.which("nasm")
            clean = assemble_sys(source, nasm, work)
            with patch.dict(os.environ, {"NASMENV": "-DMPC60_AMBIENT_FLAG=1"}):
                self.assertEqual(assemble_sys(source, nasm, work), clean)

    def test_report_budget_matches_the_actual_sys_body(self):
        from tools.measure import measure

        nasm = shutil.which("nasm")
        report = measure(DEFAULT_PAGE, nasm)
        with TemporaryDirectory() as tmp:
            sys_file = assemble_sys(DEFAULT_PAGE, nasm, Path(tmp))
        self.assertTrue(report["fits_cold_sys"])
        self.assertEqual(report["body_bytes"], len(sys_file) - 32)
        self.assertEqual(report["bytes_remaining"], 1024 - report["body_bytes"])
        self.assertEqual(report["page_bytes"] + report["bootstrap_bytes"], report["body_bytes"])

    def test_report_budget_for_oversized_assembled_page(self):
        from tools.measure import measure

        with TemporaryDirectory() as tmp:
            page = Path(tmp) / "oversize.asm"
            page.write_text("bits 16\norg 0\ntimes 1025 db 0\n")
            report = measure(page, shutil.which("nasm"))
        self.assertFalse(report["fits_cold_sys"])
        self.assertEqual(report["page_bytes"], 1025)
        self.assertLess(report["bytes_remaining"], 0)

    def test_refuses_an_assembled_page_without_any_instructions(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            page = work / "empty.asm"
            page.write_text("bits 16\norg 0\n")
            with self.assertRaisesRegex(ValueError, "empty page"):
                assemble_sys(page, shutil.which("nasm"), work)

    def test_graphics_reservation_preserves_one_kib_launch_bound(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            nasm = shutil.which("nasm")
            regular = assemble_sys(DEFAULT_PAGE, nasm, work)
            graphics = assemble_sys(DEFAULT_PAGE, nasm, work, reserve_bytes=3072)
            self.assertEqual(len(regular), len(graphics))
            self.assertNotEqual(regular, graphics)
            self.assertIn(bytes.fromhex("c706ac59fef3"), graphics)
            self.assertIn(bytes.fromhex("ea0000407f"), graphics)
            with self.assertRaises(ValueError):
                assemble_sys(DEFAULT_PAGE, nasm, work, reserve_bytes=3073)

    def test_graphics_template_rejects_the_default_reservation(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            nasm = shutil.which("nasm")
            page = DEFAULT_PAGE.parents[1] / "graphics/page.asm"
            with self.assertRaises(subprocess.CalledProcessError):
                assemble_sys(page, nasm, work)
            self.assertLessEqual(len(assemble_sys(page, nasm, work, reserve_bytes=3072)), 1056)

    def test_audition_page_reuses_public_api_without_changing_accepted_sys(self):
        with TemporaryDirectory() as tmp:
            page = DEFAULT_PAGE.parents[1] / "audition/page.asm"
            data = assemble_sys(page, shutil.which("nasm"), Path(tmp))
            self.assertEqual(sha256(data),
                             "eb4282a7e238bd2c574537b10889f2e27e1982bb6b5da3c68e1416fae0ee23ae")
            self.assertIn('%include "b5_audition.inc"', page.read_text())

    def test_optional_voice_state_example_fits_the_standard_cold_launch(self):
        with TemporaryDirectory() as temporary:
            source = DEFAULT_PAGE.parents[1] / "audition/voice-state.asm"
            result = assemble_sys(source, shutil.which("nasm"), Path(temporary))
            self.assertLessEqual(len(result), 1056)
            self.assertIn(b"PREVIEW REQUESTED", result)
            self.assertIn(b"VOICE QUERY FAILED", result)

    def test_program_note_example_fits_the_standard_cold_launch(self):
        with TemporaryDirectory() as tmp:
            page = DEFAULT_PAGE.parents[1] / "state/notes.asm"
            result = assemble_sys(page, shutil.which("nasm"), Path(tmp))
            self.assertLessEqual(len(result), 1056)
            self.assertIn(b"PROGRAM NOTE BOUNDS OK", result)
            self.assertIn(b"PROGRAM PAD BOUNDS OK", result)

    def test_named_config_uses_the_same_dos_entry_at_build_and_runtime(self):
        from tools.media import config_dos_name

        with TemporaryDirectory() as tmp:
            page = DEFAULT_PAGE.parents[1] / "file/page.asm"
            work = Path(tmp)
            custom = config_dos_name("SETUP_2.CF")
            self.assertEqual(custom, b"SETUP_2 CF ")
            sys_file = assemble_sys(page, shutil.which("nasm"), work, data_name=custom)
            self.assertIn(b"SETUP_2         CF \0", sys_file)
            self.assertNotIn(b"TOOLDATA        BIN\0", sys_file)
            default = assemble_sys(page, shutil.which("nasm"), work)
            self.assertIn(b"TOOLDATA        BIN\0", default)

    def test_resident_example_uses_the_distinct_handoff(self):
        with TemporaryDirectory() as tmp:
            page = DEFAULT_PAGE.parents[1] / "resident/page.asm"
            sys = assemble_sys(page, shutil.which("nasm"), Path(tmp))
            self.assertIn(b"M60RESIDENT V1", sys)
            self.assertNotIn(bytes.fromhex("c706ac59feff"), sys)

    def test_cold_data_file_uses_bounded_dos_payload(self):
        from tools.media import DATA_NAME, read_data_file
        self.assertEqual(DATA_NAME, b"TOOLDATABIN")
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "config"
            for size in (0, 257):
                path.write_bytes(bytes(size))
                with self.assertRaises(ValueError):
                    read_data_file(path)
            payload = bytes(range(256))
            path.write_bytes(payload)
            self.assertEqual(read_data_file(path), payload)


class BuildOutputTests(TestCase):

    def test_named_build_keeps_the_sys_stem_inside_and_outside_the_disk(self):
        from tools.media import read_fat12

        with TemporaryDirectory() as temporary:
            out = Path(temporary) / "output"
            arguments = ["build", "--rom", "stock.bin", "--out", str(out), "--stem", "MYAPP_2"]

            def converter(_img, hfe, _converter):
                hfe.write_bytes(b"HFE fixture")

            with (
                patch("sys.argv", arguments),
                patch.object(build, "stock_rom"),
                patch.object(build.shutil, "which", return_value="/tmp/fake-nasm"),
                patch.object(build, "assemble_sys", return_value=b"SYS fixture"),
                patch.object(build, "make_hfe", side_effect=converter),
            ):
                build.main()
            self.assertEqual({path.name for path in out.iterdir()}, {
                "MYAPP_2.SYS", "MYAPP_2.IMG", "MYAPP_2.HFE", "SHA256SUMS.txt",
            })
            self.assertEqual(read_fat12((out / "MYAPP_2.IMG").read_bytes()),
                             {b"MYAPP_2 SYS": (out / "MYAPP_2.SYS").read_bytes()})

    @skipUnless(shutil.which("nasm"), "requires NASM")
    def test_debug_listing_is_bound_to_the_relocated_page_and_sys(self):
        with TemporaryDirectory() as temporary:
            project = Path(temporary)
            page = project / "external page.asm"
            page_data = bytes.fromhex("b834129090")
            page.write_text("bits 16\ncpu 186\norg 0\nmov ax, 1234h\nnop\nnop\n")
            for lease, address in ((1536, 0x7FA00), (3072, 0x7F400)):
                out = project / str(lease)
                args = ["build", "--rom", "stock.bin", "--out", str(out),
                        "--page", str(page), "--stem", "MYAPP_2",
                        "--debug-listing", "--reserve-bytes", str(lease)]

                def converter(_img, hfe, _converter):
                    hfe.write_bytes(b"HFE fixture")

                with (
                    self.subTest(lease=lease),
                    patch("sys.argv", args),
                    patch.object(build, "stock_rom"),
                    patch.object(build, "make_hfe", side_effect=converter),
                ):
                    build.main()
                    sys_file = (out / "MYAPP_2.SYS").read_bytes()
                    debug = out / "debug"
                    layout = json.loads((debug / "layout.json").read_text())
                    self.assertEqual(layout["sys_sha256"], sha256(sys_file))
                    self.assertEqual(layout["page_ram_address"], address)
                    self.assertEqual(layout["cold_body_ram_address"], 0x5000)
                    self.assertEqual(layout["page_bytes"], len(page_data))
                    self.assertEqual(sys_file[layout["page_sys_offset"]:], page_data)
                    self.assertEqual(layout["lease_bytes"], lease)
                    self.assertIn("B83412", (debug / "page.lst").read_text())
                    self.assertIn("restore_tail:", (debug / "boot.lst").read_text())
                    self.assertNotIn("debug", (out / "SHA256SUMS.txt").read_text())

    def test_stem_rejects_invalid_or_reserved_dos_names(self):
        from tools.media import sys_dos_name

        for name in ("", "lowercase", "ABCDEFGHI", "../FILE", "A.B", "TÉST", "CON", "LPT1"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                sys_dos_name(name)
    def test_failed_checksum_write_does_not_leave_partial_media(self):
        with TemporaryDirectory() as temporary:
            out = Path(temporary) / "output"
            arguments = ["build", "--rom", "stock.bin", "--out", str(out)]

            def fake_converter(_img, hfe, _converter):
                hfe.write_bytes(b"HFE fixture")

            with (
                patch("sys.argv", arguments),
                patch.object(build, "stock_rom"),
                patch.object(build.shutil, "which", return_value="/tmp/fake-nasm"),
                patch.object(build, "assemble_sys", return_value=b"SYS fixture"),
                patch.object(build, "make_hfe", side_effect=fake_converter),
                patch.object(Path, "write_text", side_effect=OSError("disk full")),
                patch("sys.stderr"),
                self.assertRaises(SystemExit) as error,
            ):
                build.main()
            self.assertEqual(error.exception.code, 1)
            self.assertFalse(out.exists(), "failed build exposed partial output")
            self.assertEqual(list(out.parent.iterdir()), [])
