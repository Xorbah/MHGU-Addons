"""Blend the final Sylvan west trail into Area 6 without moving the floor.

The clearing uses grd01_BM. Its own translucent counterpart lets us carry
that exact turf over the trail end and both filled pockets in a single pass.
"""
import numpy as np

from sylvan_west import ACROSS, FORWARD, ORIGIN, _Room, _axes, _height


def _check(ok, reason):
    if not ok:
        raise ValueError('Meadow turf: '+reason)


def _smooth(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)


def coverage(p):
    """World-anchored blend, wider over the left pocket by the small shrubs."""
    s,d=_axes(p)
    wobble=82.*np.sin((s+.3*d)/147.)+46.*np.cos((s-.7*d)/76.)
    left=_smooth((340.-s)/220.)
    # Full coverage across the two perpendicular cuts. Neither the width of
    # the trail nor its final cross-section defines a visible texture edge.
    return (_smooth((d+625.+wobble)/(565.+wobble))*
            _smooth((375.+165.*left-d-wobble)/(315.-wobble))*
            _smooth((s+236.+.6*wobble)/(206.+.6*wobble))*
            _smooth((1260.-s-.5*wobble)/(177.-.5*wobble)))


def _ground(path,room,night):
    from canopy_sightlines import strip_faces
    first=72 if night else 63
    slots=[10,15,17,70,71,72] if night else [25,31,29,59,60,61]
    surfaces=[]
    for area,indices in ((path,[first,first+1]),(room,slots)):
        m=area.source
        for j in indices:
            tri=strip_faces(m,m['mesh_list'][j])+area.origin
            s,d=_axes(tri)
            near=(s.max(1)>-350)&(s.min(1)<1420)&(d.min(1)<650)&(d.max(1)>-920)
            surfaces.append(tri[near])
    return np.concatenate(surfaces)


def _drape(ground):
    from landings import project
    # Narrow spacing along the curved shoulders. The middle of the original
    # walking surface is planar and needs fewer subdivisions.
    s,d=np.meshgrid(np.r_[np.arange(-320,241,20),np.arange(280,961,40),
                           np.arange(980,1381,20)],np.arange(-840,601,30))
    row=s.shape[1]
    start=np.arange(s.size).reshape(s.shape)[:-1,:-1].ravel()
    faces=(start[:,None,None]+np.array([[0,1,row],[1,row+1,row]])).reshape(-1,3)
    p=ORIGIN+s.reshape(-1,1)*ACROSS+d.reshape(-1,1)*FORWARD
    p[:,1]=_height(d.ravel())
    # Follow the upper of the existing terrain and trail, fading before the
    # steeper rocks. Keep translucent turf off buried or unsupported faces.
    off=project(p[:,[0,2]],ground,p[:,1],90.)-p[:,1]
    alpha=coverage(p)*_smooth((22.-abs(off))/14.)
    keep=alpha[faces].max(1)>.5/255.
    used,ids=np.unique(faces[keep],return_inverse=True)
    _check(np.isfinite(off[used]).all(),'unsupported meadow border')
    p[:,1]+=np.clip(off,-9.,12.)+3.3
    return p[used],alpha[used],ids.reshape(-1,3)


def _native(room,night,p,alpha):
    from fern_paths import encode,field_noise,floor_uv
    # The native translucent grass has 10:10:10:2 normals and one UV set.
    # Use nearby controls from both sides of the original meadow material
    # split to interpolate its texture phase, lighting and packed normals.
    controls=[]
    for slot in ([23,26] if night else [44,46]):
        raw,v=room.rows(slot)
        s,d=_axes(v)
        take=(s>-260)&(s<1290)&(d>-817)&(d<560)&(abs(v[:,1]-_height(d))<35.)
        controls.append((v[take],raw[take]))
    v,raw=(np.concatenate(x) for x in zip(*controls))
    _check(raw.shape==(21,24),'expected the Sylvan grass controls')
    uv=raw[:,16:20].copy().view('<f2').astype(float)
    delta=uv-floor_uv(v,416.,-np.pi/6)
    _check(np.ptp(delta,axis=0).max()<.015,'unexpected native grass UV scale')
    w=1./(1.+np.sum((p[:,None,[0,2]]-v[None,:,[0,2]])**2,axis=2))
    w/=w.sum(1,keepdims=True)
    uv=floor_uv(p,416.,-np.pi/6)+w@delta
    bits=raw[:,12:16].copy().view('<u4')
    normal=w@(((bits >> np.array([0,10,20]))&1023)-512.)
    normal*=511./np.linalg.norm(normal,axis=1,keepdims=True)
    nx,ny,nz=np.rint(512.+normal).clip(0,1023).astype('<u4').T
    packed=nx|(ny<<10)|(nz<<20)|np.uint32(3<<30)
    # Ease out of the trail shadow, retaining the local variation in the
    # native daytime and nighttime lighting instead of a flat colour band.
    d=_axes(p)[1]
    shade=1.-(.24 if night else .16)*_smooth((330.-d)/780.)
    shade+=.034*field_noise(p,177.)+.021*field_noise(p,83.)
    buf=np.empty((len(p),24),'u1')
    buf[:,:12]=encode(p-room.origin,'<f4')
    buf[:,12:16]=encode(packed,'<u4')
    buf[:,16:20]=encode(uv,'<f2')
    buf[:,20:23]=np.rint((w@raw[:,20:23])*shade[:,None]).clip(0,127)
    buf[:,23]=np.rint(255.*alpha)
    return buf


def _leaves(path,first):
    # The original path has two coincident leaf projections and the filled
    # native pockets have one. Release them together where the new turf takes
    # over, including the alpha knots along the side of the left pocket.
    changed={}
    for rel in (47,48,49,53,58,59):
        raw,v=path.rows(first+rel)
        s,d=_axes(v)
        take=np.flatnonzero((s>-320)&(s<1380)&(d>-840)&(d<600))
        p=v[take]
        fade=coverage(p)*_smooth((27.-abs(p[:,1]-_height(d[take])))/16.)
        before=raw[take,-1]
        after=np.rint(before*(1.-fade))
        raw[take,-1]=after
        changed[str(first+rel)]=int((after!=before).sum())
    return changed


def patch(a01,a06,key):
    """Return both MOD blobs and an audit. Input must be final Sylvan."""
    from canopy_trails import append_layers
    _check(key in ('day','night','sync'),'unknown lighting')
    night=key!='day'
    first=72 if night else 63
    path,room=_Room(a01,1),_Room(a06,6)
    _check(path.source['meshes']==first+60 and room.source['meshes']==(73 if night else 62),
           'expected the final Sylvan rooms')
    palette={'grass':(50,19)}
    src=room.source
    q=src['mesh_list'][palette['grass'][night]]
    _check((q['stride'],q['alpha'],q['fmt'])==(24,3,0x207d603b)
           and src['material_names'][q['material']]=='XfBAW_1__m00_109',
           'missing native transparent grass material')
    p,alpha,faces=_drape(_ground(path,room,night))
    buf=_native(room,night,p,alpha)
    a06,_=append_layers(a06,night,[('grass',buf,faces)],palette)
    leaves=_leaves(path,first)
    return bytes(path.data),a06,dict(variant=key,material='grd01_BM',vertices=len(p),
                                     faces=len(faces),area1_opacity=leaves)
