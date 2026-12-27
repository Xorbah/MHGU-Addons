"""Independent reconstruction of the camp approach from the two packed stages."""
from collections import Counter
import json
from math import asin, cos, degrees, radians, sin
import os
import re

for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from field import ROOT, MOD, entries, mod, origins, sbc
from verify_pond import ART, ROM
from verify_summit_camera import FEET, FORWARD, poses, sweep
from check_views import scene_faces
from ridgeway_eaves import digest


def ground(folder):
    path=folder/ROM/'loc/arc/stage/map_com/m01.arc'
    b,=[b for n,t,b in entries(path) if 'm01a01d' in n and n.endswith('g00') and t==sbc.T_SBC]
    data=sbc.parse(b)
    v=np.frombuffer(data['verts'],'<f4').reshape(-1,4)[:,:3]
    ix=np.frombuffer(data['tris'],'<u2').reshape(-1,16)[:,6:9].astype(int)
    for part in data['parts']:
        _,_,start,count,offset,_=part['pairs']
        ix[start:start+count]+=offset
    return v[ix].astype(float),digest(path)


def plane(t):
    a,b,c=t
    n=np.cross(b-a,c-a)
    assert abs(n[1])>.01
    return np.array([-n[0]/n[1],-n[2]/n[1],n@a/n[1]])


def overlap(t,other):
    """Project two faces to XZ, then clip their overlap to a convex polygon."""
    p=t[:,[0,2]]
    q=other[:,[0,2]]
    cross=lambda a,b:a[0]*b[1]-a[1]*b[0]
    side=np.sign(cross(q[1]-q[0],q[2]-q[0]))
    assert side
    for a,b in zip(q,np.roll(q,-1,axis=0)):
        if not len(p):
            break
        out=[]
        c=p[-1]
        u=side*cross(b-a,c-a)
        for d in p:
            w=side*cross(b-a,d-a)
            if (u>=-1.e-6)!=(w>=-1.e-6):
                out.append(c+(d-c)*(u/(u-w)))
            if w>=-1.e-6:
                out.append(d)
            c,u=d,w
        p=out
    return np.c_[p,np.ones(len(p))] if len(p) else np.empty((0,3))


def clearance(upper,lower):
    # Include all four adjoining half-panels on both sides of the changed
    # cross section. The difference between two planes is affine, so checking
    # each intersection polygon's vertices bounds its full area.
    results=[]
    for i in [100,101,102,103,104,105,120,121,122,123,124,125]:
        for j in [10,11,12,13]:
            poly=overlap(upper[i],lower[j])
            if len(poly):
                diff=poly@(plane(upper[i])-plane(lower[j]))
                results.append(float(diff.min()))
    assert results and min(results)>=8.999
    return dict(overlap_pairs=len(results),minimum_vertical_gap=round(min(results),4))


def loaded(model,i):
    return scene_faces(dict(model,mesh_list=[model['mesh_list'][i]]),0).astype(float)


def nearby(faces):
    sel=((faces.max(1)>=[-2000,-650,3950])&(faces.min(1)<=[250,700,6000])).all(1)
    return faces[sel]


def counts(layers,views):
    measurements=sweep(layers,views)
    out=dict(poses=len(measurements))
    for col,k in enumerate(('center','volume')):
        parts=[s[col] for s in measurements.values()]
        out[k]=sum(bool(x) for x in parts)
        out[k+'_parts']=dict(Counter(n for names in parts for n in names))
    return out


def cameras(layers):
    lengths=range(300,701,100)
    def low(yaw,step):
        return [v for d in range(300,701,step) for v in
                poses(FEET,yaw,[d],[degrees(asin(-drop/d)) for drop in [20.,40.]])]
    result=dict(normal=counts(layers,list(poses(FEET,FORWARD,lengths,[0,10,20,30]))),
                low=counts(layers,low(FORWARD,100)),
                raised_focus=counts(layers,list(poses(FEET,FORWARD,lengths,[0,10,20,30],170.))))
    for heading in [12,16]:
        a=radians(heading)
        result[f'low_{heading}deg']=counts(layers,low((sin(a),0.,-cos(a)),50))
    return result


