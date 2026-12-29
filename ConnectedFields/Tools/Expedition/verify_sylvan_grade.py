"""World-space measurements on the packed field, independent of the grader."""
import json
import numpy as np

from sylvan_ground import require


def sample(faces,points):
    from landings import project
    here=((faces.min(1)<=points.max(0)+[0,450,0]) &
          (faces.max(1)>=points.min(0)-[0,450,0])).all(1)
    return project(points[:,[0,2]],faces[here],-100,270)


def measurements(heights):
    def worst(axis):
        with np.errstate(invalid='ignore'):
            diff=abs(np.diff(heights,axis=axis))
        return round(float(diff[np.isfinite(diff)].max()),4)
    return dict(samples=heights.size,missing=int((~np.isfinite(heights)).sum()),
                across=worst(0),along=worst(1))


def floor_check(path,prior):
    from verify_cairn_camp import ground
    # Read the old terminal edge, independently of the grade control points.
    base,_=ground(prior)
    packed,digest=ground(path)
    right,left,_=base[20457]
    side=(right-left)/np.linalg.norm(right-left)
    forward=np.cross([0.,1.,0.],side)
    u,v=np.meshgrid(np.arange(-800,351,4),np.linspace(5,1056,113))
    points=left+u.reshape(-1,1)*forward+v.reshape(-1,1)*side
    old,new=[measurements(sample(t,points).reshape(u.shape)) for t in (base,packed)]
    require(old['missing']==46 and old['along']>97, 'Incorrect western gate reference')
    require(new['missing']==0 and new['along']<1.5 and new['across']<3.7, 'Hole or step at gate')
    require(len(packed)==len(base)+1 and np.array_equal(packed[:-1,:,[0,2]],base[:,:,[0,2]]),
            'Existing floor footprint changed')
    change=(base!=packed[:-1]).any((1,2))
    require(int(change.sum())==59,'Unexpected number of altered faces')
    require(np.array_equal(packed[-1],packed[[20457,20457,8403],[1,0,0]]),
            'Unwelded terminal bridge')
    # Check coverage through the entire tiny pocket, including the apex.
    du,dv=np.meshgrid(np.linspace(-2,67,139),np.linspace(731,804,147))
    p=left+du.reshape(-1,1)*forward+dv.reshape(-1,1)*side
    y=sample(packed,p)
    require(np.all(np.isfinite(y)) and np.max(np.abs(np.diff(y.reshape(du.shape),axis=1)))<.3,
            'Open floor past the terminal edge')
    return dict(archive=digest,before=old,after=new,pocket_samples=len(y))


def edges(path,key,scale=4):
    import verify_verdant_edges as ve
    records={r['name']:r for r in json.loads((ve.cs.REVIEW/'Canopy/ProbeViews.json').read_bytes())['views']}
    night=key!='day'
    first=65 if night else 54
    scene=ve.scene(path,night)
    views={}
    for name in ve.EDGES:
        measure=ve.summarize(name,records[name],scene,first,scale)
        bands=[measure[k] for k in ('previous','left','bank')]
        views[name]=dict(samples=sum(m['samples'] for m in bands),
                         misses=sum(m['no_local_solid'] for m in bands),
                         max_step=max(m['max_y_step'] for m in bands))
        require(all(v and v['mesh'].startswith('6/') and int(v['mesh'][2:])>=first
                    for v in measure['probes'].values()),'Missing material behind the native bank')
    # Same yaw and pitch as the west reference. Follow the new floor up.
    west=dict(eye=[6033.9326171875,110.3654,-14012.6025390625],
              up=[.15526089072227478,.984931468963623,-.07618410140275955],
              target=[6467.2001953125,25.62235,-14225.2001953125],aspect=16/9,fov=50.)
    x,y=np.meshgrid((np.arange(570*scale)+.5)/scale,(np.arange(56*scale)+.5)/scale+146.)
    # The higher lens sees farther across the clearing in the top two rows.
    hits,depth,heights,_=ve.raster(scene,ve.lens(west),x,y,far=4500.)
    views['WestSix']=dict(samples=hits.size,max_depth=round(float(depth.max()),3),misses=int((hits<0).sum()),
                          max_step=round(float(np.abs(np.diff(heights,axis=0)).max()),4))
    require(all(not item['misses'] and item['max_step']<14 for item in views.values()),
            f'Uncovered bank or abrupt terrain edge {views}')
    return dict(scale=scale,views=views)
