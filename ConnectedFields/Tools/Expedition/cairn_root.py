"""Read-only native Area 5 winding check. No map or camera edits."""
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

from field import GAME, ROOT, MOD, entries, mod, origins
import mrl
from verify_bend import ART, OUT as CAMERA, samples
from ridgeway_eaves import digest
from ridgeway_five import _near

OUT=CAMERA.parents[1]/'Cairn/Root'
ROOT_MESHES=(1,6)
STAGE='cd7567eeece64e1e516c2f61ec43d96f10af2d1d6cf8f8748b5f55c1dede9868'


def area(stage):
    data=entries(stage)
    model,=[b for n,t,b in data if t==MOD and n.endswith('m01a05n')]
    states,=[b for n,t,b in data if n.endswith('m01a05n') and b.startswith(b'MRL\0')]
    return model,states


def materials(model,blob):
    # Read the actual local GU shader package instead of the converter's dump path.
    path=GAME/'system/app_shader/AppShaderPackage.mfx'
    old=mrl.PKG[0x22]
    try:
        mrl.PKG[0x22]=(str(path),16,24)
        table={m['name']:m for m in mrl.read(blob)['mats']}
    finally:
        mrl.PKG[0x22]=old
    out={}
    for i in (*ROOT_MESHES,28):
        q=model['mesh_list'][i]
        name=model['material_names'][q['material']]
        mat=table[mrl.name_hash(name)]
        blend,depth,raster=mat['states'][:3]
        assert (blend,depth)==('BSSolid','DSZTestWrite')
        assert (raster,q['alpha'])==(('RSMesh',0) if i in ROOT_MESHES else ('RSMeshCN',1))
        out[str(i)]=dict(name=name,blend=blend,depth=depth,raster=raster,alpha=q['alpha'],
                         raster_word=hex(mat['words'][5]))
    return out


def faces(model):
    # Match build.py. Strip parity includes degenerates and resets at each restart.
    ids,triangles=[],[]
    for i,q in enumerate(model['mesh_list']):
        assert q['prim']==4
        start=q['streamOff']+q['stride']*q['vertexStart']
        v=np.ndarray((q['numVertices'],3),'<f4',buffer=model['vb'],offset=start,strides=(q['stride'],4))
        index=np.frombuffer(model['ib'],'<u2',count=q['numIndices'],offset=q['indexStart']*2)
        strips=np.lib.stride_tricks.sliding_window_view(index,3)
        a,b,c=strips.T
        valid=(strips.max(1)<65535)&(a!=b)&(a!=c)&(b!=c)
        pos=np.arange(len(index))
        parity=(pos-np.maximum.accumulate(np.where(index==65535,pos+1,0)))[:-2]
        corners=strips[valid].astype(int)-q['vertexStart']
        odd=parity[valid]%2==1
        corners[odd]=corners[odd][:,[1,0,2]]
        assert np.all((corners>=0)&(corners<len(v)))
        tri=v[corners].astype(float)+origins[5]
        keep=_near(tri)
        # Keep all root and foliage faces for the wider heading sweep.
        if i in (*ROOT_MESHES,28):
            keep[:]=True
        triangles.extend(tri[keep])
        ids.extend((i,j) for j in np.flatnonzero(keep))
    return np.array(triangles),np.array(ids)


def intersections(tri,eyes,rays,near,far):
    """One segment per row. Negative normal dot ray is the outward-facing side."""
    a,b,c=tri.transpose(1,0,2)
    u,v=b-a,c-a
    n=np.cross(u,v)
    # Compact batches keep the many-position heading sweep inexpensive.
    d=n@rays.T
    with np.errstate(divide='ignore',invalid='ignore'):
        t=(np.sum(n*a,axis=1)[:,None]-n@eyes.T)/d
        p=eyes[None,:,:]-a[:,None,:]
        x=np.einsum('ijk,jk->ij',np.cross(p,v[:,None,:]),rays)/d
        y=np.einsum('ijk,jk->ij',np.cross(u[:,None,:],p),rays)/d
    ok=(t>=near)&(t<=far)&(x>=-1e-8)&(y>=-1e-8)&(x+y<=1.00000001)
    return np.where(ok,t,np.inf),d<0


