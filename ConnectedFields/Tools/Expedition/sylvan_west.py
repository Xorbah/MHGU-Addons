"""Align the final Verdant west approach with the Area 6 clearing.

grade(points) accepts world-space XYZ rows, including duplicate floor vertices.
It returns a copy. Apply it to the merged g00 vertex stream before recomputing
face planes and spatial bounds. patch(a01,a06,key) edits the matching scenery.
"""
import numpy as np

ORIGIN=np.array([7184.5498046875,-56.099998474121094,-15123.1171875])
ACROSS=np.array([7624.67138671875,-56.099998474121094,-14156.6337890625])-ORIGIN
ACROSS/=np.linalg.norm(ACROSS)
FORWARD=np.cross([0.,1.,0.],ACROSS)

# Original world-space vertices on the 0.22.2 merged g00. A position match
# includes Y to leave the lower backing, distant terrain and stacked floors alone.
SURVEY=np.array([
    (5754.7998,-238.6807,-14352.8848),
    (5760.1162,-240.6539,-14490.7070),
    (5937.8135,-211.4728,-13669.8711),
    (5966.3062,-214.2890,-14575.1240),
    (6163.3027,-187.9242,-14679.7285),
    (6204.7930,-240.6539,-13514.2217),
    (6346.3081,-45.1700,-14877.4043),
    (6373.2861,-161.5594,-14755.8145),
    (6402.9229,-214.2890,-13616.3379),
    (6437.8145,-129.7156,-14535.8975),
    (6562.8149,-53.8438,-14752.4043),
    (6567.1636,-135.1945,-14867.2686),
    (6607.8599,-187.9242,-13703.5049),
    (6620.8281,-94.9488,-13852.8838),
    (6687.8159,-10.4588,-14968.9102),
    (6779.4302,-108.8297,-14938.3408),
    (6810.4351,-161.5594,-13795.8594),
    (6870.8286,-99.6393,-14285.8975),
    (6904.3228,-32.1726,-14843.9102),
    (6962.3354,-46.2176,-13944.3906),
    (6971.9795,-82.4648,-15052.7119),
    (7010.8042,-135.1945,-13893.0586),
    (7120.8301,-50.1965,-14718.9102),
    (7154.3237,11.8404,-15276.9229),
    (7184.5498,-56.1000,-15123.1172),
    (7217.8330,-108.8297,-13975.6328),
    (7303.8428,-24.4394,-14035.8965),
    (7370.8301,-2.6273,-15151.9229),
    (7414.0942,-82.4648,-14081.8516),
    (7520.3491,35.8115,-13910.8965),
    (7553.8428,-33.5697,-14468.9102),
    (7587.3364,-16.2528,-15026.9229),
    (7624.6714,-56.1000,-14156.6338),
    (7770.3496,10.9675,-14343.9092),
    (7803.8433,-15.5553,-14901.9229),
])


def _height(d):
    return -37.+.074*d+.0883*np.minimum(d+667.9,0.)


def grade(points):
    """Return XYZ positions with only surveyed floor heights changed."""
    a=np.asarray(points)
    if a.shape[-1:]!=(3,):
        raise ValueError('Expected world-space XYZ coordinates')
    out=np.array(a,dtype=np.result_type(a.dtype,np.float32),order='C',copy=True)
    v=out.reshape(-1,3)
    i=np.flatnonzero(((v>=SURVEY.min(0)-.004)&(v<=SURVEY.max(0)+.004)).all(1))
    if len(i):
        p=v[i].astype(float)
        take=np.zeros(len(p),bool)
        for anchor in SURVEY:
            take|=(abs(p-anchor)<.004).all(1)
        v[i[take],1]=_height((p[take]-ORIGIN)@FORWARD)
    return out


def _check(ok,reason):
    if not ok:
        raise ValueError('Sylvan west: '+reason)


def _axes(v):
    return (v-ORIGIN)@ACROSS,(v-ORIGIN)@FORWARD


def _native(v):
    """Keep original material splits on the clearing, just under the path.

    Several intermediate mesh vertices do not exist in the simplified g00.
    They must follow the grade too, or the bank retains a sawtooth silhouette.
    """
    s,d=_axes(v)
    hit=np.any(grade(v)!=v,axis=1)
    hit|=(s>0)&(s<1063)&(d>-1760)&(d<475)&(v[:,1]>-265)&(v[:,1]<70)
    out=v.copy()
    out[hit,1]=_height(d[hit])-1.25
    return out


