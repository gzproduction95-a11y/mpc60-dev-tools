"""Combine user-supplied stock B5 EPROM dumps into the verified build input."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.build import B5_BYTES, sha256, verify_stock_rom
from tools.emulator import MAME_LANES


def combine(parts, output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(output)
    image = bytearray(B5_BYTES)
    for lane_file, start, end, lane in MAME_LANES:
        chip = Path(lane_file).suffix[1:]
        size = (end - start) // 2
        with parts[chip].open("rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size:
            raise ValueError(f"{chip.upper()} requires a {size}-byte dump")
        image[start + lane:end:2] = data
    verify_stock_rom(image)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="mpc60-rom-", dir=output.parent) as temporary:
        staged = Path(temporary) / "stock.bin"
        staged.touch(mode=0o600)
        staged.write_bytes(image)
        os.link(staged, output)
    return {"bytes": len(image), "sha256": sha256(image)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for chip in ("ic2", "ic3", "ic4", "ic5"):
        parser.add_argument("--" + chip, type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new local combined ROM path")
    args = parser.parse_args()
    parts = {chip: getattr(args, chip) for chip in ("ic2", "ic3", "ic4", "ic5")}
    try:
        result = combine(parts, args.out)
    except (OSError, ValueError) as error:
        parser.exit(1, f"ROM preparation failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
