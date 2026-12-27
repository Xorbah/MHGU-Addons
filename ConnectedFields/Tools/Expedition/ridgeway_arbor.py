"""Fit the raised Area 5 entrance terrain to the shipped Frontier landing.

This is an isolated candidate. Keep the original triangles, their horizontal
footprint and all copies of each shared seam. Never write into the source tree.
"""
from pathlib import Path
import json, os, shutil, struct, sys
from tempfile import TemporaryDirectory

for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from field import ROOT, MOD, entries, arcpack, mod, origins, sbc
from ridgeway_eaves import digest
from ridgeway_five import _near
from check_views import scene_faces
from verify_pond import ART, ROM

SOURCE=ROOT/'eaves-night'
DEST=ROOT/'arbor-night'
BASELINE='236e3d8e763603b48929a4741254625c6a963bfb095bb508d4de6593585910e9'
REVIEW=Path(__file__).resolve().parents[2]/'Review/Expedition/Ridgeway/Arbor.json'
PATCH={4:list(range(18,45)),51:[*range(166,206),*range(280,295)]}
SHARED=(1,4,6,51,62)


def ground():
    rows=entries(SOURCE/ROM/'loc/arc/stage/map_com/m01.arc')
    raw,=[b for n,t,b in rows if 'm01a01d' in n and n.endswith('g00') and t==sbc.T_SBC]
    data=sbc.parse(raw)
    v=np.frombuffer(data['verts'],'<f4').reshape(-1,4)[:,:3]
    ix=np.frombuffer(data['tris'],'<u2').reshape(-1,16)[:,6:9].astype(int)
    for part in data['parts']:
        _,_,start,count,offset,_=part['pairs']
        ix[start:start+count]+=offset
    tri=v[ix].astype(float)
    return tri[_near(tri)]


def height(tri,v):
    a,b,c=tri.transpose(1,0,2)
    e,f=b-a,c-a
    dx,dz=v[0]-a[:,0],v[2]-a[:,2]
    det=e[:,0]*f[:,2]-e[:,2]*f[:,0]
    div=np.where(abs(det)<1.e-6,1,det)
    p=(f[:,2]*dx-f[:,0]*dz)/div
    q=(e[:,0]*dz-e[:,2]*dx)/div
    valid=(p>=-1.e-5)&(q>=-1.e-5)&(p+q<=1.00001)&(det<-.1)
    y=(a[:,1]+e[:,1]*p+f[:,1]*q)[valid]
    assert len(y) and np.ptp(y)<.1,(v,y)
    return float(y[0])


def faces(model,i):
    q=model['mesh_list'][i]
    return scene_faces(dict(model,mesh_list=[q]),0).astype(float)+origins[5]


