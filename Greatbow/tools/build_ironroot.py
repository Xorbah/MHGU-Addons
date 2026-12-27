"""Append the English Greatbow Art to the pinned GU resident archives."""
import argparse
from pathlib import Path
import struct
import zlib

IRONROOT = 191
CASTLE_WALLS = 8


def art_table(data):
    if len(data) != 8 + 25 * IRONROOT or struct.unpack_from('<I', data, 4)[0] != IRONROOT:
        raise ValueError('Expected the original GU Hunter Arts table')
    start = 8 + 25 * CASTLE_WALLS
    record = bytearray(data[start:start + 25])
    if struct.unpack_from('<III', record) != (8, 830, 8):
        raise ValueError('Castle Walls parameters differ')
    # The native effect family also prevents stacking with Castle Walls.
    struct.pack_into('<II', record, 0, IRONROOT, 500)
    struct.pack_into('<H', record, 19, 800)
    return data[:4] + struct.pack('<I', IRONROOT + 1) + data[8:] + record


def art_text(data):
    if data[:4] != b'GMD\0' or struct.unpack_from('<II', data, 24) != (4 * IRONROOT, 0):
        raise ValueError('Unexpected Hunter Art text layout')
    text = bytearray(data)
    text.extend(b'Ironroot Stance\0Ironroot Stance\0'
                b'Reduce damage for 15 seconds.\r\nResist wind and knockback\r\nwhile drawing. No dashing.\0'
                b'Brace for 15 seconds to reduce damage.\r\nOnce planted, resist wind pressure and\r\n'
                b'knockback through the draw. You cannot\r\ndash while the stance is active.\0')
    struct.pack_into('<I', text, 24, 4 * (IRONROOT + 1))
    struct.pack_into('<I', text, 32, len(text) - 55)
    return text


def append_entry(source, dest, name, transform):
    archive = bytearray(source.read_bytes())
    count = struct.unpack_from('<H', archive, 6)[0]
    entry, = [i for i in range(12, 12 + count * 80, 80)
              if archive[i:i + 64].split(b'\0')[0] == name]
    size, flags, offset = struct.unpack_from('<III', archive, entry + 68)
    result = transform(zlib.decompress(archive[offset:offset + size]))
    packed = zlib.compress(result)
    struct.pack_into('<III', archive, entry + 68, len(packed),
                     (flags & 0xe0000000) | len(result), len(archive))
    archive.extend(packed)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(archive)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('native', 'icons', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    for root, relative, table, transform in (
        (args.native, 'loc/arc/resident.arc', rb'table\hunterArtsData', art_table),
        (args.icons, 'eng/arc/resident_eng.arc', rb'eng\table\hunterArtsData_eng', art_text),
    ):
        append_entry(root / relative, args.output / relative, table, transform)
