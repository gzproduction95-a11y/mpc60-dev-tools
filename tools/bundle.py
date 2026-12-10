"""Build verified demo media for MPC60 Tools."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from tools.build import PAGE_RESERVATIONS, ROOT

CORE_EXAMPLES = ("hello", "audition")
EXAMPLES = {
    "hello": (),
    "audition": ("--tone",),
    "input": (),
    "graphics": (),
    "resident": (),
    "state": (),
    "midi": (),
    "file": ("--data-file", str(ROOT / "examples/file/TOOLDATA.TXT")),
}



def example_reservation(name):
    return PAGE_RESERVATIONS[1] if name == "graphics" else PAGE_RESERVATIONS[0]


def tool_path(name):
    executable = shutil.which(name)
    if executable is None:
        raise ValueError(f"executable not found: {name}")
    return str(Path(executable).resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--hxcfe", default="hxcfe")
    parser.add_argument("--nasm", default="nasm")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--all-examples", action="store_true", help="include every bundled template")
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists():
        parser.exit(1, f"Output already exists: {out}\n")

    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, "-B", "-m", "tools.build", "--rom", str(args.rom.resolve()),
                   "--hxcfe", tool_path(args.hxcfe), "--nasm", tool_path(args.nasm)]
        with TemporaryDirectory(prefix="mpc60-bundle-", dir=out.parent) as temporary:
            base = Path(temporary) / "examples"
            for name in EXAMPLES if args.all_examples else CORE_EXAMPLES:
                page = ROOT / "examples" / name / "page.asm"
                subprocess.run(command + ["--out", str(base / name), "--page", str(page),
                                          "--reserve-bytes", str(example_reservation(name)),
                                          *EXAMPLES[name]], cwd=ROOT, check=True, timeout=100)
            if out.exists():
                raise FileExistsError(out)
            base.rename(out)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Bundle failed: {error}\n")
    print(f"Built and verified examples in {out}")


if __name__ == "__main__":
    main()
