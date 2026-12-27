"""Compare the two packed night stages over the walkable Area 1 pond."""
import json
from pathlib import Path

import numpy as np

from field import GAME, HERE, MOD, ROOT, entries, mod
from check_views import scene_faces
from sightlines import triangle_box
from verify_hop import read, sha, settle_release

BASE = HERE.parents[1]/'Review/Expedition/Recovery'
OUT = BASE/'Pond'
ROM = Path('mods/Connected Frontier/romfs/nativeNX')
ART = ROM/'arc/stage/m01n/a01.arc'
BEFORE, AFTER = ROOT/'frontier-night', ROOT/'pond-night'

# Swept volumes around the two observed views. Test only the added scenery,
# since the existing floor and native backdrop bound the water here.
VIEWS = {
    'quest finish': ((3290.,-70.,-4150.),(320.,190.,350.)),
    'walk back': ((2960.,-70.,-4090.),(290.,190.,255.)),
}


def read_stage(home):
    archive = entries(home/ART)
    name = next(n for n,t,b in archive if t==MOD and n.endswith('m01a01n'))
    model = mod.parse(next(b for n,t,b in archive if (n,t)==(name,MOD)))
    from hashlib import sha256
    other = [(n,t,sha256(b).hexdigest()) for n,t,b in archive if (n,t)!=(name,MOD)]
    return model, other


def review():
    checks = read(OUT/'Archive checks.json')
    scans = read(OUT/'Sightlines.json')
    assert checks['sha256']==scans['sha256']==sha(AFTER/ART)
    assert not any(scans['totals'].values()) and not scans['isolated_high_faces']
    assert checks['links']==18 and checks['supported_ends']==36
    assert not checks['camera_corridor_intrusions']
    recorded = read(BASE/'Installed.json')['Night']
    installed = settle_release(read(BASE.parent/'Landing/Installed.json'))['Night']
    assert recorded['stage']==installed['stage']==sha(BEFORE/ART)!=checks['sha256']
    assert installed['hud']==sha(BEFORE/'engine_modules/CircularHUD/CircularHUD.dll')
    files = [p.relative_to(BEFORE) for p in (BEFORE/'mods').rglob('*') if p.is_file()]
    assert set(files)=={p.relative_to(AFTER) for p in (AFTER/'mods').rglob('*') if p.is_file()}
    identical = {}
    for p in [*files,Path('engine_modules/CircularHUD/frontier.bin'),Path('routes.json')]:
        if p!=ART:
            identical[p.as_posix()] = sha(BEFORE/p)
            assert identical[p.as_posix()]==sha(AFTER/p), p
    a, old = read_stage(BEFORE)
    b, new = read_stage(AFTER)
    assert old==new and a['ib']==b['ib']
    native = entries(GAME/'arc/stage/m01n/a01.arc')
    count = len(mod.parse(next(b for n,t,b in native if t==MOD and
                               n.endswith('m01a01n')))['mesh_list'])
    assert count==72
    changed = []
    measured = {k:{'before':0,'after':0} for k in VIEWS}
    for i,(m,n) in enumerate(zip(a['mesh_list'],b['mesh_list'],strict=True)):
        assert m['raw']==n['raw']
        start = m['streamOff']+m['vertexStart']*m['stride']
        stop = start+m['stride']*m['numVertices']
        if a['vb'][start:stop]!=b['vb'][start:stop]:
            changed.append(i)
        if i<count:
            continue
        for model,q,key in [(a,m,'before'),(b,n,'after')]:
            tri = scene_faces(dict(model,mesh_list=[q]),0)
            for label,(centre,half) in VIEWS.items():
                measured[label][key] += int(triangle_box(tri-centre,np.array(half)).sum())
    assert changed==[73,80], changed
    for label,v in measured.items():
        assert v['before']>0 and v['after']==0, (label,v)
    return dict(before=installed['stage'],after=checks['sha256'],unchanged=identical,
                unchanged_other_entries=len(new),changed_meshes=changed,intersections=measured,
                scope='Packed meshes, both windings. Check the game views and controls separately.')



def verify_walk(name, quest, expected, target):
    import csv
    import re
    import math
    from settle_finish import _png
    folder = OUT/name
    log = (folder/'log.txt').read_text(errors='replace')
    inputs = (folder/'input.txt').read_text()
    assert not re.search(r'^(?:poke|warp|force|kill|summon)\b',inputs,re.M)
    assert '[exit] code 0' in log
    assert expected+'/mods/Connected Frontier/romfs' in log
    assert 'frontier-night/engine_modules/CircularHUD/CircularHUD.dll' in log
    if quest==10106:
        assert 'quest 10106, 2 hunter(s)' in log and 'context: hunt' in log
        assert '[replica] '+('publisher' if name=='HunterA' else 'follower')+' ready' in log
        assert 'frame rate target 30' in log and 'frame rate target 60' not in log.split('frame rate target 30')[-1]
    else:
        assert '[quickhunt] quest 303' in log
    with (folder/'Survey.csv').open(newline='') as fp:
        rows = list(csv.DictReader(fp))
    xyz = [[float(r[k]) for k in ('x','y','z')] for r in rows]
    assert len(rows)>100 and math.dist(xyz[0],[-2738.,385.,8518.])<400.
    assert all(r['room']=='1' and int(r['hp'])>0 and int(r['monsterHP'])>0 for r in rows)
    assert math.dist(xyz[-1],target)<175., xyz[-1]
    frames = ['SurveyEnd','Turn','Inland'] if quest==303 else ['SurveyEnd','Together']
    for frame in frames:
        assert _png(folder/(frame+'.png'))=='present' and f'shots/{frame}.png' in log
    return dict(quest=quest,samples=len(rows),start=xyz[0],finish=xyz[-1],frames=frames)


def view_checks():
    finish = [3531.38,-348.12,-4382.05]
    walks = {}
    for name in ('Before','After','HunterA','HunterB'):
        quest = 303 if name in ('Before','After') else 10106
        target = [3030.,-359.,-4025.] if name=='HunterB' else finish
        walks[name] = verify_walk(name,quest,'frontier-night' if name=='Before' else 'pond-night',target)
    return walks

if __name__=='__main__':
    report = review()
    (OUT/'Comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    if (OUT/'HunterA').exists() or (OUT/'HunterB').exists():
        views = view_checks()
        # The pond walks predate the camp and Area 5 camera rebuilds.
        archived = BASE.parent/'Ridgeway/PreviousLauncher.ps1.txt'
        launcher = archived if archived.is_file() else HERE.parent/'Start-Field.ps1'
        assert "if ($LocalCorrection) { Join-Path $lab 'pond-night\\mods' }" in launcher.read_text(encoding='utf-8-sig')
        # These walks were recorded with the Pool HUD, even after later upgrades.
        manifest = dict(launcher=sha(launcher), stage=report['after'],
                        module=read(BASE/'Installed.json')['Night']['hud'],
                        source=sha(HERE/'trails.py'), walks=views,
                        scope='Two solo camera walks and a two-client pond check. The full quest clear used the earlier scenery.')
        if (BASE.parent/'Duet/Installed.json').exists():
            assert read(OUT/'Installed.json')==manifest
        else:
            (OUT/'Installed.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(report['changed_meshes'],report['intersections'])
