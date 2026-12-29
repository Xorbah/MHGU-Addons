"""Close the native Area 6 cut facing the west approach, without changing its floor.

layers() returns additional Area 1 batches, additional Area 6 batches and a
serializable audit. Area 6 batches use the west, spur and meadow palette slots.
"""
import numpy as np

from canopy_sightlines import strip_faces
from fern_paths import buffers, encode, field_noise, floor_uv, texcoord, xyz


# World coordinates identify the directed native half-edges, never the output
# positions. Re-read the actual vertices, including their original UV splits.
WEST = ((6254.802,-10.696,-15218.911), (6602.448,71.981,-15287.508),
        (6614.725,76.738,-15315.351), (6937.817,25.811,-15401.923),
        (7154.324,11.840,-15276.923), (6904.323,-32.173,-14843.910),
        (7370.830,-2.627,-15151.923), (7120.830,-50.196,-14718.910),
        (7337.336,-48.539,-14593.910), (7553.843,-33.570,-14468.910),
        (7303.843,-24.439,-14035.897), (7463.662,50.386,-13812.712))
SLOTS = {'west': (31,15), 'spur': (25,10), 'meadow': (29,17)}
PARTS = ['west']*3+['spur']*3+['meadow']*4+['spur']
GRADE = np.array([0.,.18,.37,.59,.80,1.])


def _check(ok,reason):
    if not ok:
        raise ValueError('WestSix: '+reason)


def _source(native,origin,night):
    """Match both ends in one triangle. Several endpoints have two blend values."""
    palette={}
    for key,slots in SLOTS.items():
        q=native['mesh_list'][slots[night]]
        _check(q['stride']==28 and q['alpha']==0,'unexpected native material')
        raw=np.ndarray((q['numVertices'],28),'u1',buffer=native['vb'],
                       offset=q['streamOff']+28*q['vertexStart'])
        idx=np.frombuffer(native['ib'],'<u2',count=q['numIndices'],offset=2*q['indexStart'])
        faces=np.lib.stride_tricks.sliding_window_view(idx,3)
        a,b,c=faces.T
        keep=(faces.max(1)<65535)&(a!=b)&(a!=c)&(b!=c)
        palette[key]=(strip_faces(native,q)+origin,raw,faces[keep].astype(int)-q['vertexStart'])
    rail,attrs=[],[]
    for key,p,r in zip(PARTS,WEST,WEST[1:]):
        tri,raw,ids=palette[key]
        hit=(abs(tri-p)<.01).all(2)&(abs(np.roll(tri,-1,axis=1)-r)<.01).all(2)
        rows,cols=np.where(hit)
        _check(len(rows)==1,'missing or ambiguous directed shelf edge')
        j,k=rows[0],cols[0]
        edge=tri[j,[k,(k+1)%3]]
        if not rail:
            rail.append(edge[0])
        _check(np.array_equal(rail[-1],edge[0]),'broken native shelf')
        rail.append(edge[1])
        corners=raw[ids[j]]
        native_xyz=xyz(corners)+origin
        pair=np.asarray([corners[np.flatnonzero((native_xyz==x).all(1)).item()] for x in edge])
        attrs.append(np.c_[pair[:,12:15].view('i1'),texcoord(pair),pair[:,24:28]])
    return np.asarray(rail),attrs


