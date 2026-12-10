"""Shared cold B5 MAME preparation for verification and local control."""

import shutil
from pathlib import Path


MAME_LANES = (
    ("mp6cpu1.ic4", 0x20000, 0x40000, 0),
    ("mp6cpu2.ic2", 0, 0x20000, 0),
    ("mpc6cpu4.ic5", 0x20000, 0x40000, 1),
    ("mp6cpu3.ic3", 0, 0x20000, 1),
)
DEFAULT_DRIVER = "mpc60scsi"
MAME_DRIVERS = (DEFAULT_DRIVER, "mpc60")


def add_driver_option(parser):
    parser.add_argument("--driver", choices=MAME_DRIVERS, default=DEFAULT_DRIVER,
                        help="MAME machine (mpc60scsi is the default)")


# Size and SHA-1 from the MAME 0.289 mpc60scsi/HD61830 machine definitions.
SUPPORT_ROM_IDENTITIES = {
    "mpc60/akai mpc60 panel eprom op v1-1 2764.ic2": (8192, "dd5e917d16941fce3db4bfe21d37f722d6262561"),
    "mpc60/mpc60_voice_1_v1-0.ic17": (32768, "c2f0e1d8813d4178d2f883a3f3e461e036b56229"),
    "mpc60/mpc60_voice_2_v1-0.ic18": (32768, "a22dbefb9dafbb0c4095fd0bf4e63e67b5ec3b95"),
    "mpc60/upd78c11g-044-36.ic1": (4096, "830eea667e46437f9a65280bf59234107abe49c8"),
    "hd61830/hd61830.bin": (1472, "bf3f074db5dc92e6f530cb18d6c013563099a87d"),
}
SUPPORT = tuple(SUPPORT_ROM_IDENTITIES)


def resolve_mame(executable):
    path = shutil.which(str(executable))
    if path is None:
        raise ValueError("MAME missing from PATH; use --mame")
    return str(Path(path).resolve())


def write_roms(out, rom, support_roms):
    support = {name: (support_roms / name).read_bytes() for name in SUPPORT}
    out.mkdir(parents=True, exist_ok=True)
    roms = out / "roms"
    for name, data in support.items():
        path = roms / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for name, start, end, lane in MAME_LANES:
        (roms / "mpc60" / name).write_bytes(rom[start + lane:end:2])

def mame_command(executable, out, disk, observer, *, seconds, realtime=False, driver=DEFAULT_DRIVER):
    if driver not in MAME_DRIVERS:
        raise ValueError(f"unsupported MPC60 MAME driver: {driver}")
    command = [executable, driver, "-bios", "v212", "-noreadconfig",
               "-rompath", str(out / "roms"), "-flop", str(disk), "-skip_gameinfo",
               "-video", "none", "-sound", "none", "-seconds_to_run", str(seconds),
               "-debug", "-debugger", "none", "-noautosave", "-nonvram_save",
               "-nowriteconfig", "-log", "-debuglog", "-autoboot_delay", "0",
               "-autoboot_script", str(observer)]
    if not realtime:
        command.append("-nothrottle")
    for kind in ("cfg", "nvram", "snapshot", "state", "diff"):
        command += [f"-{kind}_directory", str(out / kind)]
    return command
