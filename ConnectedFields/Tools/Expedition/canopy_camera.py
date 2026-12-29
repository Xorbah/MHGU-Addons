"""Transfer the reviewed camp shoulder and underlay to the packed Fern A01 MOD.

patch(blob, variant) returns (bytes, stats). verify(before, after, variant)
reopens both models and checks the geometry and camera. survey(variant) also
reads all installed companion rooms and the independent packed g00 floor.
Only the standalone survey pins archive hashes. No files are written.
"""
from hashlib import sha256
import json
from math import asin, cos, degrees, radians, sin
import re

import numpy as np

from field import MOD, ROOT, entries, mod, origins
from verify_cairn_camp import ROM, cameras, clearance, ground, loaded, nearby
from verify_summit_camera import FEET, poses, sweep


STAGES = {
    'day': '3379a0b381bdedf57021cb5552260d1cfb51d91ea78358123c520f92517dbaae',
    'night': '366150e63f4922423b21a070d679a5c3b567aee4c037e20fd373a33962316a43',
    'sync': '66786d9489b6e477cd7396793522b1dcaa7d6bece6a8b135bb02baa976d55316',
}
GROUND = '9742d1f57a011b392f408067a20bf93900d66c089894a179b897d2d19e1f56fc'

# Surveyed XYZ and absolute target Y. The first four are the shoulder
# outside the deck. The last two share XZ with the deck but lie below it.
BENCH = ((-1431.6355, -133.6268, 5369.1274, -215),
         (-1284.6219, -184., 4879.4062, -236),
         (-793.2305, -141.2728, 5592.5693, -212),
         (-641.2431, -184., 5094.2949, -223))
FAN = ((-2437.24, 753.1957, 3828.2097, -395),
       (-1686.8575, 472.9432, 4523.9487, -395),
       (-1311.6663, 310.2717, 4871.8184, -395),
       (-1124.0707, 295.8893, 5045.7529, -395),
       (-1106.0575, -261.4853, 5882.7158, -395))
SKIRT = ((-715.6183, -162., 5619.7334, -206), (-547.4216, -193., 5125.6313, -218))
# Relative slot, number of vertices, surveyed posts and multiplicity per post.
# Fern's last two layers are overlays laid exactly 1.6 above the base mesh.
PARTS = {1: (10800, BENCH, (6,3,6,3)), 8: (10800, BENCH, (6,3,6,3)),
         17: (16500, FAN, (3,4,5,5,3)), 20: (26400, SKIRT, (6,4)),
         49: (30171, BENCH, (3,1,6,3)), 51: (7767, FAN, (1,1,1,1,1))}


def _require(condition, why):
    if not condition:
        raise ValueError(why)


def _model(blob, variant):
    _require(variant in STAGES, 'Expected day, night or sync')
    deck = 63 if variant == 'day' else 72
    m = mod.parse(blob)
    _require(m['version'] == 0xd4 and m['meshes'] >= deck+53 and
             m['mesh_list'][deck]['numVertices'] == 7572, 'Expected a dressed Fern Area 1 model')
    return m, deck


def _view(blob, model, deck, rel):
    q = model['mesh_list'][deck+rel]
    count, stride = PARTS[rel][0], q['stride']
    _require(q['numVertices'] == count and stride in (28,32) and not q['vertexStart']
             and q['prim'] == 4 and (q['numIndices']+1)%4 == 0, f'Unexpected layout in {deck+rel}')
    first = model['offsets']['vb']+q['streamOff']
    v = np.ndarray((count,3), '<f4', buffer=blob, offset=first, strides=(stride,4))
    n = np.ndarray(v.shape, 'i1', buffer=blob, offset=first+12, strides=(stride,1))
    ix = np.frombuffer(model['ib'], '<u2', count=q['numIndices']+1,
                       offset=q['indexStart']*2).reshape(-1,4)
    _require(np.all(ix[:,3] == 65535) and ix[:,:3].max() < count and
             np.isfinite(v).all(), f'Invalid mesh data in {deck+rel}')
    return v, n, ix[:,:3].astype(np.intp), first, stride


def _selection(v, rel, seated):
    _, posts, multiplicity = PARTS[rel]
    offset = 1.6 if rel in (49,51) else 0.
    selected = np.zeros(len(v),bool)
    target = v[:,1].copy()
    for (x,y,z,dest), count in zip(posts, multiplicity, strict=True):
        hit = (abs(v[:,0]-x)<.002) & (abs(v[:,2]-z)<.002)
        _require(hit.sum()==count and len(np.unique(v[hit],axis=0))==1 and
                 np.all(abs(v[hit,1]-((dest if seated else y)+offset)) < .002),
                 f'Unrecognized corner at {x},{z} in relative slot {rel}')
        selected |= hit
        target[hit] = dest+offset
    return selected, target


