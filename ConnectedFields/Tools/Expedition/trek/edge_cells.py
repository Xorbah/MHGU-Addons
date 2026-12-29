"""Fit the valid portions of Area 5 and Area 1 cells near native walls."""
import math
import numpy as np


def fit(g, spine, wall_mask, clearing, destination):
    # The broad cell centers sit too close to a wall on the first two
    # shoulders. The last pair seats a diagonal approach to the A5 bend.
    # All rectangles retain the same center and body clearance as the grid.
    zones = (
        ((30531,30550,-14550,-14470), (30600,-14500), 13),
        ((30615,30650,-14150,-14050), (30700,-14050), 13),
        ((32601,32650,-12350,-12250), None, 2),
        ((32603,32638,-12250,-12200), (32680,-12340), 2),
    )
    # Two adjacent pockets of Area 1's outer wall lack clearance at
    # their cell centers. The outer strip leads away from the wall.
    width = clearing["cols"]
    iz = (3700-clearing["zmin"])//100
    rows = []
    proof = {5:[],1:[]}
    targets = [(5,*zone) for zone in zones]
    for center in (4900,5400):
        ix = (center-clearing["xmin"])//100
        node = iz*width+ix
        root = int(destination[node])
        if root<0 or int(destination[node-1])!=root:
            raise ValueError("Area 1 shoulder has no consistent road connection")
        targets.append((1,(center-50,center+50,3622,3650),(center-50,3700),root))
    for area, bounds, target, station in targets:
        x0,x1,z0,z1 = bounds
        x,z = (x0+x1)/2.,(z0+z1)/2.
        p = np.array([x,max(g.heights(x,z)),z])
        if not wall_mask(g,p[None,:])[0] or math.hypot(x1-x,z1-z)>70.:
            raise ValueError("Insufficient shoulder clearance")
        dest = np.array(spine[station][:3]) if target is None else np.array(
            [target[0],max(g.heights(*target)),target[1]])
        points = np.array([[a,max(g.heights(a,b)),b] for a in np.linspace(x0,x1,9)
                           for b in np.linspace(z0,z1,9)])
        if area==1 and not wall_mask(g,points).all():
            raise ValueError("Unsafe Area 1 shoulder")
        xz = np.stack([np.ones(len(points)),points[:,0]-x,points[:,2]-z],axis=1)
        model = np.round(np.linalg.lstsq(xz,points[:,1],rcond=None)[0],6)
        error = float(abs(xz@model-points[:,1]).max())
        if error>9. or math.hypot(*model[1:])>=.45:
            raise ValueError("Invalid floor fit")
        for a in points:
            run = math.hypot(a[0]-dest[0],a[2]-dest[2])
            if run>213. or abs(a[1]-dest[1])>.42*run:
                raise ValueError("Invalid entry grade")
            if g.gaps(a,dest) or g.blocked(a,dest,90.):
                raise ValueError("Unsupported or obstructed entry")
        vals = (*bounds, *model, *dest)
        rows.append("    {"+",".join(f"{v:.6f}f" for v in vals)+f",{station},{area}"+"},")
        proof[area].append(dict(bounds=bounds,station=station,waypoint=dest.tolist(),
                          rays=len(points),max_error=error))
    return "\n".join(rows), proof
