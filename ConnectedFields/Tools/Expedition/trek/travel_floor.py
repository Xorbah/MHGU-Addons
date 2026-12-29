"""Derive reversible, grounded Jurassic Frontier paths from the packed collision.

This tool is offline only. It never accesses a running process or changes an
archive. Run via run.py with an external collision path.
The six columns are x, y, z, cumulative 3D distance, tested symmetric
half-width and signed outgoing grade. The final grade is zero.
"""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import math
import re

import numpy as np

from os import environ
ROUTES = Path(__file__).with_name('frontier_paths.json')
BANK_PIN = "39b35c5fd826834b9d9f07ec08c03aa50df9d992fa2bf8e79dd6bd1d8581a5c3"
RIM_PIN = "34e0a20a4fa773f6b0e646baede11f8effe660d72fd855f0294b89ef36010a24"
SHOULDER_PIN = "2a085f768bea96e6069bfacdbd8362ff9a658afd428a42792dfac56959f93aa6"
PIN = "fd20893e618a3961876d8a1f6c4ecb7e415331ddd8088b454fa2dda1304fa6bb"
FIVE = (32758.55, 826.70, -12297.59)
TWO = (15700., 91.861, 3500.)
ONE = (-21.65, -331.44, 2252.93)
SPACING = 90.
MAX_GRADE = .48
# Registered exits overlap the native rim at up to 18 game units of
# separation. Bound interpolation error to 10 and test geometric coverage
# independently. Do not span an actual XZ hole, however small the step.
TOL = 10.
MIN_HALF = 90.
CELL = 500.


def triangles(rows, suffix):
    import sbc
    def get(tag):
        b, = [b for n, k, b in rows if k == sbc.T_SBC and "m01a01d" in n and n.endswith(tag)]
        return b
    blob = get(suffix)
    if get(suffix+"-shell") != blob:
        raise ValueError("Ground/shell disagreement: "+suffix)
    m = sbc.parse(blob)
    v = np.frombuffer(m["verts"], "<f4").reshape(-1, 4)[:, :3].astype(float)
    idx = np.frombuffer(m["tris"], "<u2").reshape(-1, 16)[:, 6:9].astype(int)
    for part in m["parts"]:
        _, _, i, count, off, _ = part["pairs"]
        idx[i:i+count] += off
    return v[idx]


def _bins(t):
    table = defaultdict(list)
    lo = np.floor((t.min(1)[:, [0, 2]]-.01)/CELL).astype(int)
    hi = np.floor((t.max(1)[:, [0, 2]]+.01)/CELL).astype(int)
    for i, ((x0, z0), (x1, z1)) in enumerate(zip(lo, hi)):
        for x in range(x0, x1+1):
            for z in range(z0, z1+1):
                table[x,z].append(i)
    return {k: np.array(v, int) for k, v in table.items()}


def _broad(table, a, b, margin=0.):
    x0 = math.floor((min(a[0], b[0])-margin)/CELL)
    z0 = math.floor((min(a[2], b[2])-margin)/CELL)
    x1 = math.floor((max(a[0], b[0])+margin)/CELL)
    z1 = math.floor((max(a[2], b[2])+margin)/CELL)
    cells = [table[x,z] for x in range(x0, x1+1) for z in range(z0, z1+1) if (x,z) in table]
    if len(cells)==1:
        return cells[0]
    return np.unique(np.concatenate(cells)) if cells else np.empty(0, int)


def _positive(c0, c1):
    """Intersect 0<=t<=1 with all affine constraints c(t)>=0."""
    d = c1-c0
    with np.errstate(divide="ignore", invalid="ignore"):
        t = -c0/d
    low = np.maximum(0., np.where(d>0, t, 0.).max(1))
    high = np.minimum(1., np.where(d<0, t, 1.).min(1))
    high[((d==0)&(c0<0)).any(1)] = -1.
    return low, high


def _gaps(low, high, length):
    cursor = 0.
    out = []
    for i in np.argsort(low):
        if high[i] <= cursor or low[i] >= high[i]:
            continue
        if (low[i]-cursor)*length > .002:
            out.append((float(cursor*length), float(low[i]*length)))
        cursor = max(cursor, high[i])
    if (1.-cursor)*length > .002:
        out.append((float(cursor*length), float(length)))
    return out


