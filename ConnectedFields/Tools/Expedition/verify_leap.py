"""Isolate two measured frame stalls from the prior same-PC combat trace."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

from drift_metrics import _read, _delta
from field import ROOT

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'Review/Expedition'


def cases():
    _,used=_read(BASE/'Return/Local/HunterB.txt','used')
    result=[]
    for left,right in [(2531,2554),(2573,2592)]:
        ids=[k for k in used if left<=k<=right]
        at=max(ids,key=lambda k:math.dist(*used[k][2:]))
        times=[used[k][0] for k in ids if k<=at]
        gap=max(_delta(b,a) for a,b in zip(times,times[1:]))
        _,hp,owner,guest=used[at]
        assert math.dist(owner,guest)>2000 and 450<gap<4000
        result.append(dict(marker=at,observed_interval_ms=gap,health=hp,owner=owner,guest=guest))
    return result


def replay():
    trials=cases()
    data=''.join(' '.join(map(str,[r['observed_interval_ms']/1000,r['health'],
                                 *r['guest'],*r['owner']]))+'\n' for r in trials)
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        zig=ROOT.parent/'windows-tools/ziglang/zig.exe'
        exe=Path(temp)/'leap.exe'
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra','-Werror',
                        str(HERE/'test_leap.c'),'-o',str(exe)],check=True,cwd=ROOT)
        rows=subprocess.run([str(exe)],input=data,text=True,capture_output=True,check=True).stdout.splitlines()
    assert len(rows)==len(trials)
    for r,row in zip(trials,rows):
        initial,final,step,first,near,settled=map(float,row.split())
        assert abs(initial-math.dist(r['owner'],r['guest']))<.01 and final<=12.01
        r.update(start_gap=initial,final_gap=final,largest_step=step,first_step_frame=int(first),
                 close_range_frame=int(near),within_12_units_seconds=round(settled/30,3))
    return dict(scope='Measured marker gaps and coordinates, simulated stationary recovery at 30 Hz. No native movement or packet replay.',
                policy=hashlib.sha256((HERE/'replica.h').read_bytes()).hexdigest(),trials=trials)


if __name__=='__main__':
    report=replay()
    out=BASE/'Drift'
    out.mkdir(exist_ok=True)
    (out/'Leaps.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)
