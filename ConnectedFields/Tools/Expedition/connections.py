"""Map-independent translation from directed game exits to physical trails."""
from collections import Counter
from math import isfinite
from dataclasses import dataclass


@dataclass(frozen=True)
class Networks:
    rooms: tuple
    directions: tuple
    trails: tuple
    one_way: tuple
    parallel: tuple
    missing: tuple

    @classmethod
    def read(cls, exits):
        rooms = tuple(sorted(exits))
        counts = Counter((a,b) for a in rooms for b in exits[a])
        directions = tuple(sorted((a,b) for a,b in counts if b in exits and a!=b))
        one_way = tuple((a,b) for a,b in directions if (b,a) not in counts)
        trails = tuple(e for e in directions if e[0]<e[1] or e in one_way)
        return cls(rooms,directions,trails,one_way,
                   tuple(sorted((a,b,n) for (a,b),n in counts.items() if n>1)),
                   tuple(sorted(set(counts)-set(directions))))

    def unreachable(self, start, reverse=False):
        graph = {a:[] for a in self.rooms}
        for a,b in self.directions:
            if reverse:a,b=b,a
            graph[a].append(b)
        seen=set()
        pending=[start]
        while pending:
            here=pending.pop()
            if here not in seen:
                seen.add(here)
                pending.extend(graph[here])
        return sorted(set(self.rooms)-seen)

    def require(self, camp, drops, built=None, arrivals=None):
        if not self.rooms or camp not in self.rooms:
            raise ValueError('No valid camp')
        if self.missing or self.parallel:
            raise ValueError(f'Unresolved or repeated gates {self.missing} {self.parallel}')
        if arrivals is not None:
            absent=set(self.directions)-set(arrivals)
            if absent:raise ValueError(f'Missing destination arrivals {sorted(absent)}')
        if set(self.one_way)!=set(drops):
            raise ValueError(f'One-way routes need explicit landings {self.one_way}')
        if any(not isfinite(height) or height<=0 for height in drops.values()):
            raise ValueError('One-way routes need a finite positive descent')
        for reverse in (False,True):
            missing=self.unreachable(camp,reverse)
            if missing:raise ValueError(f'No route {"to" if reverse else "from"} camp for {missing}')
        if built is not None and Counter(map(tuple,built))!=Counter(self.trails):
            raise ValueError('Built routes omit, duplicate or reverse a trail')


def check_clearance(rows,network,drops):
    """Check measured geometry against every original exit, including drops."""
    if Counter(tuple(row['areas']) for row in rows)!=Counter(network.trails):
        raise ValueError('Incomplete or repeated clearance measurements')
    for row in rows:
        route=tuple(row['areas'])
        expected=[drops[route]] if route in drops else []
        ends=row['landing_offsets']
        if (len(ends)!=2 or any(d is None or not abs(d)<40 for d in ends)
            or row['drops']!=expected or len(row['wall_intersections'])!=len(expected)
            or not 0<=row['steepest_degrees']<25 or not row['narrowest']>500
            or not isfinite(row['narrowest'])
            or any(len(pt)!=3 or not all(map(isfinite,pt)) for pt in row['wall_intersections'])
            or row['raised_floor_hits']!=0):
            raise ValueError(f'Unsafe trail {route}: {row}')
