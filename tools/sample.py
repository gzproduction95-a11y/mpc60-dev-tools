"""Create the bounded native SND used by the stock B5 audition example."""

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from struct import Struct, pack
from tempfile import TemporaryDirectory
import wave


TONE_FILE = b"TOOLDEMOSND"
TONE_SAMPLES = 44100
SND_HEADER = Struct("<BB16sBBBBIIII")


def snd_payload(pcm, count):
    header = SND_HEADER.pack(1, 2, b"TOOLDEMO        ", 0, 100, 0, 0,
                  0, count, count, 0)
    return header + pcm


def snd_from_wav(stream):
    """Convert an uncompressed mono 16-bit 44.1 kHz WAV of at most one second."""
    try:
        with wave.open(stream, "rb") as audio:
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 44100):
                raise ValueError("sample must be mono 16-bit PCM at 44100 Hz")
            count = audio.getnframes()
            if not 1 <= count <= TONE_SAMPLES:
                raise ValueError("sample must contain between 1 and 44100 PCM frames")
            pcm = audio.readframes(count)
            if len(pcm) != count * 2:
                raise ValueError("sample WAV has a truncated PCM payload")
    except (EOFError, wave.Error) as error:
        raise ValueError(f"could not read PCM WAV: {error}") from error
    return snd_payload(pcm, count)


def make_tone():
    """A one-second mono 440 Hz tone with a short fade at both ends."""
    pcm = bytearray()
    for index in range(TONE_SAMPLES):
        edge = min(index, TONE_SAMPLES - 1 - index, 512) / 512
        value = round(7000 * edge * math.sin(2 * math.pi * 440 * (index % 2205) / 44100))
        pcm.extend(pack("<h", value))
    return snd_payload(pcm, TONE_SAMPLES)


def describe_snd(data):
    if len(data) < SND_HEADER.size:
        raise ValueError("truncated Tools SND header")
    header = data[:SND_HEADER.size]
    pcm = data[SND_HEADER.size:]
    frames = len(pcm) // 2
    if len(pcm) % 2 or not 1 <= frames <= TONE_SAMPLES or header != snd_payload(b"", frames):
        raise ValueError("expected the bounded mono TOOLDEMO SND profile")
    return {
        "sound_name": "TOOLDEMO",
        "pcm_frames": frames,
        "pcm_bytes": len(pcm),
        "pcm_sha256": sha256(pcm).hexdigest(),
    }


def read_snd(path):
    with path.open("rb") as stream:
        data = stream.read(SND_HEADER.size + 2 * TONE_SAMPLES + 1)
    describe_snd(data)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    convert = subcommands.add_parser("from-wav", help="convert a bounded mono PCM WAV")
    convert.add_argument("wav", type=Path)
    convert.add_argument("--out", type=Path, required=True, help="new SND path")
    inspect = subcommands.add_parser("inspect", help="check a Tools-profile SND")
    inspect.add_argument("snd", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            data = read_snd(args.snd)
        else:
            with args.wav.open("rb") as stream:
                data = snd_from_wav(stream)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix="mpc60-snd-", dir=args.out.parent) as temporary:
                prepared = Path(temporary) / "sample.snd"
                prepared.write_bytes(data)
                os.link(prepared, args.out)
        report = describe_snd(data)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Sample command failed: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