def _rim(p):
    """Follow the changed native outer edge down to each old buried toe."""
    from verdant_west import WEST,GRADE
    old=np.asarray(WEST)
    new=_native(old)
    cols=p.reshape(-1,len(GRADE),3)
    peak=cols[:,0]
    shift=np.full(len(cols),np.nan)
    for (a,b),(x,y) in zip(zip(old,old[1:]),zip(new,new[1:])):
        u=((peak-a)@(b-a))/((b-a)@(b-a))
        valid=(abs(a+u[:,None]*(b-a)-peak)<.004).all(1)&(u>=-.0001)&(u<=1.0001)
        shift[valid]=(x[1]-a[1])+u[valid]*(y[1]-b[1]-x[1]+a[1])
    _check(np.isfinite(shift).all(),'unexpected lip columns')
    out=cols.copy()
    out[:,:,1]+=shift[:,None]*(1.-GRADE**2*(2.-GRADE))
    _check((np.diff(out[:,:,1],axis=1)<0).all(),'inverted bank')
    return out.reshape(-1,3)


def _approach(p,slot):
    s,d=_axes(p)
    out=p.copy()
    subset=(d>=-1781.)&(d<.01)&(s>-900.)&(s<1962.)
    delta=_height(d)-(-56.1+.11842223717*d)
    margin=np.maximum(-s,s-1062.)
    if slot in (18,51):
        # Backing must stay under the lowered terrain at the two shoulders.
        subset=(d>-1800)&(d<475)&(margin<210)
        top=_height(d)-17.+(1.6 if slot==51 else 0.)
        out[subset,1]=np.minimum(out[subset,1],top[subset])
    elif slot==57:
        # Widen the existing four-vertex apron across the two pockets between
        # the native cut and the last panel. Its corners remain under the grass.
        _check(len(p)==4 and np.allclose(s,[17,190,17,190],atol=.004)
               and np.allclose(d,[.04,.04,214,214],atol=.004),'missing west apron')
        ss=np.array([-2.,1064.,-2.,1064.])
        dd=np.array([-.5,-.5,214.,214.])
        out=ORIGIN+ss[:,None]*ACROSS+dd[:,None]*FORWARD
        out[:,1]=_height(dd)-2.55
    else:
        # The reverses, skirt edges and both alpha skins share these heights.
        fade=np.clip(1.-np.maximum(0.,margin-25.)/400.,0.,1.)
        out[subset,1]+=delta[subset]*fade[subset]
    return out


def _pairs(before,after,slots,origin):
    """Corresponding source and destination triangles for projected leaves."""
    from canopy_sightlines import strip_faces
    keep=[]
    for j in slots:
        a=strip_faces(before,before['mesh_list'][j])+origin
        b=strip_faces(after,after['mesh_list'][j])+origin
        s,d=_axes(a)
        mask=(s.max(1)>-450)&(s.min(1)<1500)&(d.max(1)>-2000)&(d.min(1)<780)
        keep.extend(zip(a[mask],b[mask]))
    return keep


def _follow(points,pairs,offset):
    """Re-evaluate the same supporting triangle at each old leaf position."""
    s,d=_axes(points)
    take=np.flatnonzero((s>-430)&(s<1480)&(d>-1980)&(d<730))
    p=points[take]
    best=np.full(len(p),np.inf)
    correction=np.zeros(len(p))
    for old,new in pairs:
        a,b,c=old
        u,v=b-a,c-a
        det=u[0]*v[2]-u[2]*v[0]
        if abs(det)<.01:
            continue
        x,z=(p-a)[:,[0,2]].T
        r=(x*v[2]-z*v[0])/det
        t=(z*u[0]-x*u[2])/det
        err=abs(a[1]+r*u[1]+t*v[1]+offset-p[:,1])
        ok=(r>=-.0001)&(t>=-.0001)&(r+t<=1.0001)&(err<best)&(err<24.)
        dy=(new-old)[:,1]
        best[ok]=err[ok]
        correction[ok]=dy[0]+r[ok]*(dy[1]-dy[0])+t[ok]*(dy[2]-dy[0])
    result=np.zeros(len(points))
    result[take]=correction
    return result


