"""Audit floor selection in the recorded 2–6 approach before terrain correction."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from check_views import scene_faces
from field import ROOT, ROOMS, MOD, entries, mod, nearest, origins, path, sbc, surface

REVIEW=Path(__file__).resolve().parents[2]/'Review/Expedition'
TRACE=REVIEW/'Drift/Release'
BACKUP=ROOT/'before-height'
ART=ROOT/'frontier-night/mods/Connected Frontier/romfs/nativeNX/arc/stage/m01n/a01.arc'


def sha(filename):
    with filename.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def collision(archive,key):
    data=next(b for n,t,b in archive if t==sbc.T_SBC and 'm01a01d' in n and n.endswith(key))
    obj=sbc.parse(data)
    idx=np.frombuffer(obj['tris'],'<u2').reshape(-1,16)
    v=np.frombuffer(obj['verts'],'<f4').reshape(-1,4)[:,:3].astype(float)
    # The stitcher concatenates each room's native groups in order.
    bounds=np.cumsum([len(surface(r,key)[2])//32 for r in ROOMS])
    return v[idx[:,6:9]],idx[:,9],np.searchsorted(bounds,idx[:,9],side='right')


def visuals():
    parts=[]
    labels=[]
    for n,t,blob in entries(ART):
        if t!=MOD:continue
        room=next((i for i in ROOMS if n.endswith(f'm01a{i:02}n')),None)
        if room is None:continue
        m=mod.parse(blob)
        for index,mesh in enumerate(m['mesh_list']):
            if mesh['alpha']:continue
            tri=scene_faces(dict(m,mesh_list=[mesh]),0)+origins[room]
            inside=(tri.min(1)<=[21000,2500,-800]).all(1)&(tri.max(1)>=[12000,-1500,-7000]).all(1)
            if not inside.any():continue
            parts.append(tri[inside])
            labels.extend([(room,index,m['material_names'][mesh['material']])]*int(inside.sum()))
    return np.concatenate(parts),labels


def vertical(tri,up):
    a,b,c=tri.transpose(1,0,2)
    u=b-a
    v=c-a
    det=u[:,0]*v[:,2]-u[:,2]*v[:,0]
    use=det<-.1 if up else abs(det)>.1
    div=np.where(use,det,1.)
    def sample(x,z):
        dx=x-a[:,0]
        dz=z-a[:,2]
        p=(v[:,2]*dx-v[:,0]*dz)/div
        q=(u[:,0]*dz-u[:,2]*dx)/div
        ids=np.flatnonzero(use&(p>=-.0001)&(q>=-.0001)&(p+q<=1.0001))
        return [(float(a[i,1]+u[i,1]*p[i]+v[i,1]*q[i]),int(i)) for i in ids]
    return sample


def wall_at(walls,x,y,z):
    # Cross section 75 units above the sampled floor. Report proximity only.
    tri,groups,rooms=walls
    y+=75
    ids=np.flatnonzero((tri[:,:,1].min(1)<=y)&(tri[:,:,1].max(1)>y))
    t=tri[ids]
    a,b=t,np.roll(t,1,axis=1)
    mask=(a[:,:,1]<=y)!=(b[:,:,1]<=y)
    a,b=a[mask],b[mask]
    v=b-a
    pts=a+v*((y-a[:,1])/v[:,1])[:,None]
    A,B=pts[:,[0,2]].reshape(-1,2,2).transpose(1,0,2)
    V=B-A
    d=[x,z]-A
    k=np.clip((d*V).sum(1)/np.maximum((V*V).sum(1),1.e-8),0,1)
    gap=np.linalg.norm(d-V*k[:,None],axis=1)
    i=gap.argmin()
    f=ids[i]
    return dict(face=int(f),group=int(groups[f]),group_room=int(rooms[f]),xz_gap=round(float(gap[i]),1))


def records():
    # The guest log includes both the exact owner message and the guest's
    # local actor at receipt. The two positions can differ in time.
    sent={}
    for l in (TRACE/'HunterA.txt').read_text().splitlines():
        if '[field-track] sent ' in l and '19:21:05.000'<=l[1:13]<'19:21:14.500':
            sent[int(l.split()[3])]=(l[1:13],list(map(int,l.split()[7:10])))
    for l in (TRACE/'HunterB.txt').read_text().splitlines():
        if '[field-track] used ' not in l:continue
        words=l.split()
        seq=int(words[3])
        if seq not in sent:continue
        time,p=sent[seq]
        assert list(map(int,words[7:10]))==p
        yield seq,time,p,list(map(int,words[12:15]))


def survey():
    backing=BACKUP/'Night.arc'
    info=json.loads((TRACE/'Build.json').read_text())
    old=json.loads((BACKUP/'Night-Archive checks.json').read_text())
    assert sha(ART)==old['sha256']==info['stage']
    assert sha(backing)==old['map_sha256']==info['collision']
    archive=entries(backing)
    tri,groups,rooms=collision(archive,'g00')
    walls=collision(archive,'w00')
    model,labels=visuals()
    ground=vertical(tri,True)
    visual=vertical(model,False)
    first_deck=len(tri)-old['matched_trail_triangles']
    route,width=path(2,6)
    with (REVIEW/'Traversal/Route samples.csv').open() as fp:
        samples=np.array([[float(r[k]) for k in 'xyz'] for r in csv.DictReader(fp)])
    def point(p):
        x,y,z=p
        hits=visual(x,z)
        floors=[]
        for h,f in ground(x,z):
            d,mesh_y,i=min(((abs(a-h),a,j) for a,j in hits),default=(None,None,None))
            mesh=None
            if i is not None:
                room,index,material=labels[i]
                mesh=dict(room=room,index=index,material=material,y=round(mesh_y,1),gap=round(d,1))
            layer='deck' if f>=first_deck else int(rooms[f])
            floors.append(dict(face=f,layer=layer,group=int(groups[f]),y=round(h,2),
                               nearest_opaque=mesh,wall=wall_at(walls,x,h,z)))
        hit=min(floors,key=lambda f:abs(f['y']-y))
        return dict(xyz=p,layer=hit['layer'],gap=round(abs(hit['y']-y),2),floors=floors)
    rows=[]
    for seq,t,p,q in records():
        a,b=point(p),point(q)
        dist,level,_,_=nearest(np.array([p]),route)
        xz=np.linalg.norm((samples-p)[:,[0,2]],axis=1)
        rows.append(dict(sequence=seq,time=t,host=a,guest=b,trail_distance=round(float(dist[0]),1),
                         trail_y=round(float(level[0]),1),nearest_recorded_walk_xz=round(float(xz.min()),1),
                         vertical_gap=abs(p[1]-q[1]),horizontal_gap=round(float(np.hypot(p[0]-q[0],p[2]-q[2])),1)))
    window=[r for r in rows if '19:21:06.000'<=r['time']<'19:21:12.000']
    split=[r for r in window if r['host']['layer']!=r['guest']['layer']]
    floors=[f for r in window for f in r['host']['floors']]
    coverage={}
    for layer in (2,6):
        subset=[f for f in floors if f['layer']==layer]
        coverage[str(layer)]=dict(samples=len(subset),faces=sorted({f['face'] for f in subset}),
            within_50=sum(bool(f['nearest_opaque'] and f['nearest_opaque']['gap']<=50) for f in subset))
    summary=dict(samples=len(window),different_layers=len(split),coverage=coverage,
        largest_vertical_gap=max(r['vertical_gap'] for r in split),
        largest_floor_error=max(r[k]['gap'] for r in window for k in ('host','guest')),
        smallest_split_distance_from_route=min(r['trail_distance'] for r in split),
        nearest_recorded_walk_xz=min(r['nearest_recorded_walk_xz'] for r in split),half_width=width)
    assert len(rows)==80 and len(window)==51 and len(split)==25
    assert summary['largest_floor_error']<1 and coverage['2']['within_50']==0
    return dict(collision=info['collision'],art=info['stage'],
        scope='Release marker pairs. Summary covers 19:21:06 through 19:21:12 exclusive. Context extends before and after.',
        method='Upward g00 triangles and two-sided opaque render intersections at the same XZ. Wall distances use a horizontal slice at floor + 75. Proximity alone does not establish accessibility. Group room on a generated wall can denote its material donor.',
        summary=summary,records=rows)


if __name__=='__main__':
    result=survey()
    destination=REVIEW/'Height/Surface survey.json'
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(result,indent=2)+'\n')
    print(result['summary'])
