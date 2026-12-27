"""Game-independent checks of exported camera clearance and reviewed captures."""
from math import isfinite, sqrt
from pathlib import Path
from struct import unpack

STATIONS = ('approach','left_shoulder','right_shoulder','far_turn','return_view')
EPS = 1e-6


def cases(stage):
    """Preserve physical gates even when two exits use the same arrival."""
    for g in stage['gates']:
        for light in sorted(stage['assets']):
            for station in STATIONS:
                yield (stage['stage'],light,g['origin'],g['index'],g['target'],g['variant'],station)


def _xyz(point):
    if len(point)!=3 or not all(type(x) in (int,float) and isfinite(x) for x in point):
        raise ValueError('A vertex needs three finite coordinates')
    return tuple(point)


def _sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def _dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def _normal(a,b,c):
    x,y,z = _sub(b,a)
    u,v,w = _sub(c,a)
    n = (y*w-z*v,z*u-x*w,x*v-y*u)
    length = sqrt(_dot(n,n))
    if length<=EPS:
        raise ValueError('Degenerate viewing volume or triangle')
    return tuple(x/length for x in n)


def volume(corners,focus):
    """Four cyclic corners at the camera and an elevated point on the subject."""
    if len(corners)!=4:
        raise ValueError('Expected four ordered camera-plane corners')
    quad = list(map(_xyz,corners))
    focus = _xyz(focus)
    if abs(_dot(_normal(*quad[:3]),_sub(quad[3],quad[0])))>EPS:
        raise ValueError('Camera plane must be flat')
    points = [*quad,focus]
    planes = []
    for ids in ((0,1,2,3),(0,1,4),(1,2,4),(2,3,4),(3,0,4)):
        a,b,c = [points[i] for i in ids[:3]]
        normal = _normal(a,b,c)
        sides = [_dot(normal,_sub(p,a)) for i,p in enumerate(points) if i not in ids]
        if max(sides)<-EPS:
            normal = tuple(-x for x in normal)
        elif min(sides)<=EPS:
            raise ValueError('Invalid corner order or focus in camera plane')
        planes.append((a,normal))
    return planes


def intersects(planes,vertices):
    """Clip the entire two-sided triangle. Edge and coplanar contact count."""
    if len(vertices)!=3:
        raise ValueError('Expected one triangle')
    polygon = list(map(_xyz,vertices))
    _normal(*polygon)
    for origin,normal in planes:
        output = []
        a = polygon[-1]
        da = _dot(normal,_sub(a,origin))+EPS
        for b in polygon:
            db = _dot(normal,_sub(b,origin))+EPS
            if (db>=0)!=(da>=0):
                t = da/(da-db)
                output.append(tuple(x+t*(y-x) for x,y in zip(a,b)))
            if db>=0:
                output.append(b)
            a,da = b,db
        if not output:
            return False
        polygon = output
    return True


def _capture(root,relative):
    if not relative:
        return False
    path = (Path(root)/relative).resolve()
    if not path.is_relative_to(Path(root).resolve()) or not path.is_file():
        return False
    # Check framing and CRCs using the same reader as the quest evidence.
    from settle_finish import _png
    with path.open('rb') as f:
        header = f.read(24)
    return len(header)==24 and min(unpack('>II',header[-8:]))>0 and _png(path)=='present'


def review(stage,data,root):
    """Report only measured cases. Geometry completeness requires source review."""
    from conversion_projection import inspect
    projections = []
    expected = set(cases(stage))
    seen,clear,blocked,unreviewed = set(),[],[],[]
    if data['stage']!=stage['stage']:
        raise ValueError('Camera records belong to another stage')
    for view in data['views']:
        key = tuple(view['case'])
        if key not in expected or key in seen:
            raise ValueError(f'Unknown or duplicate camera case {key}')
        seen.add(key)
        if not view.get('faces'):
            raise ValueError('Supply the nearby packed faces for each view')
        planes = volume(view['corners'],view['focus'])
        hits = [face['part'] for face in view['faces'] if intersects(planes,face['xyz'])]
        if 'lens' in view:
            projection = inspect(view['lens'],view['faces'])
            projections.append(dict(case=key,**projection))
            if projection['center']:
                hits.append(projection['center']['part'])
        verdict = view.get('review')
        if hits or verdict=='blocked':
            blocked.append(dict(case=key,parts=sorted(set(hits)),review=verdict))
        elif verdict=='clear' and _capture(root,view.get('image')):
            clear.append(key)
        else:
            unreviewed.append(key)
    return dict(expected=len(expected),recorded=len(seen),missing=len(expected-seen),
                reviewed_clear=len(clear),blocked=blocked,unreviewed=unreviewed,projections=projections)
