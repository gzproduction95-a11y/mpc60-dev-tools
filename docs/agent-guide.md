# Develop with an AI agent

On a new computer start with [first run](first-run.md), which produces tested
Codex and generic stdio launch settings. For a manual setup see
[quick start](quickstart.md). The server uses the configured
stock ROM, auxiliary ROMs, and a disposable copy of the given disk image. It
runs one MAME child per server instance.

## Select the firmware before using the runtime

For research, start with the [system profiles](research/systems.md).
Use `python3 -B -m tools.research --system 2.14 "Sound"` or
`python3 -B -m tools.research --system 3.10e "Sequence"` without a ROM.
With an operator-supplied combined image, use
`python3 -B -m tools.research --rom /path/to/combined.bin`. Record the
returned system and digest. Unknown images fail closed.

If `tools_runtime_supported` is false, use the matching handbook and index
only. Keep the system, address kind, evidence label and test conditions
together when citing a result. Do not run the B5 installation, builder,
examples or MCP boot steps below for that target. A port observation
does not establish a stock API. Do not rename a B5 SYS for 2.14.

## First session on a new host

1. Identify the host, Python and available executable paths. Follow the
   operator's chosen [Homebrew or supplied-tool route](first-run.md#1-get-python-and-choose-how-to-install-the-tools).
   Let the operator handle required OS-level install prompts.
2. Ask for the local stock ROM and auxiliary directory if the operator has
   not identified them. Verify the six inputs with the toolkit and stop if
   one is missing or fails identity checks.
3. Run the [single onboarding check](first-run.md#3-build-launch-and-verify)
   once in a new output directory. Use the actual PASS receipt, screenshot,
   logs and checksums in the handoff. Report the first failed stage and the
   evidence path if a check fails.
4. Use the generated command and arguments in the local client's MCP
   configuration. Confirm discovery with the client's actual tool list.
   For debugging below the panel level, start with the
   [native MAME debugger check](debugging.md).

## Connect the local server

Generate the Codex entry from the Tools directory after running setup.

```sh
python3.12 -B -m tools.mcp_config \
  --rom "$rom" --support-roms "$support" \
  --media build/examples/hello/HELLO.HFE --runs build/local-runs
```

The command prints a TOML entry with absolute paths and leaves your Codex
settings untouched. Paste the entry into the configuration for your trusted
project. Pass `--mcp-python` for a non-default environment and `--mame`
for a custom executable. Use `--driver mpc60` to generate a configuration
for the emulator's base machine. The same entry can be written manually.

```toml
[mcp_servers.mpc60_tools]
command = "/path/to/mpc60-tools/local/mcp-venv/bin/python"
cwd = "/path/to/mpc60-tools"
args = [
    "-B", "-m", "tools.mcp_server",
    "--rom", "/path/to/stock-b5.bin",
    "--support-roms", "/path/to/support-roms",
    "--media", "/path/to/HELLO.HFE",
    "--runs", "/path/to/local-runs",
    "--mame", "/path/to/mame",
]
```

Reload the client after changing the entry, or validate the same launch with
the SDK client. See [Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
for project and client configuration options.

```sh
PYTHONPATH=. local/mcp-venv/bin/python -B tests/mcp_live.py --schema-only \
  --rom "$rom" --support-roms "$support" \
  --media build/examples/hello/HELLO.HFE --runs build/mcp-check
```

## Agent workflow

1. Start from the Hello example. Consult the [B5 research handbook](research/stock-b5.md)
   when identifying an entry point and the [page guide](page-development.md)
   when using the supported text and key interface.
2. Build the custom page in a fresh output directory and retain the SYS/IMG/HFE
   hashes. Point the local MCP server at that HFE. Run `tools.inspect_media`
   on the disk and capture the top-level `sha256` of that exact file.
3. Check `mpc60_status`, then call `mpc60_start` once with the recorded HFE
   hash in `expected_media_sha256`. Check the returned `media_sha256` and
   `driver`. Use `mpc60_observe` to wait for the expected LCD title and
   check the screen after `mpc60_press`.
4. Use `mpc60_snapshot` for PNG evidence. Use `mpc60_read_ram` for bounded
   numeric comparisons of documented RAM addresses.
   Use `mpc60_pad` with a named emulated Pad such as `snare1`. Use
   `mpc60_log` with `stream="stdout"`, `"error"` or `"debug"` for a bounded
   tail of the current run.
5. Press Main Screen and check the native Play/Record page. If stock startup
   is waiting at its own SCSI search, use its displayed Cancel control before
   checking Play/Record.
6. Call `mpc60_stop`. Keep the log, screenshots and the media identity. Verify
   the media-unchanged result.

Write repeatable guest assertions as an
[editable MCP scenario](mcp.md#test-custom-guest-behavior). Use the
[NASM listings](page-development.md#locate-code-in-the-emulator) from an
optional debug build to obtain the addresses of your own code and data.

When reporting a regression, include the stock ROM SHA-256, SYS and HFE
SHA-256, the MAME version, the failing assertion and its log. Label
build/readback, simulator observations and physical results separately. For
the current tool names and argument ranges, see [MCP reference](mcp.md).
