"""Opt-in MCP stdio integration test against an independently supplied B5 ROM."""

import argparse
import asyncio
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client as client


async def run(args):
    params = StdioServerParameters(
        command=sys.executable, cwd=str(Path(__file__).resolve().parents[1]),
        args=["-B", "-m", "tools.mcp_server", "--rom", str(args.rom),
              "--support-roms", str(args.support_roms), "--media", str(args.media),
              "--runs", str(args.runs), "--mame", args.mame, "--driver", args.driver],
        env={**os.environ},
    )
    async with client(params) as (receive, send):
        async with ClientSession(receive, send) as session:
            await session.initialize()

            async def call(name, **kwargs):
                result = await session.call_tool(name, kwargs)
                if result.is_error:
                    raise AssertionError((name, result.content))
                return result.structured_content

            listed = {tool.name for tool in (await session.list_tools()).tools}
            assert listed == {
                "mpc60_log", "mpc60_observe", "mpc60_pad", "mpc60_press", "mpc60_read_ram", "mpc60_snapshot",
                "mpc60_start", "mpc60_status", "mpc60_stop", "mpc60_wheel",
            }, listed
            assert not (await call("mpc60_status"))["running"]
            assert (await call("mpc60_log", lines=1))["pending"]
            if args.schema_only:
                print(json.dumps({"status":"PASS", "tools":sorted(listed), "scope":"stdio only"}))
                return
            expected_media = sha256(args.media.read_bytes()).hexdigest()
            wrong_media = await session.call_tool("mpc60_start", {"expected_media_sha256": "0" * 64})
            assert wrong_media.is_error
            assert "media SHA-256 differs" in wrong_media.content[0].text
            assert not (await call("mpc60_status"))["running"]
            initial = await call("mpc60_start", expected_media_sha256=expected_media)
            assert initial["outcome"] == "ok" and initial["media_sha256"] == expected_media
            assert initial["driver"] == args.driver
            async def await_screen(text, cancel_scsi=False, different=None):
                for _ in range(75):
                    view = await call("mpc60_observe")
                    if text in "\n".join(view["lcd"]) and view["lcd"][2].strip() != different:
                        return view
                    if cancel_scsi and "Searching SCSI" in view["lcd"][7] and "<Cancel>" in view["lcd"][7]:
                        assert (await call("mpc60_press", button="soft4"))["outcome"] == "ok"
                        cancel_scsi = False
                    await asyncio.sleep(0.2)
                raise AssertionError(("screen condition timed out", text, view))

            await await_screen(args.title)
            if not args.disconnect:
                row = await call("mpc60_read_ram", address=0x4624, length=40)
                assert row["address"] == 0x4624 and row["length"] == 40
                assert bytes.fromhex(row["data_hex"]).startswith(args.title.encode("ascii"))
                edge = await call("mpc60_read_ram", address=0x7FFFF, length=1)
                assert len(bytes.fromhex(edge["data_hex"])) == 1
                block = await call("mpc60_read_ram", address=0x4624, length=256)
                assert block["data_hex"].startswith(row["data_hex"])
                assert len(bytes.fromhex(block["data_hex"])) == 256
                for address, length in ((0x7FFFF, 2), (0xC0000, 1), (-1, 1), (0, 0), (0, 257)):
                    rejected = await session.call_tool("mpc60_read_ram", {"address": address, "length": length})
                    assert rejected.is_error, (address, length, rejected)
                assert (await call("mpc60_status"))["running"]
            if args.disconnect:
                pid = (await call("mpc60_status"))["pid"]
            else:
                assert (await call("mpc60_press", button="soft1"))["outcome"] == "ok"
                await await_screen("SOFT 1 RECEIVED")
                status_row = await call("mpc60_read_ram", address=0x4674, length=40)
                assert bytes.fromhex(status_row["data_hex"]).startswith(b"SOFT 1 RECEIVED")
                snapshot = await session.call_tool("mpc60_snapshot", {})
                assert not snapshot.is_error, snapshot.content
                images = [item for item in snapshot.content if item.type == "image"]
                assert len(images) == 1 and base64.b64decode(images[0].data).startswith(b"\x89PNG")
                wheel_messages = set()
                for steps in (2, -1):
                    assert (await call("mpc60_wheel", steps=steps))["outcome"] == "ok"
                    if args.input_demo:
                        view = await await_screen("WHEEL OR PLUS/MINUS", different=next(iter(wheel_messages), None))
                        wheel_messages.add(view["lcd"][2].strip())
                if args.input_demo:
                    assert wheel_messages == {"WHEEL OR PLUS/MINUS: PLUS", "WHEEL OR PLUS/MINUS: MINUS"}
                    before = await call("mpc60_read_ram", address=0x89C8, length=1)
                    assert (await call("mpc60_pad", pad="perc4"))["outcome"] == "ok"
                    first = await call("mpc60_read_ram", address=0x89C8, length=1)
                    await await_screen("PAD ORDINAL: 0F")
                    assert (await call("mpc60_pad", pad="snare1"))["outcome"] == "ok"
                    second = await call("mpc60_read_ram", address=0x89C8, length=1)
                    await await_screen("PAD ORDINAL: 01")
                    assert first["data_hex"] != second["data_hex"], (before, first, second)
                    assert all(0 <= int(snapshot["data_hex"], 16) < 16
                               for snapshot in (first, second)), (first, second)
                    invalid = await session.call_tool("mpc60_pad", {"pad": "unknown"})
                    assert invalid.is_error
                    log = await call("mpc60_log", stream="error", lines=3)
                    assert not log["pending"] and 1 <= len(log["lines"]) <= 3
                    print(json.dumps({"panel_ordinals_hex": [first["data_hex"], second["data_hex"]],
                                      "wheel_guest_response": True, "pad_guest_response": True, "log_tail_checked": True}))
                assert (await call("mpc60_press", button="main"))["outcome"] == "ok"
                await await_screen("Play/Record", cancel_scsi=True)
                stop = await call("mpc60_stop")
                assert stop["stopped"] and stop["media_unchanged"]
                assert not (await call("mpc60_status"))["running"]
    if args.disconnect:
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                print(json.dumps({"status":"PASS", "scope":"stdio disconnect", "mame":"reaped"}))
                return
            await asyncio.sleep(0.1)
        raise AssertionError("MAME child survived client disconnect")
    print(json.dumps({"status": "PASS", "tools": sorted(listed), "mame": "closed",
                      "driver": args.driver, "controls": ["soft1", "main", "wheel"], "png": True, "ram_read": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rom", "support-roms", "media", "runs"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mame", default="mame")
    parser.add_argument("--driver", default="mpc60scsi")
    parser.add_argument("--title", default="HELLO MPC60")
    parser.add_argument("--input-demo", action="store_true")
    parser.add_argument("--disconnect", action="store_true")
    parser.add_argument("--schema-only", action="store_true")
    asyncio.run(run(parser.parse_args()))
