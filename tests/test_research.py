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
