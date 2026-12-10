"""Query the stock B5 research index by native address or keyword."""

import argparse
import csv
import json
import re

from tools.build import ROOT


INDEX = ROOT / "docs/research/native-functions.csv"
EVIDENCE = ("ROM-SCOPED", "STATIC-CANDIDATE", "WRAPPER-OBSERVED")
MAX_RESULTS = 512
ADDRESS_FIELDS = ("rom_address", "runtime_address")
TEXT_FIELDS = ("observed_role", "observed_inputs", "observed_return", "observed_effect_or_limit")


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
        raise ValueError("address must fit the B5 physical address space")
    return f"{address:05X}"


def lookup(query, *, evidence=None, limit=20):
    query = query.strip().casefold()
    if not query:
        raise ValueError("enter a native address or a keyword")
    if evidence is not None and evidence not in EVIDENCE:
        raise ValueError("select an evidence label from the research index")
    if not 1 <= limit <= MAX_RESULTS:
        raise ValueError(f"limit must be between 1 and {MAX_RESULTS}")
    address = physical_address(query)
    with INDEX.open(encoding="utf-8", newline="") as stream:
        hits = []
        for row in csv.DictReader(stream):
            if evidence is not None and row["evidence"] != evidence:
                continue
            if address is None:
                matched = any(query in row[field].casefold() for field in TEXT_FIELDS)
            else:
                matched = any(address == row[field] for field in ADDRESS_FIELDS)
            if matched:
                hits.append(row)
    return {"total": len(hits), "matches": hits[:limit]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="hex ROM/runtime address, segment:offset or keyword")
    parser.add_argument("--evidence", choices=EVIDENCE)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    try:
        result = lookup(args.query, evidence=args.evidence, limit=args.limit)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Research lookup failed: {error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
