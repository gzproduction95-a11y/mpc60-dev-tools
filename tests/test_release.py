from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from zipfile import ZipFile

from tools.media import SYS_NAME, fat12_image, mz_file
from tools.release import checked_media, checked_text, write_archive


class ReleaseTests(TestCase):
    def test_archive_has_a_manifest_and_refuses_an_existing_destination(self):
        with TemporaryDirectory() as temporary:
            target = Path(temporary) / "candidate.zip"
            write_archive(target, "0.2.0-rc1", {"README.md": b"test\n"})
            with ZipFile(target) as archive:
                self.assertIsNone(archive.testzip())
                manifest = archive.read("MPC60-Dev-Tools-0.2.0-rc1/SHA256SUMS.txt")
                self.assertTrue(manifest.endswith(b"  README.md\n"))
            with self.assertRaises(FileExistsError):
                write_archive(target, "0.2.0-rc1", {"README.md": b"replace"})

    def test_candidate_rejects_developer_paths_and_private_material(self):
        for text in (b"/" + b"Users/maintainer/private/boot.asm",
                     b"/" + b"private/tmp/scratch.bin", b"-----BEGIN " + b"PRIVATE KEY-----"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    checked_text(text, "README.md")

    def test_rejects_valid_sys_from_a_different_source_before_hfe_decode(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            hello = root / "hello"
            hello.mkdir()
            reviewed = mz_file(b"\x90" * 4)
            substituted = mz_file(b"\x91" * 4)
            (hello / "HELLO.SYS").write_bytes(substituted)
            (hello / "HELLO.IMG").write_bytes(fat12_image({SYS_NAME: substituted}))
            (hello / "HELLO.HFE").write_bytes(b"HFE fixture")
            (hello / "SHA256SUMS.txt").write_text("")
            with self.assertRaisesRegex(ValueError, "hello: SYS differs from reviewed assembly"):
                checked_media(root, b"", {"hello": reviewed}, b"")

    @skipUnless(shutil.which("git"), "Git is required for maintainer release checks")
    def test_source_identity_matches_reviewed_bytes(self):
        from tools.release import verify_source_commit

        with TemporaryDirectory() as temporary:
            root = Path(temporary)

            def git(*arguments):
                return subprocess.check_output(
                    ["git", "-C", str(root), *arguments],
                    stderr=subprocess.DEVNULL, text=True,
                ).strip()

            git("init", "--quiet")
            git("config", "user.name", "Release Test")
            git("config", "user.email", "release-test@example.invalid")
            (root / "README.md").write_text("reviewed\n")
            git("add", "--", "README.md")
            git("-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "fixture")
            commit = git("rev-parse", "HEAD")

            verify_source_commit(root, commit, {"README.md": b"reviewed\n"})
            for files in ({"README.md": b"working-tree edit\n"}, {"LICENSE": b"untracked\n"}):
                with self.subTest(files=files), self.assertRaisesRegex(ValueError, "does not match"):
                    verify_source_commit(root, commit, files)
            with self.assertRaisesRegex(ValueError, "not a Git commit"):
                verify_source_commit(root, "0" * 40, {"README.md": b"reviewed\n"})
