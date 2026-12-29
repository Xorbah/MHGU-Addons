"""Soften the transition between Fern's paths and the original twelve rooms.

Run with no --build to verify existing Canopy stages. The public surface
and vertex operations are independent of game data. Archive I/O is lazy.
"""
from pathlib import Path
import argparse
from hashlib import sha256
import json
import shutil
import struct
import tempfile
import numpy as np

from fern_paths import smooth, field_noise, floor_uv, encode, xyz, buffers, archive, PALETTE

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / 'Review/Expedition'
PINS = {
    'day':'3379a0b381bdedf57021cb5552260d1cfb51d91ea78358123c520f92517dbaae',
    'night':'366150e63f4922423b21a070d679a5c3b567aee4c037e20fd373a33962316a43',
    'sync':'66786d9489b6e477cd7396793522b1dcaa7d6bece6a8b135bb02baa976d55316',
}
# The clearing, forest, high plateau and deeply shaded terraces need different
# gradients. The coefficients affect the added surface only, never room lighting.
TINT = {
    0:(1.01, .99, .93), 1:(.95, .98, .96), 2:(.91, .95, .98),
    3:(1.04, .96, .89), 4:(.90, .97, .97), 5:(1.04, .99, .89),
    6:(.86, .96, 1.10), 7:(.99, .95, .95), 8:(.95, .96, 1.02),
    9:(.89, .94, 1.05), 10:(.87, .95, 1.04), 11:(1., .96, .97),
}


def endpoints(paths):
    for route in paths:
        pts = np.asarray(route['points'], float)
        for i,area in enumerate(route['areas']):
            p,q = pts[:2] if i==0 else pts[-1:-3:-1]
            forward = q-p
            span = np.linalg.norm(forward[[0,2]])
            if not span>1 or route['halfWidth']<1:
                raise ValueError('Invalid trail end')
            yield dict(anchor=p, inward=forward/span, width=float(route['halfWidth']),
                       room=area, edge=tuple(route['areas']))


def local(p, gate):
    f=gate['inward']
    x,y,z=(p-gate['anchor']).T
    along = x*f[0]+z*f[2]
    side = z*f[0]-x*f[2]
    return along,side,y-f[1]*np.clip(along,0,800)


def strength(p, gate):
    """An irregular edge, tied to world space on both sides of a material cut."""
    x,t,h=local(p,gate)
    w=gate['width']
    large=field_noise(p,366)
    small=field_noise(p,114)
    spread=1.0 if gate['room']!=6 else 1.24
    position=x+large*152+small*90
    # Allow the apron to branch as it opens into the room.
    room=smooth((-x+290)/1280)
    half=w*1.27+535+122*large+92*small+room*118
    outside=(position+1240*spread)/(1030*spread)
    inside=(1020-position)/820.
    lateral=(half-np.abs(t+81*large))/560
    foot=smooth((365.-np.abs(h))/225.)
    return smooth(outside)*smooth(inside)*smooth(lateral)*foot


def light(p, gates, night):
    """Independent colour variation with no abrupt threshold at either endpoint."""
    scale = np.ones((len(p),3))
    for g in gates:
        a=g['anchor']
        relevant = (np.abs(p-a)<[2750,1150,2750]).all(1)
        if not relevant.any():
            continue
        delta = (p[relevant]-a)*[1,2.8,1]
        fade=smooth(1.-np.linalg.norm(delta,axis=1)/2710)[:,None]
        factor=np.array(TINT[g['room']])
        if night and g['room']==6:factor*=np.array([.86,1.,1.17])
        scale[relevant] *= 1+fade*(factor-1)
    return scale


