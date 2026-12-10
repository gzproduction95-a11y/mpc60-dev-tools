"""The single 720 KiB FAT12 and cold MZ profile used by Hello MPC60."""

import re
from struct import pack, pack_into, unpack_from

SECTOR = 512
SECTORS = 1440
FAT_SIZE = 3 * SECTOR
ROOT = 7 * SECTOR
DATA = 14 * SECTOR
CLUSTER_SIZE = 2 * SECTOR
LAST_CLUSTER = 1 + (SECTORS * SECTOR - DATA) // CLUSTER_SIZE
BPB = bytes.fromhex("0002020100027000a005f9030009000200")
DEFAULT_STEM = "HELLO"
SYS_NAME = b"HELLO   SYS"
DEFAULT_DATA_FILENAME = "TOOLDATA.BIN"
DATA_NAME = b"TOOLDATABIN"
DATA_LIMIT = 256
BOOT_BODY_LIMIT = 1024
MZ_HEADER_BYTES = 32


def dos_stem(stem):
    if not re.fullmatch(r"[A-Z0-9_-]{1,8}", stem):
        raise ValueError("DOS stem must be 1–8 uppercase letters, digits, underscores or hyphens")
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", stem):
        raise ValueError("DOS stem is a reserved device name")
    return stem.encode("ascii").ljust(8, b" ")


def sys_dos_name(stem):
    return dos_stem(stem) + b"SYS"


def config_dos_name(filename):
    stem, _, suffix = filename.partition(".")
    if not re.fullmatch(r"[A-Z0-9_-]{1,3}", suffix) or suffix == "SYS":
        raise ValueError("configuration requires a DOS 8.3 name with a non-SYS extension")
    return dos_stem(stem) + suffix.encode("ascii").ljust(3, b" ")


def read_data_file(path):
    with path.open("rb") as stream:
        data = stream.read(DATA_LIMIT + 1)
    if not 1 <= len(data) <= DATA_LIMIT:
        raise ValueError(f"cold data file must contain 1 through {DATA_LIMIT} bytes")
    return data


def mz_file(body):
    if not 4 <= len(body) <= BOOT_BODY_LIMIT:
        raise ValueError("boot body must fit the reviewed 4–1024 byte window")
    size = len(body) + MZ_HEADER_BYTES
    header = pack("<2s13H", b"MZ", size % SECTOR, (size + SECTOR - 1) // SECTOR,
                  0, 2, 0, 0xffff, 0, 0, 0, 0, 0, 0x20, 0)
    return header + bytes(4) + body


def cold_sys_body(sys_file):
    body = sys_file[MZ_HEADER_BYTES:]
    if mz_file(body) != sys_file:
        raise ValueError("expected the Tools cold MZ header")
    return body


def _fat_value(table, cluster):
    pair, = unpack_from("<H", table, cluster * 3 // 2)
    return (pair >> (4 if cluster % 2 else 0)) & 0xfff


def _set_fat_value(table, cluster, value):
    offset = cluster * 3 // 2
    pair, = unpack_from("<H", table, offset)
    encoded = ((pair & 0xf) | (value << 4) if cluster % 2 else
               (pair & 0xf000) | value)
    pack_into("<H", table, offset, encoded)


def _valid_name(name):
    allowed = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_ -"
    return len(name) == 11 and name[0] != 0x20 and all(c in allowed for c in name)


def fat12_image(files):
    if len(files) > (DATA - ROOT) // 32:
        raise ValueError("too many root entries")
    disk = bytearray(SECTORS * SECTOR)
    disk[:11] = bytes.fromhex("eb3c90") + b"MPC60TLS"
    disk[11:28] = BPB
    disk[510:512] = b"\x55\xaa"
    fat = bytearray(FAT_SIZE)
    fat[:3] = b"\xf9\xff\xff"
    cluster = 2
    for index, (name, data) in enumerate(files.items()):
        if not _valid_name(name) or not data:
            raise ValueError("expected a nonempty file with a padded DOS 8.3 name")
        count = (len(data) + CLUSTER_SIZE - 1) // CLUSTER_SIZE
        end = cluster + count
        if end - 1 > LAST_CLUSTER:
            raise ValueError("files do not fit on a 720 KiB disk")
        for current in range(cluster, end):
            _set_fat_value(fat, current, 0xfff if current + 1 == end else current + 1)
        entry = ROOT + index * 32
        disk[entry:entry + 11] = name
        disk[entry + 11] = 0x20
        pack_into("<HHHI", disk, entry + 22, 0, 0x21, cluster, len(data))
        start = DATA + (cluster - 2) * CLUSTER_SIZE
        disk[start:start + len(data)] = data
        cluster = end
    disk[SECTOR:ROOT] = fat + fat
    return bytes(disk)


def read_fat12(disk):
    if len(disk) != SECTORS * SECTOR or disk[11:28] != BPB:
        raise ValueError("expected a 720 KiB FAT12 image")
    fat = disk[SECTOR:SECTOR + FAT_SIZE]
    if fat[:3] != b"\xf9\xff\xff" or fat != disk[SECTOR + FAT_SIZE:ROOT]:
        raise ValueError("invalid or disagreeing FAT copies")
    files, used = {}, set()
    for offset in range(ROOT, DATA, 32):
        if disk[offset] == 0:
            break
        name = bytes(disk[offset:offset + 11])
        if not _valid_name(name) or name in files or disk[offset + 11] != 0x20:
            raise ValueError("unexpected root entry")
        cluster, size = unpack_from("<HI", disk, offset + 26)
        if not 0 < size <= len(disk) - DATA:
            raise ValueError("invalid file size")
        payload = bytearray()
        while len(payload) < size:
            if not 2 <= cluster <= LAST_CLUSTER or cluster in used:
                raise ValueError("invalid, looping, or cross-linked cluster chain")
            used.add(cluster)
            start = DATA + (cluster - 2) * CLUSTER_SIZE
            payload.extend(disk[start:start + CLUSTER_SIZE])
            cluster = _fat_value(fat, cluster)
        if cluster < 0xff8:
            raise ValueError("cluster chain disagrees with file size")
        files[name] = bytes(payload[:size])
    return files
