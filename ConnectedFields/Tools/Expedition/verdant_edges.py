"""Rebuild Area 6 cut banks. Keep the step exactly on the original floor break."""
import numpy as np

from canopy_sightlines import strip_faces
from canopy_skirt import _SPUR, _EAST, _edges, _carrier, _sprays, _check
from fern_paths import floor_uv, encode, field_noise, xyz

# Extend the survey on both sides of the old short returns. Every edge below
# must still belong to a unique opaque triangle in the supplied native MOD.
SPUR = ((14348.076,-58.083,-8236.855), (14564.582,-57.395,-8111.855),
        *_SPUR, (15680.608,114.758,-8044.867), (15555.608,96.718,-7828.36),
        (15647.115,143.515,-7486.852))
EAST = ((19879.169,62.536,-10816.983),(20129.169,32.758,-11249.996),*_EAST)


def geometry(rail,spur,deck,side,project=None):
    """Drape the bank over the unused shoulder, with no raised walking surface.

    Offset controls are (fraction along the actual shelf, x run, z run).
    The centre of each mouth is a real step. Its front must stay vertical
    until the end of the overlap with the playable floor.
    """
    if project is None:
        from landings import project
    pieces=[]
    def section(i,j,knots):
        f,x,z=np.asarray(knots,float).T
        a,b=rail[[i,j]]
        points=a+f[:,None]*(b-a)
        delta=np.stack([x,x*0,z],axis=1)
        if pieces:
            _check(np.linalg.norm(points[0]-pieces[-1][0][-1])<.01 and
                   np.array_equal(delta[0],pieces[-1][1][-1]),'Open bank corner')
            points,delta=points[1:],delta[1:]
        pieces.append((points,delta))
    straight=[(t,0,0) for t in np.linspace(0,1,10)]
    section(0,1,straight)
    section(1,2,straight)
    if spur:
        section(2,3,[(0,0,0),(.1,0,0),(.2,0,0),(.3,0,0),(.417,0,0),
                     (.465,-10,39),(.54,-37,122),(.66,-70,165),
                     (.78,-102,212),(.89,-125,216),(1,-151,211)])
        # Native return doubles back. Close the triangular pocket first,
        # then follow its outer chord, avoiding overlapped ribbons.
        section(3,6,[(0,-151,211),(.18,-186,182),(.41,-199,155),
                     (.59,-209,121),(.83,-239,103),(1,-246,90)])
        section(6,7,[(0,-246,90),(.23,-251,72),(.4,-246,68),(.62,-262,57),
                     (.77,-280,48),(1,-261,42)])
    else:
        section(2,3,[(0,0,0),(.09,0,0),(.17,0,0),(.23,14,43),(.31,24,83),
                     (.42,38,139),(.54,43,182),(.68,32,222),(.79,-1,237),
                     (.9,-46,241),(1,-81,239)])
        section(3,4,[(0,-81,239),(.055,-127,224),(.11,-144,201),(.17,-158,173),
                     (.23,-168,148),(.3,-149,120),(.37,-120,85),(.43,-67,45),(.51,0,0)])
    top,offset=map(np.vstack,zip(*pieces))
    toe=top+offset
    def below(tri,samples=toe):
        near=tri[((tri.max(1)>=toe.min(0)-[2,350,2])&(tri.min(1)<=toe.max(0)+[2,350,2])).all(1)]
        return project(samples[:,[0,2]],near,samples[:,1],350.)
    base=np.maximum(below(deck),below(side))
    _check(np.isfinite(base).all(),'Missing shoulder support')
    drop=np.maximum(12.,top[:,1]-base+16.)
    t=np.array([0.,.19,.42,.66,.85,1.])
    roll=t*t*(2.-t)
    p=top[:,None]+offset[:,None]*t[None,:,None]
    p[:,:,1]-=drop[:,None]*roll
    # Check the interior of every toe segment as well as its two endpoints.
    # A bank may straddle a shoulder triangle with a different gradient.
    t0=p[:,-1]
    seam=np.linspace(t0[:-1],t0[1:],21).reshape(-1,3)
    burial=np.maximum(below(deck,seam),below(side,seam))-seam[:,1]
    _check(np.isfinite(burial).all() and burial.min()>10.,'Floating bank toe')
    along=np.arange(len(p)-1)[:,None]*len(t)+np.arange(len(t)-1)
    faces=(along.ravel()[:,None,None]+np.array([[0,1,len(t)],[len(t),1,len(t)+1]])).reshape(-1,3)
    p=p.reshape(-1,3)
    distance=(drop[:,None]*roll).ravel()
    grade=np.tile(t,len(top))
    if spur:
        # Use the very same samples on the long shared edge, including
        # intermediates, so the pocket and the bank cannot crack apart.
        n=len(p)
        b,e=[np.argmin(np.linalg.norm(top-rail[i],axis=1)) for i in (3,6)]
        p=np.vstack([p,rail[4:6]])
        faces=np.vstack([faces,[b*len(t),n+1,n],
                         [[i*len(t),(i+1)*len(t),n+1] for i in range(b,e)]])
        distance=np.r_[distance,0.,0.]
        grade=np.r_[grade,0.,0.]
    a,b,c=p[faces].transpose(1,0,2)
    normal=np.cross(b-a,c-a)
    _check((normal[:,1]>=-.0001).all() and (np.linalg.norm(normal,axis=1)>.001).all(),
           'Folded or degenerate bank triangle')
    return p,faces,grade,distance,top



