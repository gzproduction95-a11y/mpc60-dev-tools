# Akai 2.14 on the MPC60

[简体中文](stock-214.zh-CN.md) · [Compare systems and check the ROM](systems.md) ·
[Address index](stock-214.csv) · [3.10e](stock-310e.md)

**2.14 looks for `SYSTEM.SYS` before the application initializes.** It can
load a custom MZ file, but a renamed B5 example has the wrong stack, memory
layout and continuation. This research targets the combined stock CPU ROM
with SHA-256 `b283eaf6fd13892c15bd2d2081d9520c0a94d3333218ebaf431e9e593ce1a165`.

```sh
python3 -B -m tools.research --system 2.14 FE00:1D67
python3 -B -m tools.research --system 2.14 05F4:9B92
python3 -B -m tools.research --system 2.14 "Sound"
```

The stock observations and experiments below use MAME 0.289, `mpc60scsi`
and BIOS `v214`. The early boot probes required no ROM injection, vector
adjustment or forced instruction pointer. An **extension** means an
independently tested program running on those EPROMs. Its features are
outside the stock firmware and the public B5 runtime.

## Boot

| Phase | Address | Stock behavior |
| --- | --- | --- |
| Reset | `FFFF0 → FE00:1C00` | BIOS initializes SS, DS and ES to zero and uses stack `0000:2FDC`. |
| Loader setup | `FFD26`, `FFD30`, `FFD7E` | Installs INT 45h at `FE00:0000` and supplies fixed root name `SYSTEM.SYS` and load segment `02FE`. |
| MZ load | `FE000–FE1D3` | INT 41h opens the file. Reads 28 header bytes, checks MZ, computes payload size from pages and header paragraphs, reads in chunks up to 16 KiB, relocates and closes. |
| Entry | `FFD4B–FFD63` | A far jump may select a header stack. With CS, IP, SS and SP zero in the tested header, entry was `02FE:0000` with the BIOS stack. There is no new far-call return frame. |
| Native fallback | `FE00:1D67 → C000:0008` | Used by the successful handback experiment. The application copies initial data, clears RAM and transfers at `C005F` to `D894:0000`. |

The early test compared three cases. A disk with a differently named 3.x
SYS entered native startup. Changing the directory name alone caused the
3.x payload to load at `02FE0` and stall at its stack guard. A 51-byte MZ
with a 19-byte purpose-built probe executed and returned to native startup.
SP observed after two pushes was `2FD8`, consistent with `2FDC` on entry.
The BIOS region `[FE000,100000)` matches the studied 2.12 image, but the
application data and entry points diverge. Never select this profile for 2.12.

## Memory

The MZ body starts only **32 bytes** below the initialization destination.
Data from `F2B80` fills `[03000,0AAF0)`. The subsequent clear loop compares
against segment `1E97`. Native runtime DS is `05F4`. A SYS can be loaded
successfully and still erase itself when native startup resumes.

- The entry trace had `DS=0000`, `ES=02FE`. At `C000:0047` the clear
  continuation had `DS=F2B8` and `ES=0300`. At the callback, SS, DS and ES
  were `05F4` with SP `D370`. These are snapshots of different phases.
- The one-shot probe restored the initialization callback at physical
  `05F14` to `C021:0004`. The foreground experiment restored task row 8 at
  `05EFE` to `C035:000D`. The dispatcher at `D894:0236` reads 18-byte rows.
  Main `C35F:0008` was reached once. At 45 simulated seconds the eight-line
  Play/Record display matched the empty control. At 18 seconds it was still
  possible to see a drive-wait screen.
- A nonzero Sequence limit survived the observed startup through
  `D4B6:000E`. The base far pointer is at `DS:9B96`, the limit at `9B92`,
  lookup scratch at `9B9A` and live end at `9B9E`. The base was `1000:E970`.
  Check all of them, including segment words, before assuming space is free.

| Separate MAME builds | Sequence reservation | Upper limit or observation |
| --- | ---: | --- |
| Empty stock | 0 | `7000:FFFE` |
| One-shot resident | 1 KiB | `7000:FBFE`, probe at `7FC0:0000` |
| File / input probe | 8 KiB | `7000:DFFE`, 4 KiB of data checked |
| Track / sequence queue experiments | 16 / 20 KiB | `7000:BFFE` / `7000:AFFE` |
| Later integrated experiment | 187,170 bytes including guards | Single `SYSTEM.SYS` on the boot disk, no permanently reserved Sample RAM |

