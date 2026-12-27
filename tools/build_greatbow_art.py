"""Build the Greatbow's private model and release effect for GU 1.4."""
import argparse
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
import arcpack
import mod
from greatbow_contacts import contact_model

def straight_limb(data):
    model = mod.parse(data)
    base = model['aabb'][:3]
    unit = model['invbind'][0][0] / 32767
    out = bytearray(data)
    for mesh in model['mesh_list']:
        stride = mesh['stride']
        joint_offset = {36: 16, 24: 20}.get(stride)
        for i in range(mesh['numVertices']):
            off = model['offsets']['vb'] + mesh['streamOff'] + (mesh['vertexStart'] + i) * mesh['stride']
            q = struct.unpack_from('<3h', data, off)
            x, y, z = [v * unit + b for v, b in zip(q, base)]
            # Both render meshes split the string at a ring of vertices
            # blended between root and joint 2. Bind the ring to joint 2
            # and give both versions the same center in model space.
            if joint_offset and data[off+joint_offset:off+joint_offset+4] == struct.pack('<2e',0,2):
                if struct.unpack_from('<h',data,off+6)[0] == 0x49c9:
                    struct.pack_into('<h',out,off+6,0)
                    if stride == 36:
                        struct.pack_into('<3h',out,off,*(round((v-b)/unit) for v,b in zip((x+.8,y-.2,z-6),base)))
            if y >= -8:
                continue
            # Blend at the grip, keeping the surface relief on the straight
            # brace and tapering its final section to one terrain contact.
            blend = min(1, (-y - 8) / 26)
            blend = blend * blend * (3 - 2 * blend)
            taper = min(1, max(0, (y - base[1]) / 19))
            x = x * (1 - blend) + x * .68 * taper * blend
            z = z * (1 - blend) + (8 + .095 * (z + 42) * taper) * blend
            struct.pack_into('<h', out, off, round((x-base[0])/unit))
            struct.pack_into('<h', out, off+4, round((z-base[2])/unit))
    return bytes(out)

def write_arc(dst, entries):
    packed = arcpack.build(entries)
    assert arcpack.read(packed)[1] == entries
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(packed)

def build(rom, overlay, motion):
    weapon = Path('arc/weapon/w10')
    assert not (rom/weapon/'002.arc').exists()
    entries = []
    for n,t,d in arcpack.read((rom/weapon/'107.arc').read_bytes())[1]:
        if t in (0x2749c8a8,0x58a15856):
            if t == 0x58a15856 and n.endswith('bow107'):
                d = contact_model(straight_limb(d))
            n = n.replace('107','002')
        entries.append((n,t,d))
    write_arc(overlay/weapon/'002.arc', entries)
    entries = arcpack.read(motion.read_bytes())[1]
    donor = arcpack.read((rom/'arc/enemy/em068_00.arc').read_bytes())[1]
    dust = r'effect\cm\cm202_002'
    resources = {dust}
    # Pull the effect's models, materials and textures in original archive order.
    while True:
        old = len(resources)
        for n,t,d in donor:
            if n in resources:
                resources.update(p.decode() for p in re.findall(rb'effect\\base\\[a-zA-Z0-9_]+',d))
        if len(resources) == old:
            break
    def records(d):
        assert d[:12] == b'PEL\0'+struct.pack('<II',15,0)
        pos = 16
        for _ in range(struct.unpack_from('<I', d, 12)[0]):
            end = pos + d[pos] + 163
            yield d[pos:end]
            pos = end
    pel = next(d for n,t,d in donor if n.endswith('em068_00c') and d[:3]==b'PEL')
    rec = bytearray(next(r for r in records(pel) if r[1:r[0]+1].decode() == dust and struct.unpack_from('<H',r,r[0]+51)[0]==3))
    at = rec[0]+3
    struct.pack_into('<3f',rec,at,0,0,0)
    struct.pack_into('<3f',rec,at+32,.76,.76,.76)
    struct.pack_into('<H',rec,at+48,2800)
    # Use a detached world-space placement for the one-shot plume.
    rec[at+0x36:at+0x3b] = bytes((3,4,2,1,0))
    wake = bytearray(rec)
    struct.pack_into('<H',wake,at+48,2801)
    struct.pack_into('<3f',wake,at+32,.48,.14,.48)
    release_records = rec + wake
    out = []
    for n,t,d in entries:
        if n == r'effect\pel\pl\w10_000':
            count = struct.unpack_from('<I', d, 12)[0]
            original = list(records(d))
            assert all(struct.unpack_from('<H',r,r[0]+51)[0]!=2800 for r in original)
            end = 16+sum(map(len,original))
            code_count = struct.unpack_from('<I',d,end)[0]
            d = (d[:12]+struct.pack('<I',count+2)+d[16:end]+release_records+
                 struct.pack('<I',code_count+2)+release_records+d[end+4:])
        out.append((n,t,d))
    existing = {(n,t) for n,t,d in out}
    write_arc(overlay/'arc/player/quest/w10.arc', [(n,t,d) for n,t,d in donor if n in resources and (n,t) not in existing]+out)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('rom','overlay','motion'):
        parser.add_argument(name,type=Path)
    build(**vars(parser.parse_args()))

