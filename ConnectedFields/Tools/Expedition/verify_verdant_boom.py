"""Replay Verdant's local camera limits against the packed Frontier scenery.

    python -B verify_verdant_boom.py --stage night --archive path/to/a01.arc

No game access or output files. The live camera buffer contains the native eye,
even when the rendered matrix is translated. Replay derives the effective eye
from that native vector. It cannot read a rendered pixel or confirm a callback.
"""
import argparse
from hashlib import sha256
import json
from math import asin, cos, degrees, radians, sin
import os
from pathlib import Path

for _thread in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[_thread] = '1'
import numpy as np
import canopy_sightlines as cs


# Focus XYZ, horizontal direction from focus to camera, inner/outer radii, cap.
ZONES = (
    (37262,719,-11756,-.91,-.42,340,800,355),
    (51070,46,5640,-.333,.943,375,905,183),
    (51140,-3559,-5880,-.982,-.19,545,1150,310),
    (30720,-212,21455,.676,.737,625,1080,185),
    (-600,-149,4770,-.242,.970,300,725,490),
)


def _smooth(x):
    x = np.clip(x,0.,1.)
    return x*x*(3.-2.*x)


def corrected(eye,target):
    """Model only the geometric part of the aligned, connected follow lens."""
    eye,target = np.asarray(eye,float),np.asarray(target,float)
    if eye.ndim!=2 or eye.shape[1]!=3 or target.shape!=eye.shape:
        raise ValueError('Expected paired n by 3 eyes and targets')
    if not (np.isfinite(eye).all() and np.isfinite(target).all()):
        raise ValueError('Nonfinite lens')
    dx,dy,dz = (eye-target).T
    h = np.hypot(dx,dz)
    r = np.hypot(h,dy)
    eligible = (h>=100)&(r>=175)&(r<=725)&(dy<.17*r)
    horizontal = np.where(eligible,h,1.)
    step = np.zeros_like(r)
    tilt = _smooth((.162-np.arctan2(dy,h))/.108)
    for x,y,z,u,v,inner,outer,cap in ZONES:
        d = np.hypot(target[:,0]-x,target[:,2]-z)
        dot = (dx*u+dz*v)/horizontal
        w = (_smooth((outer-d)/(outer-inner))*_smooth((dot-.53)/.36)
             *_smooth((420.-abs(target[:,1]-y))/205.))
        step = np.maximum(step,w*tilt*np.maximum(r-cap,0.))
    use = eligible & (step>.01)
    result = eye.copy()
    result[use] += (target[use]-eye[use])*(step[use]/r[use])[:,None]
    return result


def _count(geometry,eyes,targets,up=(0,1,0),*,variable=False):
    tri,lo,hi,tiles,mesh,faces,layers = geometry
    marks = np.zeros((len(eyes),4),bool)
    hits = {}
    for i,j,front,depth,touch in cs._trace(tri,lo,hi,tiles,eyes,targets,up,variable_boom=variable):
        layer = layers[mesh[j]]
        solid = layer['visible'] and layer['solid'] and (front or layer['raster']=='RSMeshCN')
        marks[i] |= (depth is not None,touch,solid and depth is not None,solid and touch)
        if solid:
            hits.setdefault(i,[]).append(dict(mesh=layer['id'],face=int(faces[j]),near=touch,
                                             depth=None if depth is None else round(depth,3)))
    totals = dict(zip(('axis','near','solid_axis','solid_near'),map(int,marks.sum(0))))
    return dict(poses=len(eyes),**totals,solid_poses=len(hits)),hits


def _add(total,parts):
    for k,v in parts.items():
        total[k] = total.get(k,0)+v


def _ordinary_and_low(geometry,deck,routes):
    normal = dict(changed=0)
    low = dict(before={},after={},changed=0,remaining=[])
    for mode,labels,eye,target in cs._views(deck,routes,True):
        adjusted = corrected(eye,target)
        changed = int(np.any(adjusted!=eye,axis=1).sum())
        original,_ = _count(geometry,eye,target)
        if mode[0]!='low':
            normal['changed'] += changed
            _add(normal,original)
            if changed:
                raise ValueError('A standard follow or turned eye changed')
            continue
        low['changed'] += changed
        _add(low['before'],original)
        final,hits = _count(geometry,adjusted,target,variable=True)
        _add(low['after'],final)
        for i,parts in hits.items():
            low['remaining'].append(dict(probe=list(labels[i]),direction=mode[1],hits=parts))
    if normal['poses']!=45774 or low['after']['poses']!=15258:
        raise ValueError('Incomplete standard or low camera sweep')
    return normal,low


