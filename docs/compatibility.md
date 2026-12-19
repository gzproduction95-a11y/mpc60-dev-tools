# Compatibility

| Target | Evidence |
| --- | --- |
| Stock Vimana 3.15B5, MAME 0.289 `mpc60scsi` | The eight example paths were exercised at application or simulator level. A deliberately malformed memory state was tested separately in MAME. |
| Stock Vimana 3.15B5, MAME 0.289 `mpc60` | Optional base machine without the emulated SCSI controller. Hello, Graphics, Input Monitor and Audition passed with the same floppy media and stock B5 ROM. |
| Custom SYS name on floppy | Stock B5 in MAME loaded `SDKAPP_2.SYS` from HFE with the unchanged Hello payload. It accepted Soft 1 and returned to native Play/Record. |
| Physical hardware with stock 3.15B5 | Operator reports cover the Audition smoke test and the four-step Graphics test, including Perc 4, wheel motion and return to native Play/Record. See [physical acceptance](hardware-acceptance.md) for exact media and scope. |
| MPC60 versus MPC60II | The hardware reports leave the model badge unspecified. Model-specific acceptance requires an identified unit. |
| [Roger Linn Design 3.10e](research/stock-310e.md) | Offline identification and research lookup. Separate floppy SYS probes reached Main with the MAME vector adjustment. SCSI SYS fallback used modified firmware. No Tools runtime support. |
| [Akai 2.14](research/stock-214.md) | Offline identification and research lookup. Separate `SYSTEM.SYS` probes reached Play/Record before and after a Sequence reservation in MAME. No Tools runtime support. |
| Other Vimana versions, or modified EPROM | The builder requires the exact combined stock B5 ROM and reports an error otherwise. |
| macOS ARM64 | Python 3.12 and 3.10.21. Live MCP 2.3.0 and MAME 0.289, NASM 3.02, HxC 2.16.13.1. The Python 3.10.21 workflow passed with an offline wheel directory and upstream HxC ZIP. |
| Other host OS and architectures | The tool commands accept supplied executables. The complete install/build/test chain remains unverified on those hosts. |

See [system research](research/systems.md) for exact hashes and evidence
levels. The driver options below apply to the supported B5 runtime.

Use `--driver mpc60` for the base machine. By default, Tools uses
`mpc60scsi`. MAME adds the SCSI bus and controller to the base machine for the latter target.
[MAME 0.289 driver source](https://github.com/mamedev/mame/blob/mame0289/src/mame/akai/mpc60.cpp#L652-L666)

The HFE is 720 KiB logical FAT12 with an 80-track double-sided DD layout.
MAME uses the stock B5 bytes in the existing BIOS slots and the documented
one-time early interrupt-vector compatibility adjustment. Simulator timing
and media support remain separate from physical hardware results.
