"""Build the public examples and verify the local stock-B5 MAME/MCP workflow."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from tools.build import ROOT, sha256
from tools.bundle import EXAMPLES
from tools.emulator import add_driver_option
from tools.hxc_setup import VERSION as HXC_VERSION
from tools.inspect_media import inspect
from tools.mcp_config import codex_config, server_arguments
from tools.setup import add_setup_options, bootstrap, check_setup_options, require_rom_inputs


def probe(*command):
    return subprocess.check_output(command, stderr=subprocess.STDOUT, text=True, timeout=30)


def check_tool_versions(paths):
    versions = {}
    checks = (
        ("nasm", "-v", r"NASM version ([\d.]+)", "3.02"),
        ("mame", "-version", r"^\s*([\d.]+)", "0.289"),
        ("hxcfe", "-help", r"libhxcfe version\s*:\s*([\d.]+)", HXC_VERSION),
    )
    for name, flag, pattern, expected in checks:
        result = re.search(pattern, probe(paths[name], flag))
        actual = result[1] if result else "unrecognized"
        if actual != expected:
            raise ValueError(f"{name} requires the verified version {expected}; found {actual}. "
                             "See docs/first-run.md for official sources and explicit tool paths.")
        versions[name] = actual
    return versions


def run_logged(command, log, timeout):
    with log.open("w", encoding="utf-8") as stream:
        try:
            subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                           check=True, timeout=timeout)
        except subprocess.SubprocessError as error:
            raise ValueError(f"{log.stem} failed; see {log}") from error
    return log.read_text(encoding="utf-8")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run(args):
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(f"Output already exists: {out}")
    rom = args.rom.resolve()
    support = args.support_roms.resolve()
    rom_identity = require_rom_inputs(rom, support)
    dependencies = bootstrap(args)
    if dependencies["missing"]:
        raise ValueError("Missing dependencies: " + ", ".join(dependencies["missing"])
                         + ". See docs/first-run.md.")
    host = dependencies["host_tools"]
    versions = check_tool_versions(host)
    if not re.search(rf"^\s*{args.driver}\s", probe(host["mame"], "-listfull", args.driver), re.MULTILINE):
        raise ValueError(f"MAME does not include the {args.driver} driver")

    out.mkdir(parents=True, exist_ok=False)
    examples = out / "examples"
    run_logged([sys.executable, "-B", "-m", "tools.bundle", "--all-examples",
                "--rom", str(rom), "--nasm", host["nasm"], "--hxcfe", host["hxcfe"],
                "--out", str(examples)], out / "build.log", 900)

    hello = examples / "hello" / "HELLO.HFE"
    media = inspect(hello)
    write_json(out / "hello-media.json", media)
    mcp_python = dependencies["mcp_python"]
    client_runs = out / "client-runs"
    config_args = server_arguments(rom, support, hello, client_runs, host["mame"], driver=args.driver)
    config = codex_config(rom, support, hello, client_runs, mcp_python, host["mame"], driver=args.driver)
    (out / "codex.toml").write_text(config + "\n", encoding="utf-8")
    write_json(out / "mcp-client.json", {"mcpServers": {"mpc60_tools": {
        "command": mcp_python, "args": config_args, "cwd": str(ROOT),
    }}})

    runs = out / "mcp-runs"
    smoke_log = run_logged([mcp_python, "-B", str(ROOT / "tests/mcp_live.py"),
                            "--rom", str(rom), "--support-roms", str(support),
                            "--media", str(hello), "--runs", str(runs),
                            "--driver", args.driver, "--mame", host["mame"]],
                           out / "mcp-smoke.log", 180)
    smoke = json.loads(smoke_log.strip().splitlines()[-1])
    if smoke["status"] != "PASS" or sha256(hello.read_bytes()) != media["sha256"]:
        raise ValueError(f"MCP verification failed or original HFE changed; see {out}")
    snapshots = sorted(runs.rglob("*.png"))
    if not snapshots:
        raise ValueError(f"MCP returned no saved screenshot; see {out}")
    report = {
        "status": "PASS",
        "scope": "stock 3.15B5 host build, disk readback and direct MCP stdio/MAME",
        "python_version": sys.version.split()[0],
        "tool_versions": versions,
        "dependencies": dependencies,
        "rom_inputs": rom_identity,
        "example_checksums": {
            name: str((examples / name / "SHA256SUMS.txt").relative_to(out))
            for name in EXAMPLES
        },
        "hello_hfe_sha256": media["sha256"],
        "mcp": smoke,
        "snapshots": [str(path.relative_to(out)) for path in snapshots],
        "logs": ["build.log", "mcp-smoke.log"],
    }
    write_json(out / "onboarding.json", report)
    return report


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_setup_options(parser)
    add_driver_option(parser)
    parser.add_argument("--rom", type=Path, required=True, help="user-supplied combined stock B5 ROM")
    parser.add_argument("--support-roms", type=Path, required=True, help="user-supplied MAME auxiliary ROMs")
    parser.add_argument("--out", type=Path, required=True, help="new local evidence directory")
    args = parser.parse_args(argv)
    check_setup_options(parser, args)
    return args


def main():
    try:
        print(json.dumps(run(parse_args()), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Onboarding failed: {error}")


if __name__ == "__main__":
    main()
