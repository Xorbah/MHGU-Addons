"""Dress the existing Frontier connections without rebuilding their geometry.

Every placement comes from a triangle on the shipped route. Material slots
are specific to the pinned 1.4.0 day/night inputs and are not global IDs.
"""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import shutil
import struct
import tempfile

import numpy as np

from field_paths import LAB_ROOT as ROOT

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]/'Review/Expedition/Fern'
VARIANTS = {
    'day': ('frontier', 'd9ff530e08e0b204e23f45bed98035dfefb92dd432d35c956e06228a39530556'),
    'night': ('frontier-night', 'd4a5eb4eae86a02ea1ffb30161c75108642fcef13b2cff1d91c739ffa11105c4'),
    'sync': ('cairn-night', 'ee5aa0e722abc2b1ef3fc1fd8ebef567a10c0d37c26d651fa2d852331ec775e1'),
}
# Use local native shaders and their corresponding texture/lighting variants.
PALETTE = dict(moss=(21,71), fronds=(11,61), earth=(13,63),
               bank=(59,48), ledge=(32,15), outcrop=(62,51), bush=(44,27), lichen=(3,55))
MODROOT = Path('mods/Connected Frontier/romfs/nativeNX/arc/stage')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def clamp(t):
    return np.clip(t, 0., 1.)


def smooth(t):
    a = clamp(t)
    return a*a*(3.-2.*a)


def field_noise(p, length):
    x,y,z = (p/length).T
    return (.44*np.sin(x+.73*z+.33*y) + .33*np.cos(z-.82*x-.44*y)
            + .23*np.sin(1.7*x-1.44*z+.2*y))


def tint(luminance, night):
    rgb = np.array([.92, .99, 1.04] if night else [1., .997, .95])
    return np.clip(np.rint(luminance[:,None]*rgb), 0, 190).astype('u1')


def floor_uv(p, pitch, angle):
    # World projection keeps seams aligned and density stable around corners.
    c,s = np.cos(angle), np.sin(angle)
    return (p[:,[0,2]] @ np.array([[c,s],[-s,c]]))/pitch


def encode(a, dtype):
    return np.ascontiguousarray(a, dtype).view('u1').reshape(len(a),-1)


def buffers(m, i):
    part = m['mesh_list'][i]
    assert not part['vertexStart']
    return np.ndarray((part['numVertices'],part['stride']), 'u1',
                      buffer=m['vb'],offset=part['streamOff'])


def xyz(buf):
    return buf[:,:12].copy().view('<f4').astype(float)


def texcoord(buf):
    return buf[:,20:24].copy().view('<f2').astype(float)


def terrain(buf, stride, uv, rgb):
    out = np.empty((len(buf),stride),'u1')
    out[:,:20] = buf[:,:20]
    out[:,20:24] = encode(uv,'<f2')
    if stride == 32:
        out[:,24:28] = out[:,20:24]
    out[:,-4:-1], out[:,-1] = rgb, buf[:,-1]
    return out


def dress(buf, slot, night):
    p = xyz(buf)
    sun = field_noise(p,715)
    fleck = field_noise(p,187)
    if slot == 0:
        # Small fallen leaves and pale petals already occur in Frontier moss.
        # The moonlit variant includes luminous flecks in the albedo.
        level = (.61 if night else 1.)*(91 + 12*sun + 7*fleck)
        return 'moss', floor_uv(p,489,.31), tint(level, night)
    if 1 <= slot <= 15:
        uv = texcoord(buf)
        low = smooth(1.-uv[:,1]/1.48)
        light = 56 + low*15 + 9*sun + 6*fleck
        return 'bank', uv*[.42,.67], tint(light,night)
    if slot == 16:
        # Retain the exact graded opacity and original footprint at the 1–2 lip.
        return 'fronds', floor_uv(p,472,-.41), tint(78+9*sun+6*fleck,night)
    if 17 <= slot <= 19:
        # The substrate is exposed on steep cuts. Project with a height
        # component here so these slopes don't stretch into a grassy curtain.
        uv = floor_uv(p,816,.36)+p[:,1:2]*[.00044,-.00117]
        return 'lichen', uv, tint(59+7*sun+6*fleck,night)
    if slot in range(20,23) or slot >= 40:
        surface = 'outcrop' if slot in (44,45,46) else 'ledge'
        return surface, texcoord(buf)*.66, tint(56+8*sun+6*fleck,night)
    return None


