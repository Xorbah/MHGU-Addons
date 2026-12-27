"""Compare packed scenery along modeled follow-camera lines. No live game access."""
from collections import Counter
import json
from math import asin, cos, degrees, radians, sin
from pathlib import Path
import re
import sys

import numpy as np
from conversion_camera import volume, intersects

OUT = Path(__file__).resolve().parents[2]/'Review/Expedition/Summit'
FEET = [(-500,-262,4335),(-600,-249,4770)]
FORWARD = (.242,0.,-.970)


def poses(feet,forward,distances,pitches,focus_height=100.,half=(18.,14.)):
    """Sample a boom behind the subject. Positive pitch raises the camera."""
    f = np.array(forward,float)
    if f[1] or not np.isfinite(f).all() or not np.linalg.norm(f):
        raise ValueError('Expected a finite horizontal direction')
    f /= np.linalg.norm(f)
    up = np.array([0.,1.,0.])
    right = np.cross(f,up)
    for index,point in enumerate(feet):
        target = np.array(point,float)+up*focus_height
        for d in distances:
            for pitch in pitches:
                a = radians(pitch)
                center = target+d*(sin(a)*up-cos(a)*f)
                vertical = cos(a)*up+sin(a)*f
                quad = np.array([center+sx*half[0]*right+sy*half[1]*vertical
                                 for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))])
                yield (index,d,pitch),center,target,quad


def rays(tris,eye,target):
    """Two-sided segment/face intersections. Coplanar contact is a volume test."""
    a,b,c = tris.transpose(1,0,2)
    e,f,v = b-a,c-a,target-eye
    h = np.cross(v,f)
    dot = lambda x,y: np.einsum('ij,ij->i',x,y)
    det = dot(e,h)
    valid = abs(det)>1.e-8
    scale = np.where(valid,det,1.)
    s = eye-a
    q = np.cross(s,e)
    u,w,t = dot(s,h)/scale, (q@v)/scale, dot(f,q)/scale
    return valid & (u>=-1.e-9) & (w>=-1.e-9) & (u+w<=1.000000001) & (t>=0) & (t<=1)


def sweep(layers,views):
    """layers maps part names to packed world-space triangles, shape (n,3,3)."""
    views = list(views)
    limits = np.vstack([np.vstack((q,t)) for _,_,t,q in views])
    low,high = limits.min(0),limits.max(0)
    selected = {}
    for name,tris in layers:
        if not np.isfinite(tris).all():
            raise ValueError(f'Invalid vertices in {name}')
        hit = ((tris.max(1)>=low-1.e-6)&(tris.min(1)<=high+1.e-6)).all(1)
        subset = tris[hit].astype(float)
        if len(subset):
            a,b,c = subset.transpose(1,0,2)
            good = np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-6
            if good.any():
                selected[name] = subset[good]
    result = {}
    for key,eye,target,quad in views:
        box = np.vstack((quad,target))
        lo,hi = box.min(0),box.max(0)
        planes = volume(quad.tolist(),target.tolist())
        line,clearance = [],[]
        for name,tris in selected.items():
            local = tris[((tris.max(1)>=lo-1.e-6)&(tris.min(1)<=hi+1.e-6)).all(1)]
            if not len(local):
                continue
            if rays(local,eye,target).any():
                line.append(name)
            if any(intersects(planes,face) for face in local.tolist()):
                clearance.append(name)
        assert set(line)<=set(clearance)
        result[key] = (line,clearance)
    return result


def summarize(layers,views):
    samples = sweep(layers,views)
    records = [[*key,round(float(eye[1]),2),*samples[key]] for key,eye,_,_ in views]
    totals = {}
    for column,label in enumerate(('centerline','volume')):
        sets = [v[column] for v in samples.values()]
        totals[label] = dict(by_part=dict(Counter(name for names in sets for name in names)),
            old_fan=sum('old_fan' in s for s in sets),new_fan=sum('new_fan' in s for s in sets),
            native=sum(any(k.startswith('native/') for k in s) for s in sets),
            other_added=sum(any(k.startswith('added/') for k in s) for s in sets),
            any_before=sum(bool(set(s)-{'new_fan'}) for s in sets),
            any_after=sum(bool(set(s)-{'old_fan'}) for s in sets))
    return dict(samples=len(records),totals=totals,rows=records)