def check(before,after):
    source,updated=[entries(root/ART) for root in (before,after)]
    k,=[i for i,(a,b) in enumerate(zip(source,updated,strict=True)) if a!=b]
    assert source[k][:2]==updated[k][:2] and source[k][0].endswith('m01a01n')
    assert source[k][1]==MOD
    m,n=[mod.parse(rows[k][2]) for rows in (source,updated)]
    assert m['ib']==n['ib']
    assert all(a['raw']==b['raw'] for a,b in zip(m['mesh_list'],n['mesh_list'],strict=True))
    groups=(73,80,92)
    old={i:loaded(m,i) for i in groups}
    new={i:loaded(n,i) for i in groups}
    moved={}
    for i in groups:
        a,b=old[i],new[i]
        assert np.array_equal(a[:,:,(0,2)],b[:,:,(0,2)])
        for p,q in zip(a.reshape(-1,3),b.reshape(-1,3),strict=True):
            if p[1]!=q[1]:
                assert p[1]>q[1]
                assert moved.setdefault(tuple(p),tuple(q))==tuple(q)
        meta=m['mesh_list'][i]
        first=meta['streamOff']
        end=first+meta['numVertices']*32
        u,v=(np.frombuffer(z['vb'][first:end],'u1').reshape(-1,32) for z in (m,n))
        assert np.array_equal(u[:,15:],v[:,15:])
        if i==92:
            assert np.array_equal(u[:,12:15],v[:,12:15])
        else:
            hit=(a!=b).any((1,2))
            x,y,z=b[hit].transpose(1,0,2)
            normal=np.cross(y-x,z-x)
            normal/=np.linalg.norm(normal,axis=1)[:,None]
            stored=v[:,12:15].view('i1').reshape(-1,3,3)[hit]
            assert np.array_equal(stored,np.repeat(np.rint(normal*127.)[:,None,:],3,axis=1))
    assert len(moved)==6
    for batch in [old,new]:
        assert np.array_equal(batch[73][100:126],batch[80][136:162,::-1])
        assert np.array_equal(batch[92][10:14],batch[92][4410:4414,::-1])
    seam=[tuple(p) for p in old[73][120,:2]]
    deck=loaded(m,72)
    assert np.array_equal(deck,loaded(n,72))
    assert all(p not in moved and (deck==p).all(2).any() for p in seam)
    common=[]
    copies=0
    for idx,(name,t,data) in enumerate(source):
        match=re.search(r'm01a(\d\d)n$',name)
        if t!=MOD or not match:
            continue
        room=int(match[1])
        resident=m if idx==k else mod.parse(data)
        for j in range(len(resident['mesh_list'])):
            prior=nearby(loaded(resident,j)+origins[room])
            if not len(prior):
                continue
            current=nearby(new[j]) if idx==k and j in groups else prior
            for p,q in moved.items():
                hit=(prior==p).all(2)
                if hit.any():
                    assert idx==k and j in groups and np.all(current[hit]==q)
                    copies+=int(hit.sum())
            if idx!=k or j not in groups:
                common.append((f'{room}/{j}',prior))
    assert copies==46
    floor,fingerprint=ground(before)
    assert fingerprint==digest(after/ROM/'loc/arc/stage/map_com/m01.arc')
    common.append(('ground_collision',nearby(floor)))
    original,now=[cameras(common+[(f'1/{i}',nearby(batch[i])) for i in groups])
                  for batch in (old,new)]
    assert original['low']['center']==6 and original['low']['volume']==8
    assert original['low']['volume_parts']=={'1/73':8,'1/80':8,'1/92':2}
    assert all(x['center']==0 for x in now.values())
    assert all(x['volume']==0 for key,x in now.items() if key!='low_12deg')
    # At the shallower heading the bottom corner reaches genuine walkable
    # ground at 600/650/700. Keep both the original geometry and that result.
    assert now['low_12deg']['volume']==3
    assert now['low_12deg']['volume_parts']=={'1/46':3,'1/63':3,'ground_collision':3}
    assert all(original['low_12deg']['volume_parts'][k]==3
               for k in now['low_12deg']['volume_parts'])
    return dict(scope='Modeled two-sided sight line and 36 by 28 camera plane. All local static '
                       'stage mesh candidates and packed g00 floor included. Does not measure '
                       'camera collision response, pixels or arbitrary yaw. No live views inferred.',
                feet=FEET,forward=FORWARD,distances=[300,400,500,600,700],
                normal_pitches=[0,10,20,30],normal_focus=100,raised_focus=170,
                low_eye_above_feet=[80,60],extra_heading_distance_step=50,
                observed_limit='At 12 degrees, the low camera plane touches native floor and '
                               'its collision at 600, 650 and 700. All center rays clear. '
                               'The deck and native floor were deliberately held fixed.',
                collision_archive=fingerprint,deck_triangles=len(deck),unchanged_deck_edge=seam,
                matched_vertex_copies=copies,backing_before=clearance(old[73],old[92]),
                backing_after=clearance(new[73],new[92]),camera=dict(before=original,after=now))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Verification requires active assertions')
    print(json.dumps(check(ROOT/'arbor-night',ROOT/'cairn-night'),indent=2,allow_nan=False))