MATERIALS={'meadow':(29,17),'spur':(25,10),'east':(18,13),'west':(31,15)}


def native_bank(native,origin,night,rail,spur,p,faces,grade,distance,top):
    """Carry the original UVs, vertex lighting, normals and material blend
    across the cut. The authored blend at each native edge is the top row.
    """
    from fern_paths import texcoord
    palette={}
    for name,slots in MATERIALS.items():
        q=native['mesh_list'][slots[night]]
        _check((q['stride'],q['alpha'])==(28,0),'Unexpected clearing material')
        raw=np.ndarray((q['numVertices'],28),'u1',buffer=native['vb'],
                       offset=q['streamOff']+28*q['vertexStart'])
        palette[name]=(xyz(raw)+origin,raw)
    def anchor(name,v):
        a,r=palette[name]
        idx=np.flatnonzero(np.max(abs(a-v),axis=1)<.01)
        _check(len(idx)==1,'Missing or ambiguous shelf colour')
        row=r[idx[0]]
        return np.r_[row[12:15].view('i1'),texcoord(row[None])[0],row[24:28]]
    branch='spur' if spur else 'east'
    corner=np.array([anchor('meadow' if i<2 else branch,v) for i,v in enumerate(rail[:5])])
    # Fill the re-entrant fold with the last meadow surface, anchored at B.
    if spur:
        rest=np.repeat(corner[4:5],3,axis=0)
        rest[:,3:5]+=floor_uv(rail[5:]-rail[4],416.,-np.pi/6)
        corner=np.vstack([corner,rest])
    spans=[(0,1),(1,2),(2,3)]+([(3,6),(6,7)] if spur else [(3,4)])
    light=np.empty((len(top),9))
    valid=np.zeros(len(top),bool)
    for i,j in spans:
        line=rail[j]-rail[i]
        t=((top-rail[i])@line)/(line@line)
        ok=(np.linalg.norm(top-rail[i]-t[:,None]*line,axis=1)<.01)&(t>-.001)&(t<1.001)
        light[ok]=corner[i]+t[ok,None]*(corner[j]-corner[i])
        valid|=ok
    _check(valid.all(),'Unbound edge samples')
    data=np.repeat(light,6,axis=0)
    offsets=p[:len(data)]-np.repeat(top,6,axis=0)
    if spur:
        data=np.vstack([data,corner[4:6]])
        offsets=np.vstack([offsets,np.zeros((2,3))])
    # Preserve texel density even on the short vertical sections that touch
    # the lane. Gradually return to world projection on the shallow slopes.
    run=np.linalg.norm(offsets[:,[0,2]],axis=1)
    down=np.hypot(run,distance)-run
    uv=data[:,3:5]+floor_uv(offsets,416.,-np.pi/6)+down[:,None]*([.0004,.00236] if spur else [.0018,.0016])
    raw=np.zeros((len(p),28),'u1')
    raw[:,:12]=encode(p-origin,'<f4')
    raw[:,12:15]=np.rint(data[:,:3]).astype('i1').view('u1')
    raw[:,15:20]=[255,73,73,73,127]
    raw[:,20:24]=encode(uv,'<f2')
    fade=grade*(.038+.045*field_noise(p,112.))
    raw[:,24:27]=np.rint(data[:,5:8]*(1.-fade[:,None]))
    raw[:,27]=np.rint(data[:,8])
    cut=np.argmin(np.linalg.norm(top-rail[2],axis=1))*6
    for name,take in [('meadow',faces.min(1)<cut),(branch,faces.min(1)>=cut)]:
        ids,local=np.unique(faces[take],return_inverse=True)
        yield name,raw[ids],local.reshape(-1,3)


