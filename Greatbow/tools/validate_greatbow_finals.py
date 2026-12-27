"""Check all Greatbow rigs and final model assignments against the native catalog, base game and active overlays."""
import argparse
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
import arcpack
import mod
from greatbow_fittings import FINALS


def verify_rig(archive, slot):
    entries = arcpack.read(archive.read_bytes())[1]
    body = next(d for n, _, d in entries if n.endswith(f'bow{slot:03}') and d[:3] == b'MOD')
    assert any(n.endswith(f'ya{slot:03}') and d[:3] == b'MOD' for n, _, d in entries)
    model = mod.parse(body)
    meshes = model['mesh_list']
    assert model['bones'] == 6
    assert sum(s['numVertices'] for s in meshes) == model['vertices'] < 65535
    if slot == 2:
        # Petrified uses the original eight meshes with no extra fitted arm surface.
        assert any(n == r'weapon\w10\bow107\bow107_BM' for n, _, _ in entries)
        assert [s['numVertices'] for s in meshes] == [302,464,118,215,246,111,306,32]
        assert all(s['streamOff'] + s['stride']*s['numVertices'] <= len(model['vb']) for s in meshes)
        print(archive.name, 'starter skeleton, arrow and original mesh layout verified')
        return
    assert any(n.endswith(f'arm{slot:03}_BM') for n, _, _ in entries)
    surface = meshes[7]
    # The 32 original vertices belong to the animated grip.
    assert surface['stride'] == 36
    buf = np.frombuffer(model['vb'], 'u1', surface['numVertices']*36,
                        surface['streamOff']).reshape(-1, 36)[32:]
    unit = model['invbind'][0][0]/32767
    points = buf[:, :6].copy().view('<i2')*unit + model['aabb'][:3]
    joints = buf[:, 18:20].copy().view('<f2').ravel()
    assert np.all(points.min(0) >= np.array(model['aabb'][:3])-.03)
    assert np.all(points.max(0) <= np.array(model['aabb'][4:7])+.03)
    ground = points[(joints == 0) & (points[:, 1] < -108.37)]
    assert len(ground) and np.linalg.norm(ground.mean(0)-[0, -108.386, 8]) < .1
    # Intersect surface triangles with the plane of each string seat.
    indices = np.frombuffer(model['ib'], '<u2', surface['numIndices'], surface['indexStart']*2)
    triangles = np.lib.stride_tricks.sliding_window_view(indices, 3)
    triangles = triangles[((triangles >= 32) & (triangles != 65535)).all(axis=1)]-32
    for joint, y in ((0, -85.56), (1, -57.03)):
        tri = points[triangles[(joints[triangles] == joint).all(axis=1)]]
        a, b = tri.reshape(-1, 3), np.roll(tri, 1, axis=1).reshape(-1, 3)
        keep = ((a[:, 1]-y)*(b[:, 1]-y) <= 0) & (np.abs(b[:, 1]-a[:, 1]) > 1e-6)
        a, b = a[keep], b[keep]
        cross = a+(b-a)*((y-a[:, 1])/(b[:, 1]-a[:, 1]))[:, None]
        assert len(cross) and cross[:, 0].min() < -.95 < cross[:, 0].max()
        assert cross[:, 2].min() < 7.5 < cross[:, 2].max()
    print(archive.name, model['vertices'], 'vertices, both seats and ground contact verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models', type=Path, help='Greatbow w10 directory')
    parser.add_argument('profile', type=Path, help='Game directory with data and mods')
    args = parser.parse_args()
    source = (ROOT/'module/greatbow_native.c').read_text(encoding='utf8')
    native = [int(n) for n in re.findall(r'    \{"[^"]+","[^"]+",\d+,\d+,(\d+),', source)]
    assert len(native) == 55 and len(set(native)) == 55
    assert list(FINALS.items()) == list(zip(native[25:46], native[:21]))
    other = [args.profile/'data']
    other.extend(d for d in (args.profile/'mods').iterdir() if d.name != 'Greatbow Animation')
    for slot in native[:25]:
        verify_rig(args.models/f'{slot:03}.arc', slot)
    for slot in native[25:]:
        filename = f'{slot:03}.arc'
        for folder in other:
            occupied = folder/'romfs/nativeNX/arc/weapon/w10'/filename
            if occupied.exists():
                raise ValueError(f'Bow model collision at {occupied}')
        verify_rig(args.models/filename, slot)


if __name__ == '__main__':
    main()