def retone(blob, gates, night):
    """Preserve every original position, alpha, UV, normal, index and draw slot."""
    from field import mod
    m=mod.parse(blob)
    first=72 if night else 63
    if m['meshes']!=first+53:raise ValueError('Expected a Fern stage')
    edit=bytearray(blob)
    total=0
    for s in [*range(17),47,48,49,50,51,52]:
        q=m['mesh_list'][first+s]
        src=buffers(m,first+s)
        pos=xyz(src)
        out=np.ndarray(src.shape,'u1',buffer=edit,offset=m['offsets']['vb']+q['streamOff'])
        color=src[:,-4:-1].astype(float)
        if s==52:
            # Keep crossed foliage cards together. Give the blue night fronds
            # a lower, less uniform light level without masking their tips.
            pos=np.repeat(pos.reshape(-1,4,3).mean(1),4,axis=0)
            grade=(.84,.86,.79) if night else (.88,.92,.84)
        elif s==0:
            grade=(.72,.75,.78) if night else (.94,.95,.94)
        elif 1<=s<=15:
            grade=(.92,.94,.99) if night else (.96,.99,.98)
        else:
            grade=(.82,.87,.90) if night else (.93,.97,.94)
        pattern=1.+.060*field_noise(pos,418)+.048*field_noise(pos,127)
        out[:,-4:-1]=np.clip(np.rint(color*grade*pattern[:,None]*light(pos,gates,night)),0,255)
        total+=len(src)
    return bytes(edit),total


def flowers(blob, night):
    from field import mod
    m=mod.parse(blob)
    q=m['mesh_list'][-1]
    if (q['numVertices'],q['stride'])!=(7992,24):raise ValueError('Unexpected flower layout')
    edit=bytearray(blob)
    raw=np.ndarray((7992,24),'u1',buffer=edit,offset=m['offsets']['vb']+q['streamOff'])
    roots=xyz(raw).reshape(-1,8,3).mean(1)
    shade=(.75 if night else .85)+.12*field_noise(roots,405)
    raw[:,20:23]=np.rint(raw[:,20:23]*np.repeat(shade,8)[:,None])
    return bytes(edit)


def refine(tri, gate, spacing=115.):
    """Subdivide only existing faces. Never interpolate between two floor layers."""
    kept=[]
    for level in range(28):
        if not len(tri):break
        lo=(tri-gate['anchor']).min(1)
        hi=(tri-gate['anchor']).max(1)
        limits=np.array([2640,950,2640])
        tri=tri[((lo<limits)&(hi>-limits)).all(1)]
        if not len(tri):break
        edges=((tri-np.roll(tri,-1,axis=1))**2).sum(2)
        big=edges.max(1)>spacing**2
        if (~big).any():kept.append(tri[~big])
        if not big.any():break
        # Bisect a long edge without splitting the short edges of a bank.
        v=tri[big]
        i=edges[big].argmax(1)
        a,b,c=(v[np.arange(len(v)),(i+k)%3] for k in range(3))
        mid=(a+b)/2
        tri=np.concatenate([np.stack(x,axis=1) for x in [(a,mid,c),(mid,b,c)]])
    else:
        raise ValueError('Unexpectedly large terrain triangle')
    return np.concatenate(kept) if kept else np.empty((0,3,3))


def carrier(m, area, first, kind):
    from field import origins
    from check_views import scene_faces
    if kind=='path':
        # The decorated shoulder has both windings. Keep only up-facing copies.
        meshes=m['mesh_list'][first:first+16]+m['mesh_list'][first+17:first+20]
    else:
        part=m['mesh_list'][:first] if area==1 else m['mesh_list']
        meshes=[q for q in part if q['alpha']==0 and q['stride'] in (24,28,32) and q['numIndices']>=3]
    tri=scene_faces(dict(m,mesh_list=meshes),0).astype(float)+origins[area]
    a,b,c=tri.transpose(1,0,2)
    n=np.cross(b-a,c-a)
    grade=n[:,1]/np.maximum(1.,np.linalg.norm(n,axis=1))
    if kind=='path':
        return tri[grade>.82]
    tri=tri[np.abs(grade)>.82].copy()
    neg=grade[np.abs(grade)>.82]<0
    tri[neg]=tri[neg,::-1]
    return tri