def compact(points, normals, alpha, faces):
    """Drop empty faces and duplicated corners on either side of the diagonal."""
    a,b,c = points[faces].transpose(1,0,2)
    y = np.cross(b-a,c-a)[:,1]
    keep = (np.abs(y) > .01) & (alpha[faces].max(1)>0)
    faces = faces[keep].copy()
    flip = y[keep]<0
    faces[flip] = faces[flip,::-1]
    ids, local = np.unique(faces.ravel(),return_inverse=True)
    return points[ids], normals[ids], alpha[ids], local.reshape(-1,3)


def accent(points, normals, alpha, faces, which, night):
    p, normal, opacity, tris = compact(points,normals,np.rint(alpha),faces)
    if which == 'earth':
        pitch, angle, stride, shade = 663,.72,32,72
    else:
        pitch, angle, stride, shade = 472,-.41,28,79
    buf = np.empty((len(p),stride),'u1')
    buf[:,:12] = encode(p+[0,1.6,0],'<f4')
    buf[:,12:15] = np.rint(np.clip(normal,-1,1)*127).astype('i1').view('u1')
    buf[:,15:20] = [255,73,73,73,127]
    buf[:,-1] = opacity
    tone = shade+10*field_noise(p,715)+8*field_noise(p,187)
    if night:
        tone *= .83
    return which,terrain(buf,stride,floor_uv(p,pitch,angle),tint(tone,night)),tris


def deck_details(deck, night):
    """Split the two original triangles *along* their diagonal, even on twists."""
    p = xyz(deck).reshape(-1,6,3)
    c,b,a,d = (p[:,i] for i in range(4))
    assert np.array_equal(p[:,4],b) and np.array_equal(p[:,5],c)
    t = np.array([0,.09,.19,.305,.405,.5,.595,.695,.81,.91,1.])
    x = t[None,:,None]
    strips = [i[:,None]*(1-x)+j[:,None]*x for i,j in ((a,c),(b,c),(b,d))]
    pts = np.stack(strips,axis=1).reshape(-1,3)
    ids = np.arange(len(pts)).reshape(len(p),3,-1)
    S,M,E = ids.transpose(1,0,2)
    # S and E are successive cross-sections. M is the real shared diagonal.
    tris = np.stack([np.stack(v,axis=-1) for v in (
        (S[:,:-1],S[:,1:],M[:,:-1]),(S[:,1:],M[:,1:],M[:,:-1]),
        (M[:,:-1],M[:,1:],E[:,1:]),(E[:,1:],E[:,:-1],M[:,:-1]))]).reshape(-1,3)
    n = deck[:,12:15].copy().view('i1').reshape(-1,6,3)/127.
    normal = np.repeat(np.stack((n[:,0],(n[:,0]+n[:,3])*.5,n[:,3]),1),len(t),axis=1)
    normal = normal.reshape(-1,3)
    rel = np.broadcast_to(t*2-1,ids.shape).ravel()
    broad = field_noise(pts,487)
    short = field_noise(pts,153)
    # Worn patches weave gently across the moss. Leave breaks, with no
    # hard lines even on a long straight. Edges feather into the same fern
    # texture as the bottom of the shoulder, using identical UV phase.
    axis = .145*broad + .053*short
    wear = smooth((.43+.105*short-np.abs(rel-axis))/.34)
    opacity = wear * (37+84*smooth(.35+.62*broad+.66*short))
    edge = smooth((np.abs(rel)-.46+.12*short-.11*broad)/.44)
    # Merge the center of each entrance into the verge. Compute distance
    # down each route separately so crossing trails cannot colour one another.
    uv = texcoord(deck).reshape(-1,6,2)
    ends = np.r_[np.flatnonzero(uv[:,0,0]==0),len(p)]
    along = np.zeros_like(ids,dtype=float)
    for i,j in zip(ends,ends[1:]):
        u,v = uv[i:j,0,0,None],uv[i:j,1,0,None]
        sample = along[i:j]
        sample[:,0],sample[:,1],sample[:,2] = u,v*(1-t)+u*t,v
        sample[:] = np.minimum(sample,v[-1]-sample)*450
    fringe = smooth(1-along.ravel()/890+.15*short)
    opacity *= 1-fringe
    edge = np.maximum(edge,.80*fringe)
    yield accent(pts,normal,opacity,tris,'earth',night)
    yield accent(pts,normal,edge*(196+40*short),tris,'fronds',night)


def verge_details(shoulders, night):
    rows = np.concatenate(shoulders)
    dist = texcoord(rows)[:,1].reshape(-1,3)
    # The backing is double-sided. Only cover the top, once.
    valid = (dist.max(1)<1.15) & (rows[::3,13].view('i1')>40)
    faces = np.arange(len(rows)).reshape(-1,3)[valid]
    pts = xyz(rows)
    v = dist.ravel()
    opacity = (196+40*field_noise(pts,153))*smooth((1.14-v)/.98)
    return accent(pts,rows[:,12:15].copy().view('i1')/127.,opacity,faces,'fronds',night)


