"""Find lining that breaks through a trail, using exact triangle intersections in XZ."""
import numpy as np
from fern_paths import buffers,xyz


def cross(a,b):
    return a[...,0]*b[...,1]-a[...,1]*b[...,0]


def separation(deck,bed):
    """Maximum bed minus trail Y for each pair of overlapping projected triangles."""
    def probe(a,b):
        p,q,r=b.transpose(1,0,2)
        ax=a[:,:,[0,2]]-p[:,None,[0,2]]
        e=(q-p)[:,None,[0,2]]
        f=(r-p)[:,None,[0,2]]
        det=cross(e,f)
        u=cross(ax,f)/det
        v=cross(e,ax)/det
        valid=(u>=-1e-7)&(v>=-1e-7)&(u+v<1.0000001)
        return valid,a[:,:,1]-(p[:,1,None]+u*(q-p)[:,1,None]+v*(r-p)[:,1,None])
    with np.errstate(invalid='ignore',divide='ignore'):
        va,da=probe(bed,deck)
        vb,db=probe(deck,bed)
        a,b=deck[:,:,None],bed[:,None]
        e=np.roll(a,-1,axis=1)-a
        f=np.roll(b,-1,axis=2)-b
        delta=(b-a)[...,[0,2]]
        det=cross(e[...,[0,2]],f[...,[0,2]])
        t=cross(delta,f[...,[0,2]])/det
        u=cross(delta,e[...,[0,2]])/det
        ok=(t>=-1e-7)&(u>=-1e-7)&(t<=1.0000001)&(u<=1.0000001)
        height=b[...,1]+f[...,1]*u-a[...,1]-e[...,1]*t
    return np.maximum.reduce([np.where(va,da,-np.inf).max(1),
                              np.where(vb,-db,-np.inf).max(1),
                              np.where(ok,height,-np.inf).max((1,2))])


def pairs(deck,bed):
    from collections import defaultdict
    def tiles(tri):
        lo=np.floor(tri.min(1)[:,[0,2]]/750).astype(int)
        hi=np.floor(tri.max(1)[:,[0,2]]/750).astype(int)
        for (x,z),(u,v) in zip(lo,hi):
            yield [(i,j) for i in range(x,u+1) for j in range(z,v+1)]
    cells=defaultdict(list)
    for j,keys in enumerate(tiles(bed)):
        for k in keys:cells[k].append(j)
    candidates=np.asarray([(i,j) for i,keys in enumerate(tiles(deck))
                           for j in set(j for k in keys for j in cells[k])],int).reshape(-1,2)
    i,j=candidates.T
    lo,hi=deck.min(1),deck.max(1)
    a,b=bed.min(1),bed.max(1)
    valid=((hi[i]>=a[j]-[0,160,0])&(lo[i]<=b[j]+[0,12,0])).all(1)
    return i[valid],j[valid]


def audit(model,first):
    deck=xyz(buffers(model,first)).reshape(-1,3,3).astype(float)
    bed=np.concatenate([xyz(buffers(model,first+k)) for k in (17,18,19)]).reshape(-1,3,3).astype(float)
    i,j=pairs(deck,bed)
    delta=separation(deck[i],bed[j])
    return i,j,delta,deck,bed


def patch(blob,night):
    """Recess shallow breaks in decorative backing, retaining cliffs and shelf anchors."""
    from field import mod
    from canopy_skirt import _SPUR,_EAST
    first=72 if night else 63
    model=mod.parse(blob)
    i,j,d,deck,bed=audit(model,first)
    height=np.full(len(bed),-np.inf)
    np.maximum.at(height,j,d)
    a,b,c=bed.transpose(1,0,2)
    n=np.cross(b-a,c-a)
    grade=n[:,1]/np.maximum(1.,np.linalg.norm(n,axis=1))
    anchors=np.asarray(_SPUR+_EAST)-[0,36,0]
    protected=set(map(tuple,np.round(anchors[:,[0,2]],1)))
    short=np.linalg.norm(bed-np.roll(bed,1,axis=1),axis=2).max(1)<1120
    targets=np.flatnonzero((height>=-1.6)&(height<89.)&(grade>.88)&short)
    moved={}
    selected=[]
    for k in targets:
        if any(tuple(v) in protected for v in np.round(bed[k][:,[0,2]],1)):continue
        selected.append(int(k))
        for x,y,z in bed[k]:
            key=(x,z,round(y,2))
            moved[key]=max(moved.get(key,0),float(np.ceil(height[k]+8)))
    out=bytearray(blob)
    copies={}
    for slot in (17,18,19,51):
        q=model['mesh_list'][first+slot]
        assert not q['vertexStart'] and q['stride'] in (28,32)
        p=xyz(buffers(model,first+slot))
        raw=np.ndarray((len(p),3),'<f4',buffer=out,
                       offset=model['offsets']['vb']+q['streamOff'],strides=(q['stride'],4))
        lift=1.6 if slot==51 else 0.
        adjusted=0
        for k,(x,y,z) in enumerate(p):
            key=(x,z,round(float(y-lift),2))
            change=moved.get(key,0)
            if slot==51 and not change:
                change=max(moved.get((x,z,round(float(y-lift)+v,2)),0) for v in (-.01,.01))
            if change:
                raw[k,1]-=change
                adjusted+=1
        assert np.all(raw.min(0)>=p.min(0)-.001) and np.all(raw.max(0)<=p.max(0)+.001),slot
        copies[str(slot)]=adjusted
    result=bytes(out)
    m=mod.parse(result)
    after=np.concatenate([xyz(buffers(m,first+k)) for k in (17,18,19)]).reshape(-1,3,3)
    assert np.array_equal(after[:,:,[0,2]],bed[:,:,[0,2]])
    assert (after[:,:,1]<=bed[:,:,1]).all()
    assert np.array_equal(buffers(m,first),buffers(model,first))
    assert m['ib']==model['ib']
    k=np.isin(j,selected)
    worst=separation(deck[i[k]],after[j[k]]).max()
    assert worst<=-7.99 and {9368,9393,9434}.issubset(selected)
    # Validate the exact shared height and the lifted foliage on every affected copy.
    overlay=xyz(buffers(m,first+51))
    for (x,z,y),delta in moved.items():
        match=overlay[(overlay[:,0]==x)&(overlay[:,2]==z)]
        assert len(match) and np.any(abs(match[:,1]-(y+1.6-delta))<.012)
    return result,dict(pairs=len(i),recessed_faces=len(selected),posts=len(moved),
                       copies=copies,max_shift=max(moved.values()),worst_after=round(float(worst),3))