def nearby(faces, g):
    lo,hi=g['anchor']-[2640,950,2640],g['anchor']+[2640,950,2640]
    return faces[((faces.min(1)<=hi)&(faces.max(1)>=lo)).all(1)]


def patches(tri, g, floor, path):
    """Keep near-level vegetation on the visible ground. No floating patch grids."""
    from landings import project
    tri=refine(nearby(tri,g),g,226 if path else 214)
    pts,ids=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    cover=strength(pts,g)
    if not path:
        # Filter flat roofs, pond surfaces, rocks and distant collision islands.
        weights=np.flatnonzero(cover>0)
        p=pts[weights]
        y=project(p[:,[0,2]],nearby(floor,g),p[:,1],110.)
        cover[weights]*=smooth((94.-abs(y-p[:,1]))/55)
    # Avoid filling pockets in the water at the 1–6 approach.
    if g['edge']==(1,6) and g['room']==1:
        cover*=smooth((pts[:,0]-3840.)/650.)
    # Preserve the already dressed camp corner under the extended camera boom.
    if g['edge']==(0,1) and g['room']==1:
        _,side,_=local(pts,g)
        cover*=smooth((245.-side)/245.)
    if not path:
        # Leave the clearing's own light and multistage moss visible beyond
        # the lip. Dark opaque foliage exaggerates the native material split.
        along,side,_=local(pts,g)
        taper=smooth((along+655+field_noise(pts,215)*143)/850)
        cover*=(.26+.64*taper) if g['room']==6 else (.48+.45*taper)
    alpha=cover*(216.+20*field_noise(pts,329)+16*field_noise(pts,110))
    keep=(alpha[ids].max(1)>2)
    if not keep.any():return None
    selected,faces=np.unique(ids[keep],return_inverse=True)
    return pts[selected],alpha[selected],faces.reshape(-1,3)


def material(p,opacity,faces,room,night):
    tone=(56. if night else 80.)+8*field_noise(p,430)+6*field_noise(p,173)
    if room==6:tone*=1.51 if night else 1.34
    tint=np.array(TINT[room])*([.91,.98,1.04] if night else [1.,1.,.97])
    buf=np.zeros((len(p),28),'u1')
    buf[:,:12]=encode(p+[0.,2.65,0.],'<f4')
    buf[:,12:20]=[0,127,0,255,73,73,73,127]
    buf[:,20:24]=encode(floor_uv(p,472.,-.41),'<f2')
    buf[:,24:27]=np.clip(np.rint(tone[:,None]*tint),0,185)
    buf[:,27]=np.clip(np.rint(opacity),0,242)
    return buf,faces


def combine(chunks):
    """Batch in 16-bit draw ranges without splitting or duplicating a face."""
    vb=[]; ib=[]; n=0
    for raw,ids in chunks:
        if not len(raw) or len(raw)>60000 or ids.min()<0 or ids.max()>=len(raw):
            raise ValueError('Bad patch indices')
        if n+len(raw)>60000:
            yield np.concatenate(vb),np.concatenate(ib)
            vb=[];ib=[];n=0
        vb.append(raw);ib.append(ids+n);n+=len(raw)
    if vb:yield np.concatenate(vb),np.concatenate(ib)