class _Room:
    def __init__(self,blob,area):
        from field import mod,origins
        self.source=mod.parse(blob)
        self.origin=origins[area]
        self.data=bytearray(blob)
        self.changed={}

    def rows(self,j):
        m=self.source
        mesh=m['mesh_list'][j]
        pos=m['offsets']['vb']+mesh['streamOff']+mesh['stride']*mesh['vertexStart']
        raw=np.ndarray((mesh['numVertices'],mesh['stride']),'u1',buffer=self.data,offset=pos)
        return raw,raw[:,:12].copy().view('<f4').astype(float)+self.origin

    def move(self,j,p,*,bounds=False):
        import struct
        from fern_paths import encode
        from fern_flowers import _sphere
        raw,before=self.rows(j)
        data=encode(p-self.origin,'<f4')
        changed=(raw[:,:12]!=data).any(1)
        if not changed.any():
            return
        _check(np.isfinite(p).all(),'invalid scenery coordinates')
        raw[changed,:12]=data[changed]
        self.changed[str(j)]=int(changed.sum())
        # Only the added, identity-transform envelopes have one record per
        # slot. Leave the original engine's oriented room bounds untouched.
        if bounds:
            start=self.source['envelopes_off']+144*j
            _check(np.array_equal(np.frombuffer(self.data,'<f4',16,start+64),np.eye(4).ravel()),
                   'unexpected envelope transform')
            xyz=data.copy().view('<f4').astype(float)
            lo,hi=xyz.min(0),xyz.max(0)
            struct.pack_into('<12f',self.data,start+16,*_sphere(lo,hi),*lo,0,*hi,0)
            struct.pack_into('<4f',self.data,start+128,*((hi-lo)*.5),0.)


def patch(a01,a06,key):
    """Return updated packed MOD bytes for rooms 1 and 6, followed by the audit."""
    from field import mod
    from fern_paths import encode,texcoord
    _check(key in ('day','night','sync'),'unknown lighting variant')
    night=key!='day'
    first=72 if night else 63
    native=65 if night else 54
    path,field=_Room(a01,1),_Room(a06,6)
    _check(len(path.source['mesh_list'])>=first+59 and len(field.source['mesh_list'])>=native+7,
           'expected final Verdant stage')
    surfaces=[2,10,15,17] if night else [13,25,31,29]
    blades=[23,26] if night else [44,46]
    for j in surfaces+blades:
        _,p=field.rows(j)
        field.move(j,_native(p))
    rims=[native+5,native+6]
    for j in rims:
        _,p=field.rows(j)
        field.move(j,_rim(p),bounds=True)
    for rel in (0,1,8,18,20,21,47,48,49,51,57):
        j=first+rel
        raw,p=path.rows(j)
        moved=_approach(p,rel)
        if rel==57:
            uv=np.linalg.lstsq(np.c_[p[:,[0,2]],np.ones(4)],texcoord(raw),rcond=None)[0]
            raw[:,20:24]=encode(np.c_[moved[:,[0,2]],np.ones(4)]@uv,'<f2')
        path.move(j,moved,bounds=rel==57)
    _check(path.changed.get(str(first))==45,'wrong number of deck vertices')
    before,after=field.source,mod.parse(bytes(field.data))
    pairs=_pairs(before,after,surfaces+rims,field.origin)
    pairs+=_pairs(path.source,mod.parse(bytes(path.data)),
                  [first+k for k in (0,1,18)],path.origin)
    for rel in (52,53,54,58):
        j=first+rel
        _,p=path.rows(j)
        if rel in (52,54):
            # Move each crossed plant card rigidly by its ground displacement.
            roots=p.reshape(-1,4,3)[:,:2].mean(1)
            p[:,1]+=np.repeat(_follow(roots,pairs,-2.),4)
        else:
            p[:,1]+=_follow(p,pairs,2.65)
        path.move(j,p,bounds=rel==58)
    return bytes(path.data),bytes(field.data),dict(variant=key,area1=path.changed,area6=field.changed)
