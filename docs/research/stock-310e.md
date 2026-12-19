# Roger Linn Design 3.10e on the MPC60

[简体中文](stock-310e.zh-CN.md) · [Compare systems and check the ROM](systems.md) ·
[Address index](stock-310e.csv) · [Timing Correct measurements](timing-correct.csv)

**A stock 3.10e can load a floppy SYS in the tested emulator setup.**
The included B5 examples require a different host contract. Use this
handbook to inspect a 3.10e trace or design a separate port. The quoted
experiments used the combined CPU ROM with SHA-256
`951f1d702daa235e74a44246ab7a015b3acc41b42a5e47ddc19eec1faefa9c9f`.

```sh
python3 -B -m tools.research --system 3.10e EAB6:0074
python3 -B -m tools.research --system 3.10e "Sequence"
python3 -B -m tools.research --system 3.10e "Swing"
```

Addresses without a colon are physical hex. Ranges written `[start,end)`
exclude the end. Most code locations are **static**. The tests below
distinguish diagnostics, extension experiments and isolated CPU comparisons.

## Boot

The reset chain is `FFFF0 → FFF00 → C0000`. In contrast to 2.14 the application
has already initialized native data when the floppy SYS runs. The region
`[C0257,C22BB)` matches B5 across 8,292 bytes, including INT 45h for MZ,
INT 41h for files and INT 43h for text. This similarity stops short of the
caller's frame, IRQ ownership and return path.

| Stage | 3.10e | What was observed |
| --- | --- | --- |
| Startup and selection | `C47A0 → C4857` | Stock floppy search uses `*.SYS`. At `C48B3` the SCSI path skips SYS loading. |
| Finder and call | `C48D0 → C48E1` | A disk containing only `PROBE.SYS` succeeded. The empty control returned `FD00h` from the finder. |
| Loader | `EABC3 → EAC2B → C025F → EAC4E` | The 34-byte MZ probe reached `0500:0000` with `SS:SP=0040:45B4`. It stopped there by design. |
| Native frame | `14AF:26BC` | Saved return `C472:01C6`. B5 instead uses native SS `144D` and return `C473:0218`. |
| Later return experiment | `EABD4 → C48E6` | A separate 246-byte body restored overwritten data and native state. Main, Disk and Main again were observed. |

The loader's temporary INT 02h and INT 12h targets are `EAB6:0062` and
`EAB6:0055`. The native targets are `E4A3:0068` and `E4A3:000E`. A correct
handback must also restore Timer0, the interrupt mask and native stack.
An NMI can see a partly updated far pointer. Valid final values alone do not
prove a safe transition.

**Emulator condition.** The original MAME 0.289 base-machine control entered
System Error before searching the floppy. A CPU trace found INT 0Ah at
`0000:00D1` through early initialization. Successful MAME probes used the
documented one-time RAM vector adjustment at `C0046` to `C000:00D1` with the
original ROM intact. The first successful entry used `mpc60scsi` without a
hard disk and the v212 slot with the actual 3.10e bytes. The slot name alone
cannot identify the firmware. Later extension cold starts exercised both
machine configurations under this compatibility condition.

## Memory

| Location | Ownership and lifetime |
| --- | --- |
| `[049E0,0921C)` | Initialized globals from `F7DB0`, length `483Ch`. Native DS is `049E`. The bytes overwritten at `05000` correspond to `F83D0` in this ROM. |
| `[0921C,11A4E)` | Zero-initialized state. |
| `1721:0020` | Kernel task state referenced by `F745:0036`. Main ran as task 7 in the studied context. |
| `[244B0,269B0)` | Executable RAM copy of `[FC610,FEB10)`. An address in the copy only has meaning after it is installed. |
| `[269C0,7FFFE)` | Empty Sequence arena. Far pointers at `DS:592C` and `DS:5930` hold the base and limit. The live end at `DS:5924` can change. |

The Sequence start is 1,600 bytes higher than on B5. Compare the complete
far pointers before and after a load, close, compaction or new recording.
Sample RAM is separate. Example **experimental** budgets, never defaults for
a third party, were as follows.

- A small resident probe reserved 8,704 Sequence bytes and read back a
  7,168-byte payload. A larger one reserved 162,736 bytes, of which 161,200
  were payload. Neither permanently reserved sample memory.
- Corrupting the fifth chunk of the larger payload prevented activation.
  The file closed once, the limit returned to `7000:FFFE` and Disk still worked.
- A later compact layout left a 205,006-byte native span. A 51-sequence,
  two-step Song fixture used 204,986 bytes. Do not combine that capacity
  with the earlier probe sizes.

## Panel

