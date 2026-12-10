"""Install the pinned upstream macOS HxC command-line distribution."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile


VERSION = "2.16.13.1"
URL = ("https://github.com/jfdelnero/HxCFloppyEmulator/releases/download/"
       "HxCFloppyEmulator_V2_16_13_1/HxCFloppyEmulator_soft.zip")
ARCHIVE_SHA256 = "e83e361407893dcdab10cc2e169bf0504dfe3802360a902b01269b4585778091"
ARCHIVE_SIZE = 14168716
RELEASE_ROOT = "HxCFloppyEmulator_soft/HxCFloppyEmulator_Software"
DMG_MEMBER = f"{RELEASE_ROOT}/macOS/HxCFloppyEmulator.dmg"
LICENSE_FILES = ("COPYING", "COPYING_FULL")
CLI = Path("App/hxcfe")
CLI_FILES = (CLI, Path("Frameworks/libhxcfe.dylib"), Path("Frameworks/libusbhxcfe.dylib"))


def hxc_installed(destination):
    executable = destination / CLI
    if all((destination / file).is_file() for file in CLI_FILES):
        return shutil.which(str(executable))
    return None


def install_hxc(destination, archive=None):
    if sys.platform != "darwin":
        raise ValueError("automatic HxC setup is currently available on macOS")
    if destination.exists():
        raise FileExistsError(f"HxC install path exists: {destination}")
    if archive is None:
        with urlopen(URL, timeout=45) as source:
            data = source.read(ARCHIVE_SIZE + 1)
    else:
        with archive.open("rb") as source:
            data = source.read(ARCHIVE_SIZE + 1)
    if len(data) != ARCHIVE_SIZE or sha256(data).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("HxC archive SHA-256 or length differs from the pinned upstream asset")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="mpc60-hxc-", dir=destination.parent) as temporary:
        work = Path(temporary)
        contents = work / "cli"
        contents.mkdir()
        image = work / "hxc.dmg"
        with ZipFile(BytesIO(data)) as package:
            with package.open(DMG_MEMBER) as member, image.open("wb") as output:
                shutil.copyfileobj(member, output)
            for name in LICENSE_FILES:
                (contents / name).write_bytes(package.read(f"{RELEASE_ROOT}/{name}"))
        mount = work / "mounted"
        mount.mkdir()
        subprocess.run(["hdiutil", "attach", str(image), "-readonly", "-nobrowse",
                        "-mountpoint", str(mount)], check=True, timeout=90,
                       stdout=subprocess.DEVNULL)
        try:
            for file in CLI_FILES:
                target = contents / file
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(mount / "hxcfe_cmdline" / file, target)
        finally:
            subprocess.run(["hdiutil", "detach", str(mount)], check=True, timeout=30,
                           stdout=subprocess.DEVNULL)
        if hxc_installed(contents) is None:
            raise ValueError("upstream HxC CLI is incomplete or not executable")
        if destination.exists():
            raise FileExistsError(destination)
        contents.rename(destination)
    return str(destination / CLI)