def geometry(rail,support):
    """Widen only on the empty shoulders. Run vertically through the deck mouth."""
    offsets=np.zeros_like(rail)
    offsets[[1,2,3,4,11],:]=[[-13,0,195],[-12,0,194],[-46,0,185],[-105,0,112],[-135,0,40]]
    tops,shifts,sections=[],[],[]
    first=0
    for i,(a,b) in enumerate(zip(rail,rail[1:])):
        if i<4:
            u=np.linspace(0.,1.,max(2,int(np.ceil(np.linalg.norm(b-a)/48)))+1)
            run=u
        elif i==4:
            u=np.array([0.,1/6,1/3,1.])
            run=np.minimum(3*u,1.)
        elif i==10:
            u=np.array([0.,.23,.43,.63,.80,1.])
            run=np.maximum(0.,(u-.23)/.77)
        else:
            # Retain each whole native edge across the walkable deck.
            u=run=np.array([0.,1.])
        tops.extend(a+u[:-1,None]*(b-a))
        shifts.extend(offsets[i]+run[:-1,None]*(offsets[i+1]-offsets[i]))
        sections.append((first,u))
        first+=len(u)-1
    top=np.vstack([tops,rail[-1]])
    shift=np.vstack([shifts,offsets[-1]])
    toe=top+shift
    # Bound each end using the lower supporting ground of both incident
    # segments. This also covers the steps between the backing and the deck.
    sample=np.linspace(toe[:-1],toe[1:],25,axis=1)
    base=support(sample.reshape(-1,3)).reshape(len(toe)-1,25)
    _check(np.isfinite(base).all(),'unsupported bank toe')
    low=base.min(1)
    drop=top[:,1]-np.minimum(np.r_[low[0],low],np.r_[low,low[-1]])+13.
    _check((drop>10).all() and (drop<260).all(),'invalid bank depth')
    p=top[:,None]+shift[:,None]*GRADE[None,:,None]
    p[:,:,1]-=drop[:,None]*(GRADE**2*(2.-GRADE))
    burial=base-np.linspace(p[:-1,-1,1],p[1:,-1,1],25,axis=1)
    _check(burial.min()>12.99,'exposed bottom edge')
    return p,sections,float(burial.min())


def _skin(p,origin,uvlight,u):
    """Interpolate authored normals, texture coordinates and vertex blend."""
    a,b=uvlight
    data=a+u[:,None]*(b-a)
    shift=p-p[:,:1]
    run=np.linalg.norm(shift[:,:,[0,2]],axis=2)
    # Extend texture distance over the vertical cuts as well as the ramps.
    delta=b[3:5]-a[3:5]
    across=np.array([-delta[1],delta[0]])/np.linalg.norm(delta)
    bend=(np.hypot(run,shift[:,:,1])-run)/416.
    uv=data[:,None,3:5]+floor_uv(shift.reshape(-1,3),416.,-np.pi/6).reshape(*run.shape,2)
    uv+=bend[:,:,None]*across
    points=p.reshape(-1,3)
    raw=np.zeros((len(points),28),'u1')
    raw[:,:12]=encode(points-origin,'<f4')
    v=np.repeat(data,len(GRADE),axis=0)
    raw[:,12:15]=np.rint(v[:,:3]).astype('i1').view('u1')
    raw[:,15:20]=[255,73,73,73,127]
    raw[:,20:24]=encode(uv.reshape(-1,2),'<f2')
    fade=np.tile(GRADE,len(data))*(.065+.05*field_noise(points,128.))
    # Top-lit native normals on a vertical cut act like a bright shelf.
    # Blend towards the shadow tone of the adjacent lower trail. Calculate
    # this per column so shared vertices on adjoining materials still match.
    from fern_paths import smooth
    steep=smooth(1.-run[:,-1]/np.maximum(1.,-shift[:,-1,1]))
    roll=np.tile(GRADE,len(data))
    shade=np.repeat(steep,len(GRADE))*(.22+.17*roll+.065*field_noise(points,81.))
    raw[:,24:27]=np.rint(v[:,5:8]*(1.-fade[:,None])*(1.-shade[:,None])).clip(0,255)
    raw[:,27]=np.rint(v[:,8])
    step=len(GRADE)
    starts=np.arange(len(points)).reshape(-1,step)[:-1,:-1].ravel()
    faces=(starts[:,None,None]+np.array([[0,1,step],[step,1,step+1]])).reshape(-1,3)
    return raw,faces


