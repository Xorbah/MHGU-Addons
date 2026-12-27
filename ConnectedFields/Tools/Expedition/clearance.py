"""Measure the exported trail surfaces and inspect the middle of each path for barriers."""
import numpy as np


def high_faces(deck, floor):
    """Find native ground that would lift a hunter off the interior of a trail."""
    pair = deck.astype(float).reshape(-1, 2, 3, 3)
    first, last = pair[:, 0, [2, 0]], pair[:, 1, [1, 0]]
    a, b = first.mean(1), last.mean(1)
    split = np.linalg.norm((a[1:]-b[:-1])[:, [0, 2]], axis=1) > .1
    starts = np.r_[0, 1 + np.flatnonzero(split)]
    floor = floor.astype(float)
    lo, hi = floor.min(1), floor.max(1)
    results = []
    for i, j in zip(starts, [*starts[1:], len(pair)]):
        # Leave the first and last two sections for the original landings.
        p = first[i+2:j-2]
        q = last[i+2:j-2]
        planes = np.vstack([p + (q-p)*s for s in (0., .25, .5, .75, 1.)])
        points = np.vstack([planes[:, 0] + (planes[:, 1]-planes[:, 0])*r
                            for r in (.17, .34, .5, .66, .83)])
        low = points.min(0)
        top = points.max(0) + [0., 500., 0.]
        ids = np.flatnonzero(((lo <= top) & (hi >= low)).all(1))
        hits = []
        for k in range(0, len(ids), 64):
            selected = ids[k:k+64]
            x, y, z = floor[selected].transpose(1, 0, 2)
            u, v = y-x, z-x
            det = u[:, 0]*v[:, 2] - u[:, 2]*v[:, 0]
            div = np.where(det < -.001, det, 1.)
            dx = points[:, None, 0]-x[:, 0]
            dz = points[:, None, 2]-x[:, 2]
            r = (dx*v[:, 2]-dz*v[:, 0])/div
            s = (dz*u[:, 0]-dx*u[:, 2])/div
            h = x[:, 1] + r*u[:, 1] + s*v[:, 1] - points[:, None, 1]
            inside = (det < -.001) & (r >= 0.) & (s >= 0.) & (r+s <= 1.)
            mask = inside & (h > 75.) & (h < 500.)
            hits.extend(selected[mask.any(0)].tolist())
        results.append(hits)
    return results


def landing_offset(floor, point):
    """Distance to the nearest native supporting surface under each join."""
    a, b, c = floor.transpose(1, 0, 2)
    u, v, d = b-a, c-a, point-a
    det = u[:, 0]*v[:, 2] - u[:, 2]*v[:, 0]
    valid = det < -1.e-4
    divisor = np.where(valid, det, 1.)
    p = (d[:, 0]*v[:, 2] - d[:, 2]*v[:, 0])/divisor
    q = (d[:, 2]*u[:, 0] - d[:, 0]*u[:, 2])/divisor
    inside = valid & (p >= -1.e-5) & (q >= -1.e-5) & (p+q <= 1.00001)
    heights = (p*u[:, 1]+q*v[:, 1]-d[:, 1])[inside]
    return round(float(heights[np.argmin(abs(heights))]), 2) if len(heights) else None


def check_trails(deck, walls, edges, floor):
    # Recover each cross section from the two real triangles in a quad. Work
    # directly from the collision archive, including original walls from other areas.
    pair = deck.astype(float).reshape(-1, 2, 3, 3)
    first = pair[:, 0, [2, 0]]
    last = pair[:, 1, [1, 0]]
    a, b = first.mean(1), last.mean(1)
    gaps = a[1:] - b[:-1]
    starts = np.r_[0, 1 + np.flatnonzero(np.linalg.norm(gaps[:, [0, 2]], axis=1) > 0.1)]
    assert len(starts) == len(edges)
    lo, hi = walls.min(1), walls.max(1)
    floor = floor.astype(float)
    report = []
    for edge, i, j in zip(edges, starts, [*starts[1:], len(pair)]):
        widths = np.vstack((first[i:j], last[i:j]))
        delta = b[i:j] - a[i:j]
        run = np.linalg.norm(delta[:, [0, 2]], axis=1)
        drops = (b[i:j-1, 1] - a[i+1:j, 1])
        obstacles = []
        # Intersect three lines at ankle, waist and head level against the
        # actual wall triangles. Recheck both sides of the centre line.
        for k in range(i, j):
            nearby = ((lo <= np.maximum(a[k], b[k]) + [100, 185, 100]) &
                      (hi >= np.minimum(a[k], b[k]) - [100, 0, 100])).all(1)
            if not nearby.any():
                continue
            t, u, v = walls[nearby].astype(float).transpose(1, 0, 2)
            u -= t
            v -= t
            normal = np.cross(u, v)
            direction = b[k] - a[k]
            side = np.array([-direction[2], 0., direction[0]]) / run[k-i]
            origins = a[k] + np.array([side*x + [0, y, 0] for x in (-75, 0, 75) for y in (25, 95, 175)])
            rays = origins[:, None, :] - t
            denom = -normal @ direction
            valid = np.abs(denom) > 1.e-6
            denom = np.where(valid, denom, 1.)
            dist = np.sum(rays * normal, axis=2) / denom
            cross = np.cross(rays, direction)
            x = np.sum(cross * v, axis=2) / denom
            y = -np.sum(cross * u, axis=2) / denom
            hits = valid & (dist >= 0.) & (dist <= 1.) & (x >= 0.) & (y >= 0.) & (x + y <= 1.)
            if hits.any():
                r, c = np.argwhere(hits)[0]
                obstacles.append((origins[r] + direction*dist[r, c]).round(1).tolist())
        report.append(dict(areas=list(edge), sections=int(j-i),
                           landing_offsets=[landing_offset(floor, a[i]), landing_offset(floor, b[j-1])],
                           narrowest=round(float(np.linalg.norm(widths[:, 0]-widths[:, 1], axis=1).min()), 1),
                           steepest_degrees=round(float(np.degrees(np.arctan2(abs(delta[:, 1]), run)).max()), 1),
                           drops=drops[abs(drops) > 0.1].round(1).tolist(),
                           wall_intersections=obstacles))
    for row,hits in zip(report,high_faces(deck,floor)):
        row['raised_floor_hits']=len(hits)
    return report
