"""Verify the complete MPC60 Dev Tools release ZIP without extracting it."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from stat import S_IFMT, S_IFREG
from zipfile import BadZipFile, ZipFile


VERSION_PATTERN = r"[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?"
SHA256_PATTERN = r"[0-9a-f]{64}"
COMMIT_PATTERN = r"[0-9a-f]{40}"
PATH_COMPONENT = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")
MANIFEST = "SHA256SUMS.txt"


def stream_sha256(stream):
    digest = sha256()
    for chunk in iter(lambda: stream.read(128 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def archive_members(archive):
    roots = set()
    members = {}
    folded_paths = set()
    for info in archive.infolist():
        root, separator, path = info.orig_filename.partition("/")
        parts = path.split("/")
        if not separator or not all(
            PATH_COMPONENT.fullmatch(part) and not part.endswith(".") for part in parts
        ):
            raise ValueError(f"unsafe archive path: {info.orig_filename!r}")
        if S_IFMT(info.external_attr >> 16) not in (0, S_IFREG):
            raise ValueError(f"expected a regular file: {info.orig_filename}")
        folded = path.casefold()
        if folded in folded_paths:
            raise ValueError(f"duplicate archive path: {path}")
        roots.add(root)
        members[path] = info
        folded_paths.add(folded)
    if len(roots) != 1:
        raise ValueError("expected one MPC60 Dev Tools archive root")
    root = roots.pop()
    match = re.fullmatch(rf"MPC60-(?:Dev-)?Tools-({VERSION_PATTERN})", root)
    if not match:
        raise ValueError(f"invalid MPC60 Dev Tools archive root: {root!r}")
    for path in folded_paths:
        parent, separator, _ = path.rpartition("/")
        while separator:
            if parent in folded_paths:
                raise ValueError(f"archive file also used as a directory: {parent}")
            parent, separator, _ = parent.rpartition("/")
    return match[1], members


def metadata(archive, members, name, limit):
    info = members.get(name)
    if info is None or info.file_size > limit:
        raise ValueError(f"missing or oversized archive metadata: {name}")
    return archive.read(info).decode("ascii")


def verify_manifest(archive, members):
    contents = metadata(archive, members, MANIFEST, 64 * 1024)
    hashes = {}
    for line in contents.splitlines():
        digest, separator, name = line.partition("  ")
        if not separator or not name or not re.fullmatch(SHA256_PATTERN, digest):
            raise ValueError("invalid archive checksum manifest line")
        if name in hashes:
            raise ValueError(f"duplicate checksum manifest path: {name}")
        hashes[name] = digest
    if hashes.keys() != (members.keys() - {MANIFEST}):
        raise ValueError("archive manifest coverage differs from the ZIP file list")
    for name, digest in hashes.items():
        with archive.open(members[name]) as stream:
            if stream_sha256(stream) != digest:
                raise ValueError(f"checksum mismatch: {name}")
    return len(hashes)


def verify_package(path, expected_sha256=None):
    if expected_sha256 is not None:
        expected_sha256 = expected_sha256.lower()
        if not re.fullmatch(SHA256_PATTERN, expected_sha256):
            raise ValueError("expected SHA-256 must contain 64 hexadecimal digits")
    with path.open("rb") as stream:
        actual_sha256 = stream_sha256(stream)
        if expected_sha256 is not None and actual_sha256 != expected_sha256:
            raise ValueError("archive SHA-256 differs from the expected digest")
        with ZipFile(stream) as archive:
            version, members = archive_members(archive)
            count = verify_manifest(archive, members)
            if metadata(archive, members, "VERSION.txt", 64) != version + "\n":
                raise ValueError("version does not match the archive root")
            commit = metadata(archive, members, "SOURCE-COMMIT.txt", 64)
            if not re.fullmatch(COMMIT_PATTERN + "\n", commit):
                raise ValueError("invalid source commit identity in the archive")
    return {
        "version": version,
        "source_commit": commit[:-1],
        "archive_sha256": actual_sha256,
        "verified_files": count,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="MPC60 Dev Tools release ZIP")
    parser.add_argument("--sha256", help="expected SHA-256 from a trusted release record")
    args = parser.parse_args()
    try:
        report = verify_package(args.package, args.sha256)
    except (OSError, ValueError, RuntimeError, BadZipFile) as error:
        parser.exit(1, f"Package verification failed: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