Startup calls the dispatcher at `D858:0006`, Main at `D734:0002` and key
polling at `C4C3:0349`. The corresponding call sites are `C4850`, `D8683`
and `D7C73`. Each routine has local tables or relative calls. A moved page
can start correctly and still fail on the first numeric confirmation.
A redraw failure in a copy-page experiment was traced to two missed tables.
All ten branches were checked on CPU after correction.

Track releases across page changes. A native `50h` refresh may arrive while
a key is held. Panel input at `244B:0E02`, the Pad FIFO at `17DC:06AC`
and the voice queue at `17DC:2B36` are different observation points. A queue
read and an arriving IRQ can overlap. An isolated empty-read test consumed
the new event exactly once on the following poll.

**MAME extension evidence.** A graphics test checked the 1,920-byte 240×64
frame, seven LCD states, restoration of all 320 text bytes and the INT 43h
vector. Two tracks produced DSP onset counts `1/1`, `0/1` and `1/0` in
normal, mute and solo tests. Eight strikes each in Main, during waveform
scan and in a processing page reached the UART, queue and DSP in order.
These observations give useful regression targets, not a physical latency bound.

## Sequence

Take a consistent snapshot of `DS:5792` (slot), `5D0E` (mode), `5D10`
(record), `5D14–5D27` (five far pointers), `5D48` (prefetch) and `5507`
(elapsed). One mode-zero Step Edit window held 384 ticks of prefetch.
Do not decode only the committed record while an editor owns an active ring.

The [index](stock-310e.csv) includes 19 UI/sequence address correspondences
and six PCM counterparts from a B5 comparison. Five helpers in `D734`
have same-segment callers. The remaining 14 in that group have far-call
witnesses. These establish locations. A safe calling convention would
also need the native task, segments, lock state, arguments, clobbers and
failure paths.

| Native operation | Location | Constraint from the port |
| --- | --- | --- |
| Find slot | `EDD9:0007` | A slot lookup and an open edit context are separate states. |
| Close | `EC0A:000B` | May **commit** changes. It is unsafe as a generic cancel. |
| Open / rebind | `F153:0009` | Can create a first record. A failed reopen must preserve the next record and terminator. |
| Seek | `EF4F:000D` | Stopped foreground and coherent clock state required by the tested edit path. |

**Observed checks.** A two-bar 4/4 edit changed Note 82 to velocity 73,
offset 5 and duration 128. Step Edit and native playback agreed, Note 83
survived, and an independent 457-byte SEQ reload differed in RAM only by slot.
Removing a note left a 24-tick gap while both bars still summed to 384 ticks.
CPU fault injection at reopen checked rollback and lock release. Other
MAME fixtures covered first insert, groups of 2–4, same-cell selection,
move, duplicate, locate, loop following and boundary consumption of Next,
Repeat, End and Stop. A playing restart produced MIDI Stop then Start.
In a separate double-Stop experiment all 16 voices released while the
sequence and display stayed intact. These were extensions using native services.

## Audio

| Object | Location on 3.10e | Observed layout |
| --- | --- | --- |
| Program | `17DC:5444` (`1D204`) | Eight slots, `077Eh` bytes each. Compare the slot in `DS:BD5C` with the active far pointer at `DS:AB23`. |
| Note | Program + `3Eh` | Notes 35–98, 24 bytes per Note. The Sound ID is at the start of each row. The local Pad map starts at `73Eh` within the Program. |
| Sound | `049E:AB27` | 128 descriptors of 36 bytes. In the mono fixture, the 32-bit count and sample base are at decimal offsets 28 and 32. |
| Sample allocations | Physical `10867` | 300 ten-byte rows. The observed extent start and count are at decimal offsets 2 and 6. Both are 32-bit word quantities. |

Confirm slot identity after every allocation or compaction. The mono processing probe declined a nonzero type at descriptor
offset `13h`. Stereo needs separate channel bounds, leases and recovery.

| Native PCM landmark | 3.10e | B5 counterpart |
| --- | --- | --- |
| DSP semaphore 1 acquire / release | `E3CB:00D8 / 00E1` | `E3FF:00DE / 00E7` |
| Silence idle-voice sends | `E3E6:000C` | `E41B:0002` |
| Block transfer | `E1C2:0004` | `E1F2:0002` |
| Pitch mute | `E3D9:000A` | `E40E:0000` |
| Envelope and pitch restoration | `E2DB:0000` | `E30A:000E` |

The native voice owner and timer areas are `DS:AAD3` and `DS:AA29`.
Check edit context, capture state and idle voices. Free semaphore state
`FFFF/FF` differs from `0000/07` held by task 7. A page cannot release
another owner's lock. Preserve the DSP latch and return Timer1 after preview.

**MAME extension evidence** includes the following distinct fixtures.

- Full and 8× waveform frames, preview and stop, source changes, wheel
  motion, a 16,000-word normalization check and a 10,395-word fade check.
  A cancelled operation wrote no PCM. A stopped fade wrote a 3,072-word
  prefix. Zero crossing and trim retained source ownership.
