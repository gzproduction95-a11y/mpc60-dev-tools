# Validation and memory budget

## Scope

The candidate is an original-EPROM developer toolkit. The runtime is a
controlled cold foreground or retained cold payload on stock Vimana 3.15B5.
The tools compile, package and independently verify eight examples. See the
[compatibility table](compatibility.md) for emulator, physical and host scope.

| Evidence | What was checked |
| --- | --- |
| Host | Invalid dependency and sample input, reproducible setup inputs, byte-identical old Hello/Audition, bounded SYS header, exact FAT12 and full HFE decoding. |
| Fresh environment | Python venv created and MCP installed; upstream HxC installed online and from its pinned ZIP. A standalone build in an isolated environment with TAO/YANG unavailable reproduced the example media. A separate isolated Python 3.10.21 replay used an offline wheel directory and pinned HxC archive, reproduced all 24 example media outputs and passed the MCP Hello run. |
| Independent developer | The English quick start was followed against a copied working set. A new title on a copied page was built and checked over genuine MCP stdio, including screen, button, RAM, PNG and original-screen return. An isolated replay of the RC1 ZIP then reproduced all 24 SYS/IMG/HFE files and exercised a new program and imported WAV. For RC2, the replay receipt is carried forward with its original RC1 identity. All example media and executable source are byte-identical between the two packages. |
| MAME panel and graphics | Two distinct Pad selections, logical wheel in both directions, direct 1,920-byte VRAM and cursor/indicator updates, native text restoration, native Main. |
| MAME audio | Exact Audition stock and imported WAV tests. Active stop, silence after release, removal of the temporary native Sound and return. |
| MAME runtime | Recovery of temporary graphics state, stock ALL load/play/stop, retained lease/code/data across native load/play/stop, Program valid and invalid bounds, repeated complete and short file reads, missing-file handling and one MIDI Clock byte per UART. |
| Selected example runner | The input monitor and optional Program Note case passed in one batch. Their receipts cover both guest wheel directions and two Pad ordinals, checked Note ranges and unchanged Program pool bytes. |
| MAME negative control | Deliberate smaller Sequence upper bound rejected at SYS startup. The prospective 1,536 bytes were unchanged, and the rejected branch did not jump into native startup. This was a synthetic emulator injection. |
| Physical | The previous Audition smoke test passed on one stock-B5 unit. The combined graphics/Pad/wheel disc is the remaining physical case. |

The release includes the independent RC1 consumer receipt. Its MCP test used a clean stdio client and exercised all ten tools. A follow-up against the extracted RC2 archive passed with Codex CLI 0.171.0. The local Codex App Server discovered all ten tools in an ephemeral session. Direct calls started MAME, reached Hello, produced the Soft 1 reply, returned to stock Play/Record, and stopped the emulator with the disc unchanged. This check sent no model request.

The receipt JSON files in the release describe specific targets and ROM, SYS
and disk identities. A disposable IMG with the user's native ALL tests
surviving playback independently from the archive's HFE examples. Neither
the ALL file nor emulator ROMs are in the distribution.

## Developer replay in RC10

The isolated consumer run used the packaged instructions on macOS ARM64.
Python 3.10 installed MCP from local wheels and HxC from the pinned upstream
archive. Setup reported six verified ROM inputs in a single JSON document.
The run reproduced all eight example sets and their checksums, with private
source workspaces and network access unavailable.

An external project changed Hello to respond to Soft 2 and used a new
LCD title and its own SYS name. The developer scenario compared the opcode
from its NASM listing with actual MAME RAM, pressed Soft 2, observed the
new state and returned to stock Play/Record. Changing the expected opcode
made the same test fail at the RAM assertion and close its MAME child.
A separate Input Monitor scenario exercised both wheel directions and two
Pad selections. Each run retained its input media bytes.

The optional debug listing was checked without changing the generated
SYS, IMG, HFE or their hashes. The release verifier rejected a copy of
the archive with changed README contents and also rejected that copy
against the expected external digest.

## MAME machine selection

The default remains MAME 0.289 `mpc60scsi` with the complete software
matrix above. The same stock 3.15B5 ROM and verified floppy media also
passed four paths on the optional `mpc60` base machine.

| Example | Base machine evidence |
| --- | --- |
| Hello | Cold SYS contents, native-tail recovery, LCD, Soft 1 and return to Play/Record. |
| Graphics | Full bitmap comparison, Pad and wheel changes in video RAM, native text restoration and return. |
| Input Monitor | Existing MCP client observed both guest wheel directions and distinct Pad ordinals, then returned and shut down with unchanged test media. |
| Audition | The standard tone loaded and stayed ready through the idle interval. Preview, active stop, voice release, temporary Sound cleanup and return all passed with the exact example disk. |

These runs establish the named MAME paths. See [compatibility](compatibility.md)
for physical model evidence and the scope of other host platforms.

## Runtime memory envelope

| Area | Budget and ownership |
| --- | --- |
| Stock SYS-loaded body | 4–1,024 bytes after the MZ header; only the exact overwritten native bytes are restored from the machine's own ROM. |
| Early stack tail | 128 bytes of already-owned BIOS startup stack, plus the transfer and NMI frame described in the boot contract. |
| Normal foreground lease | 1,536 bytes from the top of the cold empty Sequence area. Hello, Audition, Input Monitor, State, MIDI and File return it on exit. |
| Disk read buffer | At most 256 bytes within the normal lease, beyond the compiled page area. It has no separate allocation. |
| Graphic foreground lease | 3,072 bytes. The 1,920-byte bitmap begins 1,024 bytes into the leased page. Mode and pointer restore before native handoff. |
| Resident example | Retains the normal 1,536-byte lease through native startup. No background execution is installed. Cold reset restores stock pool sizing. |
| Audition sample | Uses the native Sample allocator for at most 44,100 PCM words and one owned native descriptor. Cleanup at normal exit frees both. |

Application call-stack high-water under arbitrary code and physical interrupt
stress is not established. The examples use the known native stack profile
and each interface describes its ownership. The cold guard stops on an
unexpected layout. Remove the test disc and cold boot with the usual media
after a rejected startup.

### Foreground stack observations

Add `--observe-stack` to a Tools smoke command to record foreground-stack
writes in MAME. The observer follows the stock B5 foreground segment
`144D` from the page's first stack write through the debugger breakpoint at
native handoff. The receipt records entry SP, minimum observed SP, lowest
observed physical write, and the difference from entry SP.

With the original 3.15B5 ROM, the graphics case observed SP moving from
`26BA` to `264C` (110 bytes). The custom configuration-file case observed
`26BA` to `25D8` (226 bytes) during the bounded native read and exit.
These figures belong to the tested simulator paths. The early bootstrap
tail is accounted for separately above. Stack use for other callers,
interrupt schedules and hardware remains outside these measurements.

## Release scope

The release source and media are built from an explicit allowlist. The
dependency and origin review lives in [provenance](provenance.md). The
candidate can be staged without a license text for internal review.
Publication requires the confirmed project license and user approval.
