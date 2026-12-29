"""Replay the recorded approach frusta on packed opaque terrain.

Rasterize the two survey bands in memory. A missed ray has no visible
surface within 3,500 units. Reject new bank triangles over the trail and
big world-height jumps between neighboring pixels, including at the old
ribbon starts. No game launch or image data required.
"""
from collections import Counter
import json
import numpy as np
import canopy_sightlines as cs

# Historical edge coordinates, left endpoints and end of the original return
# stay fixed for comparisons even if the new model uses different topology.
EDGES = {
    'SpurRise': ([(15031.089,-12.138,-8419.868), (15464.102,54.706,-8169.868),
                  (15805.608,78.834,-8261.374)], .424, 1., 34,
                 [(398,184),(415,182),(425,183),(429,179),(482,180),(551,170)]),
    'EastLip': ([(20379.169,49.536,-11683.010), (21062.184,140.042,-11866.022),
                 (21678.212,6.716,-10933.008)], .18, .30, 22,
                [(113,232),(132,228),(157,225),(160,225),(260,206),(332,192),(359,190)]),
}
FAR = 3500.
# The hard line also runs across the preceding cut on native 6/17:779,835.
PREVIOUS = {'SpurRise':(14564.58,-57.40,-8111.85),'EastLip':(20129.17,32.76,-11250.00)}


def unit(v):
    return v/np.linalg.norm(v)


def lens(v):
    eye = np.array(v['eye'])
    f = unit(v['target']-eye)
    r = unit(np.cross(f,v['up']))
    u = np.cross(r,f)
    if abs(v['aspect']-16/9)>.0001 or not 45 < v['fov'] < 55:
        raise ValueError('A validated 16:9 lens is required')
    focal = 216/np.tan(np.deg2rad(v['fov']/2))
    def project(p):
        a = np.asarray(p)-eye
        return np.stack((384+focal*(a@r)/(a@f),216-focal*(a@u)/(a@f)),axis=-1)
    def rays(x,y):
        return f+(x[...,None]-384)*r/focal+(216-y[...,None])*u/focal
    return eye,f,r,u,focal,project,rays


def scene(path,night):
    origins = json.loads((cs.REVIEW/'Routes.json').read_bytes())['origins']
    deck,t,m,f,layers = cs._scene(path,night,origins)
    solid = np.asarray([l['solid'] and l['visible'] for l in layers])[m]
    return deck,t[solid],m[solid],f[solid],layers


def raster(scene,cam,x,y,*,far=FAR):
    """Cull to a small camera frustum. Test each remaining face in its pixel box."""
    deck,t,m,_,layers = scene
    eye,forward,right,up,focal,project,rays = cam
    culled = lambda d: ((t-eye)@d).max(1)<-1.e-6
    z = (t-eye)@forward
    ok = (z.max(1)>=cs.NEAR)&(z.min(1)<=far)
    for n in [right+(384-x.min())*forward/focal,-right+(x.max()-384)*forward/focal,
              up+(y.max()-216)*forward/focal,-up+(216-y.min())*forward/focal]:
        ok &= ~culled(n)
    hits = np.full(x.shape,-1,int)
    depth = np.full(x.shape,np.inf)
    ray = rays(x,y)
    normals = np.full(len(t),np.nan)
    for i in np.flatnonzero(ok):
        q = t[i]
        a,b,c = q
        normal = np.cross(b-a,c-a)
        if np.linalg.norm(normal)<1e-8:
            continue
        if (eye-a)@normal<=0 and layers[m[i]]['raster']!='RSMeshCN':
            continue
        normals[i] = abs(unit(normal)[1])
        if z[i].min() > 0:
            p = project(q)
            xl,yl = p.min(0)-1e-5
            xh,yh = p.max(0)+1e-5
            sl = np.s_[np.searchsorted(y[:,0],yl):np.searchsorted(y[:,0],yh,'right'),
                       np.searchsorted(x[0],xl):np.searchsorted(x[0],xh,'right')]
        else:
            sl = np.s_[:,:]
        v = ray[sl].reshape(-1,3)
        if not len(v):
            continue
        with np.errstate(invalid='ignore'):
            yes,_,d = cs.center_hits(np.broadcast_to(q,(len(v),3,3)),
                                     np.broadcast_to(eye,v.shape),v,far)
        take = yes&(d<depth[sl].ravel())
        if take.any():
            mask = take.reshape(depth[sl].shape)
            depth[sl][mask] = d[take]
            hits[sl][mask] = i
    height = eye[1]+ray[:,:,1]*np.where(hits>=0,depth,0)
    return hits,depth,height,normals


def deck_check(scene,first):
    """Bound each new opaque Area 6 face against the exact deck in plan view."""
    from verify_cairn_camp import overlap,plane
    deck,t,m,f,layers = scene
    added = np.asarray([s['id'].startswith('6/') and int(s['id'][2:])>=first
                        for s in layers])[m]
    lo,hi = deck.min(1)[:,[0,2]],deck.max(1)[:,[0,2]]
    count = 0
    worst = None
    for i in np.flatnonzero(added):
        tri = t[i]
        mask = ((lo<=tri.max(0)[[0,2]])&(hi>=tri.min(0)[[0,2]])).all(1)
        for j in np.flatnonzero(mask):
            p = overlap(tri,deck[j])
            if len(p)<3:
                continue
            x,z = (p[:,:2]-p[:1,:2]).T
            if abs(x@np.roll(z,1)-z@np.roll(x,1))<1.e-5:
                continue
            count+=1
            delta = float(np.max(p@(plane(tri)-plane(deck[j]))))
            if worst is None or delta>worst['height']:
                worst = dict(height=round(delta,4),mesh=layers[m[i]]['id'],face=int(f[i]),deck=int(j))
    return dict(added_opaque_faces=int(added.sum()),overlap_pairs=count,worst_above_deck=worst)