def _unit(tri):
    a,b,c = tri.astype(float).transpose(1,0,2)
    n = np.cross(b-a,c-a)
    lengths = np.linalg.norm(n,axis=1)
    _require(np.all(lengths>1.e-5),'Degenerate triangle')
    return n / lengths[:,None]


def _encoded(tri):
    return np.repeat(np.rint(_unit(tri)*127).astype('i1')[:,None,:],3,axis=1)


def patch(blob, variant):
    m, deck = _model(blob,variant)
    out = bytearray(blob)
    for rel in PARTS:
        v,n,ix,_,_ = _view(out,m,deck,rel)
        selected,target = _selection(v,rel,variant=='sync')
        if variant=='sync':
            continue
        faces = ix[selected[ix].any(1)]
        v[:,1] = target
        if rel in (1,8,49):
            n[faces] = _encoded(v[faces])
    after = bytes(out)
    return after, _geometry(blob,after,variant)


def _geometry(before, after, variant):
    """Independently check the full byte delta, both sides, and stationary seams."""
    a, deck = _model(before,variant)
    b, _ = _model(after,variant)
    _require(len(before)==len(after) and a['ib']==b['ib'] and a['mesh_list']==b['mesh_list'],
             'Changed indices, mesh records, material bindings or model size')
    allowed = np.zeros(len(before),bool)
    panels = {}
    for rel in PARTS:
        v,n,ix,start,stride = _view(before,a,deck,rel)
        w,k,_,_,_ = _view(after,b,deck,rel)
        selected,target = _selection(v,rel,variant=='sync')
        _selection(w,rel,True)
        _require(np.array_equal(w[:,1],target) and np.all(w[:,1]<=v[:,1]) and
                 np.array_equal(w.min(0),v.min(0)) and np.array_equal(w.max(0),v.max(0)),
                 f'Unexpected height or envelope in {deck+rel}')
        faces = ix[selected[ix].any(1)]
        left,right = v[faces],w[faces]
        alignment = (_unit(left)*_unit(right)).sum(1)
        _require(np.all(alignment>.68),f'Folded face in {deck+rel}')
        moved = v[:,1]!=w[:,1]
        if rel in (1,8,49):
            _require(np.array_equal(n[faces],_encoded(left)) and np.array_equal(k[faces],_encoded(right)),
                     f'Incorrect slope normal in {deck+rel}')
            allowed[start+stride*faces[:,:,None]+np.arange(12,15)] = True
        else:
            _require(np.all(k[faces]==[0,127,0]),f'Unexpected backing normal in {deck+rel}')
        allowed[start+stride*np.flatnonzero(moved)[:,None]+np.arange(4,8)] = True
        panels[str(deck+rel)] = dict(vertices=int(moved.sum()), faces=int(moved[ix].any(1).sum()),
                                     minimum_normal_dot=round(float(alignment.min()),6))
    diff = np.frombuffer(before,'u1')!=np.frombuffer(after,'u1')
    _require(not np.any(diff & ~allowed),'Changed protected bytes outside camp Y / slope normals')
    _require(bool(diff.any())==(variant!='sync'),'Unexpected change to the repaired sync model')
    bench,reverse,skirt = [loaded(b,deck+rel) for rel in (1,8,20)]
    _require(np.array_equal(bench[100:126],reverse[136:162,::-1]) and
             np.array_equal(skirt[10:14],skirt[4410:4414,::-1]),'Broken reverse-facing seam')
    walk = loaded(b,deck)
    _require(len(walk)==2524 and all((walk==p).all(2).any() for p in bench[120,:2]),
             'Detached deck seam')
    gap = clearance(bench,skirt)
    _require(gap['minimum_vertical_gap']>=8.999,'Backing breaks through shoulder')
    return dict(variant=variant,changed_bytes=int(diff.sum()),panels=panels,
                moved_vertices=sum(p['vertices'] for p in panels.values()),
                affected_faces=sum(p['faces'] for p in panels.values()),deck_triangles=len(walk),
                backing=gap, native_changed=False, changed_posts=0 if variant=='sync' else 11)


def _scene(m, room):
    for i in range(len(m['mesh_list'])):
        here = nearby(loaded(m,i)+origins[room])
        if len(here):
            yield f'{room}/{i}', here


def _floor_gap(tri, point):
    """Signed vertical offset with the point strictly inside the projected face."""
    a,b,c = tri.transpose(1,0,2)
    cross = lambda p,q: p[:,0]*q[:,2]-p[:,2]*q[:,0]
    area = cross(b-a,c-a)
    good = abs(area)>1.e-6
    u = cross(point-a,c-a)/np.where(good,area,1.)
    v = cross(b-a,point-a)/np.where(good,area,1.)
    inside = good & (u>=0) & (v>=0) & (u+v<=1)
    y = a[:,1]+u*(b-a)[:,1]+v*(c-a)[:,1]
    _require(inside.any(),'No collision face below the low-angle test point')
    return round(float(min((point[1]-y[inside]).tolist(),key=abs)),4)


