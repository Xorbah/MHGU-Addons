"""Measure the rendered archive including the occluding props and both ends of every link."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import numpy as np
from check_views import scene_faces
from field import OUTCROPS, MAP, ROOMS, MOD, entries, mod, origins, links, OUT, REVIEW, LIGHT, STAGE, GAME, LAB
from sightlines import obstructions, high_islands, backdrop


def check_outcrops(model,rooms):
    """Check packed triangles independently of the procedural mesh generator."""
    parts=[]
    selected=set(links(rooms))
    expected=[(edge,rocks) for edge,rocks in OUTCROPS.items() if edge in selected]
    if not expected:return parts
    for (edge,rocks),mesh in zip(expected,model['mesh_list'][-len(expected):]):
        tri=scene_faces(dict(model,mesh_list=[mesh]),0)
        assert model['material_names'][mesh['material']].endswith('m00_5')
        assert np.isfinite(tri).all() and len(tri)>0
        xyz,index=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
        index=index.reshape(-1,3)
        sides=Counter((a,b) for face in index for a,b in zip(face,np.roll(face,-1)))
        assert all(a!=b and count==1 and sides[b,a]==1 for (a,b),count in sides.items())
        assert len(xyz)-len(sides)//2+len(tri)==2*len(rocks)
        for zone in ('camera','landing','surface','shoulder','verge'):
            assert not obstructions(tri,rooms,zone).any(),(edge,zone)
        parts.append(dict(edge=edge,closed_rocks=len(rocks),triangles=len(tri),open_edges=0,intrusions=0))
    assert len(parts)==len(expected)
    return parts


def audit(filename):
    rooms=list(ROOMS)
    totals=dict(soil=0,interior=0,landings_and_approaches=0,ground_overlays=0,verge=0,lining_verge=0,
                rock_clusters=0,outer_banks=0,trail_walls=0,lining=0,skirts=0)
    rows=[]
    high=0
    outcrops=[]
    for name,kind,b in entries(filename):
        if kind!=MOD:continue
        match=re.search(rf'{MAP.stem}a(\d\d)'+LIGHT+'$',name)
        if not match:continue
        area=int(match[1])
        model=mod.parse(b)
        extra=0
        if area==1:
            base=next(src for n,t,src in entries(STAGE/'a01.arc') if t==MOD and n==name)
            extra=len(model['mesh_list'])-len(mod.parse(base)['mesh_list'])
            assert extra>=1
            outcrops=check_outcrops(model,rooms)
        tri=scene_faces(model,extra)+origins[area]
        islands=0
        for i,mesh in enumerate(model['mesh_list'][:len(model['mesh_list'])-extra]):
            if backdrop(area,i):continue
            faces=scene_faces(dict(model,mesh_list=[mesh]),0)+origins[area]
            islands+=int(high_islands(faces,area).sum())
        high+=islands
        row=dict(area=area,faces=len(tri),isolated_high_faces=islands)
        for zone,key in [('camera','interior'),('landing','landings_and_approaches'),('surface','ground_overlays'),('verge','verge')]:
            count=int(obstructions(tri,rooms,zone).sum())
            row[key]=count
            totals[key]+=count
        rows.append(row)
        if not extra:continue
        # Both versions emit deck, walls, underlying terrain, decorative stones
        # and finally perimeter banks in that order. Skirts use the wall material.
        layer='trail_walls'
        for mesh in model['mesh_list'][-extra:]:
            material=model['material_names'][mesh['material']]
            if material.endswith('m00_14'):continue # collision-backed walking deck
            if material=='XfBAN_W_1__m00_7':
                tri=scene_faces(dict(model,mesh_list=[mesh]),0)
                for zone in ('camera','landing','shoulder'):
                    totals['soil']+=int(obstructions(tri,rooms,zone).sum())
                continue
            if material.endswith('m00_24'):layer='lining'
            if layer=='lining' and material.endswith('m00_5'):layer='skirts'
            if material.endswith(('m00_6','m00_7')):layer='rock_clusters'
            if layer=='rock_clusters' and material.endswith('m00_5'):layer='outer_banks'
            tri=scene_faces(dict(model,mesh_list=[mesh]),0)
            totals[layer]+=int(obstructions(tri,rooms,'shoulder').sum())
            if layer=='lining':totals['lining_verge']+=int(obstructions(tri,rooms,'verge').sum())
    assert sorted(row['area'] for row in rows)==list(ROOMS)
    return dict(sha256=hashlib.sha256(filename.read_bytes()).hexdigest(),totals=totals,isolated_high_faces=high,
                links=len(links(rooms)),outcrops=outcrops,native=sorted(rows,key=lambda row:row['area']))


if __name__=='__main__':
    folder=REVIEW/'Nightfall/Day' if LAB.name=='frontier' else REVIEW
    folder.mkdir(parents=True,exist_ok=True)
    result=audit(OUT/STAGE.relative_to(GAME)/'a01.arc')
    print(result['totals'],'high faces',result['isolated_high_faces'])
    (folder/'Sightlines.json').write_text(json.dumps(result,indent=2)+'\n')
    assert not any(result['totals'].values()),result['totals']
    assert result['isolated_high_faces']==0
