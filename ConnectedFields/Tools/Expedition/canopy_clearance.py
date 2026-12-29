"""Keep decorative banks below the two lower approaches at crossing trails."""
import numpy as np
from canopy_pass import _read, _unit
from fern_paths import smooth

# The positions for these cameras are from settled game frames, not the minimap.
RIDGES=((4,48589.,-3460.81,-10318.),(7,32907.,-394.60,21995.))


def patch(blob,night):
    from field import mod
    from landings import project
    m=mod.parse(blob)
    first=72 if night else 63
    out=bytearray(blob)
    shift={}
    changes={}
    for s,x,y,z in RIDGES:
        v=_read(blob,m,first+s)[0].astype(float)
        r=np.hypot(v[:,0]-x,v[:,2]-z)
        for j in np.flatnonzero((r<1010)&(v[:,1]>y-55)&(v[:,1]<y+275)):
            d=float(smooth((1010.-r[j])/510.))
            # Grade the shallow bridge into the retained hillside under the deck.
            drop=(v[j,1]-y+58.)*d
            if drop>.08:shift[tuple(v[j])]=drop
    base=list(shift)
    pads=set()
    for s in (20,21,22):
        v=_read(blob,m,first+s)[0].astype(float)
        r=np.hypot(v[:,0]-48589,v[:,2]+10318)
        for j in np.flatnonzero((r<540)&(v[:,1]>-3514)&(v[:,1]<-3240)):
            drop=(v[j,1]+3516)*float(smooth((540.-r[j])/230.))
            if drop>.08:
                shift[tuple(v[j])]=drop
                pads.add(tuple(v[j]))
    overlay={(x,float(np.float32(y+1.6)),z):d for (x,y,z),d in shift.items()}
    moved={}
    for s in (*range(16),20,21,22,49):
        old,_,ids,_,_=_read(blob,m,first+s)
        v,n,_,_,_=_read(out,m,first+s)
        near=((abs(v[:,0]-48589)<1012)&(abs(v[:,2]+10318)<1012))|((abs(v[:,0]-32907)<1012)&(abs(v[:,2]-21995)<1012))
        for j in np.flatnonzero(near):
            k=tuple(map(float,old[j]))
            delta=(overlay if s==49 else shift).get(k,0.)
            if delta:
                if s==0:raise ValueError('A decorative post also belongs to the walkable trail')
                v[j,1]-=delta
                moved.setdefault(k,set()).add(s)
        diff=v[:,1]!=old[:,1]
        if not diff.any():continue
        ix=ids[diff[ids].any(1)]
        before,after=_unit(old[ix]),_unit(v[ix])
        dot=np.sum(before*after,axis=1)
        assert dot.min()>.08,(s,dot.min(),old[ix[dot.argmin()]])
        if s<16 or s==49:
            assert len(np.unique(ids))==ids.size
            n[ix]=np.rint(after*127).astype('i1')[:,None,:]
        assert (v.min(0)>=old.min(0)-.001).all() and (v.max(0)<=old.max(0)+.001).all()
        changes[str(s)]=dict(vertices=int(diff.sum()),faces=len(ix),min_dot=round(float(dot.min()),4))
    assert all(len(moved[k])>=2 for k in base)
    assert all(k in moved for k in pads)
    assert m['ib']==mod.parse(bytes(out))['ib']
    report=[]
    for s,x,y,z in RIDGES:
        v,_,idx,_,_=_read(out,m,first+s)
        tri=v[idx].astype(float)
        p=np.array([[x+a,z+b] for a in (-45,0,45) for b in (-45,0,45)])
        top=project(p,tri[((tri.min(1)<[x+55,y+250,z+55])&(tri.max(1)>[x-55,y-300,z-55])).all(1)],y,300.)
        clearance=float(y-top.max())
        assert 12<clearance<200,(s,top)
        report.append(dict(slot=s,samples=len(p),min_clearance=round(clearance,2)))
    return bytes(out),dict(panels=changes,footprints=report)
