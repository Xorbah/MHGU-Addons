"""Build isolated localized GU equipment atlases with dedicated weapon artwork."""
import argparse
import hashlib
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
import tex
from greatbow_icon import GREATBOW_CELLS, greatbow_icon
from weapon_icons import cells, reservations, sprite


# Permit only the exact original Gauntlets art when upgrading a populated atlas.
PREVIOUS_ICONS = {
    ('gauntlets', 32): 'a778bda7910f364b9a89a6fd6609807eeaafb88c9face9c98330e48a2c4a47b8',
    ('gauntlets', 48): 'bcd25c6d27fa83dbb8c51eea714612bfd47f8c5ea73c65a30888035c5fe61c2f',
}


def paint(raw, art):
    original = tex.decode(raw)
    assert original.shape == (1024, 512, 4)
    pixels = original.copy()
    def place(x, y, image, previous_hash=None):
        rgba = np.asarray(image.convert('RGBA'))
        h, w = rgba.shape[:2]
        tile = pixels[y:y+h, x:x+w]
        if tile[:, :, 3].any() and not np.array_equal(tile, rgba):
            if hashlib.sha256(tile.tobytes()).hexdigest() != previous_hash:
                raise ValueError(f'Equipment atlas cell occupied at {x}, {y}')
        tile[:] = rgba

    if art is not None:
        for x, y, size, name in ((320, 80, 32, 'tonfa32.png'), (464, 80, 48, 'tonfa-large.png')):
            with Image.open(art / name) as source:
                place(x, y, source.resize((size, size), Image.Resampling.NEAREST))
    # Allow upgrades of our first glyph while protecting unrelated occupied slots.
    previous = {32: 'a035e65a64b17858aa8d69c787d385fa6b860caa9d657326f25979ecb1bd5f52',
                48: 'a3e33ff8c29717a753f4a1598bce7954b3c51ee5eb6dbf96ba2994aa691d8265'}
    for x, y, size in GREATBOW_CELLS:
        place(x, y, greatbow_icon(size), previous[size])
    for entry in reservations():
        for x, y, size in cells(entry):
            key = entry['key']
            place(x, y, sprite(key, size), PREVIOUS_ICONS.get((key, size)))
    if np.array_equal(pixels, original):
        return raw
    result = tex.encode_gu(pixels, 'rgba8', mips=1)
    assert np.array_equal(tex.decode(result), pixels)
    return result


def build(source, output, art):
    for language in ('chS','chT','eng','fre','ger','ita','spa'):
        relative = Path(language) / 'arc' / f'resident_{language}.arc'
        archive = bytearray((source / relative).read_bytes())
        count = struct.unpack_from('<H', archive, 6)[0]
        offsets = [12+80*i for i in range(count)]
        entry, = [i for i in offsets if archive[i:i+64].split(b'\0')[0].endswith(b'HD_cmn_icon_GSM_NOMIP')]
        length, flags, offset = struct.unpack_from('<III', archive, entry+68)
        raw = zlib.decompress(archive[offset:offset+length])
        result = paint(raw, art)
        if result != raw:
            compressed = zlib.compress(result)
            struct.pack_into('<III',archive,entry+68,len(compressed),(flags & 0xe0000000)|len(result),len(archive))
            archive.extend(compressed)
        dest = output / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(archive)
        loose = Path(language) / 'GUI/99_texture/HD_cmn_icon_GSM_NOMIP.tex'
        if (source / loose).exists():
            dest = output / loose
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(paint((source / loose).read_bytes(), art))
        print(language, 'verified equipment icons')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('source', 'output'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('art', type=Path, nargs='?', help='Tonfa source art when building from stock atlases')
    args = parser.parse_args()
    build(args.source, args.output, args.art)