def summarize(name,v,scene,first,scale):
    deck,t,m,face,layers = scene
    cam = lens(v)
    project = cam[-2]
    edges,start,end,drop,probes = EDGES[name]
    a,b,c = np.array(edges)
    line = project(np.array([PREVIOUS[name],a,a+start*(b-a),b,b+end*(c-b)]))
    if not np.all(np.diff(line[:,0])>0):
        raise ValueError('Wrong angle for the surveyed edge')
    window = lambda v0,v1: (np.arange(np.floor(v0)*scale,np.ceil(v1)*scale)+.5)/scale
    x,y = np.meshgrid(window(max(0.,line[0,0]),line[-1,0]+2),
                      window(line[:,1].min()-4,line[:,1].max()+drop+1))
    hits,depth,height,normals = raster(scene,cam,x,y)
    dy = y-np.interp(x,line[:,0],line[:,1])
    band = (dy>=-2)&(dy<=drop)
    local = hits>=0
    ids = np.asarray([l['id'] for l in layers])[m[hits]]
    new = np.asarray([s['id'].startswith('6/') and int(s['id'][2:])>=first
                      for s in layers])[m[hits]] & local
    def metrics(mask):
        leak = mask&~local
        wall = mask&new&(normals[hits]<.60)
        diff = np.abs(np.diff(height,axis=0))
        good = local&mask
        steps = np.where(good[1:]&good[:-1],diff,0).max(0)
        return dict(samples=int(mask.sum()),no_local_solid=int(leak.sum()),
                    leak_bounds_xy=[float(round(q,3)) for q in
                                    [x[leak].min(),y[leak].min(),x[leak].max(),y[leak].max()]]
                                    if leak.any() else None,
                    added_steep_samples=int(wall.sum()),
                    max_steep_height_px=float(wall.sum(0).max()/scale),
                    columns_over_14_world_y_px=float((steps>14).sum()/scale),
                    max_y_step=round(float(steps.max()),3),
                    surfaces=dict(Counter(ids[good].tolist()).most_common(8)))
    previous = metrics(band&(x<line[1,0]))
    left = metrics(band&(x>=line[1,0])&(x<line[2,0]))
    bank = metrics(band&(x>=line[2,0]))
    trace = {}
    for px,py in probes:
        ix,iy = int(np.argmin(abs(x[0]-px-.5))),int(np.argmin(abs(y[:,0]-py-.5)))
        i = hits[iy,ix]
        trace[f'{px},{py}'] = (dict(mesh=layers[m[i]]['id'],face=int(face[i]),
                                   depth=round(float(depth[iy,ix]),2)) if i>=0 else None)
    return dict(edge_xy=line.round(3).tolist(),previous=previous,left=left,bank=bank,probes=trace)



def check(path,key,scale=2):
    if scale not in (1,2,4):raise ValueError('Unsupported supersampling')
    data=json.loads((cs.REVIEW/'Canopy/ProbeViews.json').read_bytes())
    records={r['name']:r for r in data['views']}
    night=key!='day'
    first=65 if night else 54
    packed=scene(path,night)
    overlaps=deck_check(packed,first)
    if overlaps['added_opaque_faces']!=1116 or overlaps['overlap_pairs']:
        raise ValueError(f'Unexpected Area 6 footprint {overlaps}')
    result={}
    for name in EDGES:
        measures=summarize(name,records[name],packed,first,scale)
        bands=[measures[k] for k in ('previous','left','bank')]
        result[name]=dict(samples=sum(m['samples'] for m in bands),
                          misses=sum(m['no_local_solid'] for m in bands),
                          max_step=max(m['max_y_step'] for m in bands),
                          contacts=measures['probes'])
        if result[name]['misses'] or result[name]['max_step']>14:
            raise ValueError(f'Uncovered terrain or abrupt seam at {name}: {result[name]}')
        if not all(v and v['mesh'].startswith('6/') and int(v['mesh'][2:])>=first
                   for v in measures['probes'].values()):
            raise ValueError('A surveyed crack is no longer backed by the intended material')
    west=dict(eye=[6033.9326171875,77.26353454589844,-14012.6025390625],
              up=[.15526089072227478,.984931468963623,-.07618410140275955],
              target=[6467.2001953125,-7.4794921875,-14225.2001953125],
              aspect=1.7777777910232544,fov=50.)
    x,y=np.meshgrid((np.arange(570*scale)+.5)/scale,(np.arange(56*scale)+.5)/scale+146.)
    hits,_,heights,_=raster(packed,lens(west),x,y)
    step=float(np.abs(np.diff(heights,axis=0)).max())
    if (hits<0).any() or step>14:
        raise ValueError('Uncovered west apron or exposed edge')
    result['WestSix']=dict(samples=int(hits.size),misses=int((hits<0).sum()),max_step=round(step,3))
    return dict(scale=scale,footprint=overlaps,views=result)