def _camp_poses():
    from verify_summit_camera import poses, FEET, FORWARD
    distances = range(300,701,100)
    for name,height in (('normal',100.),('raised_focus',170.)):
        for k,eye,t,quad in poses(FEET,FORWARD,distances,[0,10,20,30],height):
            yield (name,*k),eye,t,quad
    for name,yaw,step in (('low',FORWARD,100),('low_12deg',(sin(radians(12)),0.,-cos(radians(12))),50),
                          ('low_16deg',(sin(radians(16)),0.,-cos(radians(16))),50)):
        for d in range(300,701,step):
            for k,eye,t,quad in poses(FEET,yaw,[d],[degrees(asin(-drop/d)) for drop in (20.,40.)]):
                yield (name,*k),eye,t,quad


def _camp(geometry,path):
    """Reconstruct the historical wider 36x28 clearance pyramid separately."""
    from verify_summit_camera import sweep
    tri,lo,hi,_,mesh,_,layers = geometry
    subset = np.flatnonzero(((hi>=[-2000,-650,3950]) & (lo<=[250,700,6000])).all(1))
    groups = [(layers[i]['id'],tri[subset[mesh[subset]==i]]) for i in np.unique(mesh[subset])]
    collision = None
    for p in path.parents:
        if p.name!='nativeNX':
            continue
        file = p/'loc/arc/stage/map_com/m01.arc'
        if file.is_file():
            from field import entries, sbc
            collision = sha256(file.read_bytes()).hexdigest()
            payload, = [b for n,t,b in entries(file) if t==sbc.T_SBC and n.endswith('m01a01d-a-g00')]
            obj = sbc.parse(payload)
            vertices = np.frombuffer(obj['verts'],'<f4').reshape(-1,4)[:,:3]
            indices = np.frombuffer(obj['tris'],'<u2').reshape(-1,16)[:,6:9].astype(int)
            for part in obj['parts']:
                _,_,start,count,offset,_ = part['pairs']
                indices[start:start+count] += offset
            groups.append(('ground_collision',vertices[indices].astype(float)))
        break
    views = list(_camp_poses())
    eye,target = (np.array([v[i] for v in views]) for i in (1,2))
    adjusted = corrected(eye,target)
    changed = np.any(adjusted!=eye,axis=1)
    if len(views)!=172 or np.any(changed & (np.linalg.norm(eye-target,axis=1)<=cs.BOOM+1e-6)):
        raise ValueError('Incomplete camp sweep or a short camp boom was altered')
    revised = [(k,new,t,quad+(new-e)) for (k,e,t,quad),new in zip(views,adjusted,strict=True)]
    def summarize(items):
        results = sweep(groups,items)
        contacts = [dict(pose=list(k),center=ax,volume=vol) for k,(ax,vol) in results.items() if ax or vol]
        return dict(poses=len(results),center=sum(bool(r['center']) for r in contacts),
                    volume=sum(bool(r['volume']) for r in contacts),contacts=contacts)
    return dict(changed=int(changed.sum()),floor_checked=collision is not None,collision_sha256=collision,
                before=summarize(views),after=summarize(revised),
                method='Two-sided center segment and 36 by 28 clearance pyramid, independent of the indexed sweep.')


