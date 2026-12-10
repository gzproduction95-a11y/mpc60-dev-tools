"""Open an isolated native MAME debugger for a stock-B5 program or run a command file."""

import argparse
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys

from tools.build import ROOT, sha256
from tools.emulator import add_driver_option, resolve_mame, write_roms
from tools.setup import require_rom_inputs


# Same guarded, emulator-only stock B5 initialization used by control.lua.
STOCK_B5_MAME_BOOT = (
    'bpset c0046,w@28==d1 && w@2a==0,'
    '{logerror "MPC60 TOOLS IVT0A_MAME_COMPAT";do w@2a=c000;g}'
)


def debug_command(mame, out, disk, driver, script, *, headless=False):
    command = [
        mame, driver, "-bios", "v212", "-noreadconfig", "-nowriteconfig",
        "-rompath", str(out / "roms"), "-flop", str(disk),
        "-skip_gameinfo", "-noautosave", "-nonvram_save", "-debug", "-log", "-debuglog",
    ]
    for kind in ("cfg", "nvram", "snapshot", "state", "diff", "comment"):
        command += [f"-{kind}_directory", str(out / kind)]
    if headless:
        command += ["-debugger", "none", "-video", "none", "-sound", "none",
                    "-seconds_to_run", "30", "-nothrottle", "-autoboot_delay", "0",
                    "-autoboot_script", str(ROOT / "tools/debug_headless.lua")]
    else:
        command += ["-debugscript", str(script)]
    return command


def run(args):
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(f"Output already exists: {out}")
    rom = args.rom.resolve()
    support = args.support_roms.resolve()
    require_rom_inputs(rom, support)
    media = args.media.resolve()
    if media.suffix.lower() not in {".hfe", ".img"} or not media.is_file():
        raise ValueError("Supply an existing local HFE or IMG")
    mame = resolve_mame(args.mame)
    commands = args.debug_script.resolve() if args.debug_script is not None else None
    if commands is not None and not commands.is_file():
        raise ValueError("Supply an existing MAME debugger command file")
    original_hash = sha256(media.read_bytes())
    out.mkdir(parents=True, exist_ok=False)
    write_roms(out, rom.read_bytes(), support)
    disk = out / f"working{media.suffix}"
    copyfile(media, disk)
    script = out / "debugger.mame"
    if not args.check:
        script_body = commands.read_text(encoding="utf-8") if commands is not None else ""
        script.write_text(STOCK_B5_MAME_BOOT + "\n" + script_body, encoding="utf-8")
    command = debug_command(mame, out, disk, args.driver, script, headless=args.check)
    evidence = []
    if args.check:
        log_path = out / "debugger.log"
        with log_path.open("w", encoding="utf-8") as log:
            try:
                subprocess.run(command, cwd=out, check=True, timeout=60,
                               env={**os.environ, "SDL_VIDEODRIVER": "dummy"},
                               stdout=log, stderr=subprocess.STDOUT)
            except subprocess.SubprocessError as error:
                raise ValueError(f"Headless debugger check failed; see {log_path}") from error
        evidence = ["reset-disassembly.txt", "sys-entry-disassembly.txt"]
        for name in evidence:
            if not (out / name).is_file() or not (out / name).stat().st_size:
                raise ValueError(f"Missing {name}; see {log_path}")
    else:
        subprocess.run(command, cwd=out, check=True)
    if sha256(media.read_bytes()) != original_hash:
        raise ValueError("Source media changed during the run")
    return {"status": "PASS", "driver": args.driver, "run": str(out),
            "media_sha256": original_hash, "source_media_unchanged": True,
            "debugger_evidence": evidence}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rom", "support-roms", "media", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mame", default="mame")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--debug-script", type=Path, help="load a MAME startup command file in the native debugger")
    mode.add_argument("--check", action="store_true", help="record reset and SYS entry disassembly without a GUI")
    add_driver_option(parser)
    return parser.parse_args(argv)


def main():
    try:
        print(json.dumps(run(parse_args()), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"MAME debugger failed: {error}")


if __name__ == "__main__":
    main()