def sprouts(g,native,backdrop,g00):
    """Small offset groups on the shoulder and on supported ground inside the room."""
    from landings import project
    a,b=g['edge']
    rng=np.random.default_rng(963+a*401+b*29+g['room'])
    forward=g['inward']
    lateral=np.array([-forward[2],0.,forward[0]])
    groups=[]
    for sign in (-1,1):
        for distance in (rng.uniform(-810,-405),rng.uniform(-215,195)):
            span=g['width']*rng.uniform(.96,1.54)+max(0,-distance)*.16
            n=rng.integers(4,9)
            x=distance+rng.normal(0,124,n)
            z=sign*(span+rng.normal(0,85,n))
            groups.append(g['anchor']+x[:,None]*forward+z[:,None]*lateral)
    p=np.concatenate(groups)
    along,side,_=local(p,g)
    keep=(np.abs(side)>g['width']*.89+44)&(along<425)&(strength(p,g)>.09)
    if g['edge']==(0,1) and g['room']==1:keep&=(side<0)
    if g['edge']==(1,6) and g['room']==1:keep&=(p[:,0]>4550)
    p=p[keep]
    xz=p[:,[0,2]]
    ref=p[:,1]
    floor=project(xz,nearby(g00,g),ref,215.)
    top=project(xz,nearby(native,g),ref,215.)
    trail=project(xz,nearby(backdrop,g),ref,215.)
    valid=np.isfinite(floor)&np.isfinite(top)
    ids=np.flatnonzero(valid)
    ids=ids[abs(top[ids]-floor[ids])<42.]
    p[ids,1]=np.maximum(top[ids],trail[ids])
    # Never spawn on walls above the playable floor, or grow a uniform hedge.
    result=[]
    for i in ids:
        if p[i,1]-floor[i]>58:continue
        if all(np.linalg.norm(p[i]-q)>66 for q in result):result.append(p[i])
    return np.asarray(result).reshape(-1,3)


def transitions(model, originals, paths, night):
    from field import surface, point, mod
    first=72 if night else 63
    backdrop=carrier(model,1,first,'path')
    cache={}
    chunks=[]
    visits=[]
    plants=[]
    for gate in endpoints(paths):
        area=gate['room']
        if area not in cache:
            m=mod.parse(originals[area]) if area!=1 else model
            cache[area]=carrier(m,area,first,'room'),point(surface(area,'g00')[0],area)
        native,g00=cache[area]
        counts=dict(trail=gate['edge'],area=area)
        for source,tri in [('trail_surface',backdrop),('local_floor',native)]:
            part=patches(tri,gate,g00,source=='trail_surface')
            counts[source]=0
            if part:
                chunks.append(material(*part,area,night))
                counts[source]=len(part[2])
        roots=sprouts(gate,native,backdrop,g00)
        plants.append(roots)
        counts['sprays']=len(roots)
        visits.append(counts)
    from fern_paths import foliage
    batches=[('fronds',vb,ib) for vb,ib in combine(chunks)]
    roots=np.concatenate(plants)
    if len(roots):
        name,raw,ids=foliage(roots,night)
        raw[:,20:23]=np.rint(raw[:,20:23]*(.83 if night else .92))
        batches.append((name,raw,ids))
    return batches,visits


