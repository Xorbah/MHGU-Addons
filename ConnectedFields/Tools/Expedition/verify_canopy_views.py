"""Replay measured night cameras on each time of day without launching a game.

The fixture holds camera vectors only. A clear static sightline does not rule
out animation, dynamic occlusion or clipping at a different yaw and pitch.
"""
import json
import numpy as np
from canopy_trails import BASE, PINS, file_hash
from fern_paths import archive
from canopy_sightlines import _scene,_tiles,_trace,FOV,ASPECT


def check(key,reference=False,*,stage=None):
    from field import ROOT
    data=json.loads((BASE/'Canopy/ProbeViews.json').read_text())
    table=json.loads((BASE/'Routes.json').read_text())
    path=ROOT/(('fern-field-' if reference else 'canopy-field-')+key)/archive(key)
    if stage is not None:
        if reference:raise ValueError('A supplied stage cannot be the reference')
        path=stage
    if reference:assert file_hash(path)==PINS[key]
    rows=data['views']
    assert len({v['name'] for v in rows})==len(rows)==26
    assert all(abs(x['fov']-FOV)<.001 and abs(x['aspect']-ASPECT)<.001 for x in rows)
    eye,target,up=[np.array([x[k] for x in rows]) for k in ('eye','target','up')]
    _,tri,meshes,_,layers=_scene(path,key!='day',table['origins'])
    lo,hi=tri.min(1),tri.max(1)
    tiles=_tiles(lo,hi)
    hits=set()
    for i,idx,front,depth,touch in _trace(tri,lo,hi,tiles,eye,target,up):
        mesh=layers[meshes[idx]]
        if mesh['solid'] and mesh['visible'] and (front or mesh['raster']=='RSMeshCN'):
            hits.add(rows[i]['name'])
    return dict(stage=file_hash(path),poses=len(rows),blocked=sorted(hits))


def verify():
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    results={}
    for key in PINS:
        old=check(key,True)
        new=check(key)
        print(key,old['blocked'],'->',new['blocked'],flush=True)
        assert not new['blocked']
        results[key]=dict(before=old,after=new)
    return results


if __name__=='__main__':verify()
