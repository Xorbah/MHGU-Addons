"""Adapt only the visible shoulder and its hidden backing on the camp approach.

The walkable band and all its shared corners are fixed. The arc fingerprint
and the per-face checks intentionally bind this patch to one reviewed stage.
"""
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

from field import ROOT, MOD, arcpack, entries, mod
from verify_pond import ART
from ridgeway_eaves import digest, normals
from check_views import scene_faces

SOURCE=ROOT/'arbor-night'
DEST=ROOT/'cairn-night'
OUT=Path(__file__).resolve().parents[2]/'Review/Expedition/Cairn/Camp'
BASELINE='cd7567eeece64e1e516c2f61ec43d96f10af2d1d6cf8f8748b5f55c1dede9868'
PANELS=(73,80)
BACKING=92
# Rounded original XYZ selects a known corner. New Y is an absolute height.
# 73/80 are two opposite windings of the same 0–1 bench. These four posts
# are one and two rows outboard of the deck. Do not move its attachment row.
BENCH={
    (-1432,-134,5369):(-215,6),
    (-1285,-184,4879):(-236,3),
    (-793,-141,5593):(-212,6),
    (-641,-184,5094):(-223,3),
}
# The skirt is already detached from the deck by nine units. Its two upper
# corners follow the lower lip to keep its faces entirely beneath the bench.
SKIRT={(-716,-162,5620):(-206,6),(-547,-193,5126):(-218,4)}


def triangles(model,i):
    return scene_faces(dict(model,mesh_list=[model['mesh_list'][i]]),0)


def patch(blob):
    model=mod.parse(blob)
    out=bytearray(blob)
    allowed=set()
    stats={}
    for i in (*PANELS,BACKING):
        q=model['mesh_list'][i]
        count=26400 if i==BACKING else 10800
        assert (q['fmt'],q['stride'],q['vertexStart'],q['numVertices'])==(0x926fd032,32,0,count)
        start=model['offsets']['vb']+q['streamOff']
        v=np.ndarray((count,3),'<f4',buffer=out,offset=start,strides=(32,4))
        normal=np.ndarray(v.shape,'i1',buffer=out,offset=start+12,strides=(32,1))
        old=triangles(model,i)
        assert np.array_equal(old,v.reshape(-1,3,3))
        selectors=SKIRT if i==BACKING else BENCH
        moved=np.zeros(count,bool)
        rounded=np.rint(v).astype(int)
        for xyz,(y,copies) in selectors.items():
            hit=(rounded==xyz).all(1)
            assert hit.sum()==copies and len(np.unique(v[hit],axis=0))==1
            assert np.all(v[hit,1]>y)
            moved |= hit
            v[hit,1]=y
        for j in np.flatnonzero(moved):
            allowed.update(range(start+32*int(j)+4,start+32*int(j)+8))
        changed=moved.reshape(-1,3).any(1)
        before=old[changed]
        after=v.reshape(-1,3,3)[changed]
        assert np.array_equal(before[:,:,(0,2)],after[:,:,(0,2)])
        assert np.all(after.min((0,1))>=old.min((0,1)))
        assert np.all(after.max((0,1))<=old.max((0,1)))
        n0,n1=normals(before),normals(after)
        alignment=(n0*n1).sum(1)
        assert alignment.min()>.68
        selected=np.repeat(changed,3)
        if i in PANELS:
            # Only these materials use computed flat normals. Preserve the
            # original vertex tints, UVs and independent reverse-side shading.
            assert np.array_equal(normal[selected],np.repeat(np.rint(n0*127),3,axis=0))
            normal[selected]=np.repeat(np.rint(n1*127),3,axis=0).astype('i1')
            for j in np.flatnonzero(selected):
                allowed.update(range(start+32*int(j)+12,start+32*int(j)+15))
        else:
            # The lining shader uses fixed up normals for both sides.
            assert np.all(normal[selected]==[0,127,0])
        stats[str(i)]=dict(moved_vertices=int(moved.sum()),faces=np.flatnonzero(changed).tolist(),
                           minimum_normal_dot=round(float(alignment.min()),6))
    diff=np.flatnonzero(np.frombuffer(blob,'u1')!=np.frombuffer(out,'u1'))
    assert len(diff) and set(diff)<=allowed
    assert mod.parse(out)['ib']==model['ib']
    return bytes(out),dict(unique_positions=len(BENCH)+len(SKIRT),panels=stats,changed_bytes=len(diff))


def verify_tree(folder,expected):
    files=lambda p:{q.relative_to(p) for q in p.rglob('*') if q.is_file()}
    source=files(SOURCE)
    assert files(folder)==source and ART in source
    remaining={p.as_posix():digest(SOURCE/p) for p in sorted(source) if p!=ART}
    assert all(digest(folder/p)==s for p,s in remaining.items())
    assert entries(folder/ART)==expected
    return remaining


def build(create=False):
    from verify_cairn_camp import check
    if not __debug__:
        raise RuntimeError('Verification requires active assertions')
    assert digest(SOURCE/ART)==BASELINE
    rows=entries(SOURCE/ART)
    k,=[i for i,(n,t,b) in enumerate(rows) if t==MOD and n.endswith('m01a01n')]
    n,t,b=rows[k]
    replacement,details=patch(b)
    rows[k]=(n,t,replacement)
    if create:
        if DEST.exists():
            raise FileExistsError(DEST)
        with TemporaryDirectory(dir=ROOT) as scratch:
            stage=Path(scratch)/DEST.name
            shutil.copytree(SOURCE,stage)
            (stage/ART).write_bytes(arcpack.build(rows,1))
            remaining=verify_tree(stage,rows)
            verification=check(SOURCE,stage)
            stage.rename(DEST)
    else:
        remaining=verify_tree(DEST,rows)
        verification=check(SOURCE,DEST)
    assert digest(SOURCE/ART)==BASELINE
    return dict(source=BASELINE,stage=digest(DEST/ART),unchanged_entries=len(rows)-1,
                unchanged_files=remaining,**details,verification=verification)


if __name__=='__main__':
    result=build('--build' in sys.argv)
    if '--save' in sys.argv:
        OUT.mkdir(parents=True,exist_ok=True)
        (OUT/'Camp.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('unchanged_files','verification')},indent=2))
    print(json.dumps(result['verification']['camera'],indent=2))
