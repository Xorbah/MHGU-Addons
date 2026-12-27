"""Lower the camp underlay where it cuts across the off-path follow camera."""
from pathlib import Path
import json, shutil
import numpy as np
from field import ROOT, MOD, entries, arcpack, mod
from build_duet import BASE, digest
from verify_pond import ART, AFTER
from sightlines import triangle_box
from check_views import scene_faces

DEST = ROOT/'summit-night'
OUT = BASE/'Summit'
# World-space camera sweeps beside the 0–1 ramp. Y bounds omit the native
# walking surface. The extension catches the long fan beyond the last gate.
SECTIONS = {
    'approach': ((-615,-68,4600),(168,74,290)),
    'ramp': ((-710,5,4990),(140,152,265)),
    'turn': ((-605,66,4620),(430,230,700)),
}


def measure(tri):
    return {key:int(triangle_box(tri-c,np.array(half)).sum())
            for key,(c,half) in SECTIONS.items()}


def lower_fan(tri,centre,half,ceiling):
    """Reposition every copy of an affected corner, including adjacent faces."""
    points,inv=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    ids=inv.reshape(-1,3)
    hit=triangle_box(tri-centre,np.asarray(half))
    selected=np.unique(ids[hit])
    affected=selected[points[selected,1]>ceiling]
    points[affected,1]=ceiling
    result=points[ids]
    assert np.array_equal(result[:,:,[0,2]],tri[:,:,[0,2]])
    assert np.all(result[:,:,1]<=tri[:,:,1])
    assert not triangle_box(result-centre,np.asarray(half)).any()
    return result,dict(faces=int(hit.sum()),corners=len(affected),
                       adjusted_faces=int((result!=tri).any((1,2)).sum()))


def patch(blob):
    model=mod.parse(blob)
    # Only the generated, continuous soil underlay. Never lower native meshes.
    q=model['mesh_list'][89]
    assert q['stride']==28 and q['numVertices']==16500 and q['vertexStart']==0
    tri=scene_faces(dict(model,mesh_list=[q]),0)
    target=bytearray(blob)
    vertices=np.ndarray((16500,3),'<f4',buffer=target,offset=model['offsets']['vb']+q['streamOff'],
                        strides=(q['stride'],4))
    assert np.array_equal(vertices.reshape(-1,3,3),tri)
    before=measure(tri)
    new,stats=lower_fan(tri,*SECTIONS['turn'],-395.)
    assert stats['faces']==5 and stats['corners']==5 and all(before.values())
    assert np.all(new.min((0,1))>=tri.min((0,1))) and np.all(new.max((0,1))<=tri.max((0,1)))
    vertices[:]=new.reshape(-1,3)
    actual=mod.parse(target)
    after=measure(scene_faces(dict(actual,mesh_list=[q]),0))
    assert not any(after.values()) and actual['ib']==model['ib']
    return bytes(target),dict(mesh=89,before=before,after=after,sections=SECTIONS,**stats)


def build():
    OUT.mkdir(exist_ok=True)
    assert not (ROOT/'summit0/pid.txt').exists()
    source=AFTER/ART
    assert digest(source)==json.loads((BASE/'Recovery/Pond/Archive checks.json').read_text())['sha256']
    rows=entries(source)
    k,=[j for j,(n,t,_) in enumerate(rows) if t==MOD and n.endswith('m01a01n')]
    n,t,b=rows[k]
    updated,stats=patch(b)
    rows[k]=(n,t,updated)
    if not DEST.exists():
        shutil.copytree(AFTER/'mods',DEST/'mods')
        for name in ('routes.json','stream.json'):
            shutil.copy2(AFTER/name,DEST/name)
    output=DEST/ART
    data=arcpack.build(rows,1)
    assert arcpack.read(data)[1]==rows
    temp=output.with_suffix('.tmp')
    temp.write_bytes(data)
    temp.replace(output)
    assert entries(output)==rows
    checks=[p.relative_to(AFTER) for p in (AFTER/'mods').rglob('*') if p.is_file() and p!=source]
    assert checks and all(digest(AFTER/p)==digest(DEST/p) for p in checks)
    assert digest(DEST/'routes.json')==digest(AFTER/'routes.json')
    stats.update(source=digest(source),stage=digest(output),unchanged_entries=len(rows)-1,
                 unchanged_files=[str(p) for p in checks],scope='Added lining only. Live camera views checked separately.')
    (OUT/'Camp.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)


if __name__=='__main__':
    build()
