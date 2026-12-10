"""Build a stock 3.15B5 SYS page and independently verify its floppy image."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from tools.media import (
    DATA_NAME, DEFAULT_DATA_FILENAME, DEFAULT_STEM, MZ_HEADER_BYTES, config_dos_name,
    fat12_image, mz_file, read_data_file, read_fat12, sys_dos_name,
)
from tools.sample import TONE_FILE, make_tone, read_snd, snd_from_wav

ROOT = Path(__file__).resolve().parents[1]
HELLO = ROOT / "examples/hello"
DEFAULT_PAGE = HELLO / "page.asm"
PAGE_RESERVATIONS = (1536, 3072)
B5_BYTES = 0x40000
B5_SHA256 = "8995715f6297a7e42ddf8f0552d8c2c28d025776ce83a3aa885b1516e717bee9"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_stock_rom(data):
    if len(data) != B5_BYTES or sha256(data) != B5_SHA256:
        raise ValueError("supply the original combined Vimana 3.15B5 ROM")


def stock_rom(path):
    data = path.read_bytes()
    verify_stock_rom(data)
    return data


def make_hfe(img, hfe, converter):
    executable = shutil.which(str(converter))
    if executable is None:
        raise ValueError("HxC converter missing from PATH; use --hxcfe")
    subprocess.run(
        [str(Path(executable).resolve()), f"-finput:{img}", "-uselayout:DOS_DD_720KB",
         "-ifmode:GENERIC_SHUGART_DD_FLOPPYMODE", "-conv:HXC_HFE", f"-foutput:{hfe}"],
        cwd=img.parent, check=True, timeout=30,
    )
    with hfe.open("rb") as stream:
        if stream.read(17)[16:] != b"\x07":
            raise ValueError("expected HFE generic Shugart DD interface")
    subprocess.run(
        [sys.executable, "-B", str(ROOT / "tools/verify_hfe_roundtrip.py"), str(hfe), str(img)],
        check=True, timeout=45,
    )


def resolve_nasm(requested):
    executable = shutil.which(requested)
    if executable is None:
        raise ValueError("NASM missing from PATH; use --nasm")
    return str(Path(executable).resolve())


def run_nasm(command, work):
    environment = os.environ.copy()
    # Treat NASM source and explicit build flags as the assembly inputs.
    environment.pop("NASMENV", None)
    subprocess.run(command, cwd=work, env=environment, check=True, timeout=15)


def assemble_page(page, nasm, work, *, reserve_bytes=PAGE_RESERVATIONS[0], data_name=DATA_NAME,
                  listing=False, source_root=ROOT):
    if reserve_bytes not in PAGE_RESERVATIONS:
        raise ValueError(f"unsupported cold page reservation: {reserve_bytes}")
    page = page.resolve(strict=True)
    if not page.is_file():
        raise ValueError("page source must be a file")
    defines = [f"-DMPC60_RESERVE_BYTES={reserve_bytes}"]
    if data_name != DATA_NAME:
        native_name = (data_name[:8].ljust(16, b" ") + data_name[8:]).decode("ascii")
        defines.append(f'-DMPC60_NATIVE_DATA_NAME="{native_name}"')
    listing_args = ["-l", "page.lst"] if listing else []
    run_nasm([nasm, "-f", "bin", "-Wall", "-Werror", *defines, *listing_args,
              "-I", str(source_root / "runtime") + "/",
              "-I", str(page.parent) + "/",
              "-o", "page.bin", str(page)], work)
    page_bytes = (work / "page.bin").stat().st_size
    if page_bytes == 0:
        raise ValueError("NASM produced an empty page")
    return page_bytes


def assemble_boot(nasm, work, reserve_bytes, *, listing=False, source_root=ROOT):
    listing_args = ["-l", "boot.lst"] if listing else []
    run_nasm([nasm, "-f", "bin", "-Wall", "-Werror", *listing_args,
              f"-DMPC60_RESERVE_BYTES={reserve_bytes}",
              "-o", "body.bin", str(source_root / "examples/hello/boot.asm")], work)
    return (work / "body.bin").read_bytes()


def assemble_sys(page, nasm, work, *, reserve_bytes=PAGE_RESERVATIONS[0], data_name=DATA_NAME,
                 listing=False, source_root=ROOT):
    assemble_page(page, nasm, work, reserve_bytes=reserve_bytes,
                  data_name=data_name, listing=listing, source_root=source_root)
    return mz_file(assemble_boot(nasm, work, reserve_bytes, listing=listing, source_root=source_root))


def write_debug_listing(work, out, sys_file, stem, reserve_bytes):
    page = (work / "page.bin").read_bytes()
    page_sys_offset = len(sys_file) - len(page)
    if page_sys_offset < MZ_HEADER_BYTES or not sys_file.endswith(page):
        raise ValueError("built SYS no longer matches the cold bootstrap page layout")
    debug = out / "debug"
    debug.mkdir()
    for name in ("page.lst", "boot.lst"):
        shutil.copyfile(work / name, debug / name)
    layout = {
        "sys_name": f"{stem}.SYS",
        "sys_sha256": sha256(sys_file),
        "cold_body_sys_offset": MZ_HEADER_BYTES,
        "cold_body_ram_address": 0x5000,
        "page_sys_offset": page_sys_offset,
        "page_ram_address": 0x80000 - reserve_bytes,
        "page_bytes": len(page),
        "lease_bytes": reserve_bytes,
    }
    (debug / "layout.json").write_text(json.dumps(layout, indent=2) + "\n", encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True, help="user-supplied combined B5 ROM")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--stem", default=DEFAULT_STEM, help="DOS name stem for SYS, IMG and HFE")
    parser.add_argument("--page", type=Path, default=DEFAULT_PAGE,
                        help="ORG 0 NASM source for the foreground page")
    sample = parser.add_mutually_exclusive_group()
    sample.add_argument("--tone", action="store_true", help="include the generated audition SND")
    sample.add_argument("--sample-wav", type=Path, help="use your mono 16-bit 44100 Hz WAV (maximum 1 second)")
    sample.add_argument("--sample-snd", type=Path, help="reuse a Tools-profile SND")
    parser.add_argument("--data-file", type=Path, help="include a small TOOLDATA.BIN configuration file")
    parser.add_argument("--data-name", default=DEFAULT_DATA_FILENAME, help="DOS name for the configuration file")
    parser.add_argument("--reserve-bytes", type=int, choices=PAGE_RESERVATIONS, default=1536,
                        help="temporary cold page lease; use 3072 for the graphics template")
    parser.add_argument("--debug-listing", action="store_true",
                        help="keep local NASM listings and the cold RAM addresses")
    parser.add_argument("--nasm", default="nasm")
    parser.add_argument("--hxcfe", default="hxcfe")
    args = parser.parse_args()
    try:
        sys_name = sys_dos_name(args.stem)
        data_name = config_dos_name(args.data_name)
        if args.data_name != DEFAULT_DATA_FILENAME and not args.data_file:
            raise ValueError("--data-name requires --data-file")
        if data_name == TONE_FILE and (args.tone or args.sample_wav or args.sample_snd):
            raise ValueError("configuration name conflicts with the sample file")
        stock_rom(args.rom)
        out = args.out.resolve()
        if out.exists():
            raise FileExistsError(out)
        nasm = resolve_nasm(args.nasm)
        with tempfile.TemporaryDirectory(prefix="mpc60-hello-") as tmp:
            work = Path(tmp).resolve()
            sys_file = assemble_sys(args.page, nasm, work, reserve_bytes=args.reserve_bytes,
                                    data_name=data_name, listing=args.debug_listing)
            files = {sys_name: sys_file}
            if args.tone:
                files[TONE_FILE] = make_tone()
            elif args.sample_wav:
                with args.sample_wav.open("rb") as stream:
                    files[TONE_FILE] = snd_from_wav(stream)
            elif args.sample_snd:
                files[TONE_FILE] = read_snd(args.sample_snd)
            if args.data_file:
                files[data_name] = read_data_file(args.data_file)
            image = fat12_image(files)
            if read_fat12(image) != files:
                raise ValueError("generated FAT12 readback disagrees with SYS")
            (work / "HELLO.IMG").write_bytes(image)
            make_hfe(work / "HELLO.IMG", work / "HELLO.HFE", args.hxcfe)
            artifacts = {
                f"{args.stem}.SYS": sys_file,
                f"{args.stem}.IMG": image,
                f"{args.stem}.HFE": (work / "HELLO.HFE").read_bytes(),
            }
            out.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="mpc60-media-", dir=out.parent) as staging:
                pending = Path(staging) / "media"
                pending.mkdir()
                for name, data in artifacts.items():
                    (pending / name).write_bytes(data)
                (pending / "SHA256SUMS.txt").write_text(
                    "".join(f"{sha256(data)}  {name}\n" for name, data in artifacts.items()),
                    encoding="ascii",
                )
                if args.debug_listing:
                    write_debug_listing(work, pending, sys_file, args.stem, args.reserve_bytes)
                if out.exists():
                    raise FileExistsError(out)
                pending.rename(out)
        print(f"Built and verified media in {out}")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Build failed: {error}\n")


if __name__ == "__main__":
    main()
