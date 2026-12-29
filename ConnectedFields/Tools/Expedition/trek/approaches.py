"""Route short native approaches to the pre-checked spine, without a warp.

Each reachable cell has a local fitted floor and a downhill pointer in a
multi-source distance field. The source nodes are real spine stations. Cells
on disconnected plateaus, voids and walls receive no pointer.
"""
from pathlib import Path
import heapq
import math
import numpy as np

from travel_floor import CELL

HERE = Path(__file__).resolve().parent
STEP = 100
FINE = 25
RANGES = {
    5: (28500,39200,-19800,-10000),
    4: (27000,34600,-1000,4300),
    2: (10600,19000,-4000,8000),
    1: (-4500,6900,-4100,5800),
}
# Only a local stretch may attract an approach. Never seed across areas.
SPECS = [
    (5, "52", 0, 1700),
    (4, "52", 13000, 17500),
    (2, "52", 28600, 33000),
    (2, "21", 0, 4710),
    (1, "21", 11600, 16000),
]
NEIGHBORS = [(dx,dz,math.hypot(dx,dz)*STEP) for dx in (-1,0,1) for dz in (-1,0,1)
             if dx or dz]


def raster(g, xs, zs):
    """Topmost physical surface in each column. No fill or gap interpolation."""
    heights = np.full((len(zs),len(xs)), -np.inf)
    for bx in np.unique(xs//CELL):
        ix = np.flatnonzero(xs//CELL==bx)
        for bz in np.unique(zs//CELL):
            ids = g.at.get((bx,bz))
            if ids is None:
                continue
            iz = np.flatnonzero(zs//CELL==bz)
            x,z = np.meshgrid(xs[ix],zs[iz])
            xyz = np.column_stack((x.ravel(),z.ravel(),np.ones(x.size)))
            # Pull each barycentric coordinate into its own contiguous row.
            weights = g.bary[ids].transpose(0,2,1).reshape(-1,3)
            inside = ((xyz@weights.T).reshape(len(xyz),-1,3)>=-1.e-7).all(2)
            y = np.where(inside,xyz@g.plane[ids].T,-np.inf).max(1)
            heights[np.ix_(iz,ix)] = y.reshape(x.shape)
    return heights


def wall_mask(g, pts):
    """Reject even oblique walls approaching within 160 of a cell's center."""
    good = np.ones(len(pts),bool)
    lo,hi = np.nanmin(pts,axis=0),np.nanmax(pts,axis=0)
    wall = g.walls
    use = ((wall.min(1)<=hi+[160,350,160]) & (wall.max(1)>=lo-[160,65,160])).all(1)
    wall = wall[use]
    low,high = wall.min(1)-[160,350,160],wall.max(1)+[160,65,160]
    for i in range(0,len(pts),256):
        p = pts[i:i+256]
        mask = ((p[:,0,None]>=low[:,0])&(p[:,0,None]<=high[:,0])&
                (p[:,2,None]>=low[:,2])&(p[:,2,None]<=high[:,2])&
                (p[:,1,None]>=low[:,1])&(p[:,1,None]<=high[:,1]))
        a,b = np.nonzero(mask)
        if not len(a):
            continue
        start = wall[b][:,:,[0,2]]
        delta = np.roll(start,-1,axis=1)-start
        diff = p[a][:,None,[0,2]]-start
        frac = np.clip((diff*delta).sum(2)/np.maximum(1.e-8,(delta*delta).sum(2)),0.,1.)
        distance = ((diff-delta*frac[:,:,None])**2).sum(2).min(1)
        cross = delta[:,:,0]*diff[:,:,1]-delta[:,:,1]*diff[:,:,0]
        interior = (cross.min(1)>0)|(cross.max(1)<0)
        good[i+a[(distance<160**2)|interior]] = False
    return good


def grid(g,area):
    xmin,xmax,zmin,zmax = RANGES[area]
    h = raster(g,np.arange(xmin-100,xmax+101,FINE),np.arange(zmin-100,zmax+101,FINE))
    x,z = np.meshgrid(np.arange(xmin,xmax+1,STEP),np.arange(zmin,zmax+1,STEP))
    block = np.lib.stride_tricks.sliding_window_view(h,(9,9))[::4,::4]
    y = block[:,:,4,4]
    pos = np.stack([x,y,z],axis=2).reshape(-1,3)
    safe = np.isfinite(block).all((2,3))
    with np.errstate(invalid="ignore"):
        sx = (block[:,:,4,6]-block[:,:,4,2])/100.
        sz = (block[:,:,6,4]-block[:,:,2,4])/100.
        delta = np.arange(-4,5)*FINE
        fit = (y[:,:,None,None]+sx[:,:,None,None]*delta[None,:]
               +sz[:,:,None,None]*delta[:,None])
        error = abs(fit-block)
        safe &= (np.hypot(sx,sz)<.45)&(error[:,:,2:7,2:7].max((2,3))<=9.)
        safe &= (error.max((2,3))<=25.)
        safe &= np.maximum(abs(np.diff(block,axis=2)).max((2,3)),
                           abs(np.diff(block,axis=3)).max((2,3)))<=20.
    mask = safe.reshape(-1)
    mask[mask] = wall_mask(g,pos[mask])
    return dict(pos=pos, valid=mask, gradient=np.stack((sx,sz),axis=2).reshape(-1,2),
                cols=x.shape[1],rows=x.shape[0],xmin=xmin,zmin=zmin)


def _neighbors(t,i):
    pos,ok,nx,nz = (t[k] for k in ("pos","valid","cols","rows"))
    z,x = divmod(i,nx)
    for dx,dz,run in NEIGHBORS:
        if not (0<=x+dx<nx and 0<=z+dz<nz):
            continue
        j = i+dx+nx*dz
        if not ok[j] or abs(pos[j,1]-pos[i,1])>.42*run:
            continue
        if dx and dz and not (ok[i+dx] and ok[i+nx*dz]):
            continue
        yield j,run


def bake(g,t,spine,start,end):
    """No line extrapolation. Broken edges cannot seed or propagate a join."""
    pts,ok = t["pos"],t["valid"]
    seeds = np.flatnonzero((spine[:,3]>=start)&(spine[:,3]<=end))
    costs = np.full(len(pts),np.inf)
    dst = np.full(len(pts),-1,int)
    step = np.full(len(pts),-1,int)
    heap = []
    for j in seeds:
        p = spine[j,:3]
        # Select a target inside the cell itself. Otherwise the final
        # steering step could cross an unregistered neighbor just before
        # a successful physical arrival, especially on the A5 lip.
        for i in np.flatnonzero(ok & (abs(pts[:,0]-p[0])<49.95) & (abs(pts[:,2]-p[2])<49.95)):
            delta = pts[i]-p
            run = math.hypot(delta[0],delta[2])
            if abs(delta[1])>max(5.,run*.43):
                continue
            dist = math.hypot(run,delta[1])
            if costs[i]<=dist or (run>.001 and
                (g.gaps(pts[i],p) or g.blocked(pts[i],p,65.))):
                continue
            step[i] = i
            dst[i],costs[i] = j,dist
            heapq.heappush(heap,(dist,int(i)))
    if not heap:
        raise ValueError("No valid local spine seed")
    while heap:
        d,i = heapq.heappop(heap)
        if d>costs[i]:
            continue
        for j,run in _neighbors(t,i):
            alt = d+math.hypot(run,pts[i,1]-pts[j,1])
            if alt >= costs[j]:
                continue
            if g.gaps(pts[i],pts[j]):
                continue
            costs[j],dst[j],step[j] = alt,dst[i],i
            heapq.heappush(heap,(alt,j))
    return step,dst,costs


def encoded(t,step,dst,cost):
    good = step>=0
    out = np.zeros((len(step),5),int)
    out[good,0] = np.rint(t["pos"][good,1]*4).astype(int)
    out[good,1:3] = np.rint(t["gradient"][good]*250).astype(int)
    out[good,3] = step[good]+1
    out[good,4] = dst[good]
    if not (abs(out[:,:3]).max()<32767 and out[:,3:].max()<65535):
        raise OverflowError("Approach exceeds data type")
    if not all(step[i]==i or (dst[step[i]]==dst[i] and cost[step[i]]<cost[i]) for i in np.flatnonzero(good)):
        raise ValueError("Ambiguous join station")
    return out


def shelf_approach(g, sheet, step, dst, cost):
    """Follow the single floor west before turning toward the road."""
    result = []
    for x in (4300,4400):
        i = ((3500-sheet["zmin"])//STEP)*sheet["cols"] + (x-sheet["xmin"])//STEP
        j = i-1
        a,b = sheet["pos"][[i,j]]
        if (a[0]!=x or a[2]!=3500 or not sheet["valid"][[i,j]].all()
                or dst[i]<0 or dst[j]!=dst[i] or not cost[j]<cost[i]
                or abs(a[1]-b[1])>.42*STEP or g.gaps(a,b) or g.blocked(a,b,90.)):
            raise ValueError("Invalid westbound Area 1 approach")
        for t in np.linspace(0.,1.,21):
            q = a+t*(b-a)
            h = g.heights(q[0],q[2])
            if not h or max(h)-min(h)>1.:
                raise ValueError("Multiple supports on the Area 1 approach")
        step[i] = j
        result.append(dict(cell=int(i),waypoint=b.tolist(),station=int(dst[i])))
    return result


def generate(g, data):
    sheets,summary,defs,select = {},{},[],[]
    for area,road,start,end in SPECS:
        name = f"approach_{area}_{road}"
        if area not in sheets:
            sheets[area] = grid(g,area)
        sheet = sheets[area]
        path = data["travel_"+road]
        if path["collision"]!=g.sha or path["routes"]!=g.route_sha or not path["ok"]:
            raise ValueError("Unexpected route source")
        spine = np.asarray(path["points"])
        step,dst,cost = bake(g,sheet,spine,start,end)
        if area==1:
            clearing_destination=dst
            turn=shelf_approach(g,sheet,step,dst,cost)
        codes = encoded(sheet,step,dst,cost)
        summary[name] = dict(valid=int(sheet["valid"].sum()),linked=int((step>=0).sum()),
                             cells=len(step),stations=len(np.unique(dst[dst>=0])),
                             maxWalk=round(float(cost[step>=0].max()),2))
        print(name,summary[name],flush=True)
        if area==1:
            summary[name]["single_floor_turn"]=turn
        lines = ["{%d,%d,%d,%d,%d}"%tuple(row) if row[3] else "{0}" for row in codes]
        defs.append("static const TravelCell "+name+"[] = {\n" +
                    "".join("    "+",".join(lines[i:i+8])+",\n" for i in range(0,len(lines),8))+"};")
        condition = {(5,"52"):"goal==4 || goal==2", (4,"52"):"goal==2 || goal==5",
                     (2,"52"):"goal==4 || goal==5", (2,"21"):"goal==1",
                     (1,"21"):"goal==2"}[area,road]
        select.append(f"    if(area=={area} && ({condition})) return travel_cell_waypoint("
                      f"{name},{sheet['cols']},{sheet['rows']},{sheet['xmin']},{sheet['zmin']},"
                      f"travel_{road},p,waypoint,join_s);")
    template = (HERE/"join_template.h").read_text()
    output = template.replace("/* TABLES */","\n".join(defs)).replace("/* SELECT */","\n".join(select))
    from departure import refit
    output, proof = refit(g,output,raster,wall_mask)
    shoulder = summary["approach_5_52"]
    shoulder["valid"] += len(proof)
    shoulder["linked"] += len(proof)
    shoulder["refit"] = proof
    from edge_cells import fit
    entries, proof = fit(g, data["travel_52"]["points"], wall_mask,
                         sheets[1],clearing_destination)
    shoulder["edge_cells"] = proof[5]
    summary["approach_1_21"]["edge_cells"] = proof[1]
    output = output.replace("/* EDGES */",entries)
    from iris_departure import refit as refit_bank
    return refit_bank(g,output,summary)
