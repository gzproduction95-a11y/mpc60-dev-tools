"""Measure the assembled cold SYS without creating a disk image."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from tools.build import DEFAULT_PAGE, PAGE_RESERVATIONS, assemble_boot, assemble_page, resolve_nasm
from tools.media import BOOT_BODY_LIMIT, DATA_NAME, DEFAULT_DATA_FILENAME, MZ_HEADER_BYTES, config_dos_name


def measure(page, nasm, *, reserve_bytes=PAGE_RESERVATIONS[0], data_name=DATA_NAME):
    with tempfile.TemporaryDirectory(prefix="mpc60-measure-") as temporary:
        work = Path(temporary)
        page_bytes = assemble_page(page, nasm, work, reserve_bytes=reserve_bytes, data_name=data_name)
        payload = work / "page.bin"
        # Measure the fixed bootstrap with a small placeholder inside its normal boot limit.
        placeholder = bytes(4)
        payload.write_bytes(placeholder)
        bootstrap_bytes = len(assemble_boot(nasm, work, reserve_bytes)) - len(placeholder)
    body_bytes = bootstrap_bytes + page_bytes
    remaining = BOOT_BODY_LIMIT - body_bytes
    return {
        "page_bytes": page_bytes,
        "bootstrap_bytes": bootstrap_bytes,
        "body_bytes": body_bytes,
        "sys_bytes": body_bytes + MZ_HEADER_BYTES,
        "boot_body_limit": BOOT_BODY_LIMIT,
        "bytes_remaining": remaining,
        "lease_bytes": reserve_bytes,
        "fits_cold_sys": remaining >= 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=Path, default=DEFAULT_PAGE)
    parser.add_argument("--reserve-bytes", type=int, choices=PAGE_RESERVATIONS, default=PAGE_RESERVATIONS[0])
    parser.add_argument("--data-name", default=DEFAULT_DATA_FILENAME, help="compile-time configuration name")
    parser.add_argument("--nasm", default="nasm")
    args = parser.parse_args()
    try:
        result = measure(args.page, resolve_nasm(args.nasm), reserve_bytes=args.reserve_bytes,
                         data_name=config_dos_name(args.data_name))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Could not measure page: {error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["fits_cold_sys"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