def check():
    from field import GAME,MOD,ROOT,entries,mod,origins
    from check_views import scene_faces
    from verify_pond import ART,AFTER
    from build_duet import digest
    camp = json.loads((OUT/'Camp.json').read_text())
    paths = [AFTER/ART,ROOT/'summit-night'/ART]
    assert list(map(digest,paths))==[camp['source'],camp['stage']]
    packed = [entries(p) for p in paths]
    changes = [i for i,(a,b) in enumerate(zip(*packed,strict=True)) if a!=b]
    i, = changes
    assert packed[0][i][:2]==packed[1][i][:2] and packed[0][i][0].endswith('m01a01n')
    old,new = (mod.parse(rows[i][2]) for rows in packed)
    native, = [mod.parse(b) for n,t,b in entries(GAME/'arc/stage/m01n/a01.arc')
               if t==MOD and n.endswith('m01a01n')]
    count = len(native['mesh_list'])
    changed = int(camp['mesh'])
    assert old['ib']==new['ib'] and len(old['vb'])==len(new['vb']) and changed>=count
    assert all(a['raw']==b['raw'] for a,b in zip(old['mesh_list'],new['mesh_list'],strict=True))
    mesh = old['mesh_list'][changed]
    start = mesh['streamOff']+mesh['stride']*mesh['vertexStart']
    diff = np.flatnonzero(np.frombuffer(old['vb'],'u1')!=np.frombuffer(new['vb'],'u1'))-start
    assert len(diff) and min(diff)>=0 and max(diff)<mesh['stride']*mesh['numVertices']
    assert np.all((diff%mesh['stride']>=4)&(diff%mesh['stride']<8))
    def faces(model,j,area):
        return scene_faces(dict(model,mesh_list=[model['mesh_list'][j]]),0)+origins[area]
    def background():
        for n,t,blob in packed[0]:
            match = re.search(r'm01a(\d\d)n$',n)
            if not match or t!=MOD:
                continue
            room = int(match[1])
            model = old if room==1 else mod.parse(blob)
            for j in range(len(model['mesh_list'])):
                if room==1 and j==changed:
                    continue
                kind = 'added' if room==1 and j>=count else 'native'
                yield f'{kind}/{room}/{j}',faces(model,j,room)
    a,b = [faces(model,changed,1) for model in (old,new)]
    altered = int((a!=b).any((1,2)).sum())
    assert altered==camp['adjusted_faces'] and np.all(a[:,:,1]>=b[:,:,1])
    distances = list(range(300,701,100))
    pitches = [0,10,20,30]
    views = list(poses(FEET,FORWARD,distances,pitches))
    layers = list(background())
    layers.extend([('old_fan',a),('new_fan',b)])
    normal = summarize(layers,views)
    # Keep focus and 3D boom length fixed. This sensitivity pass deliberately
    # lowers the camera towards the uphill floor without simulating collision.
    low_views = [view for d in distances for view in
                 poses(FEET,FORWARD,[d],[degrees(asin(-drop/d)) for drop in (20.,40.)])]
    low = summarize(layers,low_views)
    return dict(scope='Offline geometry sensitivity test for two recorded approaches. Modeled '
        'camera poses, not captured camera transforms. Static room meshes only. Two-sided '
        'intersections can include transparent, culled or inactive surfaces. No camera collision, '
        'foliage animation or actual screen visibility is inferred.',
        old_stage=camp['source'],new_stage=camp['stage'],changed_mesh=changed,
        changed_triangles=altered,unchanged_archive_entries=len(packed[0])-1,
        static_meshes=len(layers)-1,feet=FEET,forward=FORWARD,focus_above_feet=100,
        camera_half_extents=[18,14],distances=distances,pitches_deg=pitches,
        columns=['approach_index','distance','pitch_deg','eye_y','centerline_parts','volume_parts'],
        low_eye_sensitivity=dict(eye_above_feet=[80,60],**low),**normal)


if __name__=='__main__':
    result = check()
    if '--save' in sys.argv:
        (OUT/'Camera.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(main=result['totals'],low=result['low_eye_sensitivity']['totals']),indent=2))
