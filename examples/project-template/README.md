# MPC60 project template

Copy this directory out of the MPC60 Tools installation. Follow the Tools quick
start to install NASM, HxC, MAME and the MCP Python environment.
This template uses GNU Make and the installed Tools commands.

From your copy of this directory, set these paths to absolute locations.

```sh
export MPC60_TOOLS="/path/to/MPC60 Tools"
export MPC60_ROM="/path/to/stock-b5.bin"
export MPC60_SUPPORT="/path/to/support-roms"
export MPC60_HXCFE="/path/to/hxcfe"
make init
```

Edit `page.asm` to change the LCD title. `make init` preserves any existing
`page.asm`. Then build and test with the new title.

```sh
make measure
make build
make test MPC60_TITLE="MY FIRST B5 PAGE"
```

Keep the template's Soft 1 and Main Screen behavior if you use this test.
The test also checks the LCD, RAM, screenshot and cleanup in MAME using MCP.
The initial unchanged page uses `MPC60_TITLE="HELLO MPC60"`.

Use `make scenario` to run the editable `scenario.json` against the same
media. Update its LCD checks and controls when you change the page.
Pass `MPC60_SCENARIO=another.json` to run a different test file in your
project. See the [MCP scenario reference](../../docs/mcp.md#test-custom-guest-behavior).

By default the output is `build/HELLO.SYS`, `build/HELLO.IMG` and
`build/HELLO.HFE` with a checksum file. A build requires a new output
directory. To retain previous artifacts, pass the same new relative path
to both `make build` and `make test`, such as `MPC60_OUTPUT=build-v2`.

To give the program its own DOS name, pass the same `MPC60_STEM` to the
build and test commands. Use up to eight uppercase letters, digits,
underscores or hyphens. For example:

```sh
make build MPC60_STEM=SDKAPP_2 MPC60_OUTPUT=build-v2
make test MPC60_STEM=SDKAPP_2 MPC60_OUTPUT=build-v2 MPC60_TITLE="MY FIRST B5 PAGE"
```

This produces `SDKAPP_2.SYS`, `SDKAPP_2.IMG` and `SDKAPP_2.HFE`. The
floppy directory also contains `SDKAPP_2.SYS`. The selected title still
comes from your page source.

`make measure` reports the remaining cold SYS body space with just NASM
and your page. Use the same `MPC60_RESERVE_BYTES` when measuring and
building, such as `3072` for the bitmap example. To add a configuration
record, set `MPC60_DATA_FILE` to its absolute path and optionally set
`MPC60_DATA_NAME` to the name used on disk. The default is
`TOOLDATA.BIN`. The Hello-specific `make test` expects a text screen
and the original button behavior. For other example checks, use the
Tools smoke commands described in the quick start.


Use `make build MPC60_DEBUG=1` to retain the two NASM listings and the
RAM address map in the build's `debug/` directory.

Set `MPC60_PYTHON` if the Python 3.12 executable has a different name.
Set `MPC60_MCP_PYTHON` to the absolute Python path printed by Tools setup if
your MCP environment is outside Tools' default `local/mcp-venv`.
If NASM is outside your PATH, set `MPC60_NASM` to its absolute path.
Set `MPC60_MAME` if MAME is outside your PATH. Use `MPC60_DRIVER=mpc60` for
MAME's base machine. The default is `mpc60scsi`. The MCP test keeps logs in
`mcp-runs/` inside your copy of the project.