- Exports and two slices matched the source PCM after compaction. With
  8,000 words free, a 16,000-word request failed without replacing the
  original sound. Test cancellation, exhaustion and fragmentation separately.
- Program copy, initialization, shared Note ownership, same-group choke,
  independent groups, Note and Sound tuning, 16 Levels and recorded variation
  were checked through native state or DSP writes. A tuning fixture moved
  DSP pitch from 4096 to 1024. The shared pitch table at `C27B5` has 181 values.
- With modeled ADC, an 80,000-word take received a Stop request at 66,492
  words and retained 69,006, reclaiming 10,994. Check the final count and
  tail allocation independently. This does not measure physical ADC timing.

## Files

| Data path | Native read | Native save | Startup call |
| --- | --- | --- | --- |
| PGM | `D635:0009` | `F457:0008` | `C4978` |
| APS | `D635:052A` | `F457:0580` | `C491D` |
| SND | `E6A0:000B` | `F4F6:000A` | Associated resolution through `D635:0989` |

These are static file-service landmarks. The PGM and APS paths can also
load associated Sounds. Check directory selection, open handles and file
closure before interpreting a successful return from an inner operation.

Stock SCSI **data** loading can coexist with a floppy SYS. The SCSI low-level
window at `FC6EB` matches 649 bytes in 2.14 at `F5096`. This says nothing
about partitions or boot policy. A separate modified-ROM comparison added
floppy-first and SCSI A fallback. Its successful boots require that paired
firmware. They are excluded from the stock profile.

- Native SEQ and ALL share live storage with resident code. An extension
  checked `04 03` capacity before clearing. In one layout a 48-sequence
  input was rejected with 46 sequences and Song unchanged. Old `04 02`
  data followed a separate path.
- PGM, APS and SND tests distinguished native bodies from optional extension
  records for tuning and mute groups. Missing SND, duplicate names, invalid
  extensions and early removal require separate checks. A failed PGM reread
  preserved 55,216 bytes of state in the tested version.
- APS restored eight Programs and referenced Sounds. A corrupt extension
  produced `F500` before Program loading. Removal **after** successful
  preflight could leave native data cleared or partly loaded. Preflight
  alone does not guarantee rollback. Verify RAM after an actual failure.
- Test Song, mixer and echo changes during playback, then restore the prior
  values. The emulated mixer checks covered state and DSP writes only.

## Timing

The [520-row dataset](timing-correct.csv) contains observed CPU results for
all 7 and 13 native Timing Correct choices at every requested Swing percentage
from 50 to 75. `T` denotes triplets. `second_tick` is relative to the pair's
origin. It is a calculated grid location, not a recorded onset.
The observed integer expression was
`(interval_ticks * effective_percent + 25) // 50`.

| At 66% requested | 3.10e effective / tick | B5 effective / tick |
| --- | --- | --- |
| 1/8 | 66% / 63 | 66% / 63 |
| 1/16 | 66% / 32 | 66% / 32 |
| 1/32 | 50% / 12 | 66% / 16 |

3.10e keeps Swing only on indices 1 and 3. B5 adds 1/4, 1/4T, 1/64,
1/64T and two OFF choices. At 120 BPM and 96 ticks per beat, four ticks
are about 20.83 ms. On the tested held-repeat branch B5 skipped an OFF
case where 3.10e entered the call path. Later port experiments added
subdivisions and persistence across parameter files and battery-backed
startup. The table above describes **unmodified firmware calculations**.

Timer0 uses `244B:0686` in the RAM copy. In 1,915 aligned bytes, 333 of
621 instructions matched exactly and 288 differed in address operands.
Both tempo calculations returned the same reload at unit scale across
2,701 settings from 30.0 to 300.0 BPM. These checks do not prove identical
playback under load, MIDI jitter, analog timing or perceived groove.

The Clock enqueue gate is at `FD3D9`. The helper at `E9899` conditionally
masks port 4. In extension experiments two emulated UARTs carried position,
Continue, Clock and Stop. Duplicate routes were suppressed in CPU tests.
Clock and MTC reception used a **test-side Timer1 wrap model**. A separate
SMPTE generator check decoded 11 consecutive 30 fps frames from emulated
RTS edges. Footswitch evidence comes from a modeled PPI on CPU.

## Evidence limits

The December 2026 comparison, boot probes, sequence and PCM studies and
successive integration runs used different test programs. A physical
operator reported menu and zoom issues in an earlier extension build.
Later corrections were exercised in MAME. There is no general hardware
sign-off here for 3.10e, actual SCSI devices, analog audio, SMPTE, pedal
timing or the public examples. See [evidence definitions](systems.md).
