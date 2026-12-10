# Develop a cold-start page

Copy [Hello](../examples/hello/page.asm) into your own project and change the
title or key handling. Keep your project outside the Tools directory if
desired. Run the builder from Tools and pass your project's path with
`--page`. See the [quick start](quickstart.md) for the initial setup and
the ROM and converter paths.

The builder's `--stem` option gives the output files and the SYS inside
the floppy image the same DOS name. This option applies to the Tools floppy
workflow. If you run `tools.smoke` against a named build, pass the same
`--stem`. For MCP, point the tool at the named HFE.


```sh
project="/path/to/My First MPC60 Project"
mkdir -p "$project"
cp examples/hello/page.asm "$project/page.asm"
# Edit the title in your copy of page.asm.
python3.12 -B -m tools.build --rom "$rom" --hxcfe "$hxcfe" \
  --page "$project/page.asm" --out "$project/build"
```

The output directory must be new. It will contain the SYS, IMG and HFE files
and their checksums. The tool finds the public NASM includes automatically.
The source may include other files from its own directory with NASM's
`%include`. Omit `--page` to build the included Hello page.

## Check the available space

```sh
python3.12 -B -m tools.measure --page "$project/page.asm"
```

The report shows assembled page bytes, bootstrap bytes, total SYS bytes,
body space remaining, and the chosen lease. The stock 1,024-byte cold
body limit excludes the 32-byte header. A negative remaining count gives
the exact excess and returns a failing exit status. Pass the same
`--reserve-bytes` and `--data-name` as the build if you use those options.
This check only needs NASM. See the [runtime memory budget](validation.md)
for the separate stack, display and data allocations.

## Locate code in the emulator

Add `--debug-listing` to a build if you need to correlate its source with
MAME memory. The output keeps two NASM listings and `layout.json` under
`debug/`. The JSON records the SYS hash and the locations of the exact
code built. Its numeric addresses and offsets are in decimal.

| Listing | Base address for its byte offsets |
| --- | --- |
| `page.lst` | Use `page_ram_address` for a running Tools page, or `page_sys_offset` to find the same bytes in the SYS on disk. Add the listing byte offset to the chosen base. |
| `boot.lst` | Use `cold_body_ram_address` at startup before relocation, or `cold_body_sys_offset` for the corresponding SYS file bytes. The restore tail runs on the startup stack. |

For example, an instruction at listing offset `0030` (hex) in a page
with the standard lease is at physical address `0x7FA30` while that page
runs. Pass its decimal address, 522800, to `mpc60_read_ram`. First
observe your page's title so that you are reading the live page. At
normal exit, the page gives the lease back to the native system.

The debug files stay next to the built media. They can contain the
page's source, including lines from its NASM includes. The SYS, IMG,
HFE and their checksums are unchanged by the option.

## Entry and exit

Assemble the foreground page with `bits 16`, `cpu 186`, and `org 0`.
The default 1,536-byte cold lease puts the page at `7FA0:0000` with the
native startup task context, `DS=049E`, `SS=144D`, and interrupts enabled.
The stock SYS loader's 1,024-byte limit applies to the complete SYS body
including the bootstrap and assembled page. Use the template's
`mpc60_page_enter` and `mpc60_page_leave` pair. Before leaving, release
owned display or audio state and balance any extra pushes from your page.
The leave macro restores the saved native frame, returns the lease and
hands back to stock startup. See the [boot contract](hello-contract.md)
for startup guards and the [API manual](api.md) for alternative leases.

## Text and keys

Include `b5_ui.inc`.

| Interface | What to pass and expect |
| --- | --- |
| `mpc60_clear_text` | Clears the whole native text LCD. Uses AX. Preserve the native register frame as in Hello. |
| `mpc60_read_key empty` | Branches to `empty` if the ordinary foreground key queue is empty. Otherwise consumes a native key and returns its logical code in AL. See the [register contract](api.md#text-and-key-input). |
| `mpc60_text_line` | Put the row in BH, the column in BL and the zero-terminated string at CS:SI. The screen has eight rows and 40 columns. Keep the string inside the remaining columns. Emit `mpc60_define_text_line` once outside the main control flow. |

## Test your page

Use the [MCP live check](mcp.md#verify-the-connection) with `--media` set to
your HFE and `--title` set to your LCD title. This check expects the Hello
template's Soft 1 response and Main Screen behavior. Adapt the assertions
if you change those controls. The separate Hello smoke test expects the
included page's default title.
