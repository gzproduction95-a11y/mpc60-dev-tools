# MPC60 MCP reference

The local stdio server operates a MAME instance from the prepared Tools
directory. Build the Hello disk first and supply your own stock B5 and
auxiliary ROMs. Use the Python environment created by the
[quick start](quickstart.md) for both the server and the live check. See the
[AI developer guide](agent-guide.md) for registering it with Codex.

```sh
local/mcp-venv/bin/python -B -m tools.mcp_server \
  --rom "$rom" --support-roms "$support" \
  --media build/examples/hello/HELLO.HFE --runs build/mcp-runs
```

Run this command as the launch command of an MCP client, with the Tools
directory as its working directory. An optional `--mame` selects a specific
executable. Add `--driver mpc60` for MAME's base machine, or omit it for
the default `mpc60scsi`. When sharing an existing MAME facility, pass its `--lease`
path so the servers use the same startup lease.

| Tool | Arguments and result |
| --- | --- |
| `mpc60_start` | Starts MAME with a disposable disk copy. An optional 64-digit `expected_media_sha256` must match before MAME starts. Returns the first observation, `media_sha256`, and `driver`. |
| `mpc60_status` | Reports whether this server's MAME child is running. |
| `mpc60_stop` | Exits and reaps the child. After a running session, the result reports whether the copy of the media was unchanged. |
| `mpc60_observe` | Returns a fresh emulated frame number and eight LCD text rows. |
| `mpc60_read_ram` | Takes integer `address` and `length`. Reads 1–256 bytes of emulated main CPU RAM. Returns the address, length, frame and bytes as `data_hex`. |
| `mpc60_snapshot` | Returns an LCD PNG from MAME. |
| `mpc60_press` | Takes `button`, one of `soft1`, `soft2`, `soft3`, `soft4`, `main`, `play` or `stop`. |
| `mpc60_pad` | Takes `pad`, one of `bass`, `snare1`, `snare2`, `hihat`, `tom1`–`tom4`, `ride1`–`ride2`, `crash1`–`crash2` or `perc1`–`perc4`. |
| `mpc60_wheel` | Takes signed `steps` from −16 to +16 excluding zero. Positive and negative values move in opposite directions. |
| `mpc60_log` | Takes optional `stream` (`stdout`, `error` or `debug`) and `lines` (1–100). Returns up to 8 KiB from the tail of a log for the latest run. |

For example, `{"address": 17956, "length": 40}` reads the first LCD text
row at physical address `0x4624`. Returned bytes are ordered by increasing
address. The entire request must fit within `0x00000`–`0x7FFFF`.
After injecting a Pad press, check a new screen or the associated native
state to see how the guest interpreted it.

Each run keeps its files and logs in a new local directory. If MAME stops
responding, the server closes and reaps the child it started. The input disk
file is used to create a disposable copy.

## Verify the connection

From Tools, run the included stdio client against an existing Hello HFE.

```sh
PYTHONPATH=. local/mcp-venv/bin/python -B tests/mcp_live.py \
  --rom "$rom" --support-roms "$support" \
  --media build/examples/hello/HELLO.HFE --runs build/mcp-check
```

Add `--schema-only` to check the connection and tool list while leaving
MAME stopped. The full run checks the LCD, panel keys, wheel, a PNG
snapshot, bounded RAM reads, return to native startup and clean shutdown.
The Input Monitor test adds guest checks for both wheel directions and two
distinct native Pad ordinals. See [validation](validation.md) for the
observed macOS, MCP, Codex and MAME results.

## Test custom guest behavior

Use the [editable scenario](../examples/project-template/scenario.json) in
the project template when testing your own page. Each step is an object with
one action. A test can send input, then check what the guest displayed or
stored. A matching RAM check uses the actual bytes observed by MPC60 MCP.

```json
[
  {"wait_lcd": {"contains": "MY CUSTOM PAGE"}},
  {"press": {"button": "soft2"}},
  {"wait_lcd": {"contains": "MODE CHANGED"}},
  {"press": {"button": "main"}},
  {"wait_lcd": {"contains": "Play/Record", "cancel_scsi": true}}
]
```

Run `make scenario` in a copied project template, with the same
`MPC60_STEM` and `MPC60_OUTPUT` used for the build. Use
`MPC60_DRIVER=mpc60` for the base emulator machine. To run it directly
from the installed Tools directory, use the command below.

```sh
local/mcp-venv/bin/python -B -m tools.run_scenario /path/to/scenario.json \
  --rom "$rom" --support-roms "$support" \
  --media /path/to/MY_PAGE.HFE --runs build/scenario-runs
```

| Action | Arguments |
| --- | --- |
| `wait_lcd` | `contains` searches each fresh LCD row. Optional `cancel_scsi: true` presses Soft 4 once if the native SCSI search offers Cancel. |
| `press` | `button`, using the named MPC60 buttons above. |
| `pad` | `pad`, using the named MPC60 Pads above. |
| `wheel` | Signed `steps`, 1–16 in either direction. |
| `expect_ram` | Numeric physical `address` and expected `hex` bytes, 1–256. Compare a running page before it releases its lease. |

The command checks the scenario before launching MAME. It starts an isolated
run, waits up to 20 seconds for each LCD assertion by default, and stops its
emulator on success or a failed assertion. It returns JSON with the run path
and media identity. A failed assertion names the step and returns a failing
exit status. The source HFE stays separate from the emulator's working copy. The scenario
requires the copied disk's SHA-256 to match the file read before launch.