def layers(m,originals,night):
    from field import mod,origins,point,surface
    from canopy_trails import combine,append_layers
    first=72 if night else 63
    native=mod.parse(originals[6])
    ground=np.concatenate([strip_faces(native,q) for q in native['mesh_list']
                           if q['alpha']==0 and q['numIndices']>=3])+origins[6]
    substrate=strip_faces(m,m['mesh_list'][first+18])
    deck=strip_faces(m,m['mesh_list'][first])
    side=np.concatenate([strip_faces(m,q) for q in m['mesh_list'][first+1:first+16]])
    floor=point(surface(6,'g00')[0],6)
    banks,plants,leaves,report=[],[],[],{}
    for name,points in [('SpurRise',SPUR),('EastLip',EAST)]:
        rail=_edges(ground,points)
        _carrier(rail[2:5],substrate)
        spur=name=='SpurRise'
        p,faces,grade,distance,top=geometry(rail,spur,deck,side)
        banks.extend(native_bank(native,origins[6],night,rail,spur,p,faces,grade,distance,top))
        leaves.append(roll_cover(p,faces,top,grade,distance,night))
        cards,ids,ferns=_sprays(rail[2:5],ground,floor,deck,name,night)
        plants.append((cards,ids))
        report[name]=dict(vertices=len(p),triangles=len(faces),ferns=ferns)
    import verdant_west
    west,shelf,report['WestSix']=verdant_west.layers(m,originals,night)
    banks.extend(shelf)
    room,report['materials']=append_layers(originals[6],night,banks,MATERIALS)
    details=[(name,vb,ib) for name,data in [('fronds',leaves),('bush',plants)]
             for vb,ib in combine(data)]
    return details+west,room,report


def roll_cover(p,faces,top,grade,distance,night):
    """Continue the room's leaf layer down the turn onto the path."""
    from canopy_trails import material
    from fern_paths import smooth
    n=6*len(top)
    v=p.copy()
    tangent=np.gradient(top,axis=0)
    out=np.cross(tangent,[0.,1.,0.])
    out/=np.linalg.norm(out,axis=1)[:,None]
    # Separate the projected alpha layer in the normal direction at the
    # vertical lip. A Y-only lift would leave those faces exactly coplanar.
    offset=out[:,None,:]*(.5+2.85*grade[:n,None].reshape(-1,6,1))
    v[:n]+=offset.reshape(-1,3)
    alpha=smooth(grade*2.35)*(175.+52.*field_noise(p,95.)+29.*field_noise(p,163.))
    raw,ids=material(v,alpha,faces,6,night)
    uv=floor_uv(p,472.,-.41)
    run=np.linalg.norm((p[:n]-np.repeat(top,6,axis=0))[:,[0,2]],axis=1)
    vertical=np.hypot(run,distance[:n])-run
    uv[:n]+=vertical[:,None]*[.00145,.00133]
    raw[:,20:24]=encode(uv,'<f2')
    v=xyz(raw)
    a,b,c=v[ids].transpose(1,0,2)
    keep=(np.cross(b-a,c-a)[:,1]>.01)&(raw[ids,27].max(1)>0)
    _check(keep.sum()>len(ids)*.95,'Fold in projected vegetation')
    used,index=np.unique(ids[keep],return_inverse=True)
    return raw[used],index.reshape(-1,3)
