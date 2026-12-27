"""Read the archived hunt, then exercise original and new C callbacks offline."""
from bisect import bisect_left
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from build_cairn import BASE, COMBAT, DLL, HERE, LOCAL, OUT, ROOT, digest
from hop_reads import _batches, _clock, _ms, MONSTER_LIST

HUNT=BASE/'Cairn/Live'
TRACK=re.compile(r'\[field-track\] sent (\d+) hp (\d+) ')
NUMBER=re.compile(r'\[field-(hit|loss)\] (sent|received) (\d+) amount (\d+)')
DISPLAY=re.compile(r'\[damage\] (\w+) (\d+) target (\w+) ')
CONTACT=re.compile(r'\[duet-contact\] frame (\d+) shot (\d+) amount (\d+) target (\w+) hp (\d+) ')


def native_zero(path,seat):
    """Resolve the independent HP read in a control batch before the late hit."""
    em=actor=info=0
    for frame,at,reads in _batches(path):
        def u32(addr):
            return reads[addr][1][0] if addr in reads and len(reads[addr][1])==1 else None
        if MONSTER_LIST in reads:
            em=u32(MONSTER_LIST)
            actor=info=0
        if em and em+0x1c in reads:
            actor=u32(em+0x1c)
            info=0
        if actor and actor+0x1428 in reads:
            info=u32(actor+0x1428)
        if not actor or not info or u32(info+0x370)!=0:
            continue
        if (u32(actor+0x1054) or 0)&255!=1 or u32(actor+0x7420) is None:
            continue
        if u32(actor+0x7420)&255!=1-seat:
            continue
        time=reads[info+0x370][0]
        if 0<=time-at<=10:
            return dict(time=_clock(time),frame=frame,actor=f'{actor:08x}',hp=0,owner=1-seat)
    raise AssertionError('No independently resolved zero HP sample')


def archive(folder):
    owner=folder/'HunterA.txt'
    follower=folder/'HunterB.txt'
    history=[]
    sent=[]
    shown=[]
    contacts=[]
    received=[]
    for slot,path in enumerate([owner,follower]):
        with path.open(encoding='utf-8-sig',errors='replace') as log:
            for line in log:
                if not slot and (match:=TRACK.search(line)):
                    history.append((_ms(line),int(match[2])))
                if match:=NUMBER.search(line):
                    if match[2]!=('received' if slot else 'sent'):
                        raise AssertionError('Unexpected owner transition')
                    item=(int(match[3]),match[1],int(match[4]),_ms(line))
                    (received if slot else sent).append(item)
                if not slot and (match:=DISPLAY.search(line)):
                    shown.append((match[1],int(match[2]),match[3],_ms(line)))
                if slot and (match:=CONTACT.search(line)):
                    contacts.append(dict(time=_clock(_ms(line)),frame=int(match[1]),shot=int(match[2]),
                                         amount=int(match[3]),actor=match[4],hp_after=int(match[5])))
    assert [s[0] for s in sent]==list(range(1,545))
    assert [(a,b,c) for a,b,c,_ in sent]==sorted((a,b,c) for a,b,c,_ in received)
    zero=[native_zero(path,slot) for slot,path in enumerate([owner,follower])]
    other_targets=sum(a[2]!=zero[0]['actor'] for a in shown)
    shown=[a for a in shown if a[2]==zero[0]['actor']]
    assert len(sent)==len(shown) and all(abs(x[3]-y[3])<=10 and x[2]==y[1]
                                        for x,y in zip(sent,shown,strict=True))
    assert history[0][1]==1340
    times=[x for x,y in history]
    assert times==sorted(times)
    first_dead=next(at for at,hp in history if hp==0)
    records=[]
    for (seq,category,amount,at),(source,value,actor,when) in zip(sent,shown,strict=True):
        assert actor==zero[0]['actor'] and (source=='unassigned')==(category=='loss')
        i=bisect_left(times,at)-1
        assert i>=0
        previous,hp=history[i]
        records.append(dict(seq=seq,source=source,amount=amount,time=_clock(at),
                            marker_time=_clock(previous),marker_hp=hp,age_ms=at-previous))
    last=records[-1]
    assert [r['seq'] for r in records if r['marker_hp']==0]==[544]
    assert (records[-2]['source'],records[-2]['amount'],records[-2]['marker_hp'])==('melee',1,1)
    assert (last['source'],last['amount'])==('report',11)
    late=contacts[-1]
    assert late['actor']==zero[1]['actor'] and late['shot']==1 and late['amount']==11 and not late['hp_after']
    assert records[-2]['time']<_clock(first_dead)<min(x['time'] for x in zero)
    assert max(x['time'] for x in zero)<late['time']<last['time']
    return records,dict(independent_zeros=zero,first_owner_zero_marker=_clock(first_dead),
                        guest_collision=late,guest_receipt=_clock(dict((k,t) for k,_,_,t in received)[544]),
                        last_three=records[-3:],owner_events=len(records),matching_receipts=len(received),
                        unrelated_target_displays_omitted=other_targets,
                        kinds=dict(Counter(r['source'] for r in records)),
                        start_hp=history[0][1],last_hp=history[-1][1],
                        max_prior_marker_age_ms=max(r['age_ms'] for r in records))