def _apron(m,first,deck):
    """Short recessed continuation beyond the deck end at screen x265–268."""
    b,a,c=deck[197]
    _check(np.max(abs(a-[7184.55,-56.1,-15123.12]))<.02 and
           np.max(abs(b-[7624.67,-56.1,-14156.63]))<.02,'unrecognized west deck end')
    along=(b-a)/np.linalg.norm(b-a)
    out=np.cross([0.,1.,0.],along)
    _check((c-a)@out<0,'reverse deck orientation')
    p=np.array([a+x*along+z*out-[0,.8,0] for x,z in ((17,.04),(190,.04),(17,214),(190,214))])
    corner=buffers(m,first)[591:594]
    _check(np.array_equal(xyz(corner),deck[197]),'unexpected deck index layout')
    raw=np.repeat(corner[1:2],4,axis=0)
    raw[:,:12]=encode(p,'<f4')
    uv=np.linalg.solve(np.c_[deck[197][:,[0,2]],np.ones(3)],texcoord(corner))
    raw[:,20:24]=encode(np.c_[p[:,[0,2]],np.ones(4)]@uv,'<f2')
    return raw,np.array([[0,1,2],[1,3,2]])


def _clear(tri,deck):
    from verify_cairn_camp import overlap
    lo,hi=deck.min(1)[:,[0,2]],deck.max(1)[:,[0,2]]
    for face in tri:
        near=(lo<=face.max(0)[[0,2]])&(hi>=face.min(0)[[0,2]])
        for panel in deck[near.all(1)]:
            p=overlap(face,panel)
            if len(p)<3:
                continue
            x,z=(p[:,:2]-p[:1,:2]).T
            _check(abs(x@np.roll(z,1)-z@np.roll(x,1))<1.e-5,'bank overlaps the deck')


def layers(m,originals,night):
    from canopy_trails import combine,material
    from field import mod,origins
    from landings import project
    first=72 if night else 63
    origin=origins[6]
    rail,attrs=_source(mod.parse(originals[6]),origin,night)
    deck=strip_faces(m,m['mesh_list'][first])
    surfaces=[deck]+[strip_faces(m,m['mesh_list'][first+i]) for i in (1,2,18)]
    def support(p):
        y=np.full(len(p),-np.inf)
        for tri in surfaces:
            near=tri[((tri.min(1)<p.max(0)+[2,500,2])&(tri.max(1)>p.min(0)-[2,500,2])).all(1)]
            if len(near):
                y=np.maximum(y,project(p[:,[0,2]],near,p[:,1],500.))
        return y
    p,sections,burial=geometry(rail,support)
    batches={name:[] for name in SLOTS}
    leaves=[]
    for key,(start,u),shade in zip(PARTS,sections,attrs,strict=True):
        strip=p[start:start+len(u)]
        raw,ids=_skin(strip,origin,shade,u)
        batches[key].append((raw,ids))
        points=xyz(raw)+origin
        a,b,c=points[ids].transpose(1,0,2)
        n=np.cross(b-a,c-a)
        length=np.linalg.norm(n,axis=1)
        _check((length>.001).all() and (n[:,1]>=-.0001).all(),'folded return')
        _clear(points[ids],deck)
        take=n[:,1]>.42*length
        if take.any():
            # Restrict leaf cover to the draped shoulders outside the lane.
            opacity=np.tile(GRADE,len(u))*(178.+48.*field_noise(points,139.))
            used,local=np.unique(ids[take],return_inverse=True)
            cards,index=material(points[used],opacity[used],local.reshape(-1,3),6,night)
            _clear(xyz(cards)[index],deck)
            leaves.append((cards,index))
    banks=[(key,v,f) for key,chunks in batches.items() for v,f in combine(chunks)]
    patch,faces=_apron(m,first,deck)
    _clear(xyz(patch)[faces],deck)
    details=[('moss',patch,faces)]+[('fronds',v,f) for v,f in combine(leaves)]
    stats=dict(native_edges=len(sections),minimum_burial=round(burial,3),
               deck_overlap_pairs=0,apron_faces=len(faces),
               bank_faces=sum(len(f) for _,_,f in banks),leaf_faces=sum(len(f) for _,f in leaves))
    return details,banks,stats