def slope_cover(beds, night):
    # Part of the backing can emerge through an incline, e.g. on 2–4.
    # Dress the top of the substrate without extending the walkable floor.
    # Use the actual triangle pitch because backing normals all point up.
    tri = xyz(np.concatenate(beds)).reshape(-1,3,3)
    a,b,c = tri.transpose(1,0,2)
    n = np.cross(b-a,c-a)
    steepness = n[:,1]/np.maximum(np.linalg.norm(n,axis=1),.001)
    cover = tri[steepness>.88]
    pts,ix = np.unique(cover.reshape(-1,3),axis=0,return_inverse=True)
    alpha = 215+27*field_noise(pts,370)
    normals = np.broadcast_to([0.,1.,0.],pts.shape)
    return accent(pts,normals,alpha,ix.reshape(-1,3),'fronds',night)


def camp_detail(m, night):
    # The original gravel extends into Area 1 beyond the end of the deck.
    # Conform to that specific patch, leaving the pond and other floors alone.
    from check_views import scene_faces
    gravel = m['mesh_list'][46 if night else 24]
    faces = scene_faces(dict(m,mesh_list=[gravel]),0).astype(float)
    assert gravel['numVertices']==124 and len(faces)==29
    for _ in range(3):
        a,b,c = faces.transpose(1,0,2)
        ab,bc,ca = (a+b)/2,(b+c)/2,(c+a)/2
        faces = np.concatenate([np.stack(v,1) for v in
                                ((a,ab,ca),(b,bc,ab),(c,ca,bc),(ab,bc,ca))])
    p = faces.reshape(-1,3)
    x,y,z = p.T
    forward = (z-5370)-.5*(x+310)
    side = (x+310)+.5*(z-5370)
    mask = smooth(1.4-np.abs(forward)/1170)*smooth(1.48-np.abs(side)/870)
    opacity = mask*(175+45*field_noise(p,184))
    normal = np.broadcast_to([0.,1.,0.],p.shape)
    return accent(p,normal,opacity,np.arange(len(p)).reshape(-1,3),'fronds',night)


def clusters(deck):
    """Seed uneven pockets inside the two verges using exact barycentric feet."""
    rng = np.random.default_rng(41722)
    verts = xyz(deck).reshape(-1,6,3)
    uv = texcoord(deck).reshape(-1,6,2)
    edges = np.r_[np.where(uv[:,0,0]==0)[0],len(verts)]
    assert len(edges)==19
    shrubs,flowers = [],[]
    for first,last in zip(edges,edges[1:]):
        # No clump at a portal, drop or edge of the supported triangles.
        for j in range(first+1,last-1):
            c,b,a,d = verts[j,:4]
            for side in (0,1):
                mid = ((a+b) if side==0 else (c+d))*.5
                if rng.random() > .51+.36*field_noise(mid[None],1080)[0]:
                    continue
                center = rng.uniform(.23,.77)
                bloom = rng.choice([0,1,2,3,4],p=[.61,.14,.10,.10,.05])
                for k in range(rng.integers(2,6)+int(bloom>1)):
                    along = np.clip(center+rng.normal(0,.155),.03,.97)
                    across = rng.uniform(.008,.118)
                    if side:
                        across = 1-across
                    if across+along<=1:
                        point = a+(b-a)*along+(c-a)*across
                    else:
                        point = d+(c-d)*(1-along)+(b-d)*(1-across)
                    (flowers if k<bloom else shrubs).append(point)
    return np.array(shrubs),np.array(flowers)


def foliage(anchors, night):
    """Low crossed sprays. Keep all tips below the waist and outside the lane."""
    rng = np.random.default_rng(7461)
    size = rng.uniform(52,118,len(anchors))
    angle = rng.uniform(0,np.pi,len(anchors))
    theta = np.concatenate((angle,angle+np.pi*.5))
    across = np.stack([np.cos(theta),np.zeros(len(theta)),np.sin(theta)],1)
    h = np.tile(size,2)[:,None,None]
    roots = np.tile(anchors,(2,1))[:,None,:]
    pts = roots + h*(across[:,None,:]*np.array([-.67,.67,-.67,.67])[None,:,None]
                     +np.array([-.22,-.22,.78,.78])[None,:,None]*[0,1,0])
    buf = np.zeros((len(pts)*4,24),'u1')
    buf[:,:12] = encode(pts.reshape(-1,3),'<f4')
    packed = 512 | (1023<<10) | (512<<20) | (3<<30)
    buf[:,12:16] = np.frombuffer(struct.pack('<I',packed),'u1')
    buf[:,16:20] = encode(np.tile([[.007,.994],[.993,.994],[.007,.006],[.993,.006]],(len(pts),1)),'<f2')
    tone = (np.tile(rng.uniform(111,167,len(anchors)),2)[:,None]*[.57,.57,1.,1.]).ravel()
    buf[:,20:23],buf[:,23] = tint(tone*(.72 if night else 1.),night),255
    faces = np.arange(0,len(buf),4)[:,None,None]+np.array([[0,1,2],[2,1,3],[2,1,0],[3,1,2]])
    return 'bush',buf,faces.reshape(-1,3)