def extract(code,guarded):
    a=code.index('static int delta(')
    b=code.index('static bool (*connected)',a)
    start='static bool terminal_before(' if guarded else 'static void observe_hit('
    c=code.index(start)
    d=code.index('/* partsync owns the outer APPLY',c)
    return code[a:b]+code[c:d]


def execute(name,folder,guarded,records,scratch):
    code=(folder/COMBAT).read_text()
    block=extract(code,guarded)
    (scratch/'callbacks.h').write_text(block)
    exe=['wsl.exe','--cd',str(scratch),'--exec']
    subprocess.run([*exe,'gcc','-std=c11','-O0','-UNDEBUG','-Wall','-Wextra',
                    '-Wno-unused-variable','-Wno-unused-function',f'-DGUARDED={int(guarded)}',
                    'test_cairn_terminal.c','-o','terminal'],check=True)
    rows=[r for r in records if r['source']!='unassigned']
    # Only the terminal state is inferred. No attempt to reconstruct the
    # exact native ordering of earlier HP changes from coarser markers.
    inputs=''.join('{seq} {source} {marker_hp} {marker_hp} {amount}\n'.format(**r) for r in rows)
    out=subprocess.run([*exe,'./terminal'],input=inputs,text=True,capture_output=True)
    if out.returncode:
        raise RuntimeError(f'{name}: {out.stderr}')
    events=[tuple(map(int,line.split())) for line in out.stdout.splitlines()]
    assert [k for k,n,v in events]==[r['seq'] for r in rows]
    excluded=[k for k,n,v in events if not n]
    assert excluded==([544] if guarded else [])
    neutral=sum(r['amount'] for r in records if r['source']=='unassigned')
    total=sum(v for k,n,v in events)
    assert neutral==476 and total==(864 if guarded else 875)
    return dict(source=digest(folder/COMBAT),module=digest(folder/DLL),callbacks=len(events),
                kept=sum(n for k,n,v in events),excluded=excluded,numbered=total,
                neutral_carried_unchanged=neutral,combined=neutral+total,
                previous_finisher_543=next(v for k,n,v in events if k==543),controls='passed')


def replay(folder=HUNT):
    if not __debug__:
        raise RuntimeError('Verification requires active assertions')
    records,evidence=archive(folder)
    build=json.loads((OUT/'Build.json').read_text())
    assert build['source']==digest(HERE/'build_cairn.py')
    results={}
    with TemporaryDirectory(dir=ROOT) as tmp:
        scratch=Path(tmp)
        shutil.copy2(HERE/'test_cairn_terminal.c',scratch)
        for kind in ('release','test'):
            before,after=[ROOT/(key+'-'+kind) for key in ('highvalley','cairn')]
            assert digest(after/COMBAT)==build[kind]['combat']
            assert digest(after/DLL)==digest(after/LOCAL)==build[kind]['hud']
            assert digest(before/COMBAT)==build[kind]['baseline']['combat']
            assert digest(before/DLL)==build[kind]['baseline']['hud']
            a,b=[(base/COMBAT).read_text() for base in (before,after)]
            # The actual emit, credit, packet encode/decode, display queue,
            # loss reconciliation and replica functions outside the observers
            # must be identical, including all downstream guard conditions.
            assert a[:a.index('static void observe_hit(')]==b[:b.index('/* Gate only the Expedition HUD.')]
            assert a[a.index('/* partsync owns the outer APPLY'):]==b[b.index('/* partsync owns the outer APPLY'):]
            for guarded,home in [(False,before),(True,after)]:
                results[home.name]=execute(home.name,home,guarded,records,scratch)
    return dict(scope='Archived marker replay and simulated native calls into the actual C observer '
                'bodies. Previous owner markers are proxies for callback-entry HP. They do not '
                'capture the exact HP at every native call. Independent zero reads precede '
                'the final guest collision and owner report. Unassigned losses are carried '
                'unchanged. No live candidate run, network simulation or claim of game HP changes.',
                traces={n:digest(folder/n) for n in ('HunterA.txt','HunterB.txt')},
                tests={n:digest(HERE/n) for n in ('verify_cairn_terminal.py','test_cairn_terminal.c')},
                evidence=evidence,replay=results,
                controls=['exact kill and overkill', 'already dead and still alive', 'unreadable HP or ID',
                    'unpaired, disconnected, wrong quest and room', 'small target', 'nested delayed blast',
                    'non-owner and zero report delta', 'previous pending report restored'],
                limits='Each remote decision uses the pre-hitsync apply snapshot. A death inside '
                       'one native apply and multiple reports nested in that same interval are '
                       'not distinguishable from an initially live target. Existing killing '
                       'and overkill numbers are never clamped to remaining HP.')


if __name__=='__main__':
    report=replay()
    if '--save' in sys.argv:
        (OUT/'Replay.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2))
