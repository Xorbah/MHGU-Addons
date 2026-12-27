"""Reproduce the camp-return trial's stale hit with the actual compiled owner policy."""
from pathlib import Path
import hashlib
import json
import subprocess
import tempfile

from verify_followup import seconds
from verify_return import BASE
from verify_refinement import packets

HERE=Path(__file__).resolve().parent


def exercise(exe):
    lines=(BASE/'Local/HunterA.txt').read_text().splitlines()
    numbered=packets(lines,'sent')
    health=[(seconds(l),int(l.split()[5])) for l in lines if '[field-track] sent ' in l]
    hit=numbered[11]
    after=next((t,n) for t,n in health if t>hit[2])
    previous=next((t,n) for t,n in reversed(health) if t<hit[2])
    extra=numbered[12]
    assert hit[:2]==('[field-hit]',1) and extra[:2]==('[field-loss]',1)
    assert previous[1]-after[1]==1 and .35<after[0]-hit[2]<.50
    assert not any(n!=after[1] for t,n in health if after[0]<=t<=extra[2])
    assert all(a[1]>=b[1] for a,b in zip(health,health[1:]))
    # Marker transmission is throttled. Model a valid, fresh internal observation
    # before the confirmed hit. Preserve the recorded hit/drop/duplicate offsets.
    case=f'1.950 S {previous[1]}\n2.000 H 1\n'
    case+=f'{2+after[0]-hit[2]:.3f} S {after[1]}\n{2+extra[2]-hit[2]:.3f} S {after[1]}\n'
    def run(data):
        return subprocess.run([str(exe)],input=data,text=True,capture_output=True,check=True).stdout.strip()
    assert not run(case)
    timeline=[]
    for line in lines:
        if '[field-hit] sent ' in line:kind='H'
        elif '[field-track] sent ' in line:kind='S'
        else:continue
        timeline.append(f'{seconds(line):.3f} {kind} {int(line.split()[5])}\n')
    assert not run(''.join(timeline))
    confirmed=sum(row[1] for row in numbered.values() if row[0]=='[field-hit]')
    assert confirmed==health[0][1]-health[-1][1]==289
    return dict(scope='Compiled owner policy replay. Internal pre-hit sample modeled separately from the recorded marker timeline.',
                hit_to_hp_ms=round((after[0]-hit[2])*1000),hit_to_duplicate_ms=round((extra[2]-hit[2])*1000),
                live_neutral_sequence=12,marker_samples=len(health),confirmed_damage=confirmed,
                net_hp_change=health[0][1]-health[-1][1],replayed_extra_damage=0,
                source={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest()
                        for n in ('loss.h','stall_credit.h','pair_loss.h','test_loss.c','receipt.h','pair_receipt.h','pair_hits.h')})


if __name__=='__main__':
    from field import ROOT
    zig=ROOT.parent/'windows-tools/ziglang/zig.exe'
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        exe=Path(d)/'policy.exe'
        subprocess.run([str(zig),'cc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra','-Werror',
                        str(HERE/'test_loss.c'),'-o',str(exe)],check=True,cwd=ROOT)
        result=exercise(exe)
    (BASE/'Timing.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k!='source'})
