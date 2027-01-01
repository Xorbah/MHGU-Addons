"""Regression check for the additive Greatbow quest overlay."""
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
import arcpack
import lmt
import lmtcodec
import msmot


def verify(before, after):
    old, new = [arcpack.read(path.read_bytes())[1] for path in (before, after)]
    assert [(n, t) for n,t,_ in old] == [(n, t) for n,t,_ in new]
    changed = set()
    for (n, _, a), (_, _, b) in zip(old, new):
        if a == b:
            continue
        changed.add(n)
        if n.endswith('hitdata'):
            assert b[:8] == a[:8] and b[12:len(a)] == a[12:]
            assert len(b) == 16+8*56 and struct.unpack_from('<I', b, 8) == (8,)
            for i, (mv, kind) in enumerate(((22,1), (32,2), (12,1))):
                row = b[16+(4+i)*56:]
                assert (row[4],row[12],row[32],row[48]) == (mv,kind,i+2,mv)
            recoil = bytearray(b[16+4*56:16+5*56])
            for field in (4, 48):
                struct.pack_into('<H', recoil, field, 40)
            assert b[16+7*56:] == recoil
        elif n.endswith('hitsize'):
            assert len(b) == 56+5*48 and struct.unpack_from('<I', b, 8) == (5,)
            for i in range(5):
                count, offset = struct.unpack_from('<II', b, 16+8*i)
                assert (count, offset) == (1,56+48*i)
                if i<2:
                    start = struct.unpack_from('<I', a, 20+8*i)[0]
                    assert a[start:start+48] == b[offset:offset+48]
        else:
            donor, final = lmt.anims(a), lmt.anims(b)
            assert {i for i,p in enumerate(final) if p and not donor[i]} == {250,251}
            assert list(lmtcodec.tracks(a)) == [t for t in lmtcodec.tracks(b) if t[0] not in (250,251)]
            for i, off in enumerate(donor):
                if off:
                    assert msmot.gu_events(a, off) == msmot.gu_events(b, final[i])
            clips = [dict((t['bone'],t['buf']) for j,_,_,t in lmtcodec.tracks(b)
                          if j == slot and t['usage'] == 0) for slot in (250,251)]
            assert clips[0][2] != clips[1][2]
    assert changed == {r'player\mot\w10\w10', r'player\hit\pl_we10_hitdata',
                       r'player\hit\pl_we10_hitsize'}
    print('Original Bow clips, events, hit data and shapes preserved. Greatbow additions verified.')


if __name__ == '__main__':
    verify(Path(sys.argv[1]), Path(sys.argv[2]))