def _corners(layers, floor):
    yaw = radians(12)
    views = [x for d in range(300,701,50) for x in
             poses(FEET,(sin(yaw),0.,-cos(yaw)),[d],
                   [degrees(asin(-drop/d)) for drop in (20.,40.)])]
    checked = sweep(layers,views)
    contacts = []
    for key,eye,_,quad in views:
        center,parts = checked[key]
        if not parts:
            continue
        _require(not center and key[0]==1 and abs(eye[1]-(FEET[1][1]+60))<.001,
                 'Unexpected 12-degree camera obstruction')
        row = dict(approach=key[0],distance=key[1],eye_above_feet=60,parts=parts)
        if floor is not None:
            row['eye_clearance'] = _floor_gap(floor,eye)
            row['lower_right_clearance'] = _floor_gap(floor,quad[1])
            _require(row['eye_clearance']>0 and row['lower_right_clearance']<0 and
                     'ground_collision' in parts,'The confirmed contact with walkable ground changed')
        contacts.append(row)
    _require([r['distance'] for r in contacts]==[600,650,700],'Unexpected residual contacts')
    return contacts


def _sweep(layers):
    sweeps = cameras(layers)
    totals = {key:sum(s[key] for s in sweeps.values()) for key in ('poses','center','volume')}
    return dict(**totals,sweeps=sweeps)


def camera(blob, variant, *, background=(), floor=None):
    """Check a finished A01 MOD, including any later projected trail detail."""
    if not __debug__:
        raise RuntimeError('Keep assertions enabled for the underlying geometry readers')
    m,deck = _model(blob,variant)
    current = list(background)
    if floor is not None:
        current.append(('ground_collision',floor))
    current.extend(_scene(m,1))
    new = _sweep(current)
    contacts = _corners(current,floor)
    gravel = {13,24,113} if variant=='day' else {46,63,122}
    expected = {f'1/{i}' for i in gravel}
    if floor is not None:
        expected.add('ground_collision')
    # Newly added overlays can also meet an already blocked corner. Report
    # these by name for the caller's separate reprojection check.
    appended = {f'1/{i}' for i in range(deck+53,m['meshes'])}
    _require(all(set(r['parts'])-appended==expected for r in contacts),
             'Unexpected original surface at a known floor corner')
    _require(new['poses']==172 and new['center']==0 and new['volume']==3,
             'Camera still obstructed outside the known floor contacts')
    return dict(after=new,low_12deg_contacts=contacts,floor_checked=floor is not None,
                other_rooms_checked=bool(background),
                additional_corner_layers=sorted(set().union(*(r['parts'] for r in contacts)) & appended),
                scope='Two-sided static intersection of the center segment and 36 x 28 '
                      'clearance pyramid. No camera response or visible pixels inferred.')


def verify(before, after, variant, *, background=(), floor=None):
    """Verify just this MOD by default. survey() also includes all static rooms and g00."""
    result = _geometry(before,after,variant)
    report = camera(after,variant,background=background,floor=floor)
    if before!=after:
        common = list(background)
        if floor is not None:
            common.append(('ground_collision',floor))
        report['before'] = _sweep(common+list(_scene(mod.parse(before),1)))
    else:
        report['before'] = report['after']
    result['camera'] = report
    return result


def installed(variant):
    """Read the immutable Fern archive. Consumers may instead supply their edited MOD."""
    folder = ROOT/('fern-field-'+variant)
    suffix = 'd' if variant=='day' else 'n'
    path = folder/ROM/('arc/stage/m01'+suffix)/'a01.arc'
    _require(sha256(path.read_bytes()).hexdigest()==STAGES[variant], 'Unrecognized installed stage')
    base = None
    others = []
    rooms = set()
    for name,kind,data in entries(path):
        match = re.search(r'm01a(\d\d)'+suffix+'$',name)
        if kind!=MOD or not match:
            continue
        room = int(match[1])
        _require(room not in rooms,'Duplicate static room model')
        rooms.add(room)
        if room==1:
            base = data
        else:
            others.extend(_scene(mod.parse(data),room))
    _require(rooms==set(range(12)) and base is not None,'Incomplete static room set')
    floor,digest = ground(folder)
    _require(digest==GROUND,'Unexpected walking collision archive')
    return base,others,nearby(floor)


def survey(variant):
    before,others,floor = installed(variant)
    after,_ = patch(before,variant)
    result = verify(before,after,variant,background=others,floor=floor)
    result.update(installed_stage=STAGES[variant],collision_sha256=GROUND,
                  source_mod=sha256(before).hexdigest(),candidate_mod=sha256(after).hexdigest(),
                  static_rooms=12)
    return result


if __name__=='__main__':
    print(json.dumps({k:survey(k) for k in STAGES},indent=2,allow_nan=False))
