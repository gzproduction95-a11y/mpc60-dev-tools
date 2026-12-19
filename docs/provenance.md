# Source and distribution review

| Material | Source and review |
| --- | --- |
| SYS bootstrap, foreground pages and runtime includes | Tools assembly defines the code in the SYS. The builder verifies the SHA-256 and length of the supplied stock B5 ROM. The native restoration bytes are read from the machine's EPROM at runtime. |
| HFE readback | The MPC60 project wrote the verifier in-house from the HFE v1 and IBM MFM specifications. See [HFE verifier provenance](#hfe-verifier-provenance) for the source history and license. |
| Vimana research | The index contains 509 research entries and three Tools wrapper targets. It records the project's factual addresses, interface observations and evidence labels. The public files omit raw REA paths, full disassembly and executable ROM data. |
| [3.10e and 2.14 research](research/systems.md) | Original bilingual summaries of the project's boot comparisons, native mappings, isolated CPU observations and MAME experiments. The two CSV indexes record functional facts and limits. The timing CSV contains numerical inputs and outputs only. No ROM bytes, disassembly, patch payloads, private source or raw session logs are included. |
| MAME control | The Tools stdio service and Lua bridge use the existing isolated MAME ownership model and project panel mapping. The operator supplies MAME, the stock and auxiliary ROMs, and any native test fixtures. |
| Example assets | Tools generates its default mono audition tone and includes the small example configuration record. User WAV, SND, ALL and ROM inputs and MAME memory dumps remain outside the release archive. |

The packager reads an explicit allowlist and checks every source byte against
the named Git commit. A release archive includes reviewable source, guides,
generated SYS/IMG/HFE media, checksums and summarized evidence. Third-party
executables, private product implementations, raw REA workspaces and Git
history stay outside that list.

## Research sources and scope

- **3.10e** draws on the December 2026 ROM comparison, the separate Timing
  Correct and Timer0 study, cold-return probes, native Sequence and PCM
  mappings, plus the panel, allocator, media and synchronization test records.
  The modified-EPROM SCSI experiment is cited only to identify the stock limit.
- **2.14** draws on the December 2026 stock 2.x loader study, later callback,
  foreground, arena and media probes, native SET and ALL controls, and separate
  sequence, Sound, stereo, expanded-memory, Program and MIDI port tests.
- The address indexes retain site types, evidence and links back to the
  relevant handbook sections. `timing-correct.csv` transcribes 520 pairs of
  effective Swing and second-tick results from isolated CPU runs. Division
  names use `T` for triplets. No recorded performance or ROM table is shipped.
  The handbooks state where a modeled input, a special build or a hardware
  report limits a conclusion.

## HFE verifier provenance

The October 2026 Loader OS handover describes the verifier as an in-house
decoder written from the [HFE v1 format specification](https://hxc2001.com/floppy_drive_emulator/HFE-file-format.html)
and IBM MFM. The code uses the Python standard library. The workflow uses
the separately installed HxC converter to create images and this independent
decoder to check them.

| Source | Evidence |
| --- | --- |
| Loader OS handover, 2026-10-10 | Earliest copy located in the project archives, `tools/verify_hfe_roundtrip.py`. The manifest records SHA-256 `632bd97f4bcf5578edf0af997a018225415993ebae67aaaa6ecec3960aff485b`. |
| TAO OS commit `9070daca0b2f8d1d2d90e69747eb23e1c925fade` | `yin_os/tools/verify_hfe_roundtrip.py` adds stricter track geometry and sector checks. SHA-256 `786778be35f765eedd0130b54f7b5590acd29d62cc42ee3629e092d7659bdf71`. |
| MPC60 Tools commit `b0f04c94e0b27b19086b26bb8ededd7b77e5566c` | The initial copy has the same SHA-256 as the TAO OS file. Later Tools changes expose the decoder to the media inspector and release packager. |

The verifier is distributed under [MIT](../LICENSE), with copyright notice
`Copyright (c) 2026 GZ_Beatz`. Its source file carries both SPDX notices.

## Third-party dependencies

| Dependency | Package review |
| --- | --- |
| NASM 3.02 | Installed separately. Its source license is BSD-2-Clause. [Upstream notices](https://nasm.us/doc/nasm01.html) |
| MAME 0.289 | Installed separately. The upstream distribution combines components under GPL-2.0-or-later overall. [MAME license](https://docs.mamedev.org/license.html) |
| HxC 2.16.13.1 | Supplied separately or installed from the pinned upstream ZIP after an exact size and SHA-256 check. The installer preserves `COPYING` and `COPYING_FULL` next to the CLI and its libraries. The archive carries GPLv3 text and component-specific notices. [Pinned upstream release](https://github.com/jfdelnero/HxCFloppyEmulator/releases/tag/HxCFloppyEmulator_V2_16_13_1) |
| Python MCP SDK 2.3.0 | The tested `mcp` and `mcp-types` distributions identify as MIT in their metadata. The observed environment also used dependencies carrying MIT, MIT-0, BSD-3-Clause, Apache-2.0 and PSF-2.0 terms, including an Apache-2.0/BSD alternative for cryptography. The Tools ZIP specifies the main dependency. Install from the package index or a supplied wheel directory. |

The dependency evidence records the versions and declared terms in a tested
environment. Transitive packages resolved in a new environment can differ.
MPC60 Dev Tools is licensed under [MIT](../LICENSE) with copyright notice
`Copyright (c) 2026 GZ_Beatz`. Third-party components retain their own
licenses and notices.

## Checks on the generated media

The packager reassembles the eight example SYS programs from the reviewed
source copy and compares each program byte for byte. Tools ignores ambient
`NASMENV` options so that sources and explicit flags supply the assembly inputs.
The packager also checks the cold SYS
header and the exact expected files in each
720 KiB FAT12 image. It reconstructs all 1,440 sectors of every HFE and
compares the result with the IMG. It also checks the payloads for any exact
64-byte window matching the original ROM and containing at least 12 distinct
byte values. The window comparison supplements the source and build-chain
review.

## Rebuild the release archive

Run the maintainer packager from a Git checkout of the reviewed source.
Build all eight examples with `tools.bundle --all-examples` first.
Supply the version, commit, ROM and example directory.

```sh
version=1.0.0
archive="build/release/MPC60-Dev-Tools-${version}.zip"
python3 -B -m tools.release --version "$version" \
  --commit "$(git rev-parse HEAD)" --rom "$rom" \
  --media build/examples --out "$archive"
python3 -B -m tools.verify_package "$archive"
```

Use the version intended for the package. Set `--nasm` if NASM is outside
your PATH. Add one `--receipt` per reviewed
JSON evidence file. The verification command checks ZIP member paths, reports
the version and source commit, and verifies all embedded SHA-256
values. The stock ROM is a local verification input throughout.
