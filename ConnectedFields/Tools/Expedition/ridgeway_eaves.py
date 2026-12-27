"""Repack the decorative right shoulder at the Area 5 entrance in an isolated copy."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

from field import ROOT, MOD, entries, arcpack, mod
from check_views import scene_faces
from verify_pond import ART
from ridgeway_five import FEET, LENGTHS, PITCHES, HEADINGS, inspect, scene

SOURCE = ROOT/'summit-night'
DEST = ROOT/'eaves-night'
REVIEW = Path(__file__).resolve().parents[2]/'Review/Expedition/Ridgeway/Eaves.json'
BASELINE = '871888e0a3b105d9942a5316e780c04e390fb83e5b4e00280bd4d9c742ad49d3'
PANELS = (75,82)
# The two ridge posts beyond the bench in sections 43..54. Original rounded
# world position is a selector only. Never round or move the X/Z coordinates.
PROFILE = (
    ((33556,1375,-10565),1184,(34015,1686,-10697),1402),
    ((33476,1394,-10773),1002,(33939,1712,-10906),1129),
    ((33440,1465,-10960),921,(33910,1812,-11085),1008),
    ((33395,1522,-11041),842,(33858,1892,-11124),990),
    ((33327,1542,-11156),788,(33759,1919,-11207),911),
    ((33299,1561,-11376),789,(33712,1944,-11424),812),
    ((33189,1475,-11481),784,(33561,1819,-11497),805),
    ((33240,1435,-11499),782,(33614,1760,-11464),801),
    ((33176,1287,-11597),773,(33522,1546,-11532),788),
    ((33319,1201,-11752),768,(33702,1419,-11670),781),
    ((33284,969,-11863),754,(33661,1086,-11749),761),
    ((33445,852,-11912),747,(33864,916,-11748),751),
)


def digest(path):
    with path.open('rb') as stream:
        return sha256(stream.read()).hexdigest()


def normals(tri):
    a,b,c = tri.astype(float).transpose(1,0,2)
    n = np.cross(b-a,c-a)
    area = np.linalg.norm(n,axis=1)
    assert np.all(area>1.)
    return n/area[:,None]


def patch(blob):
    model = mod.parse(blob)
    output = bytearray(blob)
    targets = {key:y for a,b,c,d in PROFILE for key,y in ((a,b),(c,d))}
    allowed = set()
    selected = {}
    stats = {}
    for i in PANELS:
        m = model['mesh_list'][i]
        assert (m['fmt'],m['stride'],m['numVertices'],m['material'],m['vertexStart'])==(0x926fd032,32,10800,32,0)
        offset = model['offsets']['vb']+m['streamOff']
        v = np.ndarray((m['numVertices'],3),'<f4',buffer=output,offset=offset,strides=(32,4))
        normal = np.ndarray(v.shape,'i1',buffer=output,offset=offset+12,strides=(32,1))
        original = scene_faces(dict(model,mesh_list=[m]),0)
        assert np.array_equal(original,v.reshape(-1,3,3))
        coords = np.rint(v).astype(np.int32)
        touched = np.zeros(len(v),bool)
        for xyz,y in targets.items():
            mask = (coords==xyz).all(1)
            assert mask.sum()==6 and len(np.unique(v[mask],axis=0))==1,(i,xyz,mask.sum())
            assert np.all(v[mask,1]>y)
            touched |= mask
            v[mask,1]=y
        for k in np.flatnonzero(touched):
            allowed.update(range(offset+int(k)*32+4,offset+int(k)*32+8))
        changed = touched.reshape(-1,3).any(1)
        previous = original[changed]
        current = v.reshape(-1,3,3)[changed].copy()
        assert np.array_equal(previous[:,:,(0,2)],current[:,:,(0,2)])
        assert np.all(current.min((0,1))>=original.min((0,1)))
        assert np.all(current.max((0,1))<=original.max((0,1)))
        old_normal,new_normal = normals(previous),normals(current)
        cosine = (old_normal*new_normal).sum(1)
        assert cosine.min()>0
        corners = np.repeat(changed,3)
        calculated = np.repeat(np.rint(old_normal*127),3,axis=0)
        assert np.max(abs(normal[corners].astype(float)-calculated))<=1
        normal[corners] = np.repeat(np.rint(new_normal*127).astype('i1'),3,axis=0)
        for k in np.flatnonzero(corners):
            allowed.update(range(offset+int(k)*32+12,offset+int(k)*32+15))
        selected[i] = (previous,current)
        stats[str(i)] = dict(corners=int(touched.sum()),faces=int(changed.sum()),
                             min_normal_dot=round(float(cosine.min()),6))
    # Polygon positions and orientations are paired across the opposite windings.
    for a,b in zip(selected[75],selected[82]):
        assert np.array_equal(a,b[:,::-1])
    actual = np.flatnonzero(np.frombuffer(blob,'u1')!=np.frombuffer(output,'u1'))
    assert len(actual)>0 and set(actual)<=allowed
    after = mod.parse(output)
    assert after['ib']==model['ib']
    for i in PANELS:
        a,b = selected[i]
        tri = scene_faces(dict(after,mesh_list=[after['mesh_list'][i]]),0)
        assert np.array_equal(tri[(tri!=scene_faces(dict(model,mesh_list=[model['mesh_list'][i]]),0)).any((1,2))],b)
    return bytes(output),dict(shared_posts=len(targets),panels=stats,changed_bytes=len(actual))


def validate(before,after):
    groups = [scene(p) for p in (before,after)]
    generated = {'added/1/75','added/1/82'}
    assert set(groups[0])==set(groups[1])
    for name in set(groups[0])-generated:
        assert np.array_equal(groups[0][name],groups[1][name])
    old,new = map(inspect,groups)
    assert old['WestSheathe0']['center']['added/1/75']>0
    for seat in FEET:
        for field in ('near','center'):
            assert not generated.intersection(new[seat][field])
            assert {k:v for k,v in old[seat][field].items() if k not in generated}==new[seat][field]
    return dict(feet=FEET,headings=HEADINGS,lengths=LENGTHS,pitches=PITCHES,focus_height=100,
                poses_per_hunter=len(HEADINGS)*len(LENGTHS)*len(PITCHES),before=old,after=new)


def compare(folder,expected):
    files = lambda p:{q.relative_to(p) for q in p.rglob('*') if q.is_file()}
    source = files(SOURCE)
    assert source==files(folder) and ART in source
    unchanged = {p.as_posix():digest(SOURCE/p) for p in sorted(source) if p!=ART}
    assert all(digest(folder/p)==value for p,value in unchanged.items())
    assert entries(folder/ART)==expected
    return unchanged


def build(create=False):
    if not __debug__:
        raise RuntimeError('Verification requires active assertions')
    assert digest(SOURCE/ART)==BASELINE
    rows = entries(SOURCE/ART)
    i, = [j for j,(n,t,_) in enumerate(rows) if t==MOD and n.endswith('m01a01n')]
    name,t,blob = rows[i]
    new,details = patch(blob)
    rows[i] = (name,t,new)
    if create:
        if DEST.exists():
            raise FileExistsError(f'Refusing to overwrite {DEST}')
        with TemporaryDirectory(dir=ROOT) as scratch:
            folder = Path(scratch)/'eaves-night'
            shutil.copytree(SOURCE,folder)
            (folder/ART).write_bytes(arcpack.build(rows,1))
            compare(folder,rows)
            angles = validate(SOURCE/ART,folder/ART)
            folder.rename(DEST)
    else:
        angles = validate(SOURCE/ART,DEST/ART)
    unchanged = compare(DEST,rows)
    assert digest(SOURCE/ART)==BASELINE
    return dict(scope='Isolated night variant. Only selected decorative post heights and incident '
                'face normals may differ. No live visibility or rendering claim. Native scenery is '
                'unchanged. Nearby rays target four positions offset from the centerline.',
                source=BASELINE,stage=digest(DEST/ART),unchanged_entries=len(rows)-1,
                unchanged_files=unchanged,**details,camera=angles)


if __name__=='__main__':
    result = build('--build' in sys.argv)
    if '--save' in sys.argv:
        REVIEW.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('unchanged_files','camera')},indent=2))
