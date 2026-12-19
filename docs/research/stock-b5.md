# Stock Vimana 3.15B5 research handbook

[Compare systems](systems.md) · [3.10e](stock-310e.md) · [2.14](stock-214.md) · [Timing Correct comparison](stock-310e.md#timing)

This handbook describes the 256 KiB combined stock image with SHA-256
`8995715f6297a7e42ddf8f0552d8c2c28d025776ce83a3aa885b1516e717bee9`.
The [native function index](native-functions.csv) is searchable by physical ROM
address, runtime address, observed role, input, return and side effect. It
contains 509 research entries and three supplemental Tools wrapper targets.
The annotations retain a mixture of English and
Chinese from the research notes.

| Index label | Evidence |
| --- | --- |
| `ROM-SCOPED` (501) | The ROM identifies the entry or code range. The accompanying observations are limited to the examined paths. |
| `STATIC-CANDIDATE` (8) | A plausible entry or role with incomplete evidence. |
| `WRAPPER-OBSERVED` (3) | The Tools example exercised this stock target in the documented wrapper context. |
| `UNKNOWN` (field value) | The source records do not establish the information in that field. |

The CSV contains functional observations and addresses. The raw ROM,
disassembly, screenshots and research project are separate inputs. See
[the page contract](../hello-contract.md) and the [current development reference](../research.md)
for interfaces used by the examples. A function discovery entry does not convey
a public call contract or hardware validation.

From the Tools directory, query the same index without installing another
package. Physical and segment:offset lookup both return the canonical CSV
record. Keyword lookup covers the observed role, inputs, return and effects.

```sh
python3.12 -B -m tools.research FD7EC
python3.12 -B -m tools.research 23E9:0DFC
python3.12 -B -m tools.research LCD --evidence STATIC-CANDIDATE
python3.12 -B -m tools.research E1FC:0E35 --evidence WRAPPER-OBSERVED
```

The JSON includes the total match count and up to 20 matching records.
`--limit` changes the number returned. A valid query without a match returns
an empty list, which means this export has no record for the query.

## Memory and ownership

All ranges below are half-open physical byte ranges, written in hex. A segment
and offset form `physical = segment * 16 + offset`; a symbol observed in ROM
can have a distinct runtime address. On the stock boot path, for example,
`FC9F0–FEED0` is copied to `23E90–26370`. An entry in that RAM window depends on
the matching copy being present.

| Range | Role |
| --- | --- |
| `00000–00400` | Interrupt vector table. |
| `00400–048A9` | BIOS work area, including storage working records and display state. |
| `048A9–049D0`, `049D9–049E0` | Unassigned in the map. They include boot-adjacent state and are unsuitable for allocation. |
| `049D0–049D9` | BIOS INT 42 state. |
| `049E0–09298`, `09298–11422` | Initialized globals and zero-initialized globals, respectively. Boot loading at `05000` overlaps this region. |
| `11422–16BF0` | Incomplete ownership map containing the inferred task stack envelope. |
| `16BF0–1778A` | Kernel task and message state. The following 22 bytes remain unclassified. |
| `177A0–1A3DE` | Application queues. The Pad event queue begins at `177A:06AC`. |
| `1A3E0–1CBE0` | Shared packed-file staging. The two preceding bytes remain unclassified. |
| `1CBE0–207D4` | Program pool. Eight entries of 1,918 bytes, with a four-byte pool header. |
| `207E0–23E90` | Bar index data. The preceding 12 bytes remain unclassified. |
| `23E90–26370` | Cold-start ROM copy. The next 16 bytes remain unclassified. |
| `26380–7FFFE` | Native Sequence arena. The final two bytes have unresolved ownership. |
| `BF000–C0000` | Battery-backed address window, low byte lane on the emulated main CPU. |
| `C0000–100000` | Stock program ROM. |

MAME maps 512 KiB of main CPU RAM. Audio Sample RAM is a separate address space
on the sound side. Ordinary pages temporarily lease 1,536 bytes from the top
of the initially empty Sequence arena. Graphics leases 3,072 bytes.
Foreground examples return their lease before native startup resumes. The
Resident example retains its 1,536 bytes through startup and native playback.
The public framework provides a cold lease with an explicit handoff. See the
[validation and memory budget](../validation.md) for the MAME and
single-machine smoke evidence.

### Runtime fields used by the examples

An offset in this table is relative to the original app's `DS=049E` unless a
segment or physical address is given. Prefer the wrappers in the
[API manual](../api.md) when writing a page.

| Field | Layout and use |
| --- | --- |
| `01BE` | Word tested for empty before consuming one logical foreground key through the native routine. |
| `3FE8` | Byte updated by the native Pad decoder. The Input Monitor observed `0F` for Perc 4 and `01` for Snare 1 in MAME. Read it as the latest ordinal after valid input. |
| `AB4F–AB5F` | Voice owner bytes for native DSP slots 0–15. The end is exclusive. An idle slot stores `FFh`. The audition path reports `61h` or `62h` for its own created voice. |
| `5DB0`, `5DB2` | Low and high words of the Sequence position clock. Read as one unit with ordinary interrupts masked, then restore flags. |
| `177A:5440` | Program pool starts with a stride word (`077E`) and count word (8). Slot 0 begins at `177A:5444`. The wrapper checks the pool before accepting the returned address. |
| `C4CE`, `C4D0` | Native LCD bitmap offset and segment words. The Graphics example binds its explicitly reserved canvas and restores the original pair. |
| `017C + 16 × (port − 1)` | Base of a native output ring for MIDI Out 1–4. The timing-clock wrapper checks the first two words for expected capacity and available space before queuing. |


## Calling conventions and subsystems

A conventional native FAR call that begins with a saved BP places its first
argument at `SS:BP+6`. A far-pointer argument puts the offset before its segment
on the stack. Verify the entry's caller stack adjustment and return instruction
before making a call. The examples run with native application `DS=049E`.
The BIOS and separate application pools use other segments. An interrupt
wrapper can have a different return contract from a direct FAR entry.

| Subsystem | Research findings and practical limits |
| --- | --- |
| Panel keys and wheel | Raw panel traffic enters the IRQ 0D path. The normal queue at `049E:01BC` holds eight entries. Decoded Main is `4D`, Soft 1–4 are `78,79,7A,75`, and the wheel contributes the same logical codes as +/- (`2B` and `2D`). A consumer cannot identify the physical source from those two logical codes alone. Native transport can act before foreground delivery. |
| Pads | Raw pad identity is decoded with current bank and Program data before the downstream note queue. A queued Note is not a reversible physical Pad ID. Press and release paths use different record lengths in the native byte queue. Inspection of native panel code is static evidence; application-side ownership and Pad handling require separate tests. |
| LCD | The examples use the native text interface. The emulated text buffer starts at physical `04624` and contains eight 40-column rows. Graphics use different state and working buffers from text. Native pages can redraw behind an extension unless display ownership and restoration are managed. |
| Sound and voices | The native Sound directory is separate from PCM Sample RAM. The native SND loader returns status, followed by lookup for a Sound slot. The audition path binds a synthetic voice owner; a preview slot is distinct from the Sound ID. The existing example verifies idle startup, playback, cleanup and exit. |
| Sequence | Pool contents, bar index caches and current pointers change after load, editing and initialization. Native playback, stop and post-exit load have runtime evidence. Raw pointers and active event lists are unsuitable as a stable external editing API. |
| Program | Native Program data resolves Pad or MIDI Note routing to Sounds. Program slots and temporary disk staging have separate lifetimes. Program updates require evidence of reference validity and cleanup across save, load and switching. |
| MIDI | The two UART paths join higher-level native dispatch. MIDI, sequencer playback and physical pads can reach shared voice and transport paths. An event observed downstream can have several sources. Preserve interrupt timing when working upstream. |
| Disk | BIOS requests, file records and packed-file staging are shared native state. A successful low-level status can still allow a short read; check byte count. Native close and failure cleanup have distinct paths. Host-side FAT12/HFE tools are independent of an in-guest generic file transaction API. |

### Program and input record layouts

The layouts below come from the stock B5 ROM research. The public Program
lookup checks the native header before returning a pointer. Addresses
inside a Program are hexadecimal offsets relative to the start of one
slot. End offsets are exclusive.

| Program bytes | Native usage |
| --- | --- |
| `0000–003E` | Program name and header fields. Some fields still have unresolved meanings. |
| `003E–063E` | 64 Note records, 24 bytes each, in MIDI Note order 35–98. |
| `063E–073E` | 64 auxiliary records of four bytes each. The active mix values can instead come from Sequence or global state. |
| `073E–077E` | 64 Pad-index-to-Note entries. Native settings can select the global Pad map instead. |

The first byte of a Note record is its Sound ID, with `FF` used for an
unassigned Sound. The tuning word starts at `+09`. Attack and decay are at
`+0B` and `+0C`. These are stored field values. Conversion to physical units
and field write semantics require separate evidence.

The ordinary key queue at `049E:01BC` has an eight-byte ring header: the
capacity/width encoding at `+0`, occupied item count at `+2`, and the producer
and consumer indexes at `+4` and `+6`. Buffered data starts at `+8`.
The native translated Pad queue at `177A:06AC` uses a byte ring with
room for 128 bytes in addition to the header. The reviewed press path writes
a four-byte record, while release writes three. Each byte is queued
separately. Copying the ring to build a new input consumer would require
evidence for record boundaries, partial writes, release pairing, and
interaction with the native consumer. The public Pad helper reads only
the latest decoded ordinal.

In the native Sequence overlay, the entry at runtime `23E9:0DFC` can
advance its context's read cursor as it supplies event bytes. The writer
at `23E9:1096` can encounter a collision after writing a prefix. These
observed side effects are why the public state helpers stick to bounded
inspection. The index records their ROM source addresses, `FD7EC` and
`FDA86`, respectively.

## Hardware mapped by MAME 0.289

These are **main CPU I/O ports** in the MAME driver. Use them for emulator
observation. The public API leaves peripheral ownership with native B5.
Ranges are inclusive and written in hex.

| Ports | Device observed in the driver |
| --- | --- |
| `0000–0003` | Sound DSP host interface. Sample RAM has its own address space. |
| `0080–0083`, `0090`, `00A0` | Floppy controller registers, terminal count, and DMA data path. |
| `00B0`, `00B2`, `00B4`, `00B6` | LCD status, read data, write control, and write data respectively. |
| `0100–0107`, `0110–0117` | Serial channels for MIDI In/Out 1 and 2. |
| `0120–0127`, `0130–0137` | Serial channels for MIDI Out 3 and 4. The first channel also receives panel data. |
| `01C0–01DF`, `01E0–01FF` | Two LED latches. |
| `0200–0207` | PPI, including floppy-ready input and floppy motor/reset control. |
| `0220–023F` | SCSI controller in the `mpc60scsi` model, including the DMA handler at `0230–0231`. |

The emulated panel controller reads separate key and Pad scan matrices and
derives the Data Entry movement from a quadrature signal. The values delivered
to the foreground B5 API are logical inputs after native parsing. See the
[MAME I/O map and panel handlers](https://github.com/mamedev/mame/blob/mame0289/src/mame/akai/mpc60.cpp#L203-L315)
and [device wiring](https://github.com/mamedev/mame/blob/mame0289/src/mame/akai/mpc60.cpp#L534-L608).
The project also observed LCD rendering and four MIDI outputs in MAME.
The table makes no claim about physical timing, controller revisions, or direct I/O writes from extensions.

## From supported API to native research

Start with the [API manual](../api.md) for arguments, side effects and
ownership. The native addresses below let you find the underlying entry in the
CSV or set an observation point in MAME. In each group, named routines are listed
in call order or next to their operation. An address in this table carries
evidence for the example's exact wrapper path. The raw entry can require
additional setup when reached another way.

| Developer path | Native address and role | Example and scope |
| --- | --- | --- |
| Clear and draw LCD text | INT 43 dispatch at `C17C3`; print NUL-terminated text at `C5DD9`. | [Hello](../../examples/hello/page.asm). MAME; reached by the unchanged Audition smoke disc. |
| Read a foreground key | `E5C1A` consumes one logical byte after the wrapper tests queue occupancy. The same route reports wheel and +/− codes. | [Input Monitor](../../examples/input/page.asm). MAME for logical wheel. |
| Poll translated Pad ordinal | Direct byte read at `049E:3FE8`. There is no native call in this helper. | [Input Monitor](../../examples/input/page.asm). MAME for two distinct Pad ordinals. |
| Begin, present and end graphics | `DA121` enters graphics, `DA0CA` pushes the owned canvas to the LCD and `D9575` returns to the text environment. | [Graphics](../../examples/graphics/page.asm). MAME for full canvas, input and restored display state. |
| Load and audition one Sound | `E3B95` finds the padded Sound name, `E14EE` selects the native disk path, `E6D27` loads the SND, `E2DF5` starts preview, `E41B2` stops the owned voice and `E39B9` removes the Sound. | [Audition](../../examples/audition/page.asm). MAME for playback and cleanup; same-disk physical smoke. |
| Inspect a Program or Sequence clock | `E83B1` looks up an existing Program slot. The clock wrapper reads `049E:5DB0` and `049E:5DB2` directly. | [State](../../examples/state/page.asm). MAME for checked Program slots and native transport timing. |
| Read an exact configuration payload | `E14EE` selects the disk path, `E12B1` opens, `E156B` reads and `E12F3` closes. | [File](../../examples/file/page.asm). MAME for complete, short and missing-file paths. |
| Queue one MIDI Clock pulse | `E9B94` submits one byte through the native high-priority output ring after the wrapper checks the port and queue. | [MIDI](../../examples/midi/page.asm). MAME for one byte on each UART. |
| Resume stock startup or retain the lease | `EAEC2` is the stock boot continuation reached after the wrapper finishes cleanup and chooses whether to restore the original RAM limit. | [Hello](../../examples/hello/page.asm) and [Resident](../../examples/resident/page.asm). MAME for both handoffs, and for native transport with the lease retained. |

Addresses are physical hex values except when written as segment:offset.
Use physical or segment:offset lookup for the native call targets. The
supplemental audition, MIDI and exit entries describe the behavior observed
in their exact Tools wrappers. Follow those wrappers' public contracts. [Native index](native-functions.csv)

## SYS startup and exit

The native cold-start task finds the SYS and calls a wrapper. The BIOS MZ
loader places its body at physical `05000`, and a successful startup wrapper
hands control to the SYS. As shipped, the native handoff is a takeover with
no ordinary far return address. The Tools bootstrap validates the observed
startup frame, restores the overwritten live region from the machine's own
ROM and jumps to the foreground page under a bounded memory lease. It restores
the original limit and transfers to the existing continuation before native
startup resumes. See the [boot contract](../hello-contract.md) for exact
preconditions. This evidence does not establish hot loading, coexistence with
a running SYS, or a background registration mechanism.