def seat_backing(blob,night):
    from field import mod
    """Keep the decorative substrate below the 2–4 climb, including shared seams.

    These five high corners produce two exposed bands. Only Y on the non-playable
    lining can change. Check every copy, exact byte ranges, and the entire climb.
    """
    from landings import project
    source = mod.parse(blob)
    first = 72 if night else 63
    corrected = bytearray(blob)
    detected = []
    # Rounded survey values are unambiguous on the pinned inputs.
    corners = np.array([[19232,191,4215],[19329,187,3989],[21382,510,3085],
                        [21532,543,2761],[21556,557,3214]])
    for i in range(first+17,first+20):
        rows = buffers(source,i)
        pos = xyz(rows)
        hit = (abs(pos-[20500,400,3340])<[1900,530,1010]).all(1)
        q = source['mesh_list'][i]
        for k in np.flatnonzero(hit):
            if not (np.rint(pos[k])==corners).all(1).any():
                continue
            offset = source['offsets']['vb']+q['streamOff']+k*q['stride']+4
            struct.pack_into('<f',corrected,offset,pos[k,1]-78.)
            detected.append(pos[k])
    assert len(detected)==15 and np.array_equal(np.rint(np.unique(detected,axis=0)),corners)
    result = bytes(corrected)
    after = mod.parse(result)
    assert after['ib']==source['ib'] and after['mesh_list']==source['mesh_list']
    deck = xyz(buffers(source,first)).reshape(-1,3,3)[318:420]
    weights = np.array([(i/12,j/12,(12-i-j)/12) for i in range(13) for j in range(13-i)])
    samples = np.unique((weights@deck).reshape(-1,3),axis=0)
    def check(model):
        beds = np.concatenate([xyz(buffers(model,k)) for k in range(first+17,first+20)]).reshape(-1,3,3)
        nearby = ((beds.min(1)<=samples.max(0)+[0,700,0])&
                  (beds.max(1)>=samples.min(0)-[0,700,0])).all(1)
        delta = project(samples[:,[0,2]],beds[nearby],samples[:,1],700)-samples[:,1]
        return dict(exposed=int((delta>=-1.6).sum()),peak=round(float(delta.max()),3))
    before,new = check(source),check(after)
    assert before['exposed']>0 and new['exposed']==0
    return result,dict(corners=corners.tolist(),copies=len(detected),shift_y=-78,
                       samples=len(samples),before=before,after=new)


