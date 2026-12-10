# Quick start

Starting with a new machine? Use the [first-run setup and check](first-run.md).

Use a local terminal in the extracted MPC60 Tools directory. The full workflow
was exercised on macOS with Python 3.12, NASM, HxC's command-line converter
`hxcfe`, and MAME. The Python MCP package requires Python 3.10 or later. If you downloaded a
release ZIP, see [how to verify it](troubleshooting.md#verify-the-package).

## 1. Prepare the inputs

Supply your own 256 KiB combined Vimana 3.15B5 ROM. The builder checks its exact
SHA-256. If you already have your own four individual 3.15B5 dumps, combine
them locally by chip label:

```sh
python3.12 -B -m tools.romprep --ic2 "$ic2" --ic3 "$ic3" \
  --ic4 "$ic4" --ic5 "$ic5" --out stock-b5.bin
```

The command checks the complete combined image before publishing it to a new
file. Keep your ROMs as private inputs.

Obtain NASM, MAME and the HxC command-line converter from their upstream
distributions. Keep `hxcfe` with the shared libraries shipped alongside it.
For a package-managed installation, see [NASM](https://formulae.brew.sh/formula/nasm),
[MAME](https://formulae.brew.sh/formula/mame) and [HxC](https://github.com/jfdelnero/HxCFloppyEmulator/releases).

Use a disposable project-local environment for MCP. Replace the sample paths
with those on your machine.

```sh
rom=/path/to/stock-b5.bin
hxcfe=/path/to/hxcfe
support=/path/to/support-roms
python3.12 -B -m tools.setup --install --hxcfe "$hxcfe"
```

Add `--install-host` if you want an existing Homebrew installation to install
missing NASM and MAME. On macOS, use `--install-hxc` instead of
`--hxcfe` to fetch the verified upstream HxC CLI into `local/hxcfe-2.16.13.1`.
With an offline copy of that same upstream ZIP, supply `--hxc-archive`.
The installer preserves the upstream license and component notices in the
local HxC directory.
When setup installs HxC, set the `hxcfe` shell variable to the absolute
`host_tools.hxcfe` path printed in the JSON report. Use that path in the
following commands.
Supply tool paths with `--nasm`, `--mame` or `--hxcfe` if
they aren't on PATH. To install MCP offline, pass `--wheelhouse /path/to/wheels`
with a wheel directory containing the requirements and their dependencies.
Omit `--install` and `--install-host` to check dependencies without changing the
environment. Setup prints the resolved executables and MCP Python path as
JSON on standard output. Installation progress goes to standard error.

## 2. Build and test

```sh
python3.12 -B -m tools.bundle --rom "$rom" --hxcfe "$hxcfe" --out build/examples
python3.12 -B -m unittest discover -s tests
python3.12 -B -m tools.smoke --rom "$rom" --support-roms "$support" \
  --build build/examples/hello --out build/check-hello
```

The default emulator target is `mpc60scsi`. Pass `--driver mpc60` to a
smoke or example check for MAME's base machine without its SCSI
controller. The same ROM inputs and example media apply. See the
[compatibility table](compatibility.md) for verified paths.

Before starting MAME, arrange your own auxiliary ROMs as follows.

```text
support-roms/
  mpc60/
    akai mpc60 panel eprom op v1-1 2764.ic2
    mpc60_voice_1_v1-0.ic17
    mpc60_voice_2_v1-0.ic18
    upd78c11g-044-36.ic1
  hd61830/
    hd61830.bin
```

To verify your ROM inputs before launching MAME, run the setup command
with `--rom "$rom" --support-roms "$support"`. The JSON names each input and
identifies missing files, incorrect sizes, or mismatched digests. The
auxiliary identities are those of the MAME 0.289 configuration used in
validation.

Each example directory contains SYS, IMG, HFE and SHA-256 checksums. The
builder checks the FAT12 file contents and independently decodes all 1,440
sectors of the HFE. Use a new output directory for each build and test to
preserve earlier artifacts and logs. Add `--all-examples` to bundle all eight examples. Use the same command for the Audition
example with `--build build/examples/audition --audition` and a fresh `--out`.
See [Audition](audition.md#use-your-own-sample) to build a disk with your own short WAV.

To check several selected examples and keep a separate result for each,
build them with `tools.bundle --all-examples`, then run:

```sh
python3.12 -B -m tools.check_examples hello input graphics \
  --rom "$rom" --support-roms "$support" --builds build/examples --out build/checks
```

The command stages a verified copy for Input Monitor before handing it
to MCP. It uses fresh MAME instances and writes one log per example and a
combined `summary.json`. The Input check uses the installed MCP environment
(`--mcp-python` can override it). Supply your own nonempty native ALL
fixture with `--native-all` when checking `resident`. The optional
`program-notes` target expects a separate build in the `program-notes`
subdirectory of `--builds`. Choose the examples affected by your change
to avoid repeating unrelated verification.

## 3. Make your own page

For a separate reusable project with `make init`, `make build`, and
`make test`, start with the [project template](../examples/project-template/README.md).
You can also call the Python builder directly as shown below.

Copy `examples/hello/page.asm` to a new project and change its title or key
behavior. Use `--page` to give the builder that source. Stock B5 runs this
template as a cold-start foreground page. See the [page development guide](page-development.md)
for register and memory contracts.

```sh
cp examples/hello/page.asm my-page.asm
# Edit the page title in my-page.asm.
python3.12 -B -m tools.build --rom "$rom" --hxcfe "$hxcfe" \
  --page my-page.asm --out build/my-page
```

Use the [AI debugging guide](agent-guide.md) for the custom page. The automated
Hello smoke test uses the included Hello display text as an assertion. A
custom title has its own smoke assertion.

To exercise the logical wheel input with the included monitor, build
`examples/input/page.asm` using `--page`. With that HFE and
`--title "MPC60 INPUT MONITOR" --input-demo`, the MCP test verifies both wheel
directions and two distinct Pad ordinals displayed by the guest page. The monitor
uses logical +/- key codes also emitted by the corresponding panel buttons.

## Try bitmap graphics

Use the included 240×64 example and the larger cold foreground lease.

```sh
python3.12 -B -m tools.build --rom "$rom" --hxcfe "$hxcfe" \
  --page examples/graphics/page.asm --reserve-bytes 3072 --out build/graphics
python3.12 -B -m tools.smoke --rom "$rom" --support-roms "$support" \
  --build build/graphics --graphics --out build/check-graphics
```

The check compares the whole canvas with emulated LCD VRAM and verifies a
native text-mode return after Main Screen. Press Perc 4 to add a lower
left marker and turn the data wheel to move the lower right marker. See the [foreground API](api.md)
for buffer ownership and return contracts.

## Retain a cold-start payload

Build `examples/resident/page.asm` with the default 1,536-byte lease.
The normal tools page returns its lease on exit; this example deliberately
keeps it until reboot. To exercise the retained payload after native playback,
run the smoke command with `--resident --native-all /path/to/nonempty.ALL`
and a fresh output folder. This regression uses a disposable IMG containing
your supplied ALL file. See [resident handoff](api.md#resident-handoff).

## Read a small configuration file

Use `tools.build --page examples/file/page.asm --data-file examples/file/TOOLDATA.TXT`
with the ROM, converter and fresh output options from step 3. The builder adds
the file as TOOLDATA.BIN. To validate the exact read and short-read behavior,
run `tools.smoke --disk --data-file examples/file/TOOLDATA.TXT` with the built
image and your supplied ROMs. The existing example expects its small marker
and can be edited to handle a different binary record.

To give the config file your own name, pass `--data-name SETUP_2.CF`
together with `--data-file`. Pass that name to `tools.smoke --disk`
as well. The build uses one DOS 8.3 name for both the native reader and
the file in the disk directory. Use a non-SYS extension and one to
256 bytes of payload.


## Inspect a Program Note

The optional Note example exercises the checked read-only Program and Pad-map queries.
Build it separately from the eight standard examples.

```sh
python3.12 -B -m tools.build --rom "$rom" --hxcfe "$hxcfe" \
  --page examples/state/notes.asm --out build/program-notes
python3.12 -B -m tools.smoke --rom "$rom" --support-roms "$support" \
  --build build/program-notes --program-notes --out build/check-program-notes
```

See [Program Note records](api.md#program-note-records) for the call contract
and research layout.

## Inspect a disk before opening MAME

```sh
python3.12 -B -m tools.inspect_media build/examples/audition/HELLO.HFE
```

The JSON lists the root directory files, byte lengths and SHA-256 hashes.
For this disc expect `HELLO.SYS` and `TOOLDEMO.SND`. The HFE reader
checks every sector independently. Its `img_sha256` is the hash of the
reconstructed raw disk and should match the SHA-256 of the paired IMG.
You can also inspect the IMG or SYS directly. The command validates the
Tools cold MZ and 720 KiB FAT12/HFE profiles. It reads the file without
starting an emulator or modifying the disk.

## Troubleshooting

See the [troubleshooting guide](troubleshooting.md) for package checks,
ROM and dependency errors, media inspection and MCP diagnostics.
