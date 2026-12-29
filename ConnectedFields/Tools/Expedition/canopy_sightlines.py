"""Offline Jurassic Frontier camera checks on the 12 packed static room models.

From the Expedition tools directory with the local converters installed:
    python -B canopy_sightlines.py --stage day --output path/to/report.json
    python -B canopy_sightlines.py --stage night --archive path/to/a01.arc
Outputs only on request. Does not start or inspect game processes or saves.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os

for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name] = '1'
import numpy as np

REVIEW = Path(__file__).resolve().parents[2]/'Review/Expedition'
NEAR, BOOM, HEIGHT = 16., 490., 170.
FOV, ASPECT, PITCH = 50., 16/9, 9.866
HALF = NEAR*np.tan(np.deg2rad(FOV/2))*np.array([ASPECT,1.,0.])
EPS = 1.e-6


def strip_faces(model, q):
    """Decode GU triangle strips. Degenerates still advance the winding parity."""
    start=q['streamOff']+q['stride']*q['vertexStart']
    v=np.ndarray((q['numVertices'],3),'<f4',buffer=model['vb'],offset=start,strides=(q['stride'],4))
    idx=np.frombuffer(model['ib'],'<u2',count=q['numIndices'],offset=2*q['indexStart'])
    if len(idx)<3:
        return np.empty((0,3,3))
    strips=np.lib.stride_tricks.sliding_window_view(idx,3)
    a,b,c=strips.T
    valid=(strips.max(1)<65535)&(a!=b)&(a!=c)&(b!=c)
    j=np.arange(len(idx))
    parity=(j-np.maximum.accumulate(np.where(idx==65535,j+1,0)))[:-2]
    corners=strips[valid].astype(int)-q['vertexStart']
    odd=parity[valid]%2==1
    corners[odd]=corners[odd][:,[1,0,2]]
    if q['prim']!=4 or q['indexValueOffset'] or np.any((corners<0)|(corners>=len(v))):
        raise ValueError('Unsupported index layout')
    return v[corners].astype(float)


def _scene(path, night, origins, transform=None):
    from field import MOD, MRL, GAME, entries, mod
    import mrl
    rows=entries(path)
    layers, faces, mesh_ids, face_ids = [],[],[],[]
    native=72 if night else 63
    deck=None
    old=mrl.PKG[0x22]
    try:
        mrl.PKG[0x22]=(str(GAME/'system/app_shader/AppShaderPackage.mfx'),16,24)
        for area,origin in enumerate(origins):
            key=f'm01a{area:02}'+('n' if night else 'd')
            blob,=[b for name,t,b in rows if t==MOD and name.endswith(key)]
            shader,=[b for name,t,b in rows if t==MRL and name.endswith(key)]
            if area==1 and transform is not None:
                blob=transform(blob)
            model=mod.parse(blob)
            states={r['name']:r['states'][:3] for r in mrl.read(shader)['mats']}
            for slot,q in enumerate(model['mesh_list']):
                tri=strip_faces(model,q)+origin
                if not len(tri):
                    continue
                mat=model['material_names'][q['material']]
                blend,depth,raster=states.get(mrl.name_hash(mat),('unknown',)*3)
                opaque=blend=='BSSolid' and depth=='DSZTestWrite' and q['alpha']==0
                kind='native'
                if area==1 and slot>=native:
                    kind='deck' if slot==native else 'trail' if slot<native+47 else 'detail'
                    if kind=='deck':
                        deck=tri
                elif area==11 and slot>=(108 if night else 105):
                    kind='detail'
                j=len(layers)
                layers.append(dict(id=f'{area}/{slot}',kind=kind,material=mat,alpha=q['alpha'],
                                   blend=blend,depth=depth,raster=raster,solid=opaque,
                                   visible=bool(q['visible'])))
                faces.append(tri)
                mesh_ids.append(np.full(len(tri),j,dtype=np.int32))
                face_ids.append(np.arange(len(tri),dtype=np.int32))
    finally:
        mrl.PKG[0x22]=old
    if deck is None:
        raise ValueError('Missing packed deck')
    return deck, np.concatenate(faces), np.concatenate(mesh_ids), np.concatenate(face_ids), layers


def panels(deck,paths):
    """Find real breaks between deck segments. Keep both sides of the 10 to 3 drop."""
    quads=deck.reshape(-1,6,3)
    if not np.array_equal(quads[:,[0,1]],quads[:,[5,4]]):
        raise ValueError('Deck triangle diagonal changed')
    start,end=quads[:,[2,0]],quads[:,[1,3]]
    split=np.flatnonzero((start[1:][:,:,[0,2]]!=end[:-1][:,:,[0,2]]).any((1,2)))+1
    edges=np.r_[0,split,len(quads)]
    if not len(edges)-1==len(paths)==18:
        raise ValueError('Expected all 18 continuous XZ spans')
    for i,route in enumerate(paths):
        lo,hi=edges[i:i+2]
        endpoints=np.array([start[lo].mean(0),end[hi-1].mean(0)])
        if np.any(np.linalg.norm(endpoints-np.asarray(route['points'])[[0,-1]],axis=1)>30):
            raise ValueError(f"Route mismatch at {route['areas']}")
        yield '-'.join(map(str,route['areas'])),int(lo),quads[lo:hi]


def _views(deck,paths,stress):
    # Vary lateral position across 70% of the width. Sample each real panel
    # midpoint and both ends of each route, including the separated drop lips.
    feet,headings,labels=[],[],[]
    for key,first,qs in panels(deck,paths):
        for j,(c,b,a,d,_,_) in enumerate(qs):
            f=(b+d)-(a+c)
            f[1]=0
            f/=np.linalg.norm(f)
            stations=[0.,.5]
            if j==len(qs)-1 or not np.array_equal(qs[j+1,[2,0]],qs[j,[1,3]]):
                stations.append(1.)
            for t in stations:
                for u in (.5,.15,.85):
                    # Actual triangle interpolation across c-b, not a twisted quad.
                    feet.append(a+u*(c-a)+t*(b-a)+max(0,u+t-1)*(d-b-c+a))
                    headings.append(f)
                    labels.append((key,first+j,t,u))
    feet=np.array(feet)
    headings=np.array(headings)
    for mode,pitch,turns in [('follow',PITCH,(0,)),('turn',PITCH,(-30,30)),('low',0.,(0,))]:
        if mode=='low' and not stress:
            continue
        for yaw in turns:
            y=np.deg2rad(yaw)
            p=np.deg2rad(pitch)
            for direction in (1,-1):
                forward=direction*(headings*np.cos(y)+np.cross(headings,[0.,1.,0.])*np.sin(y))
                target=feet+[0,HEIGHT,0]
                eye=target-BOOM*np.cos(p)*forward+[0,BOOM*np.sin(p),0]
                yield (mode,direction,yaw),labels,eye,target


def _dot(a,b):
    return np.einsum('ij,ij->i',a,b)


def center_hits(tris,eyes,forward,far):
    """Depth and facing of each triangle against its paired clipped, axial ray."""
    a,b,c=tris.transpose(1,0,2)
    ab,ac=b-a,c-a
    h=np.cross(forward,ac)
    d=_dot(ab,h)
    s=eyes-a
    r=np.cross(s,ab)
    with np.errstate(invalid='ignore',divide='ignore'):
        u,v,depth=_dot(s,h)/d,_dot(forward,r)/d,_dot(ac,r)/d
    hits=(np.abs(d)>1.e-9)&(u>=-1.e-8)&(v>=-1.e-8)&(u+v<=1.00000001)
    hits&=(depth>=NEAR-EPS)&(depth<=far+EPS)
    return hits,d>0,depth


def rectangle_hits(local,half):
    """Triangle against a zero-thickness near rectangle, including coplanar containment."""
    extent=half+EPS
    good=(local.min(1)<=extent).all(1)&(local.max(1)>=-extent).all(1)
    edges=np.roll(local,-1,axis=1)-local
    def overlap(axis):
        r=np.abs(axis)@extent
        proj=np.einsum('ijk,ik->ij',local,axis)
        return (proj.min(1)<=r)&(proj.max(1)>=-r)
    normal=np.cross(edges[:,0],edges[:,1])
    good&=(_dot(normal,normal)>1.e-14)&overlap(normal)
    for edge in edges.transpose(1,0,2):
        for axis in np.eye(3):
            good&=overlap(np.cross(edge,axis))
    return good


def _tiles(lo,hi,pad=270.,cell=900):
    # Store triangle IDs in each overlapping XZ tile. Distant dome faces can
    # span thousands of tiles. Test these separately to bound memory.
    low=np.floor((lo[:,[0,2]]-pad)/cell).astype(int)
    high=np.floor((hi[:,[0,2]]+pad)/cell).astype(int)
    dx,dz=(high-low+1).T
    n=dx*dz
    giant=np.flatnonzero(n>64)
    n[giant]=0
    ids=np.repeat(np.arange(len(n)),n)
    j=np.arange(len(ids))-(np.cumsum(n)-n)[ids]
    keys=(low[ids,0]+j%dx[ids])*65536+low[ids,1]+j//dx[ids]
    sort=np.argsort(keys)
    sk=keys[sort]
    edges=np.r_[0,np.flatnonzero(np.diff(sk))+1,len(sk)]
    groups={sk[a]:ids[sort[a:b]] for a,b in zip(edges,edges[1:])}
    return groups,giant


def _pairs(tiles,low,high,eye,target,cell=900):
    groups,giant=tiles
    mid=np.floor((eye+target)[:,[0,2]]*.5/cell).astype(int)
    keys=mid[:,0]*65536+mid[:,1]
    sort=np.argsort(keys)
    sk=keys[sort]
    edges=np.r_[0,np.flatnonzero(np.diff(sk))+1,len(sk)]
    near=eye+(target-eye)*(NEAR/np.linalg.norm(target-eye,axis=1)[:,None])
    lo=np.minimum(near-16.,target)
    hi=np.maximum(near+16.,target)
    for a,b in zip(edges,edges[1:]):
        views=sort[a:b]
        ids=np.r_[groups.get(sk[a],np.empty(0,int)),giant]
        # Reject the whole group by height first, then pairwise bounds.
        ids=ids[(low[ids,1]<=hi[views,1].max())&(high[ids,1]>=lo[views,1].min())]
        if not len(ids):
            continue
        vx,tx=np.nonzero((lo[views,0,None]<=high[ids,0])&(hi[views,0,None]>=low[ids,0])
                         &(lo[views,2,None]<=high[ids,2])&(hi[views,2,None]>=low[ids,2])
                         &(lo[views,1,None]<=high[ids,1])&(hi[views,1,None]>=low[ids,1]))
        if len(vx):
            yield views[vx],ids[tx]


def _trace(tri,low,high,tiles,eye,target,up=(0,1,0),*,variable_boom=False):
    lengths=np.linalg.norm(target-eye,axis=1)
    # The tile padding covers shortened booms as well as the original 490.
    # Keep the same 0.01 tolerance for float32 captures of a full-length boom.
    valid=((lengths>NEAR)&(lengths<=BOOM+.01)).all() if variable_boom else np.allclose(lengths,BOOM,atol=.01,rtol=0)
    if not valid:
        raise ValueError('Camera length outside the indexed sweep')
    direction=(target-eye)/lengths[:,None]
    near=eye+direction*NEAR
    right=np.cross(direction,up)
    right/=np.linalg.norm(right,axis=1)[:,None]
    vert=np.cross(right,direction)
    basis=np.stack([right,vert,direction],axis=1)
    extent=np.abs(basis.transpose(0,2,1))@HALF
    rows=[]
    for poses,ids in _pairs(tiles,low,high,eye,target):
        center,front,depth=center_hits(tri[ids],eye[poses],direction[poses],lengths[poses])
        touch=((low[ids]<=near[poses]+extent[poses]+EPS)&
               (high[ids]>=near[poses]-extent[poses]-EPS)).all(1)
        subset=np.flatnonzero(touch)
        if len(subset):
            vi=poses[subset]
            local=(tri[ids[subset]]-near[vi,None,:])@basis[vi].transpose(0,2,1)
            touch[subset]=rectangle_hits(local,HALF)
        for j in np.flatnonzero(center|touch):
            rows.append((int(poses[j]),int(ids[j]),bool(front[j]),
                         float(depth[j]) if center[j] else None,bool(touch[j])))
    return rows


def _recorded():
    """Use actual eye/up vectors separately from deck probes. Never infer a live verdict."""
    from field import ROOT
    seen=[]
    poses=ROOT/'fern-lab/ForestNight/report.json'
    if poses.is_file():
        for q in json.loads(poses.read_text())['captures']:
            if 'eye' in q:
                seen.append(('ForestNight/'+q['name'],q,False))
    for name in ('Comparison','Revisit'):
        p=REVIEW/'Ridgeway/Camera'/(name+'.json')
        if p.is_file():
            for q in json.loads(p.read_text())['views']:
                seen.append((name+'/'+q['image'],q['lens'],q['target_inferred']))
    for _,q,_ in seen:
        if abs(q.get('fov',q.get('vertical_fov'))-FOV)>.001 or abs(q['aspect']-ASPECT)>.001:
            raise ValueError('Unexpected recorded lens')
        if q.get('near',NEAR)!=NEAR:
            raise ValueError('Unexpected clipping distance')
    return seen


def _counts():
    return dict(poses=0,axis=0,solid_axis=0,near=0,solid_near=0)


def analyze(variant,archive=None,*,apply_repairs=False,stress=True,recorded=True):
    """Scan the installed Fern stage, a supplied A01 ARC, or an in-memory repair."""
    from field import ROOT
    if variant not in ('day','night','sync'):
        raise ValueError('Expected day, night or sync')
    light='d' if variant=='day' else 'n'
    path=Path(archive) if archive else ROOT/('fern-field-'+variant)/'mods/Connected Frontier/romfs/nativeNX'/('arc/stage/m01'+light)/'a01.arc'
    source=(REVIEW/'Routes.json').read_bytes()
    routes=json.loads(source)
    stats={}
    def transform(blob):
        stats['input_mod']=sha256(blob).hexdigest()
        if apply_repairs:
            import canopy_camera, canopy_pass
            blob,stats['camp']=canopy_camera.patch(blob,variant)
            blob,stats['pass']=canopy_pass.patch(blob,variant)
        stats['output_mod']=sha256(blob).hexdigest()
        return blob
    if len(routes['origins'])!=12:
        raise ValueError('Missing room origin')
    deck,tri,meshes,faces,layers=_scene(path,light=='n',routes['origins'],transform)
    if not np.isfinite(tri).all():
        raise ValueError('Nonfinite scenery')
    low,high=tri.min(1),tri.max(1)
    tiles=_tiles(low,high)
    totals,by_route,events={}, {}, []
    used={}
    def batch(key,labels,eye,target,up=(0,1,0)):
        mode,direction,yaw=key
        total=totals.setdefault(mode,_counts())
        total['poses']+=len(labels)
        for route,count in Counter(item[0] for item in labels).items():
            by_route.setdefault(route,{}).setdefault(mode,_counts())['poses']+=count
        seen={}
        for p,idx,front,depth,touch in _trace(tri,low,high,tiles,eye,target,up):
            q=layers[meshes[idx]]
            used[q['id']]=q
            if p not in seen:
                route,panel,t,u=labels[p]
                row=dict(route=route,mode=mode,eye=eye[p].round(3).tolist(),
                         target=target[p].round(3).tolist(),hits=[])
                if mode=='recorded':
                    row.update(image=panel,target_inferred=t)
                else:
                    row.update(panel=panel,along=t,lateral=u,direction=direction,yaw=yaw)
                seen[p]=row
            solid=q['solid'] and q['visible'] and (front or q['raster']=='RSMeshCN')
            seen[p]['hits'].append(dict(mesh=q['id'],face=int(faces[idx]),front=front,solid=solid,
                                        depth=round(depth,3) if depth is not None else None,near=touch))
        for p,row in sorted(seen.items()):
            marks=set()
            for hit in row['hits']:
                for kind,ok in (('axis',hit['depth'] is not None),('near',hit['near'])):
                    if ok:
                        marks.add(kind)
                        if hit['solid']:marks.add('solid_'+kind)
            for k in marks:
                total[k]+=1
                by_route[row['route']][mode][k]+=1
            events.append(row)
    for key,labels,eye,target in _views(deck,routes['paths'],stress):
        batch(key,labels,eye,target)
    poses=_recorded() if recorded else []
    if poses:
        arrays=[np.array([q[name] for _,q,_ in poses]) for name in ('eye','target','up')]
        batch(('recorded',None,None),[('archived',image,inferred,None) for image,q,inferred in poses],*arrays)
    return dict(variant=variant,archive_sha256=sha256(path.read_bytes()).hexdigest(),
                routes_sha256=sha256(source).hexdigest(),rooms=12,route_count=len(routes['paths']),
                triangles=len(tri),region='All static room models. IDs are zero-based area/slot and decoded face.',
                limits='Each count is a pose, including all candidate layers. Axis and near are two-sided. '
                       'Solid counts use BSSolid depth-writing, alpha mode zero and front faces or RSMeshCN. '
                       'No pixel alpha, camera avoidance, moving objects or animation are simulated. '
                       'Feet are on the actual packed deck, not a guarantee of attainable camera poses. '
                       'Recorded poses replay prior lenses on this stage, not new in-game captures.',
                assumptions=dict(boom=BOOM,focus_height=HEIGHT,near=NEAR,vertical_fov=FOV,aspect=ASPECT,
                                 pitch=PITCH,turns=[-30,30],low_pitch=0,lateral_fraction=[.15,.5,.85],
                                 sample='Every joint and half-panel, both sides of the drop, looking both ways.',
                                 near_plane='Exact rectangle at depth 16, not a swept boom or pyramid.'),
                model=stats,counts=totals,by_route=by_route,layers=used,contacts=events)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',choices=['day','night','sync'],required=True)
    p.add_argument('--archive',type=Path,help='Override the primary a01.arc path')
    p.add_argument('--apply-repairs',action='store_true',help='Replay the two geometry patches in memory on a Fern ARC')
    p.add_argument('--no-stress',action='store_true',help='Omit the zero-degree lower camera')
    p.add_argument('--no-recorded',action='store_true',help='Skip optional earlier lens measurements')
    p.add_argument('--output',type=Path,help='Create a new JSON report. Existing files are never overwritten.')
    args=p.parse_args()
    data=analyze(args.stage,args.archive,apply_repairs=args.apply_repairs,
                 stress=not args.no_stress,recorded=not args.no_recorded)
    if args.output:
        with args.output.open('x',encoding='utf-8') as f:
            json.dump(data,f,indent=2,allow_nan=False)
    print(json.dumps(data['counts'],indent=2))


if __name__=='__main__':
    main()
