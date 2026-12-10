"""Run one bounded Hello MAME acceptance case using caller-supplied ROMs."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from tools.build import ROOT, sha256, stock_rom
from tools.emulator import add_driver_option, mame_command, resolve_mame, write_roms
from tools.media import (
    DEFAULT_DATA_FILENAME, DEFAULT_STEM, cold_sys_body, config_dos_name,
    fat12_image, read_data_file, read_fat12, sys_dos_name,
)
from tools.sample import TONE_FILE, make_tone, read_snd, snd_from_wav
from tools.verify_hfe_roundtrip import decode_hfe


def foreground_stack_observation(console, debug):
    entry_marker = re.search(r"HELLO PAGE sp=([0-9a-fA-F]{4})", debug)
    write_marker = re.search(
        r"HELLO FOREGROUND_STACK_OBSERVED ss=([0-9a-fA-F]{4}) "
        r"minsp=([0-9a-fA-F]{4}) lowest=([0-9a-fA-F]{5})", console,
    )
    if entry_marker is None or write_marker is None:
        return None
    entry = int(entry_marker[1], 16)
    segment, minimum, lowest = (int(value, 16) for value in write_marker.groups())
    if segment != 0x144D or minimum > entry or not (segment << 4) <= lowest <= (segment << 4) + entry:
        return None
    return {
        "scope": "MAME writes within the original foreground stack window",
        "stack_segment": segment,
        "entry_sp": entry,
        "minimum_observed_sp": minimum,
        "maximum_observed_sp_drop": entry - minimum,
        "lowest_observed_write": lowest,
    }


def verify(args):
    sys_name = sys_dos_name(args.stem)
    rom = stock_rom(args.rom)
    executable = resolve_mame(args.mame)
    out = args.out.resolve()
    img = (args.build / f"{args.stem}.IMG").read_bytes()
    files = read_fat12(img)
    sys_file = (args.build / f"{args.stem}.SYS").read_bytes()
    expected_files = {sys_name: sys_file}
    if args.audition:
        if args.sample_wav:
            with args.sample_wav.open("rb") as stream:
                expected_files[TONE_FILE] = snd_from_wav(stream)
        elif args.sample_snd:
            expected_files[TONE_FILE] = read_snd(args.sample_snd)
        else:
            expected_files[TONE_FILE] = make_tone()
    if args.data_file:
        expected_files[config_dos_name(args.data_name)] = read_data_file(args.data_file)
    if files != expected_files:
        raise ValueError("expected a compatible SYS and matching IMG contents")
    body = cold_sys_body(sys_file)
    native = args.native_all is not None
    if native:
        # A separate, disposable test disk. The deliverable remains SYS-only.
        disk = out / "TEST.IMG"
        files[b"NATIVE  ALL"] = args.native_all.read_bytes()
        media = fat12_image(files)
    else:
        disk = out / "TEST.HFE"
        media = (args.build / f"{args.stem}.HFE").read_bytes()
        if decode_hfe(media, generic_dd=True) != img:
            raise ValueError("HFE does not match the validated build IMG")
    out.mkdir(parents=True)
    write_roms(out, rom, args.support_roms)
    disk.write_bytes(media)
    disk_identity = sha256(media)
    command = mame_command(executable, out, disk, ROOT / "tools/hello_smoke.lua",
                           seconds=114 if args.audition else 72, driver=args.driver)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", HELLO_BODY_BYTES=str(len(body)),
               HELLO_NATIVE_PLAY=str(int(native)), HELLO_NO_INPUT=str(int(args.no_input)),
               HELLO_AUDITION=str(int(args.audition)), HELLO_GRAPHICS=str(int(args.graphics)),
               HELLO_RESIDENT=str(int(args.resident)), HELLO_STATE="notes" if args.program_notes else str(int(args.state)),
               HELLO_DISK=str(int(args.disk)), HELLO_DISK_ERROR=str(int(args.expect_file_error)),
               HELLO_MIDI=str(int(args.midi)),
               HELLO_OBSERVE_STACK=str(int(args.observe_stack)),
               HELLO_GUARD_PROBE=str(int(args.guard_probe)),
               HELLO_LIMIT="110" if args.audition else "70")
    with (out / "stdout.txt").open("wb") as stream:
        process = subprocess.run(command, cwd=out, env=env, stdout=stream,
                                 stderr=subprocess.STDOUT, timeout=75)
    console = (out / "stdout.txt").read_text(errors="replace")
    debug = "".join((out / name).read_text(errors="replace")
                    for name in ("error.log", "debug.log") if (out / name).exists())

    def snapshot(name):
        path = out / name
        return path.read_bytes() if path.is_file() else None

    before = snapshot("cold-before.bin")
    template = rom[0x38730:0x38730 + len(body)]
    witness = "HELLO LCD_VISIBLE"
    for enabled, match in ((args.graphics, "HELLO GRAPHICS_VRAM_AND_CANVAS_MATCH"),
                           (args.state, "HELLO PROGRAM_BOUNDED_LOOKUP"),
                           (args.program_notes, "HELLO PROGRAM_NOTE_BOUNDED_LOOKUP"),
                           (args.disk, "HELLO DISK_RESULT")):
        if enabled:
            witness = match
    checks = {
        "mame_exited": process.returncode == 0,
        "preload_data_matches_rom": before == template,
        "exact_sys_reached_guest": snapshot("sys-entry.bin") == body,
        "native_bytes_restored_before_page": snapshot("cold-restored.bin") == template,
        "bios_compat_witness": "HELLO IVT0A_MAME_COMPAT" in debug,
        "native_return_and_sequence_limit": ("HELLO NATIVE_CONTINUATION end=F9FE" if args.resident
                                             else "HELLO NATIVE_CONTINUATION end=FFFE") in debug,
        "display_witness": witness in console,
        "completed": "HELLO DONE" in console and "HELLO TIMEOUT" not in console,
        "media_unchanged": sha256(disk.read_bytes()) == disk_identity,
    }
    if args.graphics:
        before_owner = snapshot("lcd-owner-before.bin")
        checks.update(native_main_visible="HELLO MAIN_VISIBLE" in console,
                      restored_text_mode="HELLO GRAPHICS_RETURNED_TO_TEXT" in console,
                      pad_marks_display="HELLO GRAPHICS_PAD_RENDERED" in console,
                      wheel_moves_marker="HELLO GRAPHICS_WHEEL_BOTH_DIRECTIONS" in console,
                      restored_graphics_pointer=before_owner is not None and
                      len(before_owner) == 4 and before_owner == snapshot("lcd-owner-after.bin"),
                      graphics_screenshot=any((out / "snapshot").rglob("*.png")))
    elif args.state or args.program_notes or args.disk:
        checks["native_main_visible"] = "HELLO MAIN_VISIBLE" in console
    elif args.no_input:
        checks["returns_without_panel_input"] = any(
            marker in console for marker in ("HELLO NATIVE_STARTUP_NO_INPUT", "HELLO MAIN_VISIBLE")
        )
    else:
        checks["native_main_visible"] = "HELLO MAIN_VISIBLE" in console
        checks["physical_soft_key_in_mame"] = "HELLO SOFT1_RESPONSE" in console
    if args.audition:
        sound_table = snapshot("sound-after.bin")
        voice_table = snapshot("voices-after.bin")
        checks.update(idle_wait_retains_audition="HELLO READY_AFTER_IDLE" in console,
                      audition_output="HELLO AUDITION_AUDIO" in console,
                      audition_voice_released="HELLO AUDITION_VOICE_RELEASED" in console,
                      audition_stop="HELLO AUDITION_SILENT" in console,
                      audition_sample_removed=(sound_table is not None and
                                               len(sound_table) == 128 * 36 and
                                               b"TOOLDEMO" not in sound_table),
                      preview_owner_released=(voice_table is not None and
                                              len(voice_table) == 16 and
                                              0x61 not in voice_table and 0x62 not in voice_table))
    if args.program_notes:
        program_before = snapshot("program-before.bin")
        checks["program_pool_unchanged"] = (
            program_before is not None and len(program_before) == 15348 and
            program_before == snapshot("program-after.bin")
        )
    if args.midi:
        checks["clock_reached_all_uart_outputs"] = "HELLO MIDI_CLOCK_ALL_UARTS" in console
    if args.resident:
        resident_before = snapshot("resident-before.bin")
        checks.update(resident_main="HELLO RESIDENT_MAIN" in console,
                      resident_after_stop="HELLO RESIDENT_AFTER_STOP" in console,
                      resident_code_preserved=resident_before is not None and
                      len(resident_before) == 128 and resident_before == snapshot("resident-after.bin"))
    if native:
        checks.update(native_all_return="HELLO NATIVE_ALL_RETURN" in debug,
                      native_play_advances="HELLO PLAY_ADVANCED" in console,
                      native_stop_holds="HELLO STOP_HELD" in console)
    if args.guard_probe:
        before_pool = snapshot("pool-before-guard.bin")
        checks = {name: checks[name] for name in (
            "mame_exited", "preload_data_matches_rom", "exact_sys_reached_guest",
            "bios_compat_witness", "media_unchanged",
        )}
        checks.update(guard_rejected_lowered_limit="HELLO SYNTHETIC_GUARD_REJECTED" in console,
                      no_resident_write=before_pool is not None and len(before_pool) == 1536 and
                      before_pool == snapshot("pool-after-guard.bin"),
                      no_native_return="HELLO NATIVE_CONTINUATION" not in debug)
    stack = None
    if args.observe_stack:
        stack = foreground_stack_observation(console, debug)
        checks["foreground_stack_observed"] = stack is not None
    receipt = {"status": "PASS" if all(checks.values()) else "FAIL",
               "scope": "MAME synthetic cold-guard probe" if args.guard_probe else "MAME only", "driver": args.driver,
               "rom_sha256": sha256(rom), "sys_name": f"{args.stem}.SYS", "sys_sha256": sha256(sys_file),
               "media_sha256": disk_identity, "checks": checks,
               "witnesses": [line for line in console.splitlines() if line.startswith("HELLO ")]}
    if stack is not None:
        receipt["foreground_stack_observation"] = stack
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
    return 0 if all(checks.values()) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--support-roms", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--stem", default=DEFAULT_STEM, help="DOS name stem passed to tools.build")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mame", default="mame")
    add_driver_option(parser)
    parser.add_argument("--native-all", type=Path, help="user-supplied nonempty native ALL for a separate test disk")
    parser.add_argument("--audition", action="store_true")
    sample = parser.add_mutually_exclusive_group()
    sample.add_argument("--sample-wav", type=Path, help="verify audition against the original WAV")
    sample.add_argument("--sample-snd", type=Path, help="verify audition against a Tools-profile SND")
    parser.add_argument("--graphics", action="store_true", help="check the stock B5 graphics example")
    parser.add_argument("--resident", action="store_true", help="verify the resident cold handoff")
    parser.add_argument("--state", action="store_true", help="verify the read-only Program inspector")
    parser.add_argument("--program-notes", action="store_true", help="verify bounded read-only Program Note lookup")
    parser.add_argument("--disk", action="store_true", help="verify the bounded native data reader")
    parser.add_argument("--data-file", type=Path, help="expected data file on the example disk")
    parser.add_argument("--data-name", default=DEFAULT_DATA_FILENAME, help="DOS name passed to tools.build")
    parser.add_argument("--expect-file-error", action="store_true", help="check the disk reader failure page")
    parser.add_argument("--guard-probe", action="store_true",
                        help="inject a smaller Sequence limit before Hello SYS entry in MAME only")
    parser.add_argument("--midi", action="store_true", help="witness the MIDI Clock bytes at the four emulated UART outputs")
    parser.add_argument("--no-input", action="store_true", help="wait for the example's automatic exit")
    parser.add_argument("--observe-stack", action="store_true", help="observe writes in the stock foreground stack")
    args = parser.parse_args()
    interactive_examples = (args.graphics, args.audition, args.resident, args.state,
                            args.program_notes, args.disk, args.midi)
    if sum((*interactive_examples, args.guard_probe)) > 1:
        parser.error("choose one example per test")
    if any(interactive_examples) and args.no_input:
        parser.error("the selected example requires panel input to verify exit")
    if (args.sample_wav or args.sample_snd) and not args.audition:
        parser.error("sample input requires --audition")
    if args.expect_file_error and not args.disk:
        parser.error("--expect-file-error requires --disk")
    if args.guard_probe and args.observe_stack:
        parser.error("stack observation requires a run that enters a page")
    if args.guard_probe and args.native_all:
        parser.error("--guard-probe runs on the basic Hello disk")
    if args.resident and not args.native_all:
        parser.error("--resident requires --native-all to exercise the live retained lease")
    try:
        return verify(args)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"MAME verification failed: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
