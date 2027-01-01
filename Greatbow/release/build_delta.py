"""Build the Greatbow 1.0.0-rc.1 binary delta from a verified development profile."""
import argparse
import gzip
import hashlib
import re
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor"))
import arcpack

DE = "MHGU Definitive Edition"
CORE = "core-3.1.1.zip"
MS = "Magnet-Spike-v0.1.0-beta.7.5.zip"


def digest(b):
    return hashlib.sha256(b).digest()


def menu(data):
    # Only expose the first 15 categories (14 stock, then Greatbow).
    b = bytearray(data)
    assert b[:5] == b'IPS32' and b[-4:] == b'EEOF'
    pos = 5
    found = 0
    while pos < len(b) - 4:
        addr, length = struct.unpack_from(">IH", b, pos)
        assert length > 0
        pos += 6
        if addr == 0x1650180:
            assert b[pos:pos+length] == bytes.fromhex("11000905")
            b[pos] = 15
            found += 1
        pos += length
    assert found == 1 and pos == len(b)-4
    return bytes(b)


def build(game, dependencies, out):
    rom = game / 'data/romfs/nativeNX'
    mods = game / 'mods'
    native = mods / DE / 'exefs'
    # The verified release candidate stages all 58 archives together.
    anim = icons = mods / DE / 'romfs/nativeNX'
    if len(list((anim/'arc/weapon/w10').glob('*.arc'))) != 55:
        raise ValueError('Expected all 55 Greatbow models')
    assert digest((native/'subsdk3').read_bytes()).hex() == '08740a8fc803454c0e41d748f5e4bc13dd5656bcdd36461c6189e01856f1a04d'
    with gzip.GzipFile(filename='', fileobj=out, mode='wb', compresslevel=6, mtime=0) as stream:
        put = stream.write
        def number(i):
            put(struct.pack('<i', i))
        def label(s):
            b = s.encode('ascii')
            number(len(b))
            put(b)
        def delta(a, b):
            if a == b:
                number(0)
                return
            number(len(b))
            # XOR over the input, padding only for newly authored bytes.
            put((int.from_bytes(a[:len(b)],'little') ^ int.from_bytes(b,'little')).to_bytes(len(b),'little'))
            put(digest(b))
        def archive(name, source, donor, path):
            number(1)
            label(name)
            entries = []
            for inp in (source, donor):
                label(inp)
                if inp:
                    raw = (rom/inp).read_bytes()
                    put(digest(raw))
                    entries.extend(arcpack.read(raw)[1])
            lookup = {(n,k):i for i,(n,k,d) in enumerate(entries)}
            output = arcpack.read(path.read_bytes())[1]
            number(len(output))
            for n,k,b in output:
                original = re.sub(r'(?:bow|arm|ya)\d{3}', lambda m: ('ya' if m[0].startswith('ya') else 'bow')+'107',n) if source.endswith('/107.arc') else n
                i = lookup[original,k]
                label(n)
                number(i)
                delta(entries[i][2],b)
        put(b'GB01')
        for package, entry, target in [(CORE, DE+'/exefs/subsdk1','subsdk1'), (MS,'Magnet-Spike/exefs/subsdk1','subsdk2')]:
            with zipfile.ZipFile(dependencies/package) as z:
                delta(z.read(entry), (native/target).read_bytes())
        for b in (menu(next(native.glob('*.ips')).read_bytes()), (native/'subsdk3').read_bytes()):
            number(len(b))
            put(b)
        for name in ('loc/arc/resident.arc','eng/arc/resident_eng.arc'):
            archive(name, name, '', icons/name)
        motion = 'arc/player/quest/w10.arc'
        archive(motion, motion, 'arc/enemy/em068_00.arc', anim/motion)
        for p in sorted((anim/'arc/weapon/w10').glob('*.arc')):
            archive(p.relative_to(anim).as_posix(),'arc/weapon/w10/107.arc','',p)
        number(0)
        tex = 'eng/GUI/99_texture/HD_cmn_icon_GSM_NOMIP.tex'
        label(tex)
        orig = (rom/tex).read_bytes()
        put(digest(orig))
        delta(orig, (icons/tex).read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',type=Path)
    parser.add_argument('dependencies',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    with args.output.open('wb') as dest:
        build(args.profile, args.dependencies, dest)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest())
