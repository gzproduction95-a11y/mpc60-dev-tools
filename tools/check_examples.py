"""Run selected example checks and save a combined software result."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from tools.build import ROOT
from tools.emulator import add_driver_option
from tools.media import SYS_NAME, cold_sys_body, read_fat12
from tools.setup import venv_python
from tools.verify_hfe_roundtrip import decode_hfe


SMOKE_OPTIONS = {
    "hello": (),
    "audition": ("--audition",),
    "graphics": ("--graphics",),
    "resident": ("--resident",),
    "state": ("--state",),
    "program-notes": ("--program-notes",),
    "midi": ("--midi",),
    "file": ("--disk", "--data-file", str(ROOT / "examples/file/TOOLDATA.TXT")),
}
EXAMPLES = (*SMOKE_OPTIONS, "input")


def command(args, example, result):
    built = args.builds.resolve() / example
    common = ["--rom", str(args.rom.resolve()), "--support-roms",
              str(args.support_roms.resolve()), "--mame", args.mame, "--driver", args.driver]
    if example == "input":
        return [args.mcp_python, "-B", str(ROOT / "tests/mcp_live.py"),
                *common, "--media", str(result / "verified.HFE"), "--runs", str(result),
                "--title", "MPC60 INPUT MONITOR", "--input-demo"]
    extra = list(SMOKE_OPTIONS[example])
    if example == "resident":
        extra.extend(("--native-all", str(args.native_all.resolve())))
    return [sys.executable, "-B", "-m", "tools.smoke", *common,
            "--build", str(built), "--out", str(result), *extra]


def stage_input_disk(build, destination):
    sys_file = (build / "HELLO.SYS").read_bytes()
    cold_sys_body(sys_file)
    img = (build / "HELLO.IMG").read_bytes()
    if read_fat12(img) != {SYS_NAME: sys_file}:
        raise ValueError("input IMG does not match the SYS-only template")
    hfe = (build / "HELLO.HFE").read_bytes()
    if decode_hfe(hfe, generic_dd=True) != img:
        raise ValueError("input HFE does not match the verified IMG")
    destination.mkdir()
    (destination / "verified.HFE").write_bytes(hfe)


def check(args):
    if "resident" in args.examples and (args.native_all is None or not args.native_all.is_file()):
        raise ValueError("resident requires an existing user-supplied --native-all file")
    out = args.out.resolve()
    out.mkdir(parents=True)
    results = []
    for example in dict.fromkeys(args.examples):
        log = out / f"{example}.log"
        result = out / example
        launch = command(args, example, result)
        with log.open("w", encoding="utf-8") as stream:
            try:
                if example == "input":
                    stage_input_disk(args.builds / example, result)
                completed = subprocess.run(launch, stdout=stream, stderr=subprocess.STDOUT)
                status = "PASS" if completed.returncode == 0 else "FAIL"
            except (OSError, ValueError) as error:
                stream.write(f"Could not run the test: {error}\n")
                status = "FAIL"
        results.append({"example": example, "status": status, "log": log.name})
    report = {
        "status": "PASS" if all(case["status"] == "PASS" for case in results) else "FAIL",
        "scope": "MAME only",
        "driver": args.driver,
        "examples": results,
    }
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("examples", nargs="+", choices=EXAMPLES)
    for name in ("rom", "support-roms", "builds", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--native-all", type=Path, help="user-supplied fixture for resident only")
    parser.add_argument("--mame", default="mame")
    add_driver_option(parser)
    parser.add_argument("--mcp-python", default=str(venv_python(ROOT / "local/mcp-venv")))
    args = parser.parse_args()
    try:
        report = check(args)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Example checks failed: {error}\n")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