def append_layers(blob, night, batches, palette=PALETTE):
    from field import mod
    from fern_flowers import _sphere
    m=mod.parse(blob)
    if m['meshes']!=m['envCount'] or m['groups']!=1:raise ValueError('Unexpected terrain model layout')
    if 'fronds' in palette:
        template=m['mesh_list'][palette['fronds'][night]]
        if (template['stride'],template['alpha'])!=(28,3):raise ValueError('Unexpected leaf material')
    off=m['offsets']
    header=bytearray(blob[:off['meshes']])
    meshes=bytearray(blob[off['meshes']:m['envelopes_off']])
    env=bytearray(blob[m['envelopes_off']:off['vb']])
    vb,ib=bytearray(m['vb']),bytearray(m['ib'])
    vertices=m['vertices']
    size=[]
    for name,raw,ids in batches:
        template=m['mesh_list'][palette[name][night]]
        if raw.shape[1]!=template['stride']:raise ValueError('Material/vertex layout mismatch')
        if len(raw)>65534 or len(raw)==0 or ids.min()<0 or ids.max()>=len(raw):
            raise ValueError('Batch does not fit a 16-bit strip')
        n=len(raw)
        words=np.full((len(ids),4),65535,'<u2')
        words[:,:3]=ids
        part=bytearray(template['raw'])
        struct.pack_into('<H',part,2,n)
        struct.pack_into('<II',part,12,0,len(vb))
        struct.pack_into('<III',part,24,len(ib)//2,words.size-1,0)
        struct.pack_into('<HHH',part,38,len(meshes)//48+1,0,n-1)
        meshes+=part
        p=xyz(raw)
        lo,hi=p.min(0),p.max(0)
        env+=struct.pack('<I12x4f8f16f4f',255,*_sphere(lo,hi),*lo,0,*hi,0,
                         *np.eye(4).ravel(),*((hi-lo)*.5),0)
        vb+=raw.tobytes()
        ib+=words.tobytes()
        vertices+=n
        size.append(dict(material=name,vertices=n,triangles=len(ids)))
    va=len(header)+len(meshes)+len(env)
    ia=va+len(vb)
    struct.pack_into('<H',header,8,len(meshes)//48)
    struct.pack_into('<II',header,12,vertices,len(ib)//2)
    struct.pack_into('<I',header,24,len(vb))
    struct.pack_into('<III',header,52,va,ia,ia+len(ib))
    struct.pack_into('<I',header,128,len(meshes)//48)
    out=bytes(header+meshes+env+vb+ib+blob[m['dataEnd']:])
    check=mod.parse(out)
    assert check['meshes']==check['envCount']==m['meshes']+len(batches)
    assert check['mesh_list'][:m['meshes']]==m['mesh_list']
    assert check['vb'].startswith(m['vb']) and check['ib'].startswith(m['ib'])
    for i,(name,raw,ids) in enumerate(batches,m['meshes']):
        q=check['mesh_list'][i]
        check_ids=np.frombuffer(check['ib'],'<u2',q['numIndices']+1,q['indexStart']*2).reshape(-1,4)
        assert np.array_equal(check_ids[:,:3],ids) and (check_ids[:,3]==65535).all()
        assert np.array_equal(buffers(check,i),raw)
        tri=xyz(raw)[ids]
        normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert np.isfinite(tri).all() and (np.linalg.norm(normal,axis=1)>0).all()
        if name=='fronds':assert (normal[:,1]>0).all(), 'bad projected triangle winding'
        if name=='bush':assert np.ptp(tri[:,:,1],axis=1).max()<119
    return out,size


def prepare(originals,key):
    from field import mod
    import canopy_camera
    night=key!='day'
    paths=json.loads((BASE/'Routes.json').read_text())['paths']
    gates=list(endpoints(paths))
    if len(gates)!=36:raise ValueError('Expected 18 trails')
    source=originals[1]
    # Correct occluding faces before laying new detail on those surfaces.
    import canopy_eaves
    ridge,eaves=canopy_eaves.patch(source,key)
    landing,arbor=canopy_eaves.patch_area5(originals[5],key)
    corrected,camp=canopy_camera.patch(ridge,key)
    import canopy_pass,canopy_underlay,canopy_skirt,canopy_clearance,canopy_flags
    corrected,passes=canopy_pass.patch(corrected,key)
    corrected,clearance=canopy_clearance.patch(corrected,night)
    corrected,backing=canopy_underlay.patch(corrected,night)
    grove,flags=canopy_flags.patch(originals[3],key)
    styled,painted=retone(corrected,gates,night)
    layers,visits=transitions(mod.parse(styled),{**originals,3:grove,5:landing},paths,night)
    bank,skirts=canopy_skirt.layers(mod.parse(styled),originals,night)
    result,stats=append_layers(styled,night,layers+bank)
    bed=flowers(originals[11],night)
    info=dict(variant=key,clearance=clearance,flags=flags,backing=backing,skirts=skirts,camp=camp,passes=passes,eaves=eaves,arbor=arbor,tinted=painted,ends=visits,batches=stats)
    changed={1:result,3:grove,11:bed}
    if landing!=originals[5]:changed[5]=landing
    return changed,info


def file_hash(path):
    with path.open('rb') as f:
        return __import__('hashlib').file_digest(f,'sha256').hexdigest()


def build(key, folder=None, write=False):
    import canopy_camera
    from field import ROOT, MOD, entries, arcpack, mod
    source=ROOT/('fern-field-'+key)
    folder=folder or ('canopy-field-'+key)
    target=ROOT/folder
    if target.resolve().parent!=ROOT.resolve() or not target.name.startswith('canopy-'):
        raise ValueError('Use a fresh canopy-* directory in the development workspace.')
    if write and target.exists():raise FileExistsError(target)
    arc=archive(key)
    if file_hash(source/arc)!=PINS[key]:raise ValueError('Unexpected Fern stage')
    rows=entries(source/arc)
    suffix='d' if key=='day' else 'n'
    names={}
    for i in range(12):
        idx,=[j for j,(n,t,_) in enumerate(rows) if t==MOD and n.endswith(f'm01a{i:02}'+suffix)]
        names[i]=idx
    originals={i:rows[idx][2] for i,idx in names.items()}
    updated,report=prepare(originals,key)
    result=list(rows)
    for room,blob in updated.items():
        idx=names[room]
        result[idx]=(*rows[idx][:2],blob)
    expected=(1,3,11) if key=='sync' else (1,3,5,11)
    assert sorted(updated)==list(expected)
    assert [i for i in range(len(rows)) if rows[i]!=result[i]]==sorted(names[i] for i in expected)
    def other(path):
        return {p.relative_to(path).as_posix():file_hash(p) for p in (path/'mods').rglob('*')
                if p.is_file() and p!=path/arc}
    baseline=other(source)
    assert len(baseline)>=4
    src=mod.parse(originals[1])
    dst=mod.parse(updated[1])
    first=63 if key=='day' else 72
    assert src['ib']==dst['ib'][:len(src['ib'])]
    assert src['mesh_list']==dst['mesh_list'][:src['meshes']]
    assert np.array_equal(buffers(src,first)[:,:-4],buffers(dst,first)[:,:-4])
    assert all(c['trail_surface']>0 and c['local_floor']>0 for c in report['ends'])
    from verify_cairn_camp import ground
    floor,digest=ground(source)
    assert digest==canopy_camera.GROUND
    background=[layer for i in range(12) if i!=1
                for layer in canopy_camera._scene(mod.parse(updated.get(i,originals[i])),i)]
    stats=canopy_camera.camera(updated[1],key,background=background, floor=canopy_camera.nearby(floor))
    report['camera']=stats
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-canopy-') as tmp:
            stage=Path(tmp)/'result'
            shutil.copytree(source/'mods',stage/'mods')
            (stage/arc).write_bytes(arcpack.build(result,1))
            assert other(stage)==baseline
            assert entries(stage/arc)==result
            stage.rename(target)
    else:
        assert other(target)==baseline and entries(target/arc)==result
    report.update(folder=folder,source=PINS[key],stage=file_hash(target/arc),unmodified=baseline,
                  deck_triangles=len(buffers(dst,first))//3,entries=len(rows),
                  changed=[rows[names[i]][0] for i in expected])
    return report


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions before packing or verifying stages.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant',choices=[*PINS,'all'])
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--folder')
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    if args.folder and args.variant=='all':parser.error('Choose a single variant for --folder.')
    reports={}
    for k in PINS if args.variant=='all' else [args.variant]:
        print('Checking',k,flush=True)
        r=build(k,args.folder,args.build)
        reports[k]=r
        print(r['stage'],r['batches'],r['camera']['after'],flush=True)
    if args.report:
        with args.report.open('x') as out:json.dump(reports,out,indent=2,allow_nan=False)