def patch(blob):
    floor=ground()
    model=mod.parse(blob)
    targets={}
    for i,indices in PATCH.items():
        for v in np.unique(faces(model,i)[indices].reshape(-1,3),axis=0):
            y=height(floor,v)
            if v[1]-y>22:
                targets[tuple(v)]=y
    assert len(targets)==49
    # The root lip at the edge of pose 07 touches both material batches.
    # Retain a raised rim. Do not flatten the trunk or the canopy.
    lip=faces(model,1)[39,1]
    assert tuple(np.rint(lip))==(32876,1159,-11235)
    targets[tuple(lip)]=height(floor,lip)+45
    # 6/22 is an almost-collinear connector. Its middle point is shared
    # with 1/37. Keep the original interpolation so no new fin appears.
    a,b,c=faces(model,6)[22]
    t=(c[0]-a[0])/(b[0]-a[0])
    assert np.linalg.norm(c-(a+t*(b-a)))<.001
    targets[tuple(c)]=(1-t)*targets[tuple(a)]+t*b[1]
    output=bytearray(blob)
    allowed=set()
    seen=set()
    changed={}
    for i,q in enumerate(model['mesh_list']):
        tri=faces(model,i)
        if not _near(tri).any():
            continue
        start=model['offsets']['vb']+q['streamOff']+q['stride']*q['vertexStart']
        v=np.ndarray((q['numVertices'],3),'<f4',buffer=output,offset=start,strides=(q['stride'],4))
        active=set(map(tuple,tri.reshape(-1,3))).intersection(targets)
        if not active:
            continue
        assert i in SHARED
        for j,x in enumerate(v.astype(float)+origins[5]):
            if tuple(x) in active:
                v[j,1]=targets[tuple(x)]-origins[5,1]
                seen.add(tuple(x))
                y=start+j*q['stride']+4
                allowed.update(range(y,y+4))
    assert seen==set(targets)
    after=mod.parse(output)
    assert after['ib']==model['ib']
    for i in SHARED:
        old,new=faces(model,i),faces(after,i)
        assert np.array_equal(old[:,:,(0,2)],new[:,:,(0,2)])
        moved=(old!=new).any((1,2))
        changed[str(i)]=int(moved.sum())
        assert np.all(new[:,:,1]<=old[:,:,1])
        for a,b in zip(old[moved].reshape(-1,3),new[moved].reshape(-1,3)):
            assert abs(b[1]-targets.get(tuple(a),a[1]))<.001
        # Only expand mesh envelopes for surfaces lowered below their old bounds.
        if new[:,:,1].min() < old[:,:,1].min()-.01:
            assert i in (1,6)
            bounds=np.vstack((old.reshape(-1,3),new.reshape(-1,3)))-origins[5]
            lo,hi=bounds.min(0),bounds.max(0)
            env=model['envelopes_off']+144*i
            struct.pack_into('<4f3f4x3f4x',output,env+16,*((lo+hi)*.5),np.linalg.norm(hi-lo)*.5,*lo,*hi)
            struct.pack_into('<3f',output,env+128,*((hi-lo)*.5))
            allowed.update(range(env+16,env+64))
            allowed.update(range(env+128,env+140))
    diff=np.flatnonzero(np.frombuffer(output,'u1')!=np.frombuffer(blob,'u1'))
    assert len(diff) and set(diff)<=allowed
    return bytes(output),dict(changed_faces=changed,positions=len(targets),changed_bytes=len(diff),
          max_drop=round(max(v[1]-y for v,y in targets.items()),3))


def verify(folder,rows):
    names=lambda p:{q.relative_to(p) for q in p.rglob('*') if q.is_file()}
    files=names(SOURCE)
    assert files==names(folder) and ART in files
    assert entries(folder/ART)==rows
    unchanged={q.as_posix():digest(SOURCE/q) for q in sorted(files) if q!=ART}
    assert all(digest(folder/q)==sha for q,sha in unchanged.items())
    return unchanged


def build(create=False):
    if not __debug__:
        raise RuntimeError('Verification requires active assertions')
    assert digest(SOURCE/ART)==BASELINE
    rows=entries(SOURCE/ART)
    i,=[j for j,(name,t,b) in enumerate(rows) if t==MOD and name.endswith('m01a05n')]
    name,t,blob=rows[i]
    fixed,stats=patch(blob)
    rows[i]=(name,t,fixed)
    if create:
        if DEST.exists():
            raise FileExistsError(DEST)
        with TemporaryDirectory(dir=ROOT) as scratch:
            folder=Path(scratch)/DEST.name
            shutil.copytree(SOURCE,folder)
            (folder/ART).write_bytes(arcpack.build(rows,1))
            verify(folder,rows)
            folder.rename(DEST)
    unchanged=verify(DEST,rows)
    assert digest(SOURCE/ART)==BASELINE
    return dict(scope='Area 5 native visual landing and shared root seam. Horizontal positions, '
          'triangle indices, materials and collision unchanged. Verify recorded camera poses '
          'separately with verify_bend.py. This check does not establish live visibility.',
          source=BASELINE,stage=digest(DEST/ART),unchanged_entries=len(rows)-1,
          unchanged_files=unchanged,**stats)


if __name__=='__main__':
    result=build('--build' in sys.argv)
    if '--save' in sys.argv:
        REVIEW.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='unchanged_files'},indent=2))
