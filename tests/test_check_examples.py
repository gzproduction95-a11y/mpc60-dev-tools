from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


class CheckExamplesTests(TestCase):
    def arguments(self, root):
        return Namespace(rom=root / "b5.bin", support_roms=root / "support",
                         builds=root / "images", out=root / "checks",
                         mame="/opt/mame", driver="mpc60", mcp_python="/opt/venv/bin/python",
                         native_all=None, examples=["hello", "input"])

    def test_uses_the_existing_smoke_and_mcp_runners(self):
        from tools.check_examples import command

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = self.arguments(root)
            result = root / "result"
            hello = command(args, "hello", result)
            self.assertIn("tools.smoke", hello)
            self.assertIn(str(args.builds.resolve() / "hello"), hello)
            controller = command(args, "input", result)
            self.assertEqual(controller[0], args.mcp_python)
            self.assertIn(str(result / "verified.HFE"), controller)
            self.assertIn("--input-demo", controller)
            self.assertIn(args.mame, controller)
            for launch in (hello, controller):
                self.assertEqual(launch[launch.index("--driver") + 1], args.driver)

    def test_failure_does_not_hide_other_case_results(self):
        import subprocess
        from tools.check_examples import check

        with TemporaryDirectory() as temporary:
            args = self.arguments(Path(temporary))
            with (
                patch("tools.check_examples.stage_input_disk"),
                patch("tools.check_examples.subprocess.run", side_effect=[
                    subprocess.CompletedProcess([], 1),
                    subprocess.CompletedProcess([], 0),
                ]),
            ):
                report = check(args)
            self.assertEqual(report["status"], "FAIL")
            self.assertEqual([case["status"] for case in report["examples"]], ["FAIL", "PASS"])
            self.assertTrue((args.out / "summary.json").is_file())

    def test_resident_requires_a_separate_operator_owned_fixture(self):
        from tools.check_examples import check

        with TemporaryDirectory() as temporary:
            args = self.arguments(Path(temporary))
            args.examples = ["resident"]
            with self.assertRaisesRegex(ValueError, "--native-all"):
                check(args)
            self.assertFalse(args.out.exists())
