# Stock B5 foreground API

The current public runtime serves the Tools cold foreground page, with the
matching stock 3.15B5 ROM and the bootstrap's exclusive lease. Assembly uses
NASM in 16-bit 80186 mode. Call from the foreground with the incoming native
`DS=049E` and the stack from the [boot contract](hello-contract.md). Restore
the caller's register frame and mode before returning to the stock boot.

| Status | Meaning |
| --- | --- |
| MAME | The API was exercised on stock B5 under MAME. |
| Single-machine smoke | An example containing the API was used in one reported physical smoke test. Evidence applies to that example and machine. |
| Research | A native interface is described by the handbook and CSV. Its calling rules are still insufficient for the public runtime. |

Use the [native entry reference](research/stock-b5.md#from-supported-api-to-native-research)
to locate the corresponding B5 research record and the example for each path.

## Text and key input

Include `b5_ui.inc`.

| API | Contract | Evidence |
| --- | --- | --- |
| `mpc60_clear_text` | Foreground text mode. No arguments or status. Sets AX and clears the entire text display and its backing state through INT 43. | MAME, Audition smoke |
| `mpc60_define_text_line` / `mpc60_text_line` | Emit once outside the main flow. Set BH to row 0–7, BL to column 0–39, CS:SI to a zero-terminated string. Fit the remaining columns and keep the terminator in the caller's segment. Clobbers AX, BX and arithmetic flags. Writes the text position and display. | MAME, Audition smoke |
| `mpc60_read_key empty` | Branches to `empty` when the ordinary foreground queue is empty. Otherwise consumes the native key and places its logical code in AL. AX, BX, CX and arithmetic flags may change. The native call saves ES, DS, SI and BP. The byte queue preserves DX for ordinary key reads. | MAME, Audition smoke |
| `MPC60_KEY_MAIN`, `MPC60_KEY_SOFT1`, `MPC60_KEY_SOFT2`, `MPC60_KEY_SOFT3`, `MPC60_KEY_SOFT4` | Logical codes `4D`, `78`, `79`, `7A`, `75` respectively. | Stock B5 input map. Main and the first two soft keys exercised by the sample examples. |
| `MPC60_KEY_PLUS`, `MPC60_KEY_MINUS` | Read ordinary key codes `2B` and `2D`. The same codes can come from the dedicated +/- buttons and auto-repeat. | Both wheel directions observed by the Input Monitor in MAME |

`mpc60_read_last_pad_ordinal` takes no arguments and returns the native parser's
latest translated Pad ordinal in AL, leaving the other registers and flags
alone. It performs a read from native DS and does not consume the Pad queue or
modify native Note playback. Its practical range is 0–15 after valid input.
An initial value has no validity flag. It can be used to notice a changed Pad
selection while polling, as demonstrated by the Input Monitor in MAME. It is
a snapshot; repeated hits on the same Pad, edges, velocity, and rapid intervening
inputs are outside this contract.

## Bitmap graphics

Include `b5_graphics.inc` and build with `--reserve-bytes 3072`. Emit
`mpc60_define_graphics` once outside your main flow. The 240×64 bitmap is 1,920
bytes (`MPC60_BITMAP_SIZE`) at `CS:MPC60_BITMAP_OFFSET` in the reserved page
segment. The offset is `0400h` (30 bytes per row, most
significant bit first). The native flush maps those bytes to the controller's
bit order. Edit only this buffer and preserve the owning foreground context.
The calls use the native LCD controller routines and their busy waits.

| API | Input, result and side effects | Evidence |
| --- | --- | --- |
| `mpc60_graphics_begin` | Inactive graphics, native text mode, verified 3 KiB cold page lease. No explicit arguments. CF=0 on success, CF=1 on guard failure. Saves the current native bitmap pointer, binds the owned canvas, zeroes it and enters native graphics mode. | MAME |
| `mpc60_graphics_present` | A successful unmatched begin and an initialized owned canvas. CF=0 after flushing all 1,920 bytes or CF=1 if inactive. Updates LCD VRAM. | MAME full-canvas and VRAM match |
| `mpc60_graphics_end` | A successful unmatched begin. CF=0 after returning to native text mode and restoring the previous bitmap pointer. CF=1 if inactive. Clears the graphic display and restores normal native text state before the stock boot continues. | MAME native mode, pointer and Main return |

The three calls save general and segment registers and preserve caller flags
apart from CF. Their display operations require exclusive foreground
ownership. Calling text drawing while graphics is active can corrupt the
visible canvas. At cold exit, the 3,072-byte temporary Sequence reservation is
released by the page's normal exit path. There is no post-exit residency.

## Foreground page frame

Emit `mpc60_page_enter` once at the entry of a Tools page. It pushes the
ordinary 80186 register frame and ES on the native foreground stack.
Before leaving, restore the page's private pushes and any segment state
you changed, and release owned display or sample state. Use
`mpc60_page_leave` to restore the saved frame and resume stock startup.
Use `mpc60_page_leave_resident` for the explicit cold resident handoff.
These paired macros emit the same instructions as the existing example
entry and exit sequences.

## Firmware ticks and cold exit

| API | Contract | Evidence |
| --- | --- | --- |
| `mpc60_read_firmware_ticks` | With native DS, reads the 100 Hz tick counter into AX. No other register or flags change. The unsigned 16-bit result wraps. Use unsigned subtraction for an interval shorter than a full counter cycle. | The same instruction drives the Hello idle timer and was observed in MAME. |
| `mpc60_resume_native_boot` | From a page launched by the Tools cold loader, restore its original pushed registers and release owned display and Sound state first. Restores the original Sequence limit with interrupts masked, re-enables interrupts, and transfers to the stock continuation. No return to the page. | Identical exit code in the Hello, Audition, Input Monitor and Graphics SYS files; MAME and previous Audition smoke evidence. |

### Resident handoff

`mpc60_resume_native_boot_resident` has the same foreground cleanup
precondition as the normal exit. It transfers through the same native return
frame and retains the existing cold lease. It consumes that amount from
native Sequence capacity until reset. The example retains 1,536 bytes
at the original top of the arena with the native upper bound `7000:F9FE`.
Tool-owned code and data can stay there. This handoff installs no background
task, interrupt hook or hot-unload entry. MAME verified the original byte
content after native ALL load, Play Start and Stop.

## Native samples

Include `b5_audition.inc`. These interfaces assume native DS, an empty
cold foreground Sound context and an SND in the style of the supplied
generated test file. The caller owns the single Sound it loads and has
exclusive access to the preview voice on this path. Pass offsets relative to
CS for the name, filename, Sound ID and owner bookkeeping. Initialize the
Sound ID and slot words to `-1`.

| API | Contract | Evidence |
| --- | --- | --- |
| `mpc60_audition_load name, filename, on_failure` | Takes a zero-terminated name and the zero-terminated native DOS filename layout shown in the example. Checks that the name is unused, selects the local drive path, calls the native SND loader and looks the name up again. AX is the Sound slot on success. Branches to the supplied label otherwise. Can display native disk/normalization progress and alter text UI. Preserve CPU registers needed across native calls. | MAME and identical Audition physical-smoke SYS |
| `mpc60_audition_preview sound_id, slot, owner, on_busy` | Given a Sound ID word from the successful load, requires all native DSP voices idle. Enters native preview, then stores the verified synthetic owner byte and voice slot word. Branches if the DSP is busy or no preview owner is found. Clobbers AX, BX and flags; native calls may modify other caller-saved state. | MAME DSP playback; identical Audition physical-smoke SYS |
| `mpc60_define_audition_stop slot, owner` / `mpc60_audition_stop` | Emit once outside the page's flow. The near routine rechecks ownership with interrupts masked and releases only the matched slot. Invalidates the saved slot after an in-range attempt. Preserves incoming flags, may change AX and BX, and returns without a status. | MAME active stop and released voice; identical Audition physical-smoke SYS |
| `mpc60_audition_remove sound_id` | After stopping preview, pass the word containing the exclusively owned Sound ID. Frees the matching descriptor and its sample allocation through native removal. Treat the ID as invalid after the call; the macro does not clear the caller's word. No public status contract. | MAME descriptor and voice table after exit |

The [Audition example](audition.md) shows the full lifecycle including
repainting after native progress updates. Arbitrary sample formats,
multiple preview voices and hot use need separate contracts.

### DSP voice ownership snapshot

Emit `mpc60_define_voice_owner_read` once after including `b5_audition.inc`.
Call the generated near routine `mpc60_voice_owner` with native `DS=049E`
and unsigned slot 0–15 in BX. On a valid slot it returns CF=0 and the
owner byte in AL, preserving BX and the high byte of AX. `FFh` marks an
idle slot. The stock audition wrapper observes `61h` or `62h` for
its own preview voice. On an out-of-range slot it returns CF=1 and AL=0.
The other arithmetic flags and the meaning of unrelated owner values are
outside the contract.

The call only reads the voice table. The owner can change after a read.
Use the existing owned-voice stop routine when stopping your own preview.
The optional [voice-state example](../examples/audition/voice-state.asm)
checks rejection of slot 16 and reads the owned slot after native preview. Both checks passed in the stock B5 MAME audition run.

## Program and Sequence inspection

Include `b5_state.inc` in the native foreground context.

| API | Contract | Evidence |
| --- | --- | --- |
| `mpc60_define_program_lookup` / `mpc60_program_slot` | Emit once outside the main flow. AX is slot 0–7. Checks unsigned range, Program pool stride and count, calls the native lookup, then validates the returned canonical pointer. CF=0 gives DX:AX, CF=1 gives zero in both words. Preserves BX, CX, SI and ES. Other flags are unspecified. It neither selects a Program nor keeps the object stable across changes. Use the address only for immediate read-only inspection. | MAME valid slots 0/7 and rejected 8/-1 |
| `mpc60_read_sequence_clock` | Return the native 32-bit Sequence position clock in DX:AX. Masks ordinary interrupts for two word reads, then restores flags. No ownership change or transport operation. | Stock ROM layout and matching MAME clock reads across native play and stop |

### Program Note records

Emit `mpc60_define_program_note_lookup` once outside the main flow, alongside
`mpc60_define_program_lookup`. Pass the Program slot (0–7) in AX and the
MIDI Note number (35–98) in BX. A successful `mpc60_program_note` returns
CF=0 and the start of the selected 24-byte Note record in DX:AX. It checks
the Note number and uses the existing guarded Program slot lookup. On
failure CF=1 and DX:AX is zero. BX, CX, SI and ES are preserved. Other
flags may change.

Use the pointer for immediate read-only inspection with the native
foreground context. The function selects no Program and does not pin a slot.
See the [record layout](research/stock-b5.md#program-and-input-record-layouts)
for the meaning of the known offsets.

The optional [Program Note example](../examples/state/notes.asm) checks both
ends of the slot and Note ranges, verifies unassigned default Sound values,
and rejects out-of-range slot and Note inputs. In stock B5 MAME the page
returned to Play/Record, and the complete 15,348-byte Program pool
matched before lookup and at native handoff.

### Program Pad map

Emit `mpc60_define_program_pad_lookup` alongside `mpc60_define_program_lookup`.
Pass the Program slot (0–7) in AX and the native bank-inclusive Pad index
(0–63) in BX. `mpc60_program_pad_note` returns CF=0 with the stored mapping
(34–98) in AX. Value 34 is a special native map value. An invalid slot,
Pad index, or stored map value returns CF=1 and AX=0. The call preserves
BX, CX, DX, SI and ES through its guarded lookup.

This is a read of the specified Program's own table. Native performance
may select the global map instead. The return is a stored Note mapping,
separate from panel-event identity or velocity. The [Program example](../examples/state/notes.asm)
checks two endpoint mappings and rejected inputs. Stock B5 MAME also
verified that the whole Program pool matched at entry and native handoff.

## Bounded disk configuration read

Include `b5_disk.inc` and emit `mpc60_define_disk_read` once. The public
`mpc60_disk_read` near call takes a byte count in CX (1–`MPC60_DISK_LIMIT`, 256 bytes). Use the default
1,536-byte cold lease and preserve exclusive local disk access. The routine
opens a build-time configuration name on the cold floppy pathway, reads
exactly CX bytes into `CS:MPC60_DISK_BUFFER` at offset `0400h`, and closes a successful handle before
returning. The default is `TOOLDATA.BIN`. Set `tools.build --data-name`
with `--data-file` to put the same DOS name into the SYS and floppy
directory. The filename is fixed when the page is assembled. CF=0 means the
exact read and close succeeded. CF=1 means failure; a short transfer can leave
a partial payload in the owned buffer. It saves general registers and ES;
the native call chain restores DS. Flags other than CF are preserved.
It uses shared native disk workspace and can block on media.

The [file example](../examples/file/page.asm) exercises five successful
open/read/close cycles interleaved with five short reads in stock B5 MAME.
A separate SYS-only image confirms missing-file failure and native return.
The same read, short-read and exit checks passed with `SETUP_2.CF` in MAME.
There is no public write transaction or general hot-volume contract.

## MIDI timing clock

Include `b5_midi.inc` and emit `mpc60_define_midi_clock` outside the main
flow. `mpc60_midi_clock_pulse` accepts a stock output port number 1–4 in BX.
It queues one MIDI timing-clock byte through the existing high-priority
native ring. It rejects invalid ports, incompatible native output mode,
unexpected ring capacity and full queues. CF=0 means queued; CF=1 means
rejected. It preserves the other flags and general registers. Invoke from the
foreground with native DS; it holds ordinary interrupts only during
validation and queue submission. Its actual transmission timing follows
the stock device.

The MIDI example rejects indexes 0 and 5 and then submits one pulse to each
accepted port. The stock MAME UART output taps independently witnessed a
single `F8` on every port. The example changes neither routing setup nor
transport. Use an isolated MIDI setup if running the example on hardware.