def _segment(a,b):
    d = b-a
    run = math.hypot(d[0], d[2])
    if run < .001:
        raise ValueError("Vertical or duplicate path knot")
    return run, d[1]/run, np.array([-d[2]/run, 0., d[0]/run])


def reverse(result):
    if not result["ok"]:
        raise ValueError("Cannot reverse an invalid route")
    pts = np.asarray(result["points"], float)[::-1].copy()
    pts[:,3] = result["length"]-pts[:,3]
    pts[:-1,5] = -pts[1:,5].copy()
    pts[-1,5] = 0.
    return dict(result, areas=result["areas"][::-1], points=pts.tolist())


class FloorRoutes:
    def __init__(self, collision=None, routes=None):
        import arcpack
        path = Path(collision or environ["TREK_COLLISION"])
        self.sha = sha256(path.read_bytes()).hexdigest()
        if self.sha not in (PIN, SHOULDER_PIN, RIM_PIN, BANK_PIN):
            raise ValueError("Unrecognized Jurassic Frontier collision")
        supplied = Path(routes or ROUTES).read_bytes()
        self.route_sha = sha256(supplied).hexdigest()
        self.paths = json.loads(supplied)["paths"]
        rows = arcpack.read(path.read_bytes())[1]
        self.walls = triangles(rows, "w00")
        self.walls_at = _bins(self.walls)
        t = triangles(rows, "g00")
        a,b,c = t.transpose(1,0,2)
        u,v = b-a,c-a
        active = u[:,0]*v[:,2]-v[:,0]*u[:,2] < -1.e-4
        self.t = t[active]
        self.at = _bins(self.t)
        # Affine coefficients turn line coverage into triangle interval
        # intersection. A gap between two probes is therefore still caught.
        k = self.t.copy()
        k[:,:,1] = k[:,:,2]
        k[:,:,2] = 1.
        self.bary = np.linalg.inv(k)
        self.plane = (self.bary@self.t[:,:,1,None])[:,:,0]

    def heights(self, x, z):
        ids = self.at.get((math.floor(x/CELL),math.floor(z/CELL)))
        if ids is None:
            return []
        arg = np.array([x,z,1.])
        match = ids[((arg@self.bary[ids])>=-1.e-7).all(1)]
        return sorted(set((self.plane[match]@arg).tolist()))

    def gaps(self, a, b, tol=TOL):
        """Unsupported XZ intervals measured in units from a, optionally any Y."""
        a, b = np.asarray(a,float), np.asarray(b,float)
        ids = _broad(self.at, a, b)
        length = math.hypot(b[0]-a[0],b[2]-a[2])
        def constraints(p):
            arg = np.array([p[0],p[2],1.])
            bary = arg@self.bary[ids]+1.e-7
            if tol is None:
                return bary
            h = self.plane[ids]@arg-p[1]
            return np.column_stack((bary, tol+h, tol-h))
        return _gaps(*_positive(constraints(a),constraints(b)),length)

    def blocked(self,a,b,radius=0.,height=270.):
        """Intersect native wall triangles against the swept, sloped body box."""
        run,grade,side = _segment(a,b)
        ids = _broad(self.walls_at,a,b,radius+1.)
        if not len(ids):
            return False
        forward = np.array([side[2],0.,-side[0]])
        tri = self.walls[ids]-a
        along = tri@forward
        lateral = tri@side
        # Each convex wall triangle is clipped in local along/lateral/rise.
        rise = tri[:,:,1]-grade*along
        c = np.stack((along,run-along,radius+lateral,radius-lateral,
                      rise-4.,height-rise),axis=2)
        for poly in c[(c.max(1)>=0).all(1)]:
            for i in range(6):
                if not len(poly):
                    break
                pts = []
                prev = poly[-1]
                for cur in poly:
                    if (prev[i]>=0) != (cur[i]>=0):
                        pts.append(prev+(cur-prev)*(-prev[i]/(cur[i]-prev[i])))
                    if cur[i]>=0:
                        pts.append(cur)
                    prev = cur
                poly = pts
            if len(poly):
                return True
        return False

    def _trace(self, knots, step=SPACING):
        out = []
        for (a,k),(b,j) in zip(knots,knots[1:]):
            distance = math.hypot(b[0]-a[0], b[2]-a[2])
            if distance < .01:
                continue
            n = math.ceil(distance/step)
            for i in range(n):
                pos = a+(b-a)*(i/n)
                # The artificial deck overlaps the native exits by ~18
                # units. At the tie-in, use the upper reachable rim.
                h = self.heights(pos[0],pos[2])
                if not h:
                    raise ValueError(f"No support near {pos.tolist()}")
                if i == 0 and not out and abs(min(h,key=lambda y:abs(y-pos[1]))-pos[1])>12.:
                    raise ValueError(f"Start has no matching floor {pos.tolist()}")
                if k and j:
                    ref = min(h,key=lambda y:abs(y-pos[1]))
                    pos[1] = max(t for t in h if t <= ref+28.)
                else:
                    pos[1] = max(h) if not out else min(h,key=lambda y:abs(y-out[-1][1]))
                out.append(pos)
        end = knots[-1][0].copy()
        h = self.heights(end[0],end[2])
        if not h or abs(min(h,key=lambda y:abs(y-end[1]))-end[1])>12.:
            raise ValueError(f"End has no matching floor {end.tolist()}")
        end[1] = min(h,key=lambda y:abs(y-end[1]))
        out.append(end)
        return np.array(out)

    def _knots(self,start,end,areas,via=None):
        via = via or {}
        raw = [(np.array(start,float),False)]
        for a,b in zip(areas,areas[1:]):
            row, = [item for item in self.paths if set(item["areas"]) == {a,b}]
            forward = row["areas"][0]==a
            xyz = row["points"] if forward else row["points"][::-1]
            raw.extend((np.array(v,float),False) for v in via.get(a,()))
            # Break marker at each room. Never interpolate between unrelated
            # altitude profiles where two actual trails share an area.
            if raw[-1][1]:
                raw.append((raw[-1][0].copy(),False))
            raw.extend((np.array(v,float),True) for v in xyz)
        raw.extend((np.array(v,float),False) for v in via.get(areas[-1],()))
        raw.append((np.array(end,float),False))
        return raw

    def _width(self,a,b,limit=490.):
        _,_,side = _segment(a,b)
        prev = 0.
        for w in (45.,90.,140.,200.,280.,360.,440.,490.):
            if w > limit or self.blocked(a,b,w):
                break
            if any(self.gaps(a+side*d,b+side*d,TOL+.40*w) for d in (w,-w)):
                break
            prev = w
        return prev

    def audit(self,xyz,width=True):
        issues, spans, widths, grades = [], [], [], []
        lengths = np.linalg.norm(np.diff(xyz,axis=0),axis=1)
        for i,(a,b) in enumerate(zip(xyz,xyz[1:])):
            run,grade,_ = _segment(a,b)
            grades.append(float(grade))
            gaps = self.gaps(a,b)
            if gaps:
                spans.extend(q-p for p,q in gaps)
            half = self._width(a,b) if width else 0.
            widths.append(half)
            wall = self.blocked(a,b,.01)
            if gaps or abs(grade)>MAX_GRADE or wall or (width and half<MIN_HALF):
                issues.append(dict(segment=i, xyz=a.round(2).tolist(), to=b.round(2).tolist(),
                                   grade=round(float(grade),4), gaps=gaps, wall=wall, half=half))
        length = np.r_[0., np.cumsum(lengths)]
        widths = np.minimum(np.r_[widths[0],widths],np.r_[widths,widths[-1]])
        return dict(ok=not issues and bool(width), length=float(length[-1]),
                    max_grade=max(map(abs,grades)), min_half_width=float(widths.min()),
                    unsupported=sum(spans), max_gap=max(spans,default=0.), issues=issues,
                    points=np.column_stack((xyz,length,widths,grades+[0.])).tolist())

    def route(self,start_xyz,end_xyz,areas,via=None,width=True):
        """Areas specifies the full itinerary, not a nearest-endpoint shortcut."""
        areas = tuple(areas)
        baseline = dict(areas=list(areas), collision=self.sha, routes=self.route_sha)
        try:
            raw = self._knots(start_xyz,end_xyz,areas,via)
            xyz = self._trace(raw)
            result = self.audit(xyz,width)
        except ValueError as exc:
            return dict(baseline, ok=False, points=[], issues=[dict(reason=str(exc))])
        return dict(baseline, **result)


def c_array(name, result):
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*",name) or not result["ok"]:
        raise ValueError("Only a fully checked route can be exported")
    return ("static const TravelPoint "+name+"[] = {\n" +
            "".join("    {"+", ".join(f"{v:.6f}f" for v in p)+"},\n" for p in result["points"]) +
            "};\n")
