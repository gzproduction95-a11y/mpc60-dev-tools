from unittest import IsolatedAsyncioTestCase, TestCase

from tools.run_scenario import run_steps, validate_steps


class ScenarioFormatTests(TestCase):
    def test_accepts_documented_actions(self):
        steps = [
            {"wait_lcd": {"contains": "MY PAGE"}},
            {"press": {"button": "soft2"}},
            {"pad": {"pad": "perc4"}},
            {"wheel": {"steps": -1}},
            {"expect_ram": {"address": 0x7FA00, "hex": "601E"}},
            {"wait_lcd": {"contains": "Play/Record", "cancel_scsi": True}},
        ]
        self.assertEqual(validate_steps(steps), steps)

    def test_bad_input_reports_the_step_before_launch(self):
        for invalid in (
            {"wait_lcd": {"contains": ""}},
            {"press": {"button": "unknown"}},
            {"pad": {"pad": "../not-a-pad"}},
            {"wheel": {"steps": True}},
            {"expect_ram": {"address": 0x7FFFF, "hex": "aa00"}},
            {"expect_ram": {"address": 0, "hex": "xyz"}},
            {"expect_ram": {"address": -1, "hex": "12"}},
            {"wait_lcd": {"contains": "Ready", "cancel_scsi": "true"}},
            {"mpc60_custom": {"address": 0}},
            {"press": {"button": "main"}, "wheel": {"steps": 1}},
        ):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "step 2"):
                validate_steps([{"wait_lcd": {"contains": "MY PAGE"}}, invalid])


class ScenarioExecutionTests(IsolatedAsyncioTestCase):
    async def test_custom_control_lcd_ram_and_conditional_native_cancel(self):
        requests = []
        screens = iter((
            {"lcd": ["MY PAGE"], "frame": 1},
            {"lcd": ["STATUS SECOND"], "frame": 3},
            {"lcd": [""] * 7 + ["Searching SCSI <Cancel>"], "frame": 6},
            {"lcd": ["Play/Record"], "frame": 8},
        ))

        async def call(name, **arguments):
            requests.append((name, arguments))
            if name == "mpc60_observe":
                return next(screens)
            if name == "mpc60_read_ram":
                return {"data_hex": "601e", "frame": 4}
            return {"outcome": "ok", "frame": 2}

        steps = [
            {"wait_lcd": {"contains": "MY PAGE"}},
            {"press": {"button": "soft2"}},
            {"wait_lcd": {"contains": "STATUS SECOND"}},
            {"expect_ram": {"address": 0x7FA00, "hex": "601E"}},
            {"press": {"button": "main"}},
            {"wait_lcd": {"contains": "Play/Record", "cancel_scsi": True}},
        ]
        results = await run_steps(call, steps, timeout=1)
        self.assertEqual(len(results), len(steps))
        self.assertEqual(results[-1], {"step": 6, "action": "wait_lcd", "frame": 8})
        self.assertIn(("mpc60_read_ram", {"address": 0x7FA00, "length": 2}), requests)
        self.assertEqual(requests.count(("mpc60_press", {"button": "soft4"})), 1)

    async def test_ram_mismatch_names_the_step_and_observed_bytes(self):
        async def call(name, **arguments):
            return {"data_hex": "b0", "frame": 3}

        with self.assertRaisesRegex(RuntimeError, "step 1 .+ observed b0"):
            await run_steps(call, [{"expect_ram": {"address": 0x7FA00, "hex": "aa"}}], timeout=1)
