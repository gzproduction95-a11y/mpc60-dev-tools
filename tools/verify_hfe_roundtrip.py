#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 GZ_Beatz
# SPDX-License-Identifier: MIT
"""Independent HFE (v1) verifier: MFM-decodes an .HFE file back to sector
data and byte-compares it against the source raw .IMG.

Independent of libhxcfe, using the existing MPC60 HFE v1 readback decoder
with cylinder, head, sector and size checks for this release workflow.

Checks:
  - header signature / revision / tracks / sides / encoding / bitrate
  - every sector's IDAM + DAM CRC16 (poly 0x1021, init 0xFFFF, incl. A1 sync)
  - all 80*2*9 sectors present exactly once, payload == IMG bytes

Usage: verify_hfe_roundtrip.py file.HFE file.IMG
Exit 0 = PASS.
"""
from pathlib import Path
import struct
import sys

LSB_BITS = tuple(bytes((value >> shift) & 1 for shift in range(8)) for value in range(256))
SYNC_WORD = 0x4489
SECTOR_SYNC = bytes((SYNC_WORD >> shift) & 1 for shift in range(15, -1, -1)) * 3

def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def side_bitstream(hfe, tlo, track, side):
    off, ln = struct.unpack_from('<HH', hfe, tlo * 512 + track * 4)
    if off <= tlo or ln == 0 or off * 512 + ln > len(hfe):
        raise ValueError(f'invalid data range for track {track}')
    raw = hfe[off * 512: off * 512 + ln]
    chunks = [raw[i:i + 256] for i in range(0, len(raw), 256)]
    encoded_side = b''.join(chunks[side::2])
    return b''.join(LSB_BITS[value] for value in encoded_side)

def find_syncs(bits):
    stream = bytes(bits)
    offsets = []
    offset = stream.find(SECTOR_SYNC)
    while offset >= 0:
        offsets.append(offset)
        offset = stream.find(SECTOR_SYNC, offset + len(SECTOR_SYNC))
    return offsets

def decode_bytes(bits, start, count):
    """Data bits sit at odd positions of each 16-bit MFM cell pair group."""
    if start + 16 * count > len(bits):
        raise ValueError("truncated data after an HFE sync mark")
    out = bytearray()
    p = start
    for _ in range(count):
        v = 0
        for k in range(8):
            v = (v << 1) | bits[p + 1 + 2 * k]
        out.append(v)
        p += 16
    return bytes(out), p

def parse_track(bits, track, side):
    sectors = {}
    pending = None
    for s in find_syncs(bits):
        mark, _ = decode_bytes(bits, s, 4)          # A1 A1 A1 + mark
        if mark[:3] != b'\xa1\xa1\xa1':
            continue
        if mark[3] == 0xFE:                          # IDAM
            if pending is not None:
                raise ValueError(f'missing DAM for track {track} side {side} sector {pending}')
            chrn, _ = decode_bytes(bits, s, 4 + 4 + 2)
            crc_stored = (chrn[8] << 8) | chrn[9]
            if crc16(chrn[:8]) != crc_stored:
                raise ValueError(f'IDAM CRC fail C={chrn[4]} H={chrn[5]} R={chrn[6]}')
            cylinder, head, sector, size_code = chrn[4:8]
            if (cylinder, head, size_code) != (track, side, 2) or not 1 <= sector <= 9:
                raise ValueError(f'wrong CHRN on track {track} side {side}: {chrn[4:8].hex()}')
            if sector in sectors:
                raise ValueError(f'duplicate sector {sector} on track {track} side {side}')
            pending = sector
        elif mark[3] == 0xFB:                        # DAM
            if pending is None:
                raise ValueError(f'DAM without IDAM on track {track} side {side}')
            size = 512
            blk, _ = decode_bytes(bits, s, 4 + size + 2)
            crc_stored = (blk[4 + size] << 8) | blk[5 + size]
            if crc16(blk[:4 + size]) != crc_stored:
                raise ValueError(f'DAM CRC fail R={pending}')
            sectors[pending] = blk[4:4 + size]
            pending = None
        elif mark[3] == 0xF8:
            raise ValueError(f'deleted data mark on track {track} side {side}')
    if pending is not None or len(sectors) != 9:
        raise ValueError(f'expected 9 complete sectors on track {track} side {side}')
    return sectors

def decode_hfe(hfe, *, generic_dd=False):
    """Decode the stock Tools HFE profile into a 720 KiB raw disk."""
    if hfe[:8] != b'HXCPICFE' or len(hfe) < 1024:
        raise ValueError('bad or truncated HFE v1 header')
    rev, ntrk, nside, enc = hfe[8], hfe[9], hfe[10], hfe[11]
    bitrate, = struct.unpack_from('<H', hfe, 12)
    tlo, = struct.unpack_from('<H', hfe, 18)
    if (rev, ntrk, nside, enc, bitrate, tlo) != (0, 80, 2, 0, 250, 1):
        raise ValueError('HFE header geometry mismatch')
    if generic_dd and hfe[16] != 0x07:
        raise ValueError("expected HFE generic Shugart DD interface")
    rebuilt = bytearray(737280)
    for t in range(ntrk):
        for sd in range(nside):
            secs = parse_track(side_bitstream(hfe, tlo, t, sd), t, sd)
            for r, data in secs.items():
                off = ((t * 2 + sd) * 9 + (r - 1)) * 512
                rebuilt[off:off + 512] = data
    return bytes(rebuilt)


def main():
    hfe_path, img_path = sys.argv[1], sys.argv[2]
    img = Path(img_path).read_bytes()
    if len(img) != 737280:
        raise ValueError('expected a 720K raw IMG')
    rebuilt = decode_hfe(Path(hfe_path).read_bytes())
    print('header: rev=0 tracks=80 sides=2 encoding=0 bitrate=250 track_list_offset=1')
    if rebuilt != img:
        raise ValueError('HFE payload differs from IMG')
    print(f'PASS: {len(img) // 512} sectors, all CRC16 and CHRN checks ok, payload byte-identical to {img_path}')

if __name__ == '__main__':
    main()