These values are measured footprints, not recommended budgets. A corrupted
file probe still returned to Play/Record. In the 8 KiB input experiment the
reservation remained even on a CRC rejection. Check the actual limit instead
of assuming an error frees every allocation. The later single-file experiment
read a small MZ first and then additional content from the same file.

## Panel

Play/Record runs at `C22A:0002`. The call at `C2598` reads a key through
`D97F:002A`. The probe preserved register and flag results. SK1 (`78h`)
toggled Track off/on and SK2 (`79h`) toggled Solo on/off. Disk and Main
remained reachable with valid and corrupt media. The visible track at
`DS:A04C` maps through `94E8` to the internal track at `9D36`. Solo state
is at `4C32`. The panel slider receiver at `DD2F:0208` updates `DS:8B4F`.

The 40×8 text shadow at `0000:2C2A` and cursor at `0000:2EAA` belong to
segment zero. Using native DS here would read unrelated state.
A graphics extension preserved the text shadow and cursor while
displaying 240×64 graphics. A press started on one page can be released
on another. Tests checked both directions, empty held-key state on exit,
and actual DSP starts from two recorded tracks through mute and solo.
Across later comparisons, 24 screen captures covered the track, Pad and
sequence selection pages. Six more 1,920-byte captures covered waveform
and processing states. These are LCD memory comparisons.

**Pad identity.** Native panel decode uses A/B offsets at `DD405` and
`DD506`. The test SEQ retained Pad values 1, 33 and 49 on disk. Native
playback uses five low bits at `F532A`, in the RAM copy entered at
`0579:000F`. The stock control produced DSP start addresses 80, 80 and 912.
Values 33 and 49 therefore reused A02 and B02. Storing a larger number
does not create another bank. Distinct C/D assignments require an extension.

## Sequence

Watch `DS:9D34` (playing), `9D35` (next) and `7E10` (transport) together.
The native selector `C22A:0311` uses `D602:000B` for lookup. During handoff
the queued slot briefly became `FFh` before returning to zero. Two recorded
two-bar sequences demonstrated that the first sequence kept playing until
the boundary. Later extension tests covered slot 96, replacing a request,
leaving the page before the change, End and Loop Off preservation.

| Context | What to check |
| --- | --- |
| `DS:94A6` | Active edit versus committed record. Snapshot before interpreting pointers. |
| `94B0`, `94AC`, `94B4` | Body start, end and ring origin. A rotated file had a 14-byte offset with unchanged logical notes. |
| `94BC`, `94B8`, `94E0`, `A059` | Low and high gap pointers, pending delta and elapsed time. A Step Edit case needed 120 pending ticks to join both sides. |
| `94CC`, `A06E` | Tick and alternate Song state. A stopped seek must use the correct context. |

Keep track and Pad fields distinct. A fixture with track 2 and Pad 1
exposed a swap hidden by the original equal values. `F170:000E` reported
seven bytes for a complete test note. The close path at `D55E:0008` can
commit. Formatting an empty slot can change the visible track. A failed
first edit must not remove an existing sequence.

**Extension checks.** The test matrix included velocity, timing and duration,
numeric and wheel input, cancellation, a first note, overlapping notes,
delete, group replacement, move/duplicate, capacity rejection and disk reload.
Groups of 2, 3 and 4 used 12, 8 and 6 tick spacings in a 24-tick cell.
A note drawn at the next bar can belong to the previous bar before its
marker. Verify the persisted event, not just the LCD. Stopped locate reached
ticks 120, 528 and 144. Playback and looping were checked separately.

## Audio

The native table at `05F4:A656` has **34 Sound records of 59 bytes**.
Decimal byte offsets are 0 for the name, 18 for the PCM start and 22 for
length. The signed millisecond start and end fields are at decimal offsets
34 and 36. Older files can have negative or out-of-range values. Check the
physical extent before using either field. `C75F5` was the input call in the observed first Edit Sound page.
The Sound ID at `SS:[BP-15h]` applies only to that frame. Resolve the current
slot, assignment and length again after a change. The free-space routine
`DF05:000C` totals 80 extents. Neither total free memory nor a free slot
alone proves allocation will succeed. Compaction can move a source even
on failure.

