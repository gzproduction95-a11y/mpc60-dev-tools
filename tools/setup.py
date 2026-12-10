"""Check MPC60 Tools dependencies and optionally install them."""

import argparse
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from tools.build import B5_BYTES, B5_SHA256, ROOT
from tools import emulator
from tools.hxc_setup import VERSION as HXC_VERSION, hxc_installed, install_hxc


MCP_REQUIREMENTS = ROOT / "requirements-mcp.txt"
HOST_TOOLS = ("nasm", "mame", "hxcfe")


def venv_python(root):
    launcher = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
    return root / launcher


def verify_mcp(python):
    if not python.is_file():
        return False
    package, version = MCP_REQUIREMENTS.read_text(encoding="ascii").strip().split("==")
    check = (
        "from importlib.metadata import version; import sys; "
        "from mcp.server.mcpserver import MCPServer; "
        "sys.exit(version(sys.argv[1]) != sys.argv[2])"
    )
    return subprocess.run(
        [str(python), "-I", "-c", check, package, version],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
    ).returncode == 0


def bootstrap(args):
    root = args.venv.resolve()
    python = venv_python(root)
    tools = {name: shutil.which(getattr(args, name)) for name in HOST_TOOLS}
    if getattr(args, "hxc_dir", None) is not None and args.hxcfe == "hxcfe":
        hxc_dir = args.hxc_dir.resolve()
        tools["hxcfe"] = tools["hxcfe"] or hxc_installed(hxc_dir)
        if tools["hxcfe"] is None and args.install_hxc:
            tools["hxcfe"] = install_hxc(hxc_dir, args.hxc_archive)
    if getattr(args, "install_host", False):
        packages = [name for name in ("nasm", "mame")
                    if tools[name] is None and getattr(args, name) == name]
        if packages:
            brew = shutil.which("brew")
            if brew is None:
                raise ValueError("Homebrew is unavailable; install NASM and MAME with your package manager")
            subprocess.run([brew, "install", *packages], stdout=sys.stderr, check=True, timeout=900)
            for name in packages:
                tools[name] = shutil.which(name)

    mcp_ready = verify_mcp(python)
    if args.install and not mcp_ready:
        if sys.version_info < (3, 10):
            raise ValueError("MCP requires Python 3.10 or later; run setup with that interpreter")
        if root.exists() and not (root / "pyvenv.cfg").is_file():
            raise ValueError(f"refusing to install into an existing non-venv path: {root}")
        if not python.is_file():
            subprocess.run([sys.executable, "-m", "venv", str(root)],
                           stdout=sys.stderr, check=True, timeout=90)
        command = [str(python), "-m", "pip", "install", "--disable-pip-version-check"]
        if args.wheelhouse:
            command.extend(("--no-index", "--find-links", str(args.wheelhouse.resolve())))
        subprocess.run(command + ["-r", str(MCP_REQUIREMENTS)],
                       stdout=sys.stderr, check=True, timeout=300)
        mcp_ready = verify_mcp(python)

    missing = [name for name, executable in tools.items() if executable is None]
    if not mcp_ready:
        missing.append("MCP environment")
    return {"host_tools": tools, "mcp_python": str(python), "missing": missing}


def input_identity(path, name, expected_size, digest, expected_hash):
    item = {"name": name, "expected_bytes": expected_size, "status": "missing"}
    try:
        if not path.is_file():
            return item
        size = path.stat().st_size
        item["bytes"] = size
        if size != expected_size:
            item["status"] = "wrong_size"
            return item
        with path.open("rb") as stream:
            data = stream.read(expected_size + 1)
        if len(data) != expected_size:
            item.update(bytes=len(data), status="wrong_size")
            return item
        algorithm = digest().name
        observed = digest(data).hexdigest()
        item[algorithm] = observed
        item[f"expected_{algorithm}"] = expected_hash
        item["status"] = "valid" if observed == expected_hash else f"wrong_{algorithm}"
    except OSError:
        item["status"] = "unreadable"
    return item


def check_rom_inputs(rom, support_roms):
    checks = []
    if rom is not None:
        checks.append(input_identity(rom, "combined Vimana 3.15B5", B5_BYTES, sha256, B5_SHA256))
    if support_roms is not None:
        for name, (size, expected) in emulator.SUPPORT_ROM_IDENTITIES.items():
            checks.append(input_identity(support_roms / name, name, size, sha1, expected))
    return checks


def add_setup_options(parser):
    for name in HOST_TOOLS:
        parser.add_argument("--" + name, default=name, help=f"path or executable name for {name}")
    parser.add_argument("--venv", type=Path, default=Path("local/mcp-venv"))
    parser.add_argument("--install", action="store_true", help="install pinned MCP into the selected venv")
    parser.add_argument("--install-host", action="store_true",
                        help="use Homebrew for missing NASM and MAME")
    parser.add_argument("--install-hxc", action="store_true",
                        help="install the pinned HxC CLI into a local directory on macOS")
    parser.add_argument("--hxc-dir", type=Path, default=Path("local") / f"hxcfe-{HXC_VERSION}")
    parser.add_argument("--hxc-archive", type=Path, help="use a local copy of the pinned upstream ZIP")
    parser.add_argument("--wheelhouse", type=Path, help="install MCP from local wheels without an index")


def check_setup_options(parser, args):
    if args.hxc_archive and not args.install_hxc:
        parser.error("--hxc-archive requires --install-hxc")
    if args.wheelhouse and not args.install:
        parser.error("--wheelhouse requires --install")


def require_rom_inputs(rom, support_roms):
    checks = check_rom_inputs(rom, support_roms)
    failures = [f"{item['name']}: {item['status']}" for item in checks if item["status"] != "valid"]
    if failures:
        raise ValueError("External ROM check failed: " + "; ".join(failures))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_setup_options(parser)
    parser.add_argument("--rom", type=Path, help="check a supplied combined stock ROM")
    parser.add_argument("--support-roms", type=Path, help="check the pinned MAME auxiliary ROM identities")
    args = parser.parse_args()
    check_setup_options(parser, args)
    inputs = check_rom_inputs(args.rom, args.support_roms)
    if any(item["status"] != "valid" for item in inputs):
        print(json.dumps({"rom_inputs": inputs}, indent=2))
        parser.exit(1, "ROM input checks failed. See docs/quickstart.md.\n")
    try:
        report = bootstrap(args)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Setup failed: {error}\n")
    if inputs:
        report["rom_inputs"] = inputs
    print(json.dumps(report, indent=2))
    if report["missing"]:
        parser.exit(1, "Missing dependencies. See docs/quickstart.md.\n")


if __name__ == "__main__":
    main()
