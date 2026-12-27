"""Pair independent game-clock monster reads from two existing hunt logs.

No CSV input or marker coordinates. The owner marker HP defines the combat
window. A sample must contain its own actor, hunter, room, HP and ownership
reads in one control frame, including the native actor's exact XYZ timestamp.
"""
from bisect import bisect_left
import json
import math
from pathlib import Path
import re
import struct

from drift_metrics import FRAME, _delta, _ms, _read

SKEW_MS=10
PLAYER_LIST=0x1A85B58
MONSTER_LIST=0x1A51FE0
PEEK=re.compile(r'\[peek\] ([0-9a-fA-F]{8}): ((?:[0-9a-fA-F]{8} ?)+)\s*$')


def _clock(ms):
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'


def _xyz(words):
    return struct.unpack('<fff',struct.pack('<III',*words))


def _batches(path):
    """Keep simultaneous requests separate, even on repeated frame numbers."""
    current=None
    with path.open(encoding='utf-8-sig',errors='replace') as fp:
        for line in fp:
            if '[control] frame ' in line:
                if current is not None:yield current
                match=FRAME.search(line)
                current=(int(match[1]),_ms(line),{}) if match else None
            elif current is not None and '[peek] ' in line:
                m=PEEK.search(line)
                if not m:continue
                addr=int(m[1],16)
                if addr in current[2]:
                    # Never stitch together ambiguous partial batches.
                    current=None
                    continue
                current[2][addr]=(_ms(line),tuple(int(w,16) for w in m[2].split()))
    if current is not None:yield current


def _observed(path,slot,first,last,initial):
    player_list=monster_list=hunter=actor=info=0
    frames={}
    ambiguous=set()
    bindings=set()
    for frame,when,reads in _batches(path):
        def scalar(addr):
            return reads[addr][1][0] if addr in reads and len(reads[addr][1])==1 else 0

        # Re-resolve pointers after a cart, an actor replacement or a restart.
        if PLAYER_LIST in reads:
            player_list=scalar(PLAYER_LIST)
            hunter=0
        if MONSTER_LIST in reads:
            monster_list=scalar(MONSTER_LIST)
            actor=info=0
        if player_list and player_list+0x1c+4*slot in reads:
            hunter=scalar(player_list+0x1c+4*slot)
        if monster_list and monster_list+0x1c in reads:
            actor=scalar(monster_list+0x1c)
            info=0
        if actor and actor+0x1428 in reads:
            info=scalar(actor+0x1428)
        if not (hunter and actor and info) or len({actor,info,hunter})<3:continue
        needed=(hunter+0x40,hunter+0x1054,actor+0x40,actor+0x1054,actor+0x7420,info+0x370)
        if any(addr not in reads for addr in needed):continue
        if any(len(reads[addr][1])!=size for addr,size in zip(needed,(3,1,3,1,1,1))):continue
        if any(not 0<=_delta(reads[addr][0],when)<=SKEW_MS for addr in needed):continue
        if scalar(hunter+0x1054)&255!=1 or scalar(actor+0x1054)&255!=1:continue
        if scalar(actor+0x7420)&255!=1-slot:continue
        at,words=reads[actor+0x40]
        elapsed=_delta(at,first)
        if not 0<=elapsed<=_delta(last,first):continue
        health=scalar(info+0x370)
        if not 0<health<=initial or (slot==0 and health==initial):continue
        pos=_xyz(words)
        if not all(abs(v)<150000 for v in pos):continue
        bindings.add((hunter,actor,info))
        if frame in frames:
            if frames[frame][3:]!=(pos,health,actor):ambiguous.add(frame)
            continue
        frames[frame]=(elapsed,at,frame,pos,health,actor)
    data=sorted(v for f,v in frames.items() if f not in ambiguous)
    return data,[dict(hunter=hex(p),monster=hex(a),info=hex(b)) for p,a,b in sorted(bindings)]


def _nearest(t,times):
    # Refuse ties. Neither client may be paired more than once.
    index=bisect_left(times,t)
    candidates=sorted((abs(times[j]-t),j) for j in range(max(0,index-2),min(len(times),index+2)))
    if not candidates or candidates[0][0]>SKEW_MS:return None
    if len(candidates)>1 and candidates[0][0]==candidates[1][0]:return None
    return candidates[0][1]


def _summary(pairs,key):
    values=sorted(p[key] for p in pairs)
    def percentile(q):
        return values[math.ceil(len(values)*q)-1] if values else None
    return dict(samples=len(values),median=percentile(.5),p95=percentile(.95),
                p99=percentile(.99),max=percentile(1),
                **{f'over_{n}':sum(x>n for x in values) for n in (100,300,500,900)})


def analyze(folder):
    """Return fresh, mutually nearest direct actor observations and error summaries."""
    folder=Path(folder)
    host,guest=folder/'HunterA.txt',folder/'HunterB.txt'
    _,sent=_read(host,'sent')
    if not sent:raise ValueError('No owner HP markers')
    initial=next(iter(sent.values()))[1]
    times=[at for at,hp,_,_ in sent.values() if 0<hp<initial]
    if not times:raise ValueError('No living target after the first HP loss')
    start,end=times[0],times[-1]
    a,host_ids=_observed(host,0,start,end,initial)
    b,guest_ids=_observed(guest,1,start,end,initial)
    ta,tb=[r[0] for r in a],[r[0] for r in b]
    pairs=[]
    for i,(tick,at,frame,pos,hp,_) in enumerate(a):
        j=_nearest(tick,tb)
        if j is None or _nearest(tb[j],ta)!=i:continue
        stamp,gt,gf,native,guest_hp,_=b[j]
        pairs.append(dict(host_frame=frame,guest_frame=gf,host_timestamp=_clock(at),
                          guest_timestamp=_clock(gt),skew_ms=abs(stamp-tick),
                          host=[round(x,4) for x in pos],guest=[round(x,4) for x in native],
                          host_hp=hp,guest_hp=guest_hp,
                          vertical=round(abs(pos[1]-native[1]),4),
                          horizontal=round(math.hypot(pos[0]-native[0],pos[2]-native[2]),4),
                          distance=round(math.dist(pos,native),4)))
    return dict(scope='Native monster XYZ from complete per-frame control reads. '
                      'Same-PC game clock, unique mutual nearest match. Room 1 on both clients, '
                      'host owner and guest follower, from first HP loss through last live marker.',
                max_skew_ms=SKEW_MS,starting_hp=initial,start=_clock(start),end=_clock(end),
                bindings=dict(host=host_ids,guest=guest_ids),host_reads=len(a),guest_reads=len(b),
                samples=len(pairs),vertical=_summary(pairs,'vertical'),
                horizontal=_summary(pairs,'horizontal'),distance=_summary(pairs,'distance'),
                worst=sorted(pairs,key=lambda p:p['vertical'],reverse=True)[:5],observations=pairs)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--all',action='store_true',help='Print every paired position')
    args=parser.parse_args()
    result=analyze(args.folder)
    if not args.all:result.pop('observations')
    print(json.dumps(result,indent=2,allow_nan=False))
