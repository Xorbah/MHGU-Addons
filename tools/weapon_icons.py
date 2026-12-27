"""Shared icon-only reservations, GU pixel grids and SDK texture export."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'config/weapon_icons.json'
ART = ROOT / 'assets/weapon_icons'
# A dot is clear before the outline pass. A # is a deliberate black pixel.
SHADES = {'#': 0, 'd': 117, 'm': 148, 't': 174, 'l': 194, 'w': 255}


def cells(entry):
    yield *entry['small'], 32
    yield *entry['large'], 48


def reservations(path=REGISTRY):
    entries = json.loads(path.read_text(encoding='utf8'))
    # Packed 0..24 includes Magnet Spike (12) and all Palico gear.
    # Tonfa is 25/122 and Greatbow 26/123. Leave 27/124 unclaimed.
    # The separate SDK uses 18/253 for Accel Axe. Keep 252..255 clear.
    used = {'type': set(range(28)), 'icon': set(range(125)),
            'sdk_icon': set(range(252, 256)), 'key': set()}
    rects = [(368, 96, 32), (416, 64, 48), (320, 80, 32), (464, 80, 48),
             (352, 64, 32), (352, 976, 48)]
    for entry in entries:
        for field, taken in used.items():
            value = entry[field]
            if value in taken:
                raise ValueError(f'Duplicate or reserved {field}: {value}')
            taken.add(value)
        if (entry['type'] not in range(28, 31) or entry['icon'] not in range(125, 128)
                or entry['sdk_icon'] not in range(128, 252)):
            raise ValueError(f'Out-of-range weapon or icon ID for {entry["key"]}')
        for x, y, side in cells(entry):
            if not (0 <= x <= 512 - side and 0 <= y <= 1024 - side):
                raise ValueError('Icon outside GU atlas')
            for a, b, size in rects:
                if x < a + size and a < x + side and y < b + size and b < y + side:
                    raise ValueError(f'Overlapping icon rectangles at {x}, {y}')
            rects.append((x, y, side))
    return entries


def layout(entries):
    """Assembler constants and rectangles come from the atlas builder's IDs."""
    lines = []
    for entry in entries:
        key = entry['key'].upper()
        lines += [f'.equ FF_{key}_TYPE, {entry["type"]}',
                  f'.equ FF_{key}_ICON, {entry["icon"]}',
                  f'.macro ff_{entry["key"]}_bounds']
        for x, y, size in cells(entry):
            lines.append(f'    .float {x},{y},{x+size},{y+size}')
        lines.append('.endm')
    return '\n'.join(lines) + '\n'


def sprite(key, size):
    from PIL import Image, ImageFilter

    if size not in (32, 48, 64):
        raise ValueError('Expected a 32, 48 or 64 pixel weapon icon')
    # Use the hand-tuned 16x16 drawing at 2x for GU lists and 4x for the SDK.
    grid = 24 if size == 48 else 16
    rows = (ART / f'{key}_{grid*2}.txt').read_text(encoding='ascii').splitlines()
    if len(rows) != grid or any(len(row) != grid for row in rows):
        raise ValueError(f'Incorrect pixel grid for {key} at {size}')
    art = Image.new('RGBA', (grid, grid))
    for y, row in enumerate(rows):
        for x, mark in enumerate(row):
            if mark != '.':
                shade = SHADES[mark]
                art.putpixel((x, y), (shade, shade, shade, 255))
    border = Image.new('RGBA', art.size)
    border.putalpha(art.getchannel('A').filter(ImageFilter.MaxFilter(3)))
    border.alpha_composite(art)
    return border.resize((size, size), Image.Resampling.NEAREST)


def export(dest):
    import numpy as np
    sys.path.insert(0, str(ROOT / 'vendor'))
    import tex

    dest.mkdir(parents=True, exist_ok=True)
    entries = reservations()
    for entry in entries:
        key = entry['key']
        for size in (32, 48, 64):
            sprite(key, size).save(dest / f'{key}_{size}.png')
        path = f'GUI/ce_{key}/icon'
        entry['sdk_path'] = path.replace('/', '\\')
        target = dest / 'SDK/romfs/nativeNX' / (path + '.tex')
        target.parent.mkdir(parents=True, exist_ok=True)
        rgba = np.asarray(sprite(key, 64))
        raw = tex.encode_gu(rgba, 'rgba8', mips=1)
        if not np.array_equal(tex.decode(raw), rgba):
            raise ValueError(f'SDK texture round-trip failed for {key}')
        target.write_bytes(raw)
    (dest / 'weapon_icons.json').write_text(json.dumps(entries, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    export(parser.parse_args().output)