def repack(blob,night):
    from field import mod
    m = mod.parse(blob)
    first = 72 if night else 63
    assert m['meshes']==first+47 and m['groups']==1 and m['envCount']==m['meshes']
    def sample(name):
        return m['mesh_list'][PALETTE[name][night]]
    offsets = m['offsets']
    start = offsets['meshes']
    header = bytearray(blob[:start])
    meshes = bytearray(blob[start:start+first*48])
    env = bytearray(blob[m['envelopes_off']:offsets['vb']])
    vb = bytearray(m['vb'][:m['mesh_list'][first]['streamOff']])
    ib = bytearray(m['ib'])
    vertices = m['vertices']
    for slot in range(47):
        i = first+slot
        old = buffers(m,i)
        part = bytearray(m['mesh_list'][i]['raw'])
        binding = dress(old,slot,night)
        if binding:
            which,uv,rgb = binding
            target = sample(which)
            assert target['alpha']==m['mesh_list'][i]['alpha']
            part[:2] = target['raw'][:2]
            part[4:12] = target['raw'][4:12]
            part[20:24] = target['raw'][20:24]
            old = terrain(old,target['stride'],uv,rgb)
        struct.pack_into('<I',part,16,len(vb))
        meshes += part
        vb += old.tobytes()

    deck = buffers(m,first)
    shrubs,flowers = clusters(deck)
    details = [*deck_details(deck,night),
               verge_details([buffers(m,i) for i in range(first+1,first+16)],night),
               camp_detail(m,night),
               slope_cover([buffers(m,i) for i in range(first+17,first+20)],night),
               foliage(shrubs,night)]
    for which,buf,faces in details:
        template = sample(which)
        count = len(buf)
        assert template['stride']==buf.shape[1] and 0<count<65535
        assert 0<=faces.min() and faces.max()<count
        indices = np.full((len(faces),4),65535,'<u2')
        indices[:,:3] = faces
        part = bytearray(template['raw'])
        struct.pack_into('<H',part,2,count)
        struct.pack_into('<II',part,12,0,len(vb))
        struct.pack_into('<III',part,24,len(ib)//2,indices.size-1,0)
        struct.pack_into('<HHH',part,38,len(meshes)//48+1,0,count-1)
        meshes += part
        p = xyz(buf)
        lo,hi = p.min(0),p.max(0)
        center = (lo+hi)*.5
        env += struct.pack('<I12x4f8f16f4f',255,*center,np.linalg.norm(hi-lo)/2,
                           *lo,0,*hi,0,*np.eye(4).ravel(),*((hi-lo)*.5),0)
        vb += buf.tobytes()
        ib += indices.tobytes()
        vertices += count
    vb_at = start+len(meshes)+len(env)
    ib_at = vb_at+len(vb)
    struct.pack_into('<H',header,8,len(meshes)//48)
    struct.pack_into('<II',header,12,vertices,len(ib)//2)
    struct.pack_into('<I',header,24,len(vb))
    struct.pack_into('<III',header,52,vb_at,ib_at,ib_at+len(ib))
    struct.pack_into('<I',header,128,len(meshes)//48)
    result = bytes(header+meshes+env+vb+ib+bytes(4))
    return result,flowers,len(shrubs)


def patch(rows, night):
    from field import MOD
    from verify_fern_geometry import verify
    from fern_flowers import add_flowers
    def find(area):
        tail = f'm01a{area:02}'+('n' if night else 'd')
        k, = [i for i,(n,t,b) in enumerate(rows) if t==MOD and n.endswith(tail)]
        return k
    out = list(rows)
    base, garden = find(1),find(11)
    name,t,blob = rows[base]
    blob,backing = seat_backing(blob,night)
    model,flowers,count = repack(blob,night)
    data = verify(blob,model,night)
    out[base] = name,t,model
    name,t,blob = rows[garden]
    out[garden] = name,t,add_flowers(blob,flowers,night)
    data.update(backing=backing,shrubs=count,flowers=len(flowers),placements=sha256(encode(flowers,'<f4')).hexdigest(),
                archive_entries=len(rows),changed=[rows[i][0] for i in (base,garden)])
    return out,data


def archive(key):
    return MODROOT/('m01d' if key=='day' else 'm01n')/'a01.arc'


def build(key, folder=None, write=False):
    from field import arcpack, entries
    profile,expected = VARIANTS[key]
    source = ROOT/profile
    target = ROOT/(folder or 'fern-field-'+key)
    assert target.resolve().parent==ROOT.resolve() and target.name.startswith('fern-')
    rel = archive(key)
    assert digest(source/rel)==expected, 'Unexpected input stage'
    if write and target.exists():
        raise FileExistsError(target)
    rows,data = patch(entries(source/rel),key!='day')
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-fern-') as d:
            stage = Path(d)/'field'
            shutil.copytree(source/'mods',stage/'mods')
            (stage/rel).write_bytes(arcpack.build(rows,1))
            assert entries(stage/rel)==rows
            stage.rename(target)
    else:
        assert entries(target/rel)==rows, 'Packed models differ from a clean regeneration'
    def manifest(root):
        return {p.relative_to(root).as_posix():digest(p) for p in (root/'mods').rglob('*')
                if p.is_file() and p!=root/rel}
    other = manifest(source)
    assert manifest(target)==other and len(other)>=4
    data.update(source=profile,input=expected,stage=digest(target/rel),unmodified=other)
    return data


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('variant',choices=[*VARIANTS,'all'])
    p.add_argument('--build',action='store_true',help='Create a new sibling stage. Default verifies existing output.')
    p.add_argument('--folder',help='Single fresh fern-* test folder, directly under the stage workspace.')
    args = p.parse_args()
    if args.folder and args.variant=='all':
        p.error('Choose one variant with --folder')
    for key in VARIANTS if args.variant=='all' else (args.variant,):
        checked = build(key,args.folder,args.build)
        print(key,{k:checked[k] for k in ('stage','routes','appended_faces','shrubs','flowers')},flush=True)
