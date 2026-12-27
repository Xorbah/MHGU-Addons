"""Measure the final soil directly against the opaque floor and the packed deck."""
import hashlib
import json
import numpy as np
from field import (GAME, STAGE, OUT, REVIEW, LANDING_SOIL, LANDING_DETAIL, ROOMS, MOD, entries, mod, origins,
                   model_name, path, TEMPLATES)
from check_views import scene_faces
from landings import project, soften_detail


def measure():
    filename=OUT/STAGE.relative_to(GAME)/'a01.arc'
    archive=entries(filename)
    def room(i):
        return mod.parse(next(b for n,t,b in archive if t==MOD and n.endswith(model_name(i))))
    main=room(1)
    source=mod.parse(next(b for n,t,b in entries(STAGE/'a01.arc') if t==MOD and n.endswith(model_name(1))))
    extra=main['mesh_list'][len(source['mesh_list']):]
    def meshes(template):
        name=source['material_names'][source['mesh_list'][TEMPLATES[template]]['material']]
        return [m for m in extra if main['material_names'][m['material']]==name]
    deck=scene_faces(dict(main,mesh_list=meshes(24)),0)
    soil=meshes(13)
    assert len(soil)==len(LANDING_SOIL)
    report=[]
    for ((edge,end),(length,span,lift,runout)),mesh in zip(LANDING_SOIL.items(),soil):
        area=edge[end]
        model=room(area)
        detail=LANDING_DETAIL.get((edge,end))
        faded=0
        if detail:
            original=mod.parse(next(b for n,t,b in entries(STAGE/f'a{area:02}.arc')
                                    if t==MOD and n.endswith(model_name(area))))
            for i,m in enumerate(model['mesh_list']):
                if model['material_names'][m['material']]!=detail[0]:continue
                assert m['alpha']==2 and m['stride']==24
                start=m['streamOff']+m['vertexStart']*24
                def channel(blob):
                    return np.ndarray((m['numVertices'],),'u1',buffer=blob['vb'],offset=start+23,strides=(24,))
                points=np.ndarray((m['numVertices'],3),'<f4',buffer=original['vb'],offset=start,strides=(24,4))
                before=channel(original)
                expected=before.copy()
                soften_detail(points+origins[area],expected,detail[0],area,ROOMS)
                assert np.array_equal(channel(model),expected) and (expected<=before).all()
                faded+=int((expected!=before).sum())
            assert faded>0, 'configured floor detail missing or unchanged'
        solid=[m for m in model['mesh_list'] if not m['alpha']]
        native=scene_faces(dict(model,mesh_list=solid),0)+origins[area]
        tri=scene_faces(dict(main,mesh_list=[mesh]),0).astype(float)
        v=np.unique(tri.reshape(-1,3),axis=0)
        xyz=v[:,[0,2]]
        def near(faces):
            return faces[(faces.min(1)<=v.max(0)+[0,60,0]).all(1)&(faces.max(1)>=v.min(0)-[0,60,0]).all(1)]
        floor=project(xyz,near(deck).astype(float),v[:,1],45.)
        anchor=path(*edge)[0][end]
        top=project(xyz,near(native),np.where(np.isfinite(floor),floor,anchor[1]),lift+.01)
        assert np.isfinite(np.maximum(floor,top)).all(), 'unsupported soil vertex'
        gap=v[:,1]-np.maximum(floor,top)
        # A buried vertex is allowed where a steep bank intersects the edge.
        assert gap.max()<=12.01 and gap.min()>=-lift
        assert np.any(~np.isfinite(floor)) and np.any(~np.isfinite(top))
        normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        cosine=normals[:,1]/np.linalg.norm(normals,axis=1)
        assert cosine.min()>.62
        alpha=np.ndarray((mesh['numVertices'],),'u1',buffer=main['vb'],
                         offset=mesh['streamOff']+mesh['stride']-1,strides=(mesh['stride'],))
        assert alpha.min()==0 and alpha.max()>=230 and len(np.unique(alpha))>=100
        report.append(dict(edge=edge,area=area,triangles=len(tri),vertices=len(v),unsupported=0,detail_vertices_faded=faded,
                           native_only=int((~np.isfinite(floor)).sum()),alpha_levels=len(np.unique(alpha)),
                           maximum_lift=round(float(gap.max()),3),below_surface=int((gap<0).sum())))
    return dict(sha256=hashlib.sha256(filename.read_bytes()).hexdigest(),patches=report)


if __name__=='__main__':
    result=measure()
    (REVIEW/'Soil.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
