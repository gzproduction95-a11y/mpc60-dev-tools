# Start MPC60 Dev Tools on a new computer

[简体中文](first-run.zh-CN.md) · [Manual development workflow](quickstart.md)

The verified host is **macOS ARM64 with Python 3.12**. The MCP package requires
Python 3.10 or later. The first-run check builds all eight examples for
**stock Vimana 3.15B5**, checks their disks and runs one Hello session over MCP
stdio. Use a terminal in the toolkit directory. A release ZIP can be used
without Git. Check its [SHA-256](troubleshooting.md#verify-the-package) first.

For [3.10e and 2.14 research](research/systems.md), use the offline
lookup commands in that guide. You can skip the B5 installation below.

## 1. Get Python and choose how to install the tools

| What you have | What to use |
| --- | --- |
| Working Python 3.12 | Reuse it. Run the checks below, then use that executable for all toolkit commands. An absolute path works. |
| Homebrew and no Python 3.12 | Run `brew install python@3.12` and use `"$(brew --prefix python@3.12)/bin/python3.12"`. |
| No Homebrew and no Python | Install a 64-bit macOS Python from [Python.org](https://www.python.org/downloads/macos/) and run the checks below. For the tested 3.12 line without modifying system Python, use the standalone [uv installer](https://docs.astral.sh/uv/getting-started/installation/) and run `uv python install 3.12`. Find the interpreter with `uv python find --managed-python 3.12`. |
| Cannot install Python on this computer | Use an existing approved computer or a managed VM with a working interpreter and the native tools below. The toolkit can be extracted there without Git. The build and MCP server both run Python. |

Set `PYTHON` to the verified interpreter in the terminal you will use:

```sh
PYTHON=python3.12  # or an absolute path, such as the value from uv python find
"$PYTHON" --version
"$PYTHON" -c 'import platform, sys; print(sys.executable, platform.machine()); assert sys.version_info >= (3, 10)'
"$PYTHON" -m ensurepip --version
"$PYTHON" -m venv --help
```

### Homebrew route

Check `brew --version` and `brew --prefix`. If `brew` is absent, install using
the official [Homebrew installation instructions](https://docs.brew.sh/Installation).
On Apple Silicon they also offer an official `.pkg`. If instructed, install
Apple Command Line Tools via `xcode-select --install` and verify with
`xcode-select -p`. After installation, run the installer's shell setup
instructions. For the default Apple Silicon prefix, the current shell can
load it with `eval "$(/opt/homebrew/bin/brew shellenv)"`. Open a new terminal
after making the change permanent in your shell profile. A working setup
returns a version and expected prefix, typically `/opt/homebrew` on ARM64.

The toolkit uses an existing Homebrew with `--install-host` to install missing
NASM and MAME. You can alternatively run `brew install nasm mame` first. Brew
may move to later versions. For the pinned first-run check, use the versions
below and pass their absolute paths when the installed versions differ.
Installers may need user interaction and permission. The toolkit leaves
host-level Python and Homebrew installation to the operator.

### No-Homebrew route

Obtain the native binaries for your host and pass their absolute paths.
Keep each executable with the libraries from its own distribution.

| Tool | Source and installation | Verify |
| --- | --- | --- |
| NASM **3.02** | Download from [NASM](https://www.nasm.us/). On macOS you can build the release source from an extracted archive with Apple Command Line Tools. Run `./configure --prefix="$HOME/.local/mpc60-host"`, `make`, and `make install` in the source directory. Use the resulting `bin/nasm`. | `"$NASM" -v` reports 3.02. `ndisasm -v` checks the optional disassembler. |
| MAME **0.289** | Use [official Windows binaries or source](https://www.mamedev.org/release.html). On Apple Silicon as an alternative to Brew use the [0.289 macOS ARM64 SDLMAME distribution](https://sdlmame.lngn.net/) with the [SDL3 runtime](https://github.com/libsdl-org/SDL/releases) listed by its distributor, or build the official `mame0289` source using the [MAME compilation guide](https://docs.mamedev.org/initialsetup/compilingmame.html). Extract the archive to a directory you control and retain its support files. Use the distributor's integrity and OS installation checks. | `"$MAME" -version` reports 0.289 and `"$MAME" -listfull mpc60scsi` lists the driver. |
| HxC **2.16.13.1** | On macOS use `--install-hxc` to download and verify the pinned [upstream HxC archive](https://github.com/jfdelnero/HxCFloppyEmulator/releases/tag/HxCFloppyEmulator_V2_16_13_1), or include `--hxc-archive` with that ZIP already downloaded. With manual installation, extract the command-line distribution and keep the executable with its runtime libraries. Pass `--hxcfe` to use it. | `"$HXCFE" -help` reports libhxcfe 2.16.13.1. |

The no-Homebrew run with explicitly supplied verified executables follows the
same check below. Windows, Linux and other architectures are acquisition
options, with the full chain on those host environments still unverified.

## 2. Supply ROMs from outside the toolkit

Use your own ROM dumps or files supplied to you with permission by their
rights holder. To obtain chip dumps from a unit you own, a qualified service
or a compatible reader can read the EPROMs with the correct device profile.
Keep the chip labels, machine/revision and original readbacks together.
The toolkit can combine already acquired files. It ships no ROMs and does
not download, read hardware or program EPROMs.

- **Stock Vimana 3.15B5 program ROM:** supply the 256 KiB exact combined file.
  If you have the four 64 KiB reads, combine them by labels **IC2, IC3, IC4,
  IC5** using `tools.romprep` and the [commands in Quick start](quickstart.md#1-prepare-the-inputs).
- **Five MAME auxiliary ROMs:** supply the panel ROM, two voice ROMs, panel MCU
  and LCD character ROM in the
  [documented support tree](quickstart.md#2-build-and-test). Some parts may
  need manufacturer/service or separately authorized dumps. MAME and its
  ROM definition identify the required files. The MAME executable is a
  separate dependency from those files. The toolkit checks each file's
  exact size and digest.

Set `ROM` and `SUPPORT` to the external combined file and support directory.
If a check reports missing files or wrong digests, obtain the correct bytes
before building or starting MAME. Keep local ROMs and run directories private.

## 3. Build, launch and verify

Choose an output directory that does not yet exist. When using Homebrew and
downloading HxC on macOS:

```sh
ROM=/absolute/path/to/stock-b5.bin
SUPPORT=/absolute/path/to/support-roms
"$PYTHON" -B -m tools.onboard --install --install-host --install-hxc \
  --rom "$ROM" --support-roms "$SUPPORT" --out build/first-run
```

With native tool paths already available, omit `--install-host` and
`--install-hxc`. This is the same build and test without Homebrew:

```sh
"$PYTHON" -B -m tools.onboard --install --rom "$ROM" --support-roms "$SUPPORT" \
  --nasm "$NASM" --mame "$MAME" --hxcfe "$HXCFE" --out build/first-run
```

For an offline run, reuse the native tools, supply `--wheelhouse /path/to/wheels`
with `--install`, and use the pinned HxC ZIP or an existing `hxcfe`. On an
online machine with the same OS, architecture and Python, prepare that
directory with `"$PYTHON" -m pip download -r requirements-mcp.txt -d /path/to/wheels`.
To reuse a prepared MCP environment, pass its root with `--venv` and omit
`--install`. Run in a dedicated MAME environment. For an existing shared MAME
facility follow the [MCP shared-lease instructions](mcp.md) instead.

Success is `status: PASS` in **`onboarding.json`**. Keep the eight sets of
SYS/IMG/HFE checksums in `examples/`, `hello-media.json`, the build and MCP
logs, and the saved LCD screenshot. The check observes Hello, presses Soft 1,
checks its reply, operates the wheel, captures LCD and RAM evidence, returns
to native Play/Record and reaps the MAME child. The source HFE hash must stay
the same. On failure, read the named log, correct the input, and use a fresh
output directory.

**Connect an AI client.** Use the generated `codex.toml` entry for a trusted
Codex project. A local MCP stdio client can use the command, arguments and
working directory in `mcp-client.json`; adapt the key names to its config
format. Reference its own project's HFE for further development. The check
uses a direct local stdio client. An AI client must still be able to run local
processes and may ask the operator to trust and enable the server.
[Client configuration and testing](agent-guide.md) · [Deep debugging](debugging.md)
