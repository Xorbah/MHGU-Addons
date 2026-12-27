"""Replay seven captured Frontier camera positions against a packed night stage."""
from pathlib import Path
from struct import unpack
import json, math, re
from conversion_camera import _capture
from conversion_projection import compare_pose, inspect
from ridgeway_five import scene
from verify_pond import ART
from build_duet import BASE,ROOT,digest

OUT=BASE/'Ridgeway/Camera'


def samples(folder,label):
    rows=(folder/'log.txt').read_text(errors='replace').splitlines()
    index=0
    for line,text in enumerate(rows):
        m=re.search(r'\[vk\] saved shots/'+label+r'(\d\d)\.png',text)
        if not m:
            continue
        name=label+m[1]
        assert _capture(folder,name+'.png'), name
        begin=next(k for k in range(line-1,index-1,-1) if '[control] frame ' in rows[k])
        parts={}
        for r in rows[begin:line]:
            if '[peek] ' not in r:continue
            addr,values=r.split('[peek] ')[1].split(': ')
            parts[addr]=[unpack('>f',bytes.fromhex(x))[0] for x in values.split()]
        feet=next(x for x in parts.values() if len(x)==3)
        _,near,aspect,fov=parts['0c100090']
        eye=parts['0c1000a0'][:3]
        up=parts['0c1000b0'][:3]
        inferred='0c1000c0' not in parts
        assert not inferred or name=='Obstruct01'
        target=[feet[0],feet[1]+170,feet[2]] if inferred else parts['0c1000c0'][:3]
        assert abs(aspect-16/9)<.001 and near==16 and fov==50
        assert math.dist(target,[feet[0],feet[1]+170,feet[2]])<3
        yield dict(image=name+'.png',feet=feet,target_inferred=inferred,
                   lens=dict(eye=eye,target=target,up=up,near=near,vertical_fov=fov,aspect=aspect))
        index=line+1


def probe(profile,side='Before'):
    stage=ROOT/profile/ART
    layers=scene(stage)
    faces=[]
    for k,tri in layers.items():
        for a,b,c in tri.tolist():
            u,v=[[z-x for x,z in zip(a,q)] for q in (b,c)]
            if sum((u[i-1]*v[i]-u[i]*v[i-1])**2 for i in range(3))<1.e-10:continue
            faces.append(dict(part=k,xyz=[a,b,c]))
    result=list(samples(OUT/side,'Obstruct' if side=='Before' else 'Focus'))
    prefix='Obstruct' if side=='Before' else 'Focus'
    assert [s['image'] for s in result]==[f'{prefix}{i:02d}.png' for i in range(1,8)]
    for r in result:
        r.update(inspect(r['lens'],faces))
    return dict(scope='Nine by nine two-sided ray grid between near clip and subject depth. '
                'The first original target uses the measured player height offset. '
                'Review each screenshot independently for visibility, materials and holes.',
                profile=profile,stage=digest(stage),positions=side,views=result)


if __name__=='__main__':
    import sys
    reports=[]
    for profile,side,name in [('eaves-night','Before','Obstructions'),
                              ('arbor-night','Before','Comparison'),('arbor-night','After','Revisit')]:
        if not (ROOT/profile/ART).exists() or not (OUT/side/'log.txt').exists():
            if '--complete' in sys.argv:raise ValueError('Missing final stage or camera observations')
            continue
        result=probe(profile,side)
        reports.append(result)
        (OUT/(name+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        print(name,[(r['center'],r['hit_rays']) for r in result['views']])
    if len(reports)==3:
        old,fixed,walk=reports
        assert fixed['stage']==walk['stage'] and old['stage']!=fixed['stage']
        assert fixed['stage']==json.loads((OUT.parent/'Installed.json').read_text())['stage']
        pairs=[compare_pose(*group) for group in zip(*(r['views'] for r in reports),strict=True)]
        result=dict(scope='Original, fixed-camera replay and new walk, in that order. '
                          'Offsets use the two measured captures. Geometry alone cannot verify visibility.',
                    previous=old['stage'],installed=fixed['stage'],views=pairs)
        (OUT/'Paired.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        if '--complete' in sys.argv:
            assert not any(r['replayed_center'] for r in pairs), 'Original obstruction regressed'
