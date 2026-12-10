"""Inspect a Tools SYS, IMG or HFE without starting MAME or writing a disk."""

import argparse
import json
from pathlib import Path

from tools.build import sha256
from tools.media import cold_sys_body, read_fat12
from tools.verify_hfe_roundtrip import decode_hfe


def file_details(name, data):
    details = {"name": name, "bytes": len(data), "sha256": sha256(data)}
    if name.upper().endswith(".SYS"):
        details["body_bytes"] = len(cold_sys_body(data))
    return details


def disk_name(raw_name):
    base = raw_name[:8].decode("ascii").rstrip()
    extension = raw_name[8:].decode("ascii").rstrip()
    return f"{base}.{extension}" if extension else base


def inspect(path):
    kind = path.suffix.lower()
    if kind not in (".sys", ".img", ".hfe"):
        raise ValueError("select a Tools .SYS, .IMG or .HFE file")
    data = path.read_bytes()
    report = {"format": kind[1:], **file_details(path.name, data)}
    if kind == ".sys":
        return report
    if kind == ".hfe":
        disk = decode_hfe(data, generic_dd=True)
    else:
        disk = data
    files = read_fat12(disk)
    report["img_sha256"] = sha256(disk)
    report["files"] = [file_details(disk_name(name), payload) for name, payload in files.items()]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path, help="Tools SYS, IMG or HFE to inspect")
    args = parser.parse_args()
    try:
        report = inspect(args.media)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Media inspection failed: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
