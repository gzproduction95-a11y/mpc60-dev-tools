"""One isolated MAME child with serial named controls, used by the MCP server."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
from tempfile import mkdtemp
import time
from uuid import uuid4

from tools.build import ROOT, sha256, stock_rom
from tools.emulator import mame_command, resolve_mame, write_roms


RAM_SIZE = 0x80000
RAM_READ_MAX = 256
LOG_NAMES = {"stdout": "stdout.txt", "error": "error.log", "debug": "debug.log"}
LOG_TAIL_BYTES = 8192


BUTTONS = ("soft1", "soft2", "soft3", "soft4", "main", "play", "stop")


@contextmanager
def startup_lease(path):
    """Use the shared lease only when the operator supplies the shared path."""
    if path is None:
        yield
        return
    token = json.dumps({"schema": "mpc60-global-startup-lease-v1", "pid": os.getpid(),
                        "candidate_id": "TOOLS-MCP", "nonce": uuid4().hex,
                        "guest_launch_limit": 1})
    with path.open("x") as file:
        file.write(token)
    try:
        yield
    finally:
        if path.read_text() == token:
            path.unlink()


class Owner:
    def __init__(self, args):
        self.args = args
        self.process = None
        self.directory = None
        self.lease = None
        self.exit_code = None

    def status(self):
        code = self.process.poll() if self.process is not None else None
        if code is not None:
            self.close()
        return {"running": self.process is not None, "exit_code": self.exit_code,
                "run": str(self.directory) if self.directory else None,
                "pid": self.process.pid if self.process is not None else None}

    def start(self, *, expected_media_sha256=None):
        if self.status()["running"]:
            raise RuntimeError("MAME is already running")
        rom = stock_rom(self.args.rom)
        executable = resolve_mame(self.args.mame)
        media = self.args.media.read_bytes()
        media_sha256 = sha256(media)
        if expected_media_sha256 is not None and media_sha256 != expected_media_sha256.lower():
            raise ValueError("media SHA-256 differs from the requested disk")
        self.args.runs.mkdir(parents=True, exist_ok=True)
        self.directory = Path(mkdtemp(prefix="mpc60-", dir=self.args.runs)).resolve()
        disk = self.directory / ("media" + self.args.media.suffix.lower())
        disk.write_bytes(media)
        self.disk = disk
        self.disk_sha = media_sha256
        write_roms(self.directory, rom, self.args.support_roms)
        command = mame_command(executable, self.directory, disk, ROOT / "tools/control.lua",
                               seconds=180, realtime=True, driver=self.args.driver)
        lease = startup_lease(self.args.lease)
        lease.__enter__()
        self.lease = lease
        try:
            with (self.directory / "stdout.txt").open("wb") as log:
                self.process = subprocess.Popen(command, cwd=self.directory, stdout=log,
                                                stderr=subprocess.STDOUT,
                                                env={**os.environ, "SDL_VIDEODRIVER": "dummy"})
            self.sequence = 1
            self.exit_code = None
            observation = self.request("observe", timeout=25)
            return {**observation, "media_sha256": self.disk_sha, "driver": self.args.driver}
        except BaseException:
            self.close()
            raise

    def read_log(self, stream, lines):
        if stream not in LOG_NAMES or not 1 <= lines <= 100:
            raise ValueError("select a known log and 1 to 100 lines")
        if self.directory is None:
            return {"stream": stream, "pending": True, "lines": []}
        try:
            with (self.directory / LOG_NAMES[stream]).open("rb") as log:
                size = log.seek(0, os.SEEK_END)
                log.seek(max(0, size - LOG_TAIL_BYTES))
                data = log.read(LOG_TAIL_BYTES)
        except FileNotFoundError:
            return {"stream": stream, "pending": True, "lines": []}
        text = data.decode("utf-8", errors="replace").splitlines()
        return {"stream": stream, "pending": False, "lines": text[-lines:]}

    def read_ram(self, address, length):
        if type(address) is not int or type(length) is not int:
            raise ValueError("address and length must be integers")
        if not 1 <= length <= RAM_READ_MAX or not 0 <= address <= RAM_SIZE - length:
            raise ValueError("read must be 1 to 256 bytes entirely inside main RAM")
        reply = self.request(f"read_ram {address} {length}", data_bytes=length)
        if reply["outcome"] != "ok":
            raise RuntimeError("MAME declined the RAM read")
        return {"address": address, "length": length, "frame": reply["frame"],
                "data_hex": reply["data_hex"]}

    def request(self, command, *, timeout=8, data_bytes=0):
        if not self.status()["running"]:
            raise RuntimeError("MAME is stopped")
        work = self.directory
        identifier = self.sequence
        request = work / f"request-{identifier}"
        temporary = request.with_suffix(".tmp")
        response = work / f"reply-{identifier}"
        temporary.write_text(command + "\n", encoding="ascii")
        temporary.replace(request)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if response.is_file():
                lines = response.read_text(encoding="ascii").splitlines()
                has_data = bool(data_bytes and lines and lines[0] == "ok")
                expected_lines = 11 if has_data else 10
                if len(lines) != expected_lines or not lines[1].isdigit() or any(
                    len(line) != 40 for line in lines[2:10]
                ):
                    self.close()
                    raise RuntimeError("Malformed MAME reply")
                result = {"outcome": lines[0], "frame": int(lines[1]), "lcd": lines[2:10]}
                if has_data:
                    data_hex = lines[10]
                    if len(data_hex) != data_bytes * 2 or any(
                        digit not in "0123456789abcdef" for digit in data_hex
                    ):
                        self.close()
                        raise RuntimeError("Malformed MAME RAM data")
                    result["data_hex"] = data_hex
                self.sequence += 1
                return result
            if self.process.poll() is not None:
                self.close()
                raise RuntimeError("MAME exited before acknowledging request")
            time.sleep(0.03)
        self.close()
        raise TimeoutError("MAME did not acknowledge request; owner stopped")

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)
            self.exit_code = self.process.returncode
            self.process = None
        if self.lease is not None:
            self.lease.__exit__(None, None, None)
            self.lease = None

    def stop(self):
        if not self.status()["running"]:
            return {"stopped": True}
        try:
            reply = self.request("exit")
            if self.process.wait(timeout=4) != 0 or reply["outcome"] != "ok":
                raise RuntimeError("MAME did not exit cleanly")
            return {**reply, "stopped": True,
                    "media_unchanged": sha256(self.disk.read_bytes()) == self.disk_sha}
        finally:
            self.close()
