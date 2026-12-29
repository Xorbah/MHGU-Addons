"""Build the Area 2 west shoulder on the exact Cedar sync night scenery.

The CLI reads a pristine a01.arc and the collision producer's geometry.json.
Supply the directory with arcpack.py and mod.py via --tools. It writes only
an explicitly requested new output file. No launcher or game access.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import struct
import sys
import zlib

import numpy as np

import chase_floor as c
from chase_scene import SCENE_SHA, decode, residual

MODEL_SHA='84ce9164a8c4c9d52a960ddced483acca72df4abd6b1ad4a5815b7632d38c25f'
NATIVE_SHA='5bfcab46b007d92e7eeafe11c6a4bb7b1b05ba194c90b3acc4638e5d493cf3b2'
SHAPE_SHA='9457d552372890ca8a5a0abad06beac35eeec1509664a91df268fbbaa8a8efbd'
MOD=1486968918
DECK=72
CUT=range(53,58)
# Scene-space anchors in m01a02n. These use the local origin (15000,-80,4350).
TOE=(11003.92333984375,36.07646179199219,2848.0892333984375)
RIM=(11508.416015625,196.656494140625,3232.4285888671875)
NOSE=(11407.35107421875,205.00564575195312,3356.283203125)
UPPER=(11225.786865234375,275.37933349609375,3429.8443603515625)


def require(ok,reason):
    if not ok:
        raise ValueError('Area 2 scenery: '+reason)


def digest(b):
    return sha256(b).hexdigest()


def geometry_pin(g):
    return digest(json.dumps(g,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii'))


def surfaces(g):
    """Build the A–B–toe skin, two wings and the final sliver up to the cliff wall."""
    require(geometry_pin(g)==SHAPE_SHA,'unexpected collision shoulder')
    t={int(k):v for k,v in g['ground'].items()}
    ramp=g['shoulder']
    a,corner,b=ramp[0]
    stop=ramp[2][2]
    k=t[3404][2]
    side=lambda p:c.area(corner,k,p)
    m=c.blend(NOSE,UPPER,side(NOSE)/(side(NOSE)-side(UPPER)))
    j=(m[0],c.at(t[3404],m[0],m[2]),m[2])
    extra=[(a,b,TOE),(b,corner,NOSE),(b,NOSE,RIM),(corner,j,NOSE)]
    # End against the collision wall, with a buried return to the old substrate.
    # The short N-J-M end closes the 11.91-unit height difference at the cliff.
    walls=[(NOSE,j,m)]
    for u,v in ((stop,corner),(corner,j)):
        x,y=(u[0],-72.,u[2]),(v[0],-72.,v[2])
        walls.extend(((u,v,x),(x,v,y)))
    surface=np.asarray(ramp+extra,'<f4').astype(float)
    require(len(ramp)==6 and all(c.area(*f)>1 and math.hypot(*c.plane(f)[:2])<.45
                                for f in surface),'non-walkable infill')
    return surface,np.asarray(walls,'<f4').astype(float),t


def encode(values,dtype):
    return np.ascontiguousarray(values,dtype).view('u1').reshape(len(values),-1)


def floor_uv(p,pitch,radians):
    # Same world-space phase and texel density as the existing moss and fronds.
    a,b=np.cos(radians),np.sin(radians)
    return p[:,[0,2]]@np.array([[a,b],[-b,a]])/pitch


def noise(p,pitch):
    x,y,z=(p/pitch).T
    return .44*np.sin(x+.73*z+.33*y)+.33*np.cos(z-.82*x-.44*y)+.23*np.sin(1.7*x-1.44*z+.2*y)


def rows(p,n,uv,light,opacity,wide=False):
    raw=np.empty((len(p),32 if wide else 28),'u1')
    raw[:,:12]=encode(p,'<f4')
    raw[:,12:15]=np.rint(n*127).clip(-127,127).astype('i1').view('u1')
    raw[:,15:20]=[255,73,73,73,127]
    raw[:,20:24]=encode(uv,'<f2')
    if wide:
        raw[:,24:28]=raw[:,20:24]
    raw[:,-4:-1]=np.rint(light[:,None]*[.92,.99,1.04]).clip(0,190)
    raw[:,-1]=opacity
    return raw


def original_panels(model,g):
    """Clip just the five superseded moss triangles. Keep original interpolants."""
    mesh=model['mesh_list'][DECK]
    src,xyz,ix=decode(model,mesh)
    faces=xyz[ix[list(CUT)]]
    pinned=np.asarray([g['ground'][str(i)] for i in c.DECK])
    require(np.array_equal(faces,pinned),'unexpected deck coordinates')
    raw=src[ix[list(CUT)]]
    kept=[]
    arranged=np.asarray(g['retained'])
    for part in arranged:
        for tri,corners in zip(faces,raw):
            w=np.c_[part[:,[0,2]],np.ones(3)]@np.linalg.inv(np.c_[tri[:,[0,2]],np.ones(3)])
            if w.min()<-.00002 or np.max(abs(w@tri-part))>.0003:
                continue
            out=corners.copy()
            out[:,:12]=encode(part,'<f4')
            out[:,12:15]=np.rint(w@corners[:,12:15].copy().view('i1')).astype('i1').view('u1')
            out[:,20:24]=encode(w@corners[:,20:24].copy().view('<f2'),'<f2')
            out[:,24:28]=np.rint(w@corners[:,24:28]).clip(0,255)
            kept.append(out)
            break
    require(len(kept)==len(arranged)==24,'unmatched retained deck')
    return np.concatenate(kept)


def detail(surface):
    """Subdivide in the original planes. Fade at existing projection and native edges."""
    # Only dress the high grassy footprint. The E–F taper is already dressed.
    top=surface[[0,1,2,6,7,8,9]]
    for _ in range(3):
        a,b,d=top.transpose(1,0,2)
        ab,bd,da=(a+b)*.5,(b+d)*.5,(d+a)*.5
        top=np.concatenate([np.stack(t,1) for t in ((a,ab,da),(ab,b,bd),(da,bd,d),(ab,bd,da))])
    p=top.reshape(-1,3)
    def smooth(u):
        u=np.clip(u,0.,1.)
        return u*u*(3.-2.*u)
    # Edge distances are geometric, not based on UV seams or camera position.
    a,corner,b=surface[0]
    _,e,stop=surface[2]
    _,j,nose=surface[-1]
    _,_,toe=surface[6]
    _,_,rim=surface[8]
    edge=np.full(len(p),np.inf)
    for v,w in ((e,a),(a,toe),(toe,b),(b,rim),(rim,nose),(nose,j),(j,corner),(corner,stop),(stop,e)):
        along=(w-v)[[0,2]]
        v0=p[:,[0,2]]-v[[0,2]]
        delta=v0-np.clip((v0@along)/(along@along),0.,1.)[:,None]*along
        edge=np.minimum(edge,np.linalg.norm(delta,axis=1))
    wind=noise(p,187)
    mask=smooth((edge-12.)/56.)*smooth((p[:,2]-2848.)/45.)
    alpha=np.rint(mask*(199+37*wind)).clip(0,240).astype('u1')
    valid=alpha.reshape(-1,3).max(1)>0
    points,remap,ids=np.unique(top[valid].reshape(-1,3),axis=0,return_index=True,return_inverse=True)
    opacity=alpha.reshape(-1,3)[valid].ravel()[remap]
    faces=ids.reshape(-1,3)
    light=59+9*noise(points,715)+6*noise(points,187)
    normal=np.broadcast_to([0.,1.,0.],points.shape)
    raw=rows(points+[0.,2.2,0.],normal,floor_uv(points,472.,-.41),light,opacity)
    return raw,faces


def layers(model,g):
    top,walls,_=surfaces(g)
    base=original_panels(model,g)
    p=top.reshape(-1,3)
    normal=np.cross(top[:,1]-top[:,0],top[:,2]-top[:,0])
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    _,inverse=np.unique(p,axis=0,return_inverse=True)
    inverse=inverse.ravel()
    avg=np.zeros((inverse.max()+1,3))
    np.add.at(avg,inverse,np.repeat(normal,3,axis=0))
    avg/=np.linalg.norm(avg,axis=1)[:,None]
    light=.61*(91+12*noise(p,715)+7*noise(p,187))
    floor=rows(p,avg[inverse],floor_uv(p,489.,.31),light,255)
    # Float32 edge splits can open a submillimetric sliver between adjacent strips.
    # Keep an opaque, buried copy of the original five faces as a light seal.
    src,_,ix=decode(model,model['mesh_list'][DECK])
    seal=src[ix[list(CUT)].ravel()].copy()
    seal[:,4:8]=encode(seal[:,4:8].copy().view('<f4')-12.,'<f4')
    ground=np.concatenate((base,floor,seal))
    p=walls.reshape(-1,3)
    normal=np.cross(walls[:,1]-walls[:,0],walls[:,2]-walls[:,0])
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    uv=floor_uv(p,816.,.36)+p[:,1:2]*[.00044,-.00117]
    skirt=rows(p,np.repeat(normal,3,axis=0),uv,49+6*noise(p,187),255,True)
    side=np.arange(len(p)).reshape(-1,3)
    # Back-facing camera angles also see an opaque return, down to buried vertices.
    return [(72,ground,np.arange(len(ground)).reshape(-1,3)),
            (89,skirt,np.concatenate((side,side[:,::-1]))),
            (120,*detail(top))]


def pack(blob,m,batches):
    """Use the GU model's existing layouts, palette and envelopes. Preserve original streams."""
    require(m['version']==0xd4 and m['groups']==1 and m['meshes']==m['envCount']==132,
            'expected pinned merged GU model')
    off=m['offsets']
    header=bytearray(blob[:off['meshes']])
    meshes=bytearray(blob[off['meshes']:m['envelopes_off']])
    env=bytearray(blob[m['envelopes_off']:off['vb']])
    vb,ib=bytearray(m['vb']),bytearray(m['ib'])
    # Each packed deck triangle is independent. Make the five old strips degenerate
    # only where their 24 retained fragments and the new top take over.
    q=m['mesh_list'][DECK]
    for i in CUT:
        pos=q['indexStart']*2+i*8
        require(struct.unpack_from('<4H',ib,pos)==(3*i,3*i+1,3*i+2,65535),'deck strip changed')
        struct.pack_into('<H',ib,pos+2,3*i)
    vertices=m['vertices']
    for slot,raw,indices in batches:
        q=m['mesh_list'][slot]
        n=len(raw)
        require(q['stride']==raw.shape[1] and 0<n<65535 and indices.min()>=0 and indices.max()<n,
                'invalid added batch')
        words=np.full((len(indices),4),65535,'<u2')
        words[:,:3]=indices
        part=bytearray(q['raw'])
        struct.pack_into('<H',part,2,n)
        struct.pack_into('<II',part,12,0,len(vb))
        struct.pack_into('<III',part,24,len(ib)//2,words.size-1,0)
        struct.pack_into('<HHH',part,38,len(meshes)//48+1,0,n-1)
        meshes+=part
        p=raw[:,:12].copy().view('<f4').astype(float)
        lo,hi=p.min(0),p.max(0)
        mid=((lo+hi)*.5).astype('<f4').astype(float)
        radius=np.linalg.norm(np.maximum(hi-mid,mid-lo))+.02
        env+=struct.pack('<I12x4f8f16f4f',255,*mid,radius,*lo,0,*hi,0,*np.eye(4).ravel(),*((hi-lo)*.5),0)
        vb+=raw.tobytes()
        ib+=words.tobytes()
        vertices+=n
    n=len(meshes)//48
    va=len(header)+len(meshes)+len(env)
    ia=va+len(vb)
    struct.pack_into('<H',header,8,n)
    struct.pack_into('<II',header,12,vertices,len(ib)//2)
    struct.pack_into('<I',header,24,len(vb))
    struct.pack_into('<III',header,52,va,ia,ia+len(ib))
    struct.pack_into('<I',header,128,n)
    return bytes(header+meshes+env+vb+ib+blob[m['dataEnd']:])


def patch(blob,geometry):
    """Return the modified A01n MOD and an audit of the actual packed vertex streams."""
    import mod
    require(__debug__ and digest(blob)==MODEL_SHA,'expected pristine Cedar A01n')
    m=mod.parse(blob)
    batches=layers(m,geometry)
    result=pack(blob,m,batches)
    after=mod.parse(result)
    report=validate(m,after,geometry,batches)
    return result,dict(report,model=digest(result),geometry=SHAPE_SHA)


def validate(before,after,g,batches):
    """Check the readback, including the original deck and each new strip."""
    count=before['meshes']
    require(after['meshes']==after['envCount']==count+len(batches) and
            after['mesh_list'][:count]==before['mesh_list'] and
            after['vb'].startswith(before['vb']) and
            after['material_names']==before['material_names'] and
            after['aabb']==before['aabb'],'old model streams changed')
    start=before['mesh_list'][DECK]['indexStart']
    prior=np.frombuffer(before['ib'],'<u2')
    now=np.frombuffer(after['ib'],'<u2')[:len(prior)]
    expect=start+np.array(list(CUT))*4+1
    require(np.array_equal(np.flatnonzero(prior!=now),expect) and
            np.array_equal(now[expect],prior[expect-1]),'unrelated index change')
    _,xyz,ix=decode(after,after['mesh_list'][DECK])
    require(len(ix)==2519,'bad deck index count')
    require(np.isfinite(xyz).all(),'bad deck')
    packed=[]
    for i,(slot,raw,indices) in enumerate(batches,count):
        desc=after['mesh_list'][i]
        v,p,idx=decode(after,desc)
        require(np.array_equal(v,raw) and np.array_equal(idx,indices),'strip readback')
        require(np.isfinite(p).all() and np.isfinite(v[:,20:24].copy().view('<f2')).all(),
                'nonfinite mesh')
        geometry=p[idx]
        normals=np.cross(geometry[:,1]-geometry[:,0],geometry[:,2]-geometry[:,0])
        require((np.linalg.norm(normals,axis=1)>.001).all(),'invalid triangle')
        if slot!=89:
            require((normals[:,1]>0.).all(),'bad surface winding')
        packed.append(geometry)
    ground,wall,leaves=packed
    top,sides,t=surfaces(g)
    require(np.array_equal(ground[:24],g['retained']) and
            np.array_equal(ground[24:30],g['shoulder']) and
            np.array_equal(ground[24:34],top),'shoulder diverged from collision')
    require(np.array_equal(ground[34:]+[0,12,0],[t[i] for i in c.DECK]),'backing changed')
    require(np.array_equal(wall[:5],sides) and np.array_equal(wall[5:],sides[:,::-1]),'open return')
    # Validate every visible projection against the actual decoded support plane.
    leaf_error=[]
    for tri in leaves:
        test=tri-[0.,2.2,0.]
        error=min(max(abs(c.at(s,x,z)-y) for x,y,z in test)
                  for s in top if all(c.area(s[j-1],s[j],test.mean(0))>=-.25 for j in range(3)))
        leaf_error.append(error)
    require(max(leaf_error)<.001,'floating detail')
    return dict(cut_indices=list(CUT),retained=24,shoulder=6,wedge=1,wings=2,wall_lip=1,
                side_triangles=len(wall),backing=5,projected_faces=len(leaves),
                max_projection_error=round(float(max(leaf_error)),6),
                original_meshes=count,added_meshes=len(batches),vertices_added=after['vertices']-before['vertices'])


def native_faces(blob):
    """Read the real A02n cliff and toe splits, including native float translation."""
    import mod
    require(digest(blob)==NATIVE_SHA,'expected pristine Cedar A02n')
    native=mod.parse(blob)
    def get(slot):
        _,p,ix=decode(native,native['mesh_list'][slot])
        return p[ix]+[15000.,-80.,4350.]
    rock,apron,bank=map(get,(30,53,55))
    require(np.array_equal(bank[240,:2],[RIM,NOSE]) and np.array_equal(bank[246,0],TOE)
            and np.array_equal(rock[147,:2],[NOSE,UPPER]),'native boundary moved')
    result=[]
    for batch in (rock,apron,bank):
        ix=(batch.max(1)>[10200,-470,2320]).all(1)&(batch.min(1)<[11600,550,3800]).all(1)
        result.extend(f for f in batch[ix].tolist() if c.area(*f)>.001)
    return result


def proof(model,bank,g):
    """Measure against the repacked body, with no alpha cards counted as support."""
    import mod
    m=mod.parse(model)
    _,p,idx=decode(m,m['mesh_list'][132])
    tri=p[idx].tolist()
    skin=tri[:34]+bank
    top=tri[24:34]
    _,_,t=surfaces(g)
    def lost(ids,faces):
        return sum(c.area_loss(t[i],faces) for i in ids)
    deck_loss=lost(c.DECK,skin)
    light_loss=lost(c.DECK,skin+tri[34:])
    upper_loss=lost([2984,3016,3404,3418],skin)
    require(deck_loss<.1 and light_loss<.001 and upper_loss<.01,'uncovered surface')
    gap=residual([t[3016],t[2984]],top[6:7])[0]
    wings=residual([t[3404],t[3418]],top[7:])[0]
    require(gap<5.6 and wings<.9,'bad native joint')
    def probe(pos):
        x,_,z=pos
        floor=max(c.heights(g['shoulder']+[t[3016],t[3404],t[3418]],x,z))
        visible=max(c.heights(skin,x,z))
        return dict(x=x,z=z,collision=floor,opaque=visible,delta=round(visible-floor,5))
    line=[probe(c.blend(*c.OBSERVED,i/160)) for i in range(161)]
    side=probe((11050,0,3190))
    err=max(abs(r['delta']) for r in [*line,side])
    require(err<.34,'chase height mismatch')
    return dict(chase_samples=len(line),poses=[line[0],line[-1]],side=side,
                peak_chase_error=err,peak_wedge_error=gap,peak_wing_error=wings,
                top_slivers=round(deck_loss,6),uncovered_with_backing=round(light_loss,6),
                unsupported_east=round(upper_loss,6))


def container(raw,slot,model):
    """Copy all unrelated compressed streams byte for byte, preserving table order."""
    count=struct.unpack_from('<H',raw,6)[0]
    end=struct.unpack_from('<I',raw,88)[0]
    data=bytearray(raw[:end])
    for i in range(count):
        pos=12+i*80+68
        size,flags,at=struct.unpack_from('<3I',raw,pos)
        require(at==end and flags>>29==2,'noncontiguous GU archive')
        end+=size
        if i==slot:
            buf=zlib.compress(model,1)
            flags=(flags&0xe0000000)|len(model)
        else:
            buf=memoryview(raw)[at:end]
        struct.pack_into('<3I',data,pos,len(buf),flags,len(data))
        data.extend(buf)
    require(end==len(raw),'unexpected ARC tail')
    return bytes(data)


def _candidate(source,collision):
    import arcpack
    require(__debug__,'run without -O')
    raw=Path(source).read_bytes()
    require(digest(raw)==SCENE_SHA,'expected original Cedar sync night a01.arc')
    if isinstance(collision,dict):
        g=collision
    else:
        from trek_collision import geometry
        g=geometry(Path(collision))
    version,records=arcpack.read(raw)
    require(version==17 and len(records)==605,'unexpected GU entry table')
    def locate(tail):
        ids=[i for i,(name,k,_) in enumerate(records) if k==MOD and name.endswith(tail)]
        require(len(ids)==1,'ambiguous room '+tail)
        return ids[0]
    slot=locate('m01a01n')
    native=native_faces(records[locate('m01a02n')][2])
    name,kind,body=records[slot]
    result,report=patch(body,g)
    records[slot]=name,kind,result
    rebuilt=container(raw,slot,result)
    require(arcpack.read(rebuilt)==(version,records),'archive round trip')
    report['coverage']=proof(result,native,g)
    return rebuilt,dict(source=SCENE_SHA,archive=digest(rebuilt),records=len(records),changed=[name],
                        bytes_delta=len(rebuilt)-len(raw),**report)


def verify(source,collision,output):
    data,report=_candidate(source,collision)
    require(Path(output).read_bytes()==data,'unexpected staged scenery')
    return report


def build(source,collision,output):
    output=Path(output)
    require(output.resolve()!=Path(source).resolve(),'use a separate staged output')
    data,report=_candidate(source,collision)
    output.parent.mkdir(exist_ok=True,parents=True)
    if not output.exists():
        with output.open('xb') as stream:
            stream.write(data)
    require(output.read_bytes()==data,'refusing to overwrite different scenery')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tools',type=Path)
    parser.add_argument('--scenery',type=Path,required=True)
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--collision',type=Path,help='original Cedar sync m01.arc')
    src.add_argument('--geometry',type=Path,help='JSON from trek_collision.geometry')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    if args.tools:sys.path.insert(0,str(args.tools.resolve()))
    data=json.loads(args.geometry.read_text(encoding='utf-8-sig')) if args.geometry else args.collision
    result=(verify if args.verify_only else build)(args.scenery,data,args.output)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