# Only the two historical native lens fixtures are carried here. Each report
# digest identifies the original trial. Rows are name, frame, eye, focus, up.
# All use the checked 16:9 lens, vertical FOV 50 and near distance 16.
_CAPTURE_STAGE = '00b6cd53d052763e5016d1b30728d05c225654ceec647dd0823b0c800ed1c58e'
_TRIALS = {
    'VerdantLevel': (
        '777624d99f213da217c7535d13e34173e920698a318a3caf51364fdc5300c49b', (
        ('FiveBank', 1395, (36950.54296875, 716.7955322265625, -11893.888671875), (37262.81640625, 719.232421875, -11756.673828125), (-0.006540651433169842, 0.9999744892120361, -0.0028740018606185913)),
        ('SevenLip', 1521, (50889.10546875, 47.04991149902344, 6156.62548828125), (51053.51171875, 50.5732421875, 5695.0439453125), (-0.0024126372300088406, 0.9999741911888123, 0.006773639936000109)),
        ('SevenBank', 1679, (50923.125, 34.83543395996094, 6051.08349609375), (51087.53125, 38.640625, 5589.50390625), (-0.002605652203783393, 0.9999698400497437, 0.00731551181524992)),
        ('EightLeft', 1879, (50697.36328125, -3562.60595703125, -6362.9697265625), (51175.453125, -3558.80078125, -6255.6591796875), (-0.007577139884233475, 0.9999698996543884, -0.001700740889646113)),
        ('EightRight', 2034, (50852.76953125, -3560.724853515625, -5571.2001953125), (51103.87109375, -3558.7998046875, -5514.8251953125), (-0.00729832798242569, 0.9999720454216003, -0.0016385531052947044)),
        ('DropLip', 2245, (31269.4375, -228.7794952392578, 21483.296875), (30912.11328125, -225.115234375, 21148.025390625), (0.005453396122902632, 0.9999721050262451, 0.005116832442581654)),
    )),
    'VerdantZoom': (
        'a2fb87badee9f68cb5a64f49e46a61418910b3125a646a018989bfd74e215b71', (
        ('FiveBank', 1394, (36950.5, 717.0244750976562, -11894.12109375), (37262.81640625, 719.232421875, -11756.673828125), (-0.005922392010688782, 0.9999790787696838, -0.0026063844561576843)),
        ('SevenLip', 1521, (50888.96875, 47.37874984741211, 6156.58056640625), (51053.51171875, 50.5732421875, 5695.0439453125), (-0.002189258811995387, 0.9999788403511047, 0.0061407857574522495)),
        ('SevenBank', 1677, (50922.9921875, 35.164268493652344, 6051.03857421875), (51087.53125, 38.640625, 5589.50390625), (-0.0023823915980756283, 0.9999748468399048, 0.006682645529508591)),
        ('EightLeft', 1887, (50697.44140625, -3562.277099609375, -6363.3369140625), (51175.453125, -3558.80078125, -6255.6591796875), (-0.006921076215803623, 0.9999748468399048, -0.0015590534312650561)),
        ('EightRight', 2033, (50852.58203125, -3560.552734375, -5571.44580078125), (51103.87109375, -3558.7998046875, -5514.8251953125), (-0.0066385529935359955, 0.9999768733978271, -0.0014958027750253677)),
        ('DropLip', 2253, (31269.30859375, -228.59158325195312, 21483.43359375), (30912.11328125, -225.115234375, 21148.025390625), (0.005171889904886484, 0.9999748468399048, 0.00485643045976758)),
    )),
}


def _recorded(geometry,stage_sha):
    """Treat both trials as recorded native lenses, never as rendered eyes."""
    result = {}
    for profile,(fingerprint,rows) in _TRIALS.items():
        eye,target,up = (np.array([v[k] for v in rows]) for k in (2,3,4))
        adjusted = corrected(eye,target)
        before,native_hits = _count(geometry,eye,target,up,variable=True)
        after,effective_hits = _count(geometry,adjusted,target,up,variable=True)
        comparison = []
        for i,v in enumerate(rows):
            native = float(np.linalg.norm(eye[i]-target[i]))
            effective = float(np.linalg.norm(adjusted[i]-target[i]))
            if effective>native+.001:
                raise ValueError('Unexpected measured boom length')
            comparison.append(dict(name=v[0],frame=v[1],native_boom=round(native,3),
                                   modeled_boom=round(effective,3),native_hits=native_hits.get(i,[]),
                                   modeled_hits=effective_hits.get(i,[])))
        result[profile] = dict(report_sha256=fingerprint,
                               same_archive=_CAPTURE_STAGE==stage_sha,
                               native=before,modeled=after,views=comparison)
    return result


def check(key,path):
    """Read a day, night or sync A01 archive and return JSON-compatible evidence."""
    if key not in ('day','night','sync'):
        raise ValueError('Unknown stage variant')
    path = Path(path)
    if path.is_dir():
        path = path/'mods/Connected Frontier/romfs/nativeNX/arc/stage'/('m01d' if key=='day' else 'm01n')/'a01.arc'
    path = path.resolve(strict=True)
    route_blob = (cs.REVIEW/'Routes.json').read_bytes()
    routes = json.loads(route_blob)
    stage_sha = sha256(path.read_bytes()).hexdigest()
    deck,tri,mesh,faces,layers = cs._scene(path,key!='day',routes['origins'])
    if not np.isfinite(tri).all() or len(routes['origins'])!=12:
        raise ValueError('Missing or invalid static mesh data')
    lo,hi = tri.min(1),tri.max(1)
    geometry = tri,lo,hi,cs._tiles(lo,hi),mesh,faces,layers
    normal,low = _ordinary_and_low(geometry,deck,routes['paths'])
    return dict(variant=key,archive_sha256=stage_sha,routes_sha256=sha256(route_blob).hexdigest(),
                normal=normal,low=low,camp=_camp(geometry,path),measured=_recorded(geometry,stage_sha),
                limits='Static geometry only. Solid counts use visible front-facing opaque depth-writing '
                       'layers or uncullable opaque faces. Other counts include backfaces and alpha layers. '
                       'Lens replay uses recorded native camera vectors and an inferred rendered translation. '
                       'It assumes the live view passes the gameplay and matrix alignment guards.')


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--stage',choices=('day','night','sync'),required=True)
    cli.add_argument('--archive',required=True,type=Path)
    args = cli.parse_args()
    print(json.dumps(check(args.stage,args.archive),allow_nan=False,indent=2))
