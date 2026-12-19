# <img src="assets/mpc60-dev-tools-icon.png" width="32" height="32" alt=""> MPC60 Dev Tools

One toolkit. For taking the MPC60 further.

[Current release · v1.0.0](https://github.com/gzproduction95-a11y/mpc60-dev-tools/releases/tag/v1.0.0)

[简体中文](README.zh-CN.md)

![MPC60 Dev Tools cover](assets/mpc60-dev-tools-cover.png)

[Start on a new computer](docs/first-run.md) · [Deep debugging](docs/debugging.md)

Give a coding agent this repository link and your own ROMs, and it can set up the MPC60 development environment, build the examples, and verify them in MAME.

MPC60 Dev Tools is an independent development toolkit for building enhancements
and utilities for the Akai MPC60 family across system software versions.
It includes NASM examples, disk image packaging and verification, native
interface documentation, and a local MAME MCP server for developers and AI
agents.

Stock Vimana 3.15B5 is the first supported target. The included SYS builder,
native runtime examples, and MAME workflows are validated for that version.
The host-side disk image inspection and verification tools can also work
with compatible media from other versions. See [Compatibility](docs/compatibility.md)
for the tested scope. Bring your own ROMs.

[Quick start](docs/quickstart.md) · [Foreground API](docs/api.md) ·
[Stock B5 research handbook](docs/research/stock-b5.md) ·
[AI developer guide](docs/agent-guide.md) ·
[Project template](examples/project-template/README.md) ·
[Troubleshooting](docs/troubleshooting.md)

## Research by system

[Compare the three systems](docs/research/systems.md) or jump to
[3.10e](docs/research/stock-310e.md), [2.14](docs/research/stock-214.md) or
[3.15B5](docs/research/stock-b5.md). The 3.10e and 2.14 guides cover boot,
RAM, input, audio, sequencing, files and timing. Their address indexes
are for research only. The SYS builder, examples and MAME MCP still target B5.

```sh
python3 -B -m tools.research --system 3.10e "Swing"
python3 -B -m tools.research --system 2.14 05F4:A656
```

These searches need no ROM. To identify your own combined image locally,
run `python3 -B -m tools.research --rom /path/to/combined.bin`.

## Examples

| Example | What it demonstrates |
| --- | --- |
| Hello | Display an LCD page and react to a key press. |
| Audition | Load one SND, preview it, stop it, and release the temporary Sound. |
| Input Monitor | Observe normal keys, wheel movement, and changes in the latest native Pad ordinal. |
| Graphics | Draw a 240×64 bitmap, update it from panel input, and restore native text mode. |
| Resident | Retain a small leased RAM block across the native boot continuation. |
| State | Read the native Sequence clock and perform a bounded, read-only Program lookup. |
| MIDI | Queue a timing-clock byte through the native MIDI output ring. |
| File | Read a small configuration file and detect a short native read. |

## Build and test

Install the dependencies using the [quick start](docs/quickstart.md).
From the source directory, build verified SYS, IMG and HFE media for all
eight examples.

```sh
python3 -B -m tools.bundle --all-examples \
  --rom /path/to/stock-b5.bin --hxcfe /path/to/hxcfe --out build/examples
```

Start with Hello in MAME. The smoke test records the LCD and input
response, confirms return to stock startup, and writes a receipt.

```sh
python3 -B -m tools.smoke --rom /path/to/stock-b5.bin \
  --support-roms /path/to/support --build build/examples/hello --out build/check-hello
```

See [validation and memory budget](docs/validation.md) and [compatibility](docs/compatibility.md)
for the scope of the evidence. [Physical acceptance](docs/hardware-acceptance.md)
records the test disc identities.

See the [MCP reference](docs/mcp.md) for command and tool arguments.
中文资料可从 [3.15B5 开发参考](docs/research.md) 和
[启动与内存边界](docs/hello-contract.md) 开始。

## License

[MIT](LICENSE). Copyright (c) 2026 GZ_Beatz.
