"""Run an editable LCD, input and RAM test against a program through MPC60 MCP."""

import argparse
import asyncio
import json
from pathlib import Path
import re
import sys
import time

from tools.build import ROOT, stock_rom, sha256
from tools.control import BUTTONS, RAM_READ_MAX, RAM_SIZE
from tools.emulator import add_driver_option
from tools.mcp_config import server_arguments


PADS = re.compile(r"bass|hihat|snare[12]|tom[1-4]|ride[12]|crash[12]|perc[1-4]")


def validate_steps(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise ValueError("a scenario must have between 1 and 64 steps")
    for index, step in enumerate(steps, 1):
        if not isinstance(step, dict) or len(step) != 1:
            raise ValueError(f"step {index} must contain exactly one action")
        action, args = next(iter(step.items()))
        if not isinstance(args, dict):
            raise ValueError(f"step {index} action arguments must be an object")
        if action == "wait_lcd":
            text = args.get("contains")
            valid = (args.keys() <= {"contains", "cancel_scsi"} and isinstance(text, str)
                     and 1 <= len(text) <= 40 and all(" " <= char <= "~" for char in text)
                     and isinstance(args.get("cancel_scsi", False), bool))
        elif action == "expect_ram":
            address, digits = args.get("address"), args.get("hex")
            valid = (args.keys() == {"address", "hex"} and type(address) is int
                     and isinstance(digits, str)
                     and re.fullmatch(rf"(?:[0-9a-fA-F]{{2}}){{1,{RAM_READ_MAX}}}", digits)
                     and 0 <= address <= RAM_SIZE - len(digits) // 2)
        elif action == "press":
            valid = args.keys() == {"button"} and args["button"] in BUTTONS
        elif action == "pad":
            valid = (args.keys() == {"pad"} and isinstance(args["pad"], str)
                     and PADS.fullmatch(args["pad"]))
        elif action == "wheel":
            valid = (args.keys() == {"steps"} and type(args["steps"]) is int
                     and 0 < abs(args["steps"]) <= 16)
        else:
            valid = False
        if not valid:
            raise ValueError(f"step {index} has invalid {action!r} arguments")
    return steps


async def wait_lcd(call, contains, *, timeout, cancel_scsi=False):
    deadline = time.monotonic() + timeout
    while True:
        observation = await call("mpc60_observe")
        rows = observation["lcd"]
        if any(contains in row for row in rows):
            return observation
        if cancel_scsi and "Searching SCSI" in rows[-1] and "<Cancel>" in rows[-1]:
            await call("mpc60_press", button="soft4")
            cancel_scsi = False
        if time.monotonic() >= deadline:
            raise RuntimeError(f"LCD did not show {contains!r}; observed {rows!r}")
        await asyncio.sleep(0.2)


async def run_steps(call, steps, *, timeout):
    results = []
    for index, step in enumerate(steps, 1):
        action, args = next(iter(step.items()))
        try:
            if action == "wait_lcd":
                result = await wait_lcd(call, timeout=timeout, **args)
            elif action == "expect_ram":
                expected = args["hex"].lower()
                result = await call("mpc60_read_ram", address=args["address"], length=len(expected) // 2)
                if result["data_hex"] != expected:
                    raise RuntimeError(
                        f"RAM at {args['address']:#x} expected {expected}; observed {result['data_hex']}"
                    )
            else:
                result = await call(f"mpc60_{action}", **args)
        except RuntimeError as error:
            raise RuntimeError(f"step {index} ({action}): {error}") from error
        results.append({"step": index, "action": action, "frame": result["frame"]})
    return results


async def run_scenario(steps, args):
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    arguments = server_arguments(args.rom, args.support_roms, args.media, args.runs, args.mame,
                                 driver=args.driver)
    report = {
        "scope": "MAME via local MPC60 MCP",
        "driver": args.driver,
        "rom_sha256": sha256(stock_rom(args.rom)),
        "media_sha256": sha256(args.media.read_bytes()),
    }
    params = StdioServerParameters(command=sys.executable, cwd=str(ROOT), args=arguments)
    failures = []
    async with stdio_client(params) as (receive, send):
        async with ClientSession(receive, send) as session:
            await session.initialize()

            async def call(name, **kwargs):
                result = await session.call_tool(name, kwargs)
                if result.is_error:
                    messages = [item.text for item in result.content if item.type == "text"]
                    raise RuntimeError(f"{name}: {'; '.join(messages) or 'request failed'}")
                value = result.structured_content
                if not isinstance(value, dict):
                    raise RuntimeError(f"{name} returned no structured result")
                if value.get("outcome", "ok") != "ok":
                    raise RuntimeError(f"{name} returned {value['outcome']}")
                return value

            try:
                started = await call("mpc60_start", expected_media_sha256=report["media_sha256"])
                report["run"] = (await call("mpc60_status"))["run"]
                if started.get("media_sha256") != report["media_sha256"]:
                    raise RuntimeError("MAME did not confirm the requested disk identity")
                report["steps"] = await run_steps(call, steps, timeout=args.lcd_timeout)
            except RuntimeError as error:
                failures.append(str(error))
            finally:
                try:
                    stop = await call("mpc60_stop")
                    report["emulator_stopped"] = stop.get("stopped", False)
                    report["media_unchanged"] = stop.get("media_unchanged")
                    if not report["emulator_stopped"]:
                        failures.append("MAME did not confirm shutdown")
                    if "run" in report and report["media_unchanged"] is not True:
                        failures.append("MAME did not confirm unchanged media")
                except RuntimeError as error:
                    failures.append(str(error))
    report["status"] = "FAIL" if failures else "PASS"
    if failures:
        report["errors"] = failures
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path, help="JSON list of steps")
    for name in ("rom", "support-roms", "media", "runs"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mame", default="mame")
    add_driver_option(parser)
    parser.add_argument("--lcd-timeout", type=int, default=20,
                        help="seconds allowed for each LCD assertion (1–60)")
    args = parser.parse_args()
    if not 1 <= args.lcd_timeout <= 60:
        parser.error("--lcd-timeout must be from 1 to 60 seconds")
    try:
        steps = validate_steps(json.loads(args.scenario.read_text(encoding="utf-8")))
        result = asyncio.run(run_scenario(steps, args))
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Scenario failed: {error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
