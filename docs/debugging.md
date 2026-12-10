# Deep debugging for MPC60 development

## Choose the tool for the question

The [normal MCP workflow](mcp.md) drives the emulated panel and observes
guest state. Use it for reproducible behavior checks. To find which guest
instruction ran or wrote a value, use the **native MAME debugger** for CPU
registers, disassembly, execution breakpoints, memory watchpoints and short
instruction traces. Use a **static analyzer** to map firmware bytes and
cross-references when the emulated machine is stopped.

## Prepared here: isolated MAME debugger

This uses the same MAME 0.289, stock B5, auxiliary ROMs and built floppy as
[first run](first-run.md). MAME provides its own debugger. No additional
debugger needs to be installed if your MAME build includes one. Confirm
`"$MAME" -version` and `"$MAME" -showusage`, then find `debugger` and
`debugscript` among its reported options. Use a dedicated emulator
instance and a new run directory. Close the ordinary MCP-owned instance before
using this debugger in the same facility.

```sh
"$PYTHON" -B -m tools.debug_mame \
  --rom "$ROM" --support-roms "$SUPPORT" --mame "$MAME" \
  --media build/first-run/examples/hello/HELLO.HFE --out build/debug-hello \
  --check
```

The included headless check saves a short disassembly of the stock CPU reset
vector to `build/debug-hello/reset-disassembly.txt`, runs to the built SYS
entry at physical `0x5000`, saves `sys-entry-disassembly.txt` and quits.
The stock reset listing begins with a far jump. The SYS entry listing should
match the beginning of the boot body for the exact tested HFE. The wrapper uses
the same guarded MAME-only stock boot compatibility adjustment as the MCP
server and verifies that the source HFE hash stays the same. The wrapper records `debugger.log` for the headless check and uses a
separate writable disk copy, ROM directory, config and NVRAM. Treat the
run directory and any debug logs or dumps as local evidence.

Omit `--check` and select a graphical host session for the interactive
debugger. MAME starts stopped when the debugger is active. Use the official
[MAME debugger guide](https://docs.mamedev.org/debugger/) for the debugger
backend and commands. If your MAME binary lacks a usable graphical debugger,
use another supported build or the headless check above.

For your own code, build with `--debug` and use the generated NASM listings
and [RAM address map](page-development.md#locate-code-in-the-emulator). Use
`bpset` at the physical instruction address and `wpset` on the specific
write range, then run to the first hit. At the hit, inspect registers and
disassembly before stepping. Limit `trace` to the relevant section and
turn it off with `trace off`. MAME's command help (`help bpset`,
`help wpset`, `help trace`) states the syntax for your exact build. For a repeatable debugger session with a graphical host, pass
`--debug-script examples/project-template/debug-reset.mame` or your own
reviewed MAME command file. Define a bounded stop condition and end a
self-running script with `quit`. The headless check has its own fixed limits. Keep the precise ROM, SYS and HFE hashes with any
findings. Simulator observations and hardware verification have separate scope.

## Optional static analysis: Ghidra

Use the checked-in [stock B5 research handbook and lookup](research/stock-b5.md)
first. To inspect your own copy of the ROM interactively, one reproducible
setup is **Ghidra 12.1.4 with a 64-bit JDK 21**:

1. Install a JDK 21 for your OS and CPU from
   [Eclipse Adoptium](https://adoptium.net/temurin/releases/?version=21)
   and verify `java -version` reports 21. On macOS, use
   `export JAVA_HOME="$(/usr/libexec/java_home -v 21)"` if selecting among
   multiple installed JDKs.
2. Download and extract the binary ZIP from
   [Ghidra 12.1.4](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.1.4_build).
   Verify its published SHA-256 and follow the
   [getting-started guide for that tag](https://github.com/NationalSecurityAgency/ghidra/blob/Ghidra_12.1.4_build/GhidraDocs/GettingStarted.md).
   Start `ghidraRun` on macOS/Linux or `ghidraRun.bat` on Windows and
   verify the project manager opens.
3. Verify your external combined B5 ROM with the toolkit's ROM check. Make
   a local non-shared project and import it as **Raw Binary**. Select
   `x86:LE:16:Real Mode` with the default compiler spec. Set the base to
   `C000:0000` (physical `0xC0000`). The imported 256 KiB spans physical
   `0xC0000–0xFFFFF`. Inspect the reset vector `FFFF:0000`
   (physical `0xFFFF0`, file offset `0x3FFF0`) as an import check.
   The stock vector begins with a far jump to `F000:FF00` or an equivalent
   segment:offset alias for the same physical target.

You can exercise the same import from a terminal. Point `GHIDRA` at the
extracted Ghidra installation, use the external `ROM` path and choose a new
local project directory:

```sh
mkdir -p build/ghidra-stock
"$GHIDRA/support/analyzeHeadless" build/ghidra-stock StockMPC60 \
  -import "$ROM" -loader BinaryLoader -loader-baseAddr c000:0000 \
  -processor 'x86:LE:16:Real Mode' -cspec default -noanalysis
```

For this import-only check, the log should report Raw Binary, the selected
16-bit language, the applied base address and `Import succeeded`. Run
analysis separately when needed.

Cross-check observed addresses against the handbook. A static import can
label code and find references, but does not confirm an executed route or
RAM ownership. Keep the Ghidra project, imported image and any workspace
snapshots outside distributable files. Ghidra and the JDK are optional
external tools. Use the JDK version documented by the exact Ghidra release
you install if you choose another release.

This toolkit supplies the debugger launch path, an example command file,
the stock import coordinates, and the native lookup. For optional AI-assisted static analysis, install a current supported Node.js
and npm from [Node.js](https://nodejs.org/en/download), check `node --version`
and `npx --version`, then follow the [REA setup instructions](https://rea.tools/).
The upstream setup command is `npx rea-agents@latest setup`; inspect its plan
and restart the chosen client after enabling it. Use the Ghidra provider
with the JDK/Ghidra versions required by that REA release. Verify
`rea --version` where the CLI is installed and confirm the client sees the
REA tools. For a raw B5 import, use format `raw-binary`, architecture
`x86-16`, base `0xc0000`, and entry `FFFF:0000` if supported by the
installed provider. Check the provider's load map and reset vector against the
coordinates above before trusting addresses. This optional route can be used
without copying anyone's private analysis profiles or snapshots. REA is not a
dependency of the bundled debugger or normal MCP acceptance route.
