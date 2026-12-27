"""Check the native bank lighting on the final packed stage."""
import hashlib
import json
import numpy as np
from bank_light import BANKS, shade_bank
from field import GAME, STAGE, OUT, MOD, REVIEW, ROOMS, entries, mod, model_name, origins


def measure():
    from build import cut_model
    filename=OUT/STAGE.relative_to(GAME)/'a01.arc'
    packed=entries(filename)
    report=[]
    for area in sorted({r[1] for r in BANKS if set(r[0]).issubset(ROOMS)}):
        original=next(b for n,t,b in entries(STAGE/f'a{area:02}.arc') if t==MOD and n.endswith(model_name(area)))
        actual=next(b for n,t,b in packed if t==MOD and n.endswith(model_name(area)))
        control=cut_model(original,area,ROOMS,apply_bank=False)
        m=mod.parse(control)
        trial=bytearray(control)
        for ix,q in enumerate(m['mesh_list']):
            # Replay the falloff on an unshaded control. The lighting must
            # leave positions, normals, UVs, alpha and index data unchanged.
            if not shade_bank(trial,m,q,area,ROOMS):continue
            start=m['offsets']['vb']+q['streamOff']+q['vertexStart']*q['stride']
            def rows(data):
                return np.ndarray((q['numVertices'],q['stride']),'u1',buffer=data,offset=start)
            before=rows(control)
            after=rows(trial)
            assert np.array_equal(before[:,:-4],after[:,:-4]) and np.array_equal(before[:,-1],after[:,-1])
            assert np.all(after[:,-4:-1]<=before[:,-4:-1])
            changed=np.any(after!=before,axis=1)
            ids=np.frombuffer(actual,'<u2',count=q['numIndices'],offset=m['offsets']['ib']+2*q['indexStart'])
            visible=np.unique(ids[ids!=65535].astype(int)-q['vertexStart'])
            if not changed[visible].any():continue
            xyz=before[:,:12].copy().view('<f4')+origins[area]
            material=m['material_names'][q['material']]
            eligible=np.zeros(len(xyz),bool)
            for edge,room,name,center,half,fade,_ in BANKS:
                if area==room and name==material and set(edge).issubset(ROOMS):
                    eligible|=np.linalg.norm(np.maximum(0.,np.abs(xyz-center)-half),axis=1)<fade
            assert np.all(eligible[changed])
            report.append(dict(room=area,mesh=ix,material=material,visible_vertices=int(changed[visible].sum())))
        assert trial==actual,'native lighting differs from export'
        assert any(r['room']==area for r in report),'no exposed material in this build'
    return dict(sha256=hashlib.sha256(filename.read_bytes()).hexdigest(),banks=report)


if __name__=='__main__':
    result=measure()
    (REVIEW/'Bank checks.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