### PCM and voices

The read experiment called `EF8C:0005` in blocks of at most 56 words.
It checked the foreground, segments, DSP lock at `DS:BF44`/`DS:BF46` and
voice 1 timers at `B1BB` and `B1DB`. It waited for voice 1 while other
voices could play, restored the DSP latch and released its own lock.
The scan took 2,858 block reads. It captured 24,192 words while voice 3 was active.
The display comparison covered all 240 columns. Writes through `EFBF:0001`
required additional stopped-transport and idle-voice checks.

A 512-word mono test processed only samples 80 through 479 for a 2–12 ms
range. Cancellation left PCM intact. Fade, normalization, trim, zero
crossing, zone copy, capacity, source switching, preview and export each
had separate checks. A later point-edit experiment split 16,000 samples
into 3,013 and 12,987. Both odd tails survived SND cold reload and Pad
playback. **Stock SET endpoints remain in milliseconds**, even when an
extended SND workflow preserves individual points.

Stereo tests included two-channel audition, temporary and permanent zone
copies, 445 points per channel on reload, paired voice release and cross-channel
insertion. Mono-to-stereo duplicated the source. Stereo-to-mono selected
the left channel in the tested conversion. A boundary-search comparison
found files with start beyond end. Preserve them on inspection, reject
an invalid playback span and distinguish full-raw preview. A comparison of
release timing differed by up to 9.893 ms in MAME. This is not a hardware spec.

### Sampling and DMA

**The level meter can overwrite a sequence before Record starts.** The native
path at `DE06:0002` installs an IRQ. `DE1A3` sets up DMA1 from ADC port
`01A0h` for 2,000 words at the Sequence base. Native sampling also uses
Sequence RAM and can reinitialize it on exit. Check meter, capture, pre-roll,
cancellation, stop, IRQ restoration and the end marker as separate phases.

| MAME condition | Result |
| --- | --- |
| Stock empty machine | Longest selectable single take was 4.9 s. An earlier resident build reduced it to 3.2 s. |
| Extension with modeled ADC | 6.5 s gave 260,000 samples. A cold stock SET read restored 390,000 packed PCM bytes. A 999 ms pre-roll crossed 64 KiB. |
| Extension with only 194 Sequence bytes left | 26.2 s gave 1,048,000 samples at 40 kHz in Sample RAM. Audition and discard restored capacity and sequence data. |
| Sample memory variants | 1,048,576 words in the emulator and a 524,288-word **RAM-table model** were checked. The smaller physical configuration was not measured. |

### Program and extended Sounds

Separate programs added four-bank assignment, eight Programs and a larger
Sound directory. These tests used original EPROMs **plus** the program.
They exercised 35 and 64 Sounds, blending native and extended slots,
unassigned Sound preservation, copy, rename, delete, compression and
recording with the native table full. Truncating Sound 37 after loading
36 released temporary storage and preserved the original project.
Stock SET/ST1 cannot describe this extended directory.

Other tests covered shared Notes, Tune, choke groups, velocity switching,
layers, Attack and Decay, variation, After, Note Repeat, 16 Levels, step
editing, event copying, Program copy and initialization. Check voice
ownership per trigger. Two Pads can share a Sound and still need different
mute behavior. None of the above establishes a stock 3.x Program API.

## Files

| Stock format or path | Evidence and pitfalls |
| --- | --- |
| SND | `C04F:1BFD` validates the version. `DAC4:03E2` reads a 31-byte base header. A version-0 fixture loaded. The tested version-2 file failed the stock check. |
| SET | `C8B5:085E` accounts for 3,072 header bytes and three packed bytes per two 12-bit samples. A 512-sample fixture yielded 3,840 bytes. `SYSTEM.SET` cold-loaded the assignment. |
| ST1 / ST2 | Two 280,000-sample Sounds produced 730,110 and 116,034 bytes. Removing both 3,072-byte headers gives 840,000 packed bytes. Cold reload and resave matched both files. |
| SEQ / ALL | ALL stores sequences and Songs separately from Sounds. `SYSTEM.ALL` autoloaded. A 671-byte native file survived manual reload and resave apart from expected dirty flags. |
| SCSI | Device logic near `F4FFA` uses `0220h`, `0222h`, `0228h` and `0230h`. The 649-byte overlap at `F5096` with 3.x concerns low-level bus logic. No evidence here establishes SCSI SYS loading. |

