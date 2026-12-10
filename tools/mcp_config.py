"""Print a local Codex MCP configuration without editing user settings."""

import argparse
import json
from pathlib import Path
import shutil

from tools.build import ROOT
from tools.emulator import DEFAULT_DRIVER, MAME_DRIVERS, add_driver_option
from tools.setup import venv_python


def toml_string(value):
    return json.dumps(str(value), ensure_ascii=False).replace("\x7f", "\\u007f")


def server_arguments(rom, support, media, runs, mame, *, driver=DEFAULT_DRIVER):
    if driver not in MAME_DRIVERS:
        raise ValueError(f"unsupported MPC60 MAME driver: {driver}")
    if not rom.is_file() or not support.is_dir():
        raise ValueError("supply an existing ROM file and auxiliary ROM directory")
    if media.suffix.lower() not in {".img", ".hfe"} or not media.is_file():
        raise ValueError("select an existing IMG or HFE")
    emulator = shutil.which(str(mame))
    if emulator is None:
        raise ValueError("supply an executable MAME path")
    driver_option = ["--driver", driver] if driver != DEFAULT_DRIVER else []
    return [
        "-B", "-m", "tools.mcp_server", *driver_option,
        "--rom", str(rom.resolve()),
        "--support-roms", str(support.resolve()),
        "--media", str(media.resolve()),
        "--runs", str(runs.resolve()),
        "--mame", str(Path(emulator).absolute()),
    ]


def codex_config(rom, support, media, runs, python, mame, *, driver=DEFAULT_DRIVER):
    arguments = server_arguments(rom, support, media, runs, mame, driver=driver)
    launcher = shutil.which(str(python))
    if launcher is None:
        raise ValueError("supply an executable MCP Python path")
    # A venv's python often points at the system executable; keep the launch path.
    return "\n".join((
        "[mcp_servers.mpc60_tools]",
        f"command = {toml_string(Path(launcher).absolute())}",
        f"cwd = {toml_string(ROOT)}",
        "args = [",
        *(f"    {toml_string(argument)}," for argument in arguments),
        "]",
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--support-roms", type=Path, required=True)
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--mcp-python", default=str(venv_python(ROOT / "local/mcp-venv")))
    parser.add_argument("--mame", default="mame")
    add_driver_option(parser)
    args = parser.parse_args()
    try:
        config = codex_config(args.rom, args.support_roms, args.media, args.runs,
                              args.mcp_python, args.mame, driver=args.driver)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot generate MCP configuration: {error}\n")
    print(config)


if __name__ == "__main__":
    main()
