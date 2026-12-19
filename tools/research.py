"""Look up version-specific MPC60 research without starting a build or emulator."""

import argparse
import csv
import json
from pathlib import Path
import re

from tools.build import B5_BYTES, B5_SHA256, ROOT, sha256


DEFAULT_SYSTEM = "3.15b5"
# An index identifies observations. Only tools.build verifies a runnable target.
SYSTEMS = {
    DEFAULT_SYSTEM: (B5_SHA256, "native-functions.csv", "stock-b5.md"),
    "3.10e": ("951f1d702daa235e74a44246ab7a015b3acc41b42a5e47ddc19eec1faefa9c9f",
              "stock-310e.csv", "stock-310e.md"),
    "2.14": ("b283eaf6fd13892c15bd2d2081d9520c0a94d3333218ebaf431e9e593ce1a165",
             "stock-214.csv", "stock-214.md"),
}
EVIDENCE = ("ROM-SCOPED", "STATIC-CANDIDATE", "WRAPPER-OBSERVED",
            "CPU-OBSERVED", "MAME-STOCK", "MAME-PROBE", "MAME-PORT")
MAX_RESULTS = 512
ADDRESS_FIELDS = ("rom_address", "runtime_address")
TEXT_FIELDS = ("observed_role", "observed_inputs", "observed_return",
               "observed_effect_or_limit", "kind", "reference")


def profile(system):
    system = system.casefold()
    if system not in SYSTEMS:
        raise ValueError("unknown research system")
    digest, index, handbook = SYSTEMS[system]
    return {
        "system": system,
        "sha256": digest,
        "index": f"docs/research/{index}",
        "handbook": f"docs/research/{handbook}",
        "tools_runtime_supported": system == DEFAULT_SYSTEM,
    }


def identify(path):
    """Match the entire combined CPU image. Never save or upload input bytes."""
    with Path(path).open("rb") as stream:
        image = stream.read(B5_BYTES + 1)
    if len(image) != B5_BYTES:
        raise ValueError(f"expected a {B5_BYTES}-byte combined CPU ROM")
    digest = sha256(image)
    for system, (expected, _, _) in SYSTEMS.items():
        if digest == expected:
            return profile(system)
    raise ValueError("unknown combined ROM SHA-256, check version and byte lanes")


def physical_address(query):
    if ":" in query and not any(character.isspace() for character in query):
        parts = re.fullmatch(r"([0-9a-f]{1,4}):([0-9a-f]{1,4})", query)
        if not parts:
            raise ValueError("segment:offset must contain two 16-bit hexadecimal values")
        segment = int(parts[1], 16)
        offset = int(parts[2], 16)
        address = (segment << 4) + offset
    elif query.startswith("0x") or re.fullmatch(r"[0-9a-f]{5}", query):
        address = int(query, 16)
    else:
        return None
    if not 0 <= address <= 0xFFFFF:
        raise ValueError("address must fit the 20-bit physical address space")
    return f"{address:05X}"


def lookup(query, *, evidence=None, limit=20, system=DEFAULT_SYSTEM):
    selected = profile(system)
    query = query.strip().casefold()
    if not query:
        raise ValueError("enter a native address or a keyword")
    if evidence is not None and evidence not in EVIDENCE:
        raise ValueError("select an evidence label from the research index")
    if not 1 <= limit <= MAX_RESULTS:
        raise ValueError(f"limit must be between 1 and {MAX_RESULTS}")
    address = physical_address(query)
    with (ROOT / selected["index"]).open(encoding="utf-8", newline="") as stream:
        hits = []
        for row in csv.DictReader(stream):
            if evidence is not None and row["evidence"] != evidence:
                continue
            if address is None:
                matched = any(query in row.get(field, "").casefold() for field in TEXT_FIELDS)
            else:
                matched = any(address == row[field] for field in ADDRESS_FIELDS)
            if matched:
                hits.append(row)
    # Keep the original B5 result shape for scripts that compare it exactly.
    result = {"total": len(hits), "matches": hits[:limit]}
    if selected["system"] != DEFAULT_SYSTEM:
        result.update(selected)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", help="hex address, segment:offset or keyword")
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--system", type=str.casefold, choices=SYSTEMS,
                        help="select an index (default: 3.15b5)")
    select.add_argument("--rom", type=Path, help="identify a local combined ROM and select its index")
    parser.add_argument("--evidence", choices=EVIDENCE)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.query is None and (not (args.system or args.rom) or args.evidence or args.limit is not None):
        parser.error("enter a query, or use --rom or --system alone for the profile")
    try:
        selected = identify(args.rom) if args.rom else profile(args.system or DEFAULT_SYSTEM)
        if args.query is None:
            result = selected
        else:
            result = lookup(args.query, evidence=args.evidence, system=selected["system"],
                            limit=20 if args.limit is None else args.limit)
            if args.rom or args.system:
                result.update(selected)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Research lookup failed: {error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
