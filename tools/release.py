"""Build a deterministic review ZIP from an explicit MPC60 Dev Tools allowlist."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools.build import ROOT, assemble_sys, resolve_nasm, sha256, stock_rom
from tools.bundle import EXAMPLES, example_reservation
from tools.media import DATA_NAME, SYS_NAME, cold_sys_body, fat12_image, read_data_file
from tools.sample import TONE_FILE, make_tone
from tools.verify_hfe_roundtrip import decode_hfe
from tools.verify_package import COMMIT_PATTERN, VERSION_PATTERN


PUBLIC_DOCS = (
    "acceptance.md", "agent-guide.md", "api.md", "audition.md", "compatibility.md",
    "first-run.md", "first-run.zh-CN.md", "debugging.md",
    "hardware-acceptance.md", "hello-contract.md", "mcp.md", "page-development.md",
    "provenance.md", "github-release-copy.md", "quickstart.md", "research.md", "research/native-functions.csv",
    "research/stock-b5.md", "research/systems.md",
    "research/stock-310e.md", "research/stock-310e.zh-CN.md", "research/stock-310e.csv",
    "research/stock-214.md", "research/stock-214.zh-CN.md", "research/stock-214.csv",
    "research/timing-correct.csv", "troubleshooting.md", "validation.md",
)
PUBLIC_RUNTIME = ("audition", "disk", "graphics", "midi", "state", "ui")
PUBLIC_TOOLS = (
    "build.py", "bundle.py", "check_examples.py", "control.lua", "control.py", "debug_headless.lua", "debug_mame.py", "emulator.py",
    "hello_smoke.lua", "hxc_setup.py", "inspect_media.py", "mcp_config.py", "measure.py", "mcp_server.py", "media.py", "release.py",
    "onboard.py", "research.py", "romprep.py", "run_scenario.py", "sample.py", "setup.py", "smoke.py",
    "verify_hfe_roundtrip.py", "verify_package.py",
)
PUBLIC_TESTS = (
    "mcp_live.py", "test_build.py", "test_check_examples.py", "test_control.py", "test_mcp_config.py", "test_media.py",
    "test_release.py", "test_research.py", "test_romprep.py", "test_sample.py", "test_setup.py",
    "test_debug_mame.py", "test_onboard.py",
    "test_run_scenario.py", "test_verify_package.py",
)
EXAMPLE_INPUTS = (
    "examples/hello/boot.asm", "examples/file/TOOLDATA.TXT", "examples/state/notes.asm",
    "examples/audition/voice-state.asm",
    "examples/project-template/Makefile", "examples/project-template/README.md",
    "examples/project-template/scenario.json", "examples/project-template/debug-reset.mame",
)
MEDIA_NAMES = ("HELLO.SYS", "HELLO.IMG", "HELLO.HFE", "SHA256SUMS.txt")

NONPUBLIC = re.compile(
    rb"/" rb"Users/|/" rb"private/tmp/|\.codex/" rb"worktrees|BEGIN [A-Z ]*PRIVATE KEY",
    re.I,
)


def checked_text(data, label):
    data.decode("utf-8")
    if NONPUBLIC.search(data):
        raise ValueError(f"local or private content marker in {label}")
    return data


def read_member(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular release input: {path}")
    return path.read_bytes()


def source_members():
    names = ("README.md", "README.zh-CN.md", "requirements-mcp.txt", *EXAMPLE_INPUTS,
             *(f"docs/{name}" for name in PUBLIC_DOCS),
             *(f"runtime/b5_{name}.inc" for name in PUBLIC_RUNTIME),
             *(f"tools/{name}" for name in PUBLIC_TOOLS),
             *(f"tests/{name}" for name in PUBLIC_TESTS),
             *(f"examples/{name}/page.asm" for name in EXAMPLES))
    if (ROOT / "LICENSE").is_file():
        names += ("LICENSE",)
    return {name: checked_text(read_member(ROOT / name), name) for name in names}


def verify_source_commit(root, commit, files):
    git = ["git", "-C", str(root)]
    target = subprocess.run([*git, "cat-file", "-t", commit],
                            capture_output=True, timeout=15)
    if target.returncode or target.stdout != b"commit\n":
        raise ValueError(f"release source {commit} is not a Git commit")
    for name, data in files.items():
        tracked = subprocess.run([*git, "show", f"{commit}:{name}"],
                                 capture_output=True, timeout=15)
        if tracked.returncode or tracked.stdout != data:
            raise ValueError(f"{name} does not match release source {commit}")


def assemble_reviewed_examples(files, nasm):
    with TemporaryDirectory(prefix="mpc60-reviewed-") as temporary:
        root = Path(temporary).resolve()
        source = root / "source"
        work = root / "assemble"
        work.mkdir()
        for name, data in files.items():
            if name.endswith((".asm", ".inc")) or name == "examples/file/TOOLDATA.TXT":
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        programs = {}
        for name in EXAMPLES:
            programs[name] = assemble_sys(
                source / "examples" / name / "page.asm", nasm, work,
                reserve_bytes=example_reservation(name), source_root=source,
            )
        return programs, read_data_file(source / "examples/file/TOOLDATA.TXT")


def checked_media(folder, rom, reviewed_programs, configuration):
    result = {}
    for name in EXAMPLES:
        path = folder / name
        disk = {file: read_member(path / file) for file in MEDIA_NAMES}
        sys_file = disk["HELLO.SYS"]
        cold_sys_body(sys_file)
        if sys_file != reviewed_programs[name]:
            raise ValueError(f"{name}: SYS differs from reviewed assembly")
        expected = {SYS_NAME: sys_file}
        if name == "audition":
            expected[TONE_FILE] = make_tone()
        if name == "file":
            expected[DATA_NAME] = configuration
        if disk["HELLO.IMG"] != fat12_image(expected):
            raise ValueError(f"{name}: image data differs from the authorized files or layout")
        hashes = "".join(f"{sha256(disk[file])}  {file}\n" for file in MEDIA_NAMES[:3])
        if disk["SHA256SUMS.txt"] != hashes.encode("ascii"):
            raise ValueError(f"{name}: media checksum mismatch")
        for data in expected.values():
            for offset in range(len(data) - 63):
                window = data[offset:offset + 64]
                if len(set(window)) >= 12 and window in rom:
                    raise ValueError(f"{name}: payload matches part of the original ROM")
        try:
            if decode_hfe(disk["HELLO.HFE"], generic_dd=True) != disk["HELLO.IMG"]:
                raise ValueError("HFE payload differs from IMG")
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
        result.update({f"media/{name}/{file}": data for file, data in disk.items()})
    return result


def write_archive(destination, version, files):
    prefix = f"MPC60-Dev-Tools-{version}/"
    payload = {**files, "SHA256SUMS.txt": "".join(
        f"{sha256(data)}  {name}\n" for name, data in sorted(files.items())
    ).encode("ascii")}
    with TemporaryDirectory(prefix="mpc60-release-", dir=destination.parent) as temporary:
        output = Path(temporary) / "release.zip"
        with ZipFile(output, "w", compression=ZIP_DEFLATED) as package:
            for name, data in sorted(payload.items()):
                if Path(name).is_absolute() or ".." in Path(name).parts:
                    raise ValueError(f"unsafe release path: {name}")
                entry = ZipInfo(prefix + name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                package.writestr(entry, data, compress_type=ZIP_DEFLATED)
        with ZipFile(output) as package:
            if package.testzip() is not None:
                raise ValueError("archive failed ZIP readback")
            for name, data in payload.items():
                if package.read(prefix + name) != data:
                    raise ValueError(f"archive readback differs for {name}")
        os.link(output, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True, help="full source Git commit ID")
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--media", type=Path, required=True, help="output of tools.bundle --all-examples")
    parser.add_argument("--nasm", default="nasm", help="NASM executable for source reproduction")
    parser.add_argument("--receipt", type=Path, action="append", default=[], help="reviewed JSON result")
    parser.add_argument("--out", type=Path, required=True, help="new ZIP path")
    args = parser.parse_args()
    try:
        if not re.fullmatch(VERSION_PATTERN, args.version):
            raise ValueError("use a numeric version optionally followed by -rcN")
        if not re.fullmatch(COMMIT_PATTERN, args.commit):
            raise ValueError("use a full lowercase Git commit ID")
        files = source_members()
        verify_source_commit(ROOT, args.commit, files)
        if "-rc" not in args.version and "LICENSE" not in files:
            raise ValueError("a non-candidate release requires a LICENSE")
        rom = stock_rom(args.rom)
        programs, configuration = assemble_reviewed_examples(files, resolve_nasm(args.nasm))
        files.update(checked_media(args.media, rom, programs, configuration))
        for path in args.receipt:
            name = f"evidence/{path.name}"
            if not re.fullmatch(r"[a-z0-9-]+\.json", path.name) or name in files:
                raise ValueError(f"invalid or duplicate receipt name: {path.name}")
            receipt = checked_text(read_member(path), path.name)
            if not isinstance(json.loads(receipt), dict):
                raise ValueError(f"expected a JSON object in {path.name}")
            files[name] = receipt
        files["SOURCE-COMMIT.txt"] = (args.commit + "\n").encode("ascii")
        files["VERSION.txt"] = (args.version + "\n").encode("ascii")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_archive(args.out, args.version, files)
        print(f"{sha256(args.out.read_bytes())}  {args.out}")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Release failed: {error}\n")


if __name__ == "__main__":
    main()