A wrong second disk prompted another request and remained unchanged.
Selective ST1 loading preserved two other Sounds. Refusing overwrite or
saving to a full volume left the disk unchanged. Compare decoded audio
as well as file bytes. Native SET status bytes may change on resave.

### Version boundaries and interchange tests

| ALL field | Stock 2.14 | B5 |
| --- | --- | --- |
| Format identifier | `04 02` | `04 03` |
| Fixed bytes per Sequence | `CAh` | `151h` |
| Length and ring offset | 3 bytes each | 4 bytes each |
| Comparable two-sequence Song fixture | 671 bytes | 941 bytes |

Stock 2.14 rejected the newer fixture before clearing. B5 converted the
older four Pad events to Notes 37, 38, 58, 58, losing a distinction. Changing
the header alone is unsafe. Extension tests used the actual Program mapping,
validated the complete file before replacement and checked a rotated
131,269-byte event area with a 65,545-byte offset. The 131,719-byte result
matched the input. Truncated Songs, invalid offsets and invalid SysEx track
numbers were refused with the original project preserved in those tests.

- **PGM and APS** were added by an extension. Match Sound names uniquely,
  check references and space, and distinguish missing files from partial
  reads. A 17,843-byte APS and three SND files restored a Program.
  Multi-Program tests included eight slots, mixer state and independent
  startup without a SET. A directory error `FF04` occurred with many files.
  In that test closing handles and refreshing disk state mattered.
- **SND compatibility** included point-based files, two MPC3000 mono inputs
  of 16,000 and 70,003 samples, and split long Sounds. Two 800 KiB data disks
  carried 527,360 and 520,640 samples for the 26.2 s case. These are separate
  from stock ST1/ST2 and the Tools 720 KiB boot layout. An interrupted
  second volume can leave the first volume written.
- **Precision** depends on the path. An early import mapped sample positions
  123 and 77,777 to 3 and 1,944 ms at 40 samples/ms. Later point-aware SND
  tests retained exact endpoints. Do not infer the same precision for SET.

## Timing

Timer1 enters `FE00:1DA2` and dispatches INT 42h. `DDB94` updates
`DS:5505` roughly every 10 ms. The fine counter at `FF58h` has a 25,000-count
period in this model. Treat a pending wrap as a timing ambiguity.

A scan plus MIDI Time Code experiment found an approximately 400 ms delay
in a native arithmetic loop at `04AE:0137` (ROM `F4797`). An earlier run
received 552 of 600 messages. A bounded alternative in the extension
received all 600 twice. A regular Clock comparison received 240 ticks.
This is evidence about that workload and emulator, not a universal MIDI fault.

- The native Sync Out parameter is at file offset `260h` in the tested PAR.
  The second Clock route was session state in the 2.14 extension. UART traces
  covered Start, Continue, Clock, Stop, position, duplicate suppression and
  second-output-only operation. At bar 2 the two outputs carried `F2 10 00`.
- A separate Program experiment routed MIDI Notes 35–98, including Notes
  with no assigned Pad, captured duration and variation and retained Note Off
  destination across routing changes. Soft Thru, channel, Local, CC20,
  two drum outputs and restoration via PAR, SEQ or ALL were tested separately.
  Four ordinary SysEx messages totaling 110 bytes survived event round trip.
- Master, Sequence and Program mixer sources have different ownership.
  Native levels use 0–127 where the compared Program levels use 0–100.
  Tests checked pan, level, individual sends, echo and automation. Quantization
  can change a DSP value even when the musical setting is equivalent.

## Evidence limits

The stock controls, diagnostic builds, expanded-Sound branch and later
integrated builds were separate checkpoints. Their results cannot be added
together as one release certification. No hardware, real Gotek, analog ADC,
MIDI receiver or board-level timing claim follows from these tests. See the
[research guide](systems.md) for evidence labels and [compatibility](../compatibility.md)
for what the distributed Tools actually run.
