# Troubleshooting

Run the Tools commands from the extracted package directory. Keep the
failing build or emulator run so you can compare it with a fresh output.

## Verify the package

Verify the downloaded ZIP against the release's external SHA-256 before
running any of its code. On macOS, place the ZIP next to its `.sha256` file
and use the command below.

```sh
shasum -a 256 -c "<name of the downloaded ZIP>.sha256"
```

From an extracted copy you already trust, the following command checks
another ZIP without unpacking it. It reports its version, source commit,
archive hash, and the number of verified files as JSON.

```sh
python3.12 -B -m tools.verify_package "/path/to/MPC60-Dev-Tools-release.zip"
```

Pass `--sha256 <expected-digest>` to compare the archive against a trusted
external digest as well. The embedded manifest checks consistency with
the ZIP's own contents. A trusted external digest establishes which
release you have.

## Check dependencies and ROMs

```sh
python3.12 -B -m tools.setup --rom "$rom" --support-roms "$support" --hxcfe "$hxcfe"
```

| What you see | What to check |
| --- | --- |
| An executable appears in `missing` | Supply its absolute path as `--nasm`, `--mame` or `--hxcfe`. Keep the HxC executable alongside the libraries from the same distribution. |
| `MCP environment` appears in `missing` | Run setup with `--install` under Python 3.10 or newer. For a non-default environment, use the same `--venv` during setup and the printed `mcp_python` path when configuring the client. |
| The combined ROM shows `wrong_size` or `wrong_sha256` | Supply your own combined 256 KiB stock 3.15B5 image. If you have its four chip dumps, see [ROM preparation](quickstart.md#1-prepare-the-inputs). |
| An auxiliary ROM is missing or has the wrong digest | Match the exact directory and file names in [the quick start](quickstart.md#2-build-and-test). Setup's JSON identifies the individual file. |
| MAME warns about the program ROM checksums after setup passed | The emulator identifies its registered BIOS by different hashes. Tools checks the stock B5 image before using its bytes in those slots. Keep the warnings in your report alongside the verified Tools input. See [compatibility](compatibility.md). |

When setup installs HxC, update the `hxcfe` shell variable to the absolute
`host_tools.hxcfe` path from its JSON report.

## Diagnose a build or disk mismatch

- Run `tools.measure` on the same page with the same reservation and data
  name as the build. A negative `bytes_remaining` means the full SYS body
  exceeds the cold loader limit. The 3,072-byte graphics lease reserves
  bitmap space while the SYS body limit stays at 1,024 bytes.
- Give every build a fresh output directory. Keep the previous directory
  if you need its media or checksums. A NASM error above `Build failed`
  points to the source file and line.
- Use `tools.inspect_media` on the exact HFE selected in MAME. Confirm
  that the expected SYS appears in `files`, that its SHA-256 matches the
  standalone SYS, and that `img_sha256` matches the paired IMG.
- Pass the same `--stem` to `tools.build` and `tools.smoke`. For the
  config-file example also use the same `--data-name` and `--data-file`.
  For Audition with your own sample, pass its WAV or SND to the smoke test.

To connect an unexpected RAM value to its assembly source, build with the
[optional NASM listings](page-development.md#locate-code-in-the-emulator).
Keep the media, the listings, and the SYS hash together.

## Diagnose MCP and guest behavior

Start with the [stdio check](mcp.md#verify-the-connection) and add
`--schema-only`. This tests process launch and tool discovery without
starting MAME. If it succeeds but the MCP tools are missing from your
client, regenerate the configuration with
[`tools.mcp_config`](agent-guide.md#connect-the-local-server), confirm the
Tools working directory and venv Python path, and reload the client.

If the server starts but the guest fails to reach the page, inspect the
exact media and the latest run's `stdout.txt`, `error.log` and `debug.log`.
Through MCP, use `mpc60_log` and `mpc60_observe`. A successful input request
shows that MAME accepted the input. The LCD or guest RAM shows how the
program handled it. For a custom title, pass it to `tests/mcp_live.py --title`
or to `make test MPC60_TITLE="..."`. That check expects Hello's Soft 1 and
Main Screen behavior. For a page with different controls, edit the
[scenario file](mcp.md#test-custom-guest-behavior) and run `make scenario`.

The Audition example may display native file loading and normalization
before it accepts Soft 1. Wait for `TEST SAMPLE READY`. On return from a
sample or graphics page, the stock SCSI search can appear before
Play/Record. Use its displayed Cancel control if needed.

For a reproducible report, include the Tools version, MAME version, stock
ROM SHA-256, SYS and HFE hashes, the failing check and its log or receipt.
Keep ROM dumps and private samples in your local project.
