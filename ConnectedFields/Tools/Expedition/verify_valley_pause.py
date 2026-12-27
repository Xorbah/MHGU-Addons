"""Offline comparison of Crest and its optional valley-only pause handling."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from crest_gate import HERE, integrate as crest
from valley_pause import gates, integrate
from verify_crest_gate import LIVE
from verify_arrivals import ROOT, _sha
from glide_draws import read_draws
from drift_metrics import _ms, _delta


def replay(folder=LIVE,combat=None):
    if not __debug__:raise RuntimeError('Assertions required')
    if combat is None:combat=crest((ROOT/'summit-release/hud_src/combat.h').read_text())
    candidate=integrate(combat)
    assert candidate.count(gates())==1 and candidate.count((HERE/'valley_pause.h').read_text().strip())==1
    folder=Path(folder)
    host={r.serial:r for r in read_draws(folder/'HunterA.txt')}
    guest={g.frame:g for g in read_draws(folder/'HunterB.txt')}
    checks={};markers={}
    for line in (folder/'HunterB.txt').open(errors='replace'):
        if '[replica-check] ' in line:
            w=line.split();checks[int(w[2])]=w
        if '[field-track] used ' in line:
            w=line.split();markers[int(w[3])]=w
    late=[guest[k].now for k in (25421,25422)]
    marker=markers[2490]
    check=checks[6693]
    assert int(marker[5])==int(check[16])==int(check[18])==host[6693].hp
    assert int(check[10])==1 and all(checks[k][12]=='0' for k in (6689,6691,6693))
    stamp=host[6693].published+float(check[4])-_delta(_ms(check[0]),_ms(marker[0]))/1000
    assert all(.18<t-host[6691].published<.32 for t in late)
    ages={k:float(checks[k][4]) for k in (6689,6691,6693)}
    assert 6690 not in checks and 6692 not in checks
    rows=[]
    for spaced in (False,True):
        rows.append([host[6634].epoch,*late,stamp,*marker[7:10]])
        for k in range(6634,6727):
            h=host[k]
            age=ages.get(k,-1 if k in (6690,6692) else .015) if spaced else .015
            rows.append([h.hp,h.published,*h.actor,age])
    env=os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR',str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR',str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        exe=Path(tmp)/'test_valley.exe'
        (Path(tmp)/'gates.h').write_text(gates())
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),'-I',tmp,
            str(HERE/'test_valley_pause.c'),'-o',str(exe)],cwd=ROOT,env=env,check=True)
        text=''.join(' '.join(map(str,r))+'\n' for r in rows)
        lines=subprocess.run([str(exe)],input=text,text=True,stdout=subprocess.PIPE,check=True).stdout.splitlines()
    tests=[list(map(int,l.split()[1:])) for l in lines if l.startswith('pass ')]
    controls=[l.split()[1] for l in lines if l.startswith('reject ')]
    assert tests==[[0,6653,71,0,6692,6726],[1,6653,67,2,6693,6726]],tests
    assert len(set(controls))==20
    return dict(scope='Conditional offline C replay using measured Summit host trajectory. '
        'Mode one assumes a fresh client at each publication. Mode two uses recorded callback ages '
        'at 6689,6691,6693, marker 2490 and two guest draw clocks as proxies for late callbacks. '
        'The 6690,6692 callbacks are omitted, as no check was logged. Other callbacks assume 15 ms '
        'age, agreement, valid IDs and travel. Both assume a previously established flight with '
        'fresh owner status. No interpolation or guest writes and no assertion of live success.',
        policy=_sha(HERE/'valley_pause.h'),test=_sha(HERE/'test_valley_pause.c'),
        measured_gap_ms=round((host[6692].published-host[6691].published)*1000,3),
        measured_ages_ms={str(k):round(1000*v,3) for k,v in ages.items()},
        scenarios=[dict(first_air=r[1],air_updates=r[2],stale_holds=r[3],
        old_reset=r[4],resumed=r[4],landed=r[5]) for r in tests],rejections=controls)


if __name__=='__main__':
    print(json.dumps(replay(),indent=2,allow_nan=False))
