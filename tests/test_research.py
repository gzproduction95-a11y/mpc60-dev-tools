from unittest import TestCase


class ResearchLookupTests(TestCase):
    def test_overlay_runtime_segment_and_source_find_same_entry(self):
        from tools.research import lookup

        rom = lookup("FD7EC")
        self.assertEqual(rom, lookup("0x24c8c"))
        self.assertEqual(rom, lookup("23e9:0dfc"))
        self.assertEqual(rom["total"], 1)
        self.assertEqual(rom["matches"][0]["evidence"], "ROM-SCOPED")

    def test_keyword_search_is_bounded_and_preserves_evidence(self):
        from tools.research import lookup

        report = lookup("lcd", evidence="STATIC-CANDIDATE", limit=1)
        self.assertEqual(report["total"], 2)
        self.assertEqual(len(report["matches"]), 1)
        self.assertEqual(report["matches"][0]["evidence"], "STATIC-CANDIDATE")

    def test_verified_wrapper_targets_are_searchable_with_their_evidence(self):
        from tools.research import lookup

        for physical, segmented in (
            ("E2DF5", "E1FC:0E35"),
            ("E9B94", "E9B0:0094"),
            ("EAEC2", "EAE5:0072"),
        ):
            with self.subTest(address=physical):
                result = lookup(physical, evidence="WRAPPER-OBSERVED")
                self.assertEqual(result, lookup(segmented))
                self.assertEqual(result["total"], 1)
                self.assertEqual(result["matches"][0]["evidence"], "WRAPPER-OBSERVED")

    def test_unknown_address_and_invalid_address_remain_distinct(self):
        from tools.research import lookup

        self.assertEqual(lookup("00000"), {"total": 0, "matches": []})
        for value in ("", "x:y", "0x100000", "FFFF:FFFF"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                lookup(value)



class SystemResearchTests(TestCase):
    def test_selection_does_not_reuse_other_rom_addresses(self):
        from tools.research import lookup

        self.assertEqual(lookup("049E:AB27", system="3.10E")["matches"][0]["kind"], "ram")
        self.assertEqual(lookup("05F4:A656", system="2.14")["total"], 1)
        self.assertEqual(lookup("05F4:A656", system="3.10e")["total"], 0)
        self.assertEqual(lookup("049E:AB27", system="2.14")["total"], 0)
        # This B5 comparison address belongs only to the older B5 index.
        self.assertEqual(lookup("EAEC2", system="3.10e")["total"], 0)
        self.assertEqual(lookup("EAEC2"), lookup("EAEC2", system="3.15B5"))
        with self.assertRaises(ValueError):
            lookup("Sound", system="2.12")

    def test_214_display_storage_is_in_segment_zero(self):
        from tools.research import lookup

        for offset in ("2C2A", "2EAA"):
            with self.subTest(offset=offset):
                self.assertEqual(lookup("0000:" + offset, system="2.14")["total"], 1)
                self.assertEqual(lookup("05F4:" + offset, system="2.14")["total"], 0)

    def test_ram_alias_and_source_match_in_each_profile(self):
        from tools.research import lookup

        for system, rom, runtime in (
            ("3.10e", "FCC96", "244B:0686"),
            ("2.14", "F4797", "04AE:0137"),
        ):
            with self.subTest(system=system):
                result = lookup(rom, system=system)
                self.assertEqual(result, lookup(runtime, system=system))
                self.assertFalse(result["tools_runtime_supported"])
                self.assertEqual(result["system"], system)
                self.assertEqual(result["total"], 1)
                self.assertEqual(result["matches"][0]["kind"], "overlay")

    def test_evidence_and_limit_apply_within_one_index(self):
        from tools.research import lookup

        result = lookup("swing", system="3.10e", evidence="CPU-OBSERVED", limit=1)
        self.assertGreater(result["total"], 1)
        self.assertEqual(len(result["matches"]), 1)
        self.assertEqual(result["matches"][0]["evidence"], "CPU-OBSERVED")
        self.assertEqual(lookup("Sound", system="2.14", evidence="WRAPPER-OBSERVED")["total"], 0)
        for options in ({"limit": 0}, {"limit": 513}, {"evidence": "VERIFIED"}):
            with self.assertRaises(ValueError):
                lookup("Sound", system="2.14", **options)

    def test_profiles_and_references_ship_in_the_public_package(self):
        import csv
        from io import StringIO
        from tools.release import source_members
        from tools.research import EVIDENCE, physical_address, profile

        files = source_members()
        guide = files["docs/research/systems.md"].decode()
        self.assertIn("docs/research/timing-correct.csv", files)
        for system, size in (("3.10e", 164), ("2.14", 131), ("3.15b5", 512)):
            selected = profile(system)
            self.assertIn(selected["sha256"], guide)
            self.assertEqual(selected["tools_runtime_supported"], system == "3.15b5")
            handbook = files[selected["handbook"]].decode()
            rows = list(csv.DictReader(StringIO(files[selected["index"]].decode())))
            self.assertEqual(len(rows), size)
            if system == "3.15b5":
                continue
            self.assertIn(selected["handbook"].replace(".md", ".zh-CN.md"), files)
            self.assertIn(selected["sha256"], handbook)
            seen = set()
            for row in rows:
                with self.subTest(system=system, address=row["runtime_address"]):
                    self.assertTrue(all(row.values()))
                    self.assertNotIn(None, row)
                    self.assertIn(row["evidence"], EVIDENCE)
                    self.assertNotEqual(row["evidence"], "WRAPPER-OBSERVED")
                    self.assertIn(row["kind"], ("boot", "site", "entry", "interrupt", "overlay", "data", "ram"))
                    self.assertNotIn(row["runtime_address"], seen)
                    seen.add(row["runtime_address"])
                    self.assertRegex(row["runtime_address"], r"^[0-9A-F]{5}$")
                    if row["rom_address"] != "UNKNOWN":
                        self.assertRegex(row["rom_address"], r"^[C-F][0-9A-F]{4}$")
                    if row["runtime_cs_ip"] != "UNKNOWN":
                        self.assertEqual(physical_address(row["runtime_cs_ip"].lower()), row["runtime_address"])
                    page, heading = row["reference"].split("#")
                    self.assertEqual("docs/research/" + page, selected["handbook"])
                    self.assertIn("## " + heading.capitalize() + "\n", handbook)

    def test_known_and_unknown_combined_images(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from tools.build import B5_BYTES, verify_stock_rom
        from tools.research import SYSTEMS, identify, profile

        with TemporaryDirectory() as temporary:
            image = Path(temporary) / "user image.bin"
            for size in (0, B5_BYTES - 1, B5_BYTES + 1, B5_BYTES):
                image.write_bytes(bytes(size))
                with self.subTest(size=size), self.assertRaises(ValueError):
                    identify(image)
            # Stand in for the digest only. The tests contain no program ROM.
            for system, (digest, _, _) in SYSTEMS.items():
                with patch("tools.research.sha256", return_value=digest):
                    self.assertEqual(identify(image), profile(system))
            with self.assertRaises(ValueError):
                verify_stock_rom(image.read_bytes())
            self.assertEqual(image.read_bytes(), bytes(B5_BYTES))

    def test_cli_reports_profile_and_rejects_conflicting_selectors(self):
        import json
        import subprocess
        import sys
        from tools.build import ROOT

        def run(*args):
            return subprocess.run([sys.executable, "-B", "-m", "tools.research", *args],
                                  cwd=ROOT, capture_output=True, text=True, timeout=15)

        selected = run("--system", "3.10E")
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.assertEqual(json.loads(selected.stdout)["system"], "3.10e")
        self.assertFalse(json.loads(selected.stdout)["tools_runtime_supported"])
        result = run("--system", "2.14", "05F4:A656")
        self.assertEqual(json.loads(result.stdout)["total"], 1)
        for args in ((), ("--system", "2.14", "--rom", "unused"),
                     ("--system", "3.10e", "--limit", "1"), ("--system", "2.12", "Sound")):
            with self.subTest(args=args):
                self.assertNotEqual(run(*args).returncode, 0)

    def test_timing_dataset_is_complete_and_keeps_the_stock_difference(self):
        import csv
        from tools.build import ROOT

        with (ROOT / "docs/research/timing-correct.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 520)
        observed = {}
        for row in rows:
            requested = int(row["requested_percent"])
            key = (row["system"], int(row["grid_index"]), requested)
            effective, tick = int(row["effective_percent"]), int(row["second_tick"])
            self.assertEqual(tick, (int(row["interval_ticks"]) * effective + 25) // 50)
            self.assertNotIn(key, observed)
            observed[key] = (effective, tick)
        self.assertEqual(set(observed), {
            (system, index, pct) for system, count in (("3.10e", 7), ("3.15b5", 13))
            for index in range(count) for pct in range(50, 76)
        })
        self.assertEqual(observed["3.10e", 5, 66], (50, 12))
        self.assertEqual(observed["3.15b5", 9, 66], (66, 16))