def grid(tri,ids,view):
    lens=view['lens']
    eye,target,up=np.array([lens[k] for k in ('eye','target','up')])
    distance=np.linalg.norm(target-eye)
    forward=(target-eye)/distance
    right=np.cross(forward,up)
    right/=np.linalg.norm(right)
    vertical=np.cross(right,forward)
    offsets=((np.arange(9)+.5)*2/9-1)*np.tan(np.deg2rad(lens['vertical_fov']/2))
    rays=(forward+lens['aspect']*right*offsets[:,None]-vertical*offsets[:,None,None]).reshape(-1,3)
    t,front=intersections(tri,np.broadcast_to(eye,rays.shape),rays,lens['near'],distance)
    nearest=t.argmin(0)
    ii=np.flatnonzero(np.isfinite(t.min(0)))
    root=np.isin(ids[:,0],ROOT_MESHES)
    back=ii[root[nearest[ii]]&~front[nearest[ii],ii]]
    # Filter only the two verified root materials. Leave every other hit two-sided.
    tested=np.where(root[:,None]&~front,np.inf,t)
    retained=np.flatnonzero(np.isfinite(tested.min(0)))
    def center(depth):
        j=depth[:,40].argmin()
        if np.isfinite(depth[j,40]):
            return dict(mesh=int(ids[j,0]),face=int(ids[j,1]),front=bool(front[j,40]),
                        depth=round(float(depth[j,40]),4))
    return dict(image=view['image'],native_hits=len(ii),native_center=center(t),
                nearest_root_backs=dict(Counter(f'{a}/{b}' for a,b in ids[nearest[back]])),
                remaining_hits=len(retained),remaining_center=center(tested),
                remaining_rows=dict(Counter(str(j//9+1) for j in retained)))


def paths(tri,ids,reference):
    base=CAMERA.parent/'Live/observations.csv'
    tracks=[('previous',CAMERA/'Before/Survey.csv',''),('revisit',CAMERA/'After/Survey.csv',''),
            ('HunterA',base,'host_'),('HunterB',base,'guest_')]
    sel=np.isin(ids[:,0],(*ROOT_MESHES,28))
    near=tri[sel]
    root=ids[sel,0]!=28
    offset=np.subtract(reference['eye'],reference['target'])
    result={}
    for label,source,prefix in tracks:
        with source.open(encoding='utf-8-sig',newline='') as fp:
            rows=[[float(r[prefix+k]) for k in ('x','y','z','frame')] for r in csv.DictReader(fp)]
        q=np.array(rows)
        q=q[(q[:,0]>31800)&(q[:,0]<34300)&(q[:,2]>-12900)&(q[:,2]<-10600)]
        assert len(q)
        focus=q[:,:3]+(0,170,0)
        summary={}
        for deg in range(-180,180,15):
            c,s=np.cos(np.deg2rad(deg)),np.sin(np.deg2rad(deg))
            delta=np.array([[c,0,s],[0,1,0],[-s,0,c]])@offset
            ray=np.broadcast_to(-delta,focus.shape)
            t,front=intersections(near,focus+delta,ray,reference['near']/np.linalg.norm(delta),1.)
            hit=np.isfinite(t)
            hits=dict(root_front=int((hit[root]&front[root]).any(0).sum()),
                      root_back=int((hit[root]&~front[root]).any(0).sum()),
                      foliage=int(hit[~root].any(0).sum()))
            assert hits['root_front']==0,(label,deg,hits)
            if deg==0 or any(hits.values()):
                summary[str(deg)]=hits
        result[label]=dict(rows=len(q),frames=[int(q[0,3]),int(q[-1,3])],nonempty_or_default=summary)
    return result


def analyze(candidate=False):
    if not __debug__:
        raise RuntimeError('Validation requires assertions')
    base=ROOT/'arbor-night'/ART
    assert digest(base)==STAGE
    data=area(base)
    model=mod.parse(data[0])
    tri,ids=faces(model)
    revisits={}
    for side,label,file in [('Before','Obstruct','Comparison'),('After','Focus','Revisit')]:
        saved=json.loads((CAMERA/(file+'.json')).read_text())
        poses=list(samples(CAMERA/side,label))
        assert saved['stage']==STAGE and len(poses)==7
        revisits[side]=[]
        for pose,prior in zip(poses,saved['views'],strict=True):
            assert all(prior[k]==v for k,v in pose.items())
            hit=grid(tri,ids,pose)
            assert hit['native_hits']==prior['hit_rays'] and hit['remaining_center'] is None
            assert (hit['native_center'] is None)==(prior['center'] is None)
            revisits[side].append(hit)
    focus=revisits['After'][1]
    assert focus['native_center']==dict(mesh=1,face=38,front=False,depth=108.5247)
    assert sum(focus['nearest_root_backs'].values())==focus['native_hits']==81
    assert set(focus['remaining_rows'])=={'8','9'}
    assert not any(r['native_center'] for r in revisits['Before'])
    other=None
    if candidate:
        stage=ROOT/'cairn-night'/ART
        assert area(stage)==data
        other=dict(stage=digest(stage),area5_model_and_materials_identical=True)
    return dict(scope='Native Area 5 only. Original and revisit lenses replayed on the same Arbor stage. '
        'The second pass excludes only back faces of root meshes 1 and 6 under the RSMesh culling '
        'assumption. It retains both windings elsewhere. Framebuffer visibility is not simulated. '
        'The sweep translates the Focus02 lens to sampled feet plus 170 and rotates its eye at 15 degree '
        'increments about world Y. Counts are sampled frames, including stationary repeats, not events. '
        'Foliage mesh 28 is two-sided, alpha-tested and may have transparent pixels. '
        'Only root and foliage center rays are tested in this sweep. No stage change is made.',
        stage=STAGE,area5_mod=sha256(data[0]).hexdigest(),area5_mrl=sha256(data[1]).hexdigest(),
        materials=materials(model,data[1]),views=revisits,paths=paths(tri,ids,poses[1]['lens']),candidate=other)


if __name__=='__main__':
    result=analyze('--candidate' in sys.argv)
    if '--save' in sys.argv:
        OUT.mkdir(exist_ok=True,parents=True)
        name='Candidate.json' if result['candidate'] else 'Winding.json'
        (OUT/name).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(result['views']['After'][1])
    print({name:row['rows'] for name,row in result['paths'].items()})
