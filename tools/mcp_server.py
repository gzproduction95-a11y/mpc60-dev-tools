"""Run the MPC60 Tools local MCP server over stdio."""

import argparse
from pathlib import Path
import signal
from threading import RLock
from typing import Annotated, Any, Literal

from tools.control import Owner, RAM_READ_MAX, RAM_SIZE
from tools.emulator import add_driver_option


def main():
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.server.mcpserver.utilities.types import Image
    from pydantic import Field

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--support-roms", type=Path, required=True)
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--mame", default="mame")
    add_driver_option(parser)
    parser.add_argument("--lease", type=Path, help="shared startup lease when using shared MAME facilities")
    args = parser.parse_args()
    if args.media.suffix.lower() not in {".img", ".hfe"} or not args.media.is_file():
        parser.error("--media must name an existing IMG or HFE")
    owner = Owner(args)
    lock = RLock()
    server = MCPServer("MPC60 Tools")

    @server.tool(structured_output=True)
    def mpc60_start(
        expected_media_sha256: Annotated[str, Field(pattern=r"^[0-9a-fA-F]{64}$")] | None = None,
    ) -> dict[str, Any]:
        """Start MAME with a disposable disk copy; optionally require an exact media SHA-256."""
        with lock:
            try:
                return owner.start(expected_media_sha256=expected_media_sha256)
            except ValueError as exc:
                raise ToolError(str(exc)) from exc

    @server.tool(structured_output=True)
    def mpc60_status() -> dict[str, Any]:
        """Report whether this server's MAME child is running."""
        with lock:
            return owner.status()

    @server.tool(structured_output=True)
    def mpc60_observe() -> dict[str, Any]:
        """Read all eight LCD text rows from a fresh emulated frame."""
        with lock:
            return owner.request("observe")

    @server.tool(structured_output=True)
    def mpc60_read_ram(
        address: Annotated[int, Field(strict=True, ge=0, lt=RAM_SIZE)],
        length: Annotated[int, Field(strict=True, ge=1, le=RAM_READ_MAX)],
    ) -> dict[str, Any]:
        """Read 1–256 bytes of emulated main CPU RAM at a physical byte address; return hex."""
        with lock:
            try:
                return owner.read_ram(address, length)
            except ValueError as exc:
                raise ToolError(str(exc)) from exc

    @server.tool(structured_output=True)
    def mpc60_press(button: Literal["soft1", "soft2", "soft3", "soft4", "main", "play", "stop"]) -> dict[str, Any]:
        """Press and release one named front-panel button."""
        with lock:
            return owner.request(f"press {button}")

    @server.tool(structured_output=True)
    def mpc60_pad(
        pad: Literal["bass", "snare1", "snare2", "hihat", "tom1", "tom2", "tom3", "tom4",
                     "ride1", "ride2", "crash1", "crash2", "perc1", "perc2", "perc3", "perc4"],
    ) -> dict[str, Any]:
        """Press and release one named emulated drum pad."""
        with lock:
            return owner.request(f"pad {pad}")

    @server.tool(structured_output=True)
    def mpc60_log(
        stream: Literal["stdout", "error", "debug"] = "stdout",
        lines: Annotated[int, Field(strict=True, ge=1, le=100)] = 40,
    ) -> dict[str, Any]:
        """Read a bounded tail from a known log in the latest owned MAME run."""
        with lock:
            return owner.read_log(stream, lines)

    @server.tool(structured_output=True)
    def mpc60_wheel(steps: int) -> dict[str, Any]:
        """Move between one and sixteen emulated wheel steps in either direction."""
        if steps == 0 or abs(steps) > 16:
            raise ValueError("steps must be nonzero and between -16 and 16")
        with lock:
            return owner.request(f"wheel {steps}")

    @server.tool(structured_output=False)
    def mpc60_snapshot() -> Image:
        """Capture the emulated LCD as a PNG."""
        with lock:
            if not owner.status()["running"]:
                raise RuntimeError("MAME is stopped")
            folder = owner.directory / "snapshot"
            old = set(folder.glob("**/*.png"))
            result = owner.request("snapshot")
            new = set(folder.glob("**/*.png")) - old
            if result["outcome"] != "ok" or len(new) != 1:
                raise RuntimeError("MAME did not create a new PNG")
            return Image(path=next(iter(new)))

    @server.tool(structured_output=True)
    def mpc60_stop() -> dict[str, Any]:
        """Quit and reap this server's MAME child."""
        with lock:
            return owner.stop()

    def terminate(signum, _frame):
        raise SystemExit(128 + signum)

    previous = signal.signal(signal.SIGTERM, terminate)
    try:
        server.run()
    finally:
        signal.signal(signal.SIGTERM, previous)
        with lock:
            owner.close()


if __name__ == "__main__":
    main()
