from hashlib import sha256
from pathlib import Path
from stat import S_IFLNK
from tempfile import TemporaryDirectory
from unittest import TestCase
from warnings import catch_warnings, simplefilter
from zipfile import ZipFile, ZipInfo

from tools.release import write_archive
from tools.verify_package import verify_package


VERSION = "0.2.0-rc10"
ROOT = f"MPC60-Dev-Tools-{VERSION}/"
COMMIT = "0123456789abcdef" * 2 + "01234567"
MEMBERS = {
    "VERSION.txt": (VERSION + "\n").encode(),
    "SOURCE-COMMIT.txt": (COMMIT + "\n").encode(),
    "README.md": b"Reviewed source\n",
}


class PackageVerificationTests(TestCase):
    def test_packager_archive_reports_version_identity_and_all_hashes(self):
        with TemporaryDirectory() as temporary:
            archive = Path(temporary) / "renamed download.zip"
            write_archive(archive, VERSION, MEMBERS)
            digest = sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(verify_package(archive, digest), {
                "version": VERSION,
                "source_commit": COMMIT,
                "archive_sha256": digest,
                "verified_files": 3,
            })
            with self.assertRaisesRegex(ValueError, "archive SHA-256"):
                verify_package(archive, "0" * 64)

    def test_checks_member_hashes_and_exact_manifest_coverage(self):
        with TemporaryDirectory() as temporary:
            base = Path(temporary) / "base.zip"
            write_archive(base, VERSION, MEMBERS)
            with ZipFile(base) as archive:
                files = {info.filename: archive.read(info) for info in archive.infolist()}
            actual = ROOT + "README.md"
            for label, edited, expected in (
                ("changed", {**files, actual: b"Changed contents"}, "checksum mismatch"),
                ("extra", {**files, ROOT + "extra.txt": b"Extra contents"}, "manifest coverage"),
                ("missing", {name: data for name, data in files.items() if name != actual}, "manifest coverage"),
            ):
                with self.subTest(label=label):
                    target = Path(temporary) / f"{label}.zip"
                    with ZipFile(target, "w") as archive:
                        for name, data in edited.items():
                            archive.writestr(name, data)
                    with self.assertRaisesRegex(ValueError, expected):
                        verify_package(target)

    def test_rejects_unsafe_and_ambiguous_archive_paths(self):
        with TemporaryDirectory() as temporary:
            for label, invalid, expected in (
                ("traversal", ROOT + "../outside.txt", "unsafe archive path"),
                ("backslash", ROOT + "docs\\page.md", "unsafe archive path"),
                ("case", ROOT + "readme.md", "duplicate archive path"),
                ("duplicate", ROOT + "README.md", "duplicate archive path"),
                ("symlink", ZipInfo(ROOT + "link"), "expected a regular file"),
            ):
                with self.subTest(label=label):
                    target = Path(temporary) / f"{label}.zip"
                    write_archive(target, VERSION, MEMBERS)
                    if isinstance(invalid, ZipInfo):
                        invalid.create_system = 3
                        invalid.external_attr = (S_IFLNK | 0o777) << 16
                    with ZipFile(target, "a") as archive, catch_warnings():
                        simplefilter("ignore", UserWarning)
                        archive.writestr(invalid, b"unexpected")
                    with self.assertRaisesRegex(ValueError, expected):
                        verify_package(target)

    def test_version_and_source_identity_agree_with_the_archive(self):
        with TemporaryDirectory() as temporary:
            target = Path(temporary) / "bad-version.zip"
            write_archive(target, VERSION, {**MEMBERS, "VERSION.txt": b"0.2.0-rc1\n"})
            with self.assertRaisesRegex(ValueError, "version does not match"):
                verify_package(target)
            target = Path(temporary) / "bad-commit.zip"
            write_archive(target, VERSION, {**MEMBERS, "SOURCE-COMMIT.txt": b"not-a-commit\n"})
            with self.assertRaisesRegex(ValueError, "source commit"):
                verify_package(target)
