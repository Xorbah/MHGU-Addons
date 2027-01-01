"""Append Greatbow-only moves to the planted GU 1.4 Bow quest archive."""
from pathlib import Path
import argparse
import struct

from build_greatbow_motion import arcpack, lmt, lmtcodec, msmot, ease, tilted


def melee(body, thrust):
    # Preserve the Bow action's footwork, event timings and transition to A2.
    off = lmt.anims(body)[113]
    frames, loop, *end = struct.unpack_from('<Ii3f', body, off+8)
    assert (frames, loop) == (109, -1)
    tracks = []
    for slot, _, _, t in lmtcodec.tracks(body):
        if slot != 113:
            continue
        keys = lmtcodec.decode(t['type'], t['buf'], t['ref'], t['bounds'])
        bone, usage = t['bone'], t['usage']
        samples = []
        for f in range(frames):
            # Wind up, drive into the active frames 26..31, settle.
            load = ease(f/14)*(1-ease((f-14)/11))
            drive = ease((f-14)/13)*(1-ease((f-32)/29))
            v = lmtcodec.sample(keys, f)
            if usage == 1 and bone == 0:
                v = (v[0], v[1]-5*load-3*drive, v[2]+(16 if thrust else 9)*drive)
            elif usage == 0:
                amount = drive-.48*load
                angles = ({1:(1,0,0,11), 2:(0,1,0,17), 9:(0,1,0,12),
                           10:(0,0,1,-18), 11:(0,1,0,21)} if thrust else
                          {1:(1,0,0,8), 2:(0,1,0,-24), 5:(0,1,0,-16),
                           6:(0,0,1,21), 7:(0,1,0,-15)})
                if bone in angles:
                    pose = angles[bone]
                    v = tilted(v, pose[:3], amount*pose[3])
            samples.append(v)
        maker = msmot.rot_track if usage in (0, 3) else msmot.vec_track
        tracks.append(maker(bone, usage, samples))
    assert len(tracks) == 21
    return dict(frames=frames, loop=loop, end=end, tracks=tracks,
                events=msmot.gu_events(body, off))


def add_recoil_row(data):
    assert len(data) == 16+7*56 and struct.unpack_from('<I', data, 8) == (7,)
    out = bytearray(data)
    # Striker shares the bash shape and contact window. GU applies the
    # coating and stagger modifiers after it reads the authored values.
    recoil = bytearray(data[16+4*56:16+5*56])
    assert struct.unpack_from('<3H', recoil) == (26, 6, 22) and recoil[32] == 2
    for field in (4, 48):
        struct.pack_into('<H', recoil, field, 40)
    out.extend(recoil)
    struct.pack_into('<I', out, 8, 8)
    return out


def hits(data):
    assert len(data) == 16+4*56 and struct.unpack_from('<I', data, 8) == (4,)
    out = bytearray(data)
    struct.pack_into('<I', out, 8, 7)
    for i, (start, duration, mv, kind) in enumerate(((26,6,22,1), (26,6,32,2), (0,8,12,1))):
        row = bytearray(data[16:72])
        struct.pack_into('<3H', row, 0, start, duration, mv)
        struct.pack_into('<H', row, 12, kind)
        row[32] = i+2
        # GU keeps separate stagger power and KO/exhaust amounts.
        struct.pack_into('<H', row, 48, mv)
        if i == 0:
            row[34], row[39] = 18, 12
        elif i == 2:
            row[34], row[39] = 6, 6
        out.extend(row)
    return add_recoil_row(out)


def shapes(data):
    assert struct.unpack_from('<5I', data, 8) == (2,0,1,32,1)
    assert len(data) == 128 and struct.unpack_from('<I', data, 28) == (80,)
    out = bytearray(data[:16])
    struct.pack_into('<I', out, 8, 5)
    for i in range(5):
        out.extend(struct.pack('<II', 1, 56+48*i))
    out.extend(data[32:])
    for joint, radius, length in ((8,100.,0.), (12,74.,-205.), (16,130.,0.)):
        shape = bytearray(data[80:])
        struct.pack_into('<HH', shape, 0, joint, joint)
        struct.pack_into('<f', shape, 12, radius)
        struct.pack_into('<f', shape, 36, length)
        out.extend(shape)
    return out


def build(src, dst):
    entries = arcpack.read(src.read_bytes())[1]
    result = []
    changed = 0
    for name, kind, data in entries:
        if name == r'player\mot\w10\w10':
            slots = lmt.anims(data)
            assert slots[254] and not slots[250] and not slots[251]
            encoded = msmot.lmt_bytes({250:melee(data, False), 251:melee(data, True)})
            assert msmot.check(encoded)
            data = lmt.splice(data, encoded, [(250,250),(251,251)])
            changed += 1
        elif name == r'player\hit\pl_we10_hitdata':
            data = bytes(hits(data))
            changed += 1
        elif name == r'player\hit\pl_we10_hitsize':
            data = bytes(shapes(data))
            changed += 1
        result.append((name, kind, data))
    assert changed == 3
    archive = arcpack.build(result)
    assert arcpack.read(archive)[1] == result
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(archive)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src', type=Path)
    parser.add_argument('dst', type=Path)
    args = parser.parse_args()
    build(args.src, args.dst)

