"""Measure local observations on the shared monotonic clock, never by frame number."""
import argparse
from bisect import bisect_left
from dataclasses import dataclass
import json
from math import dist, isfinite
from pathlib import Path


@dataclass(frozen=True)
class Draw:
    frame: int
    time: float
    epoch: int
    serial: int
    published: float
    hp: int
    native: tuple
    marker: tuple


def read(path,role):
    rows=[]
    epochs=set()
    roles=[]
    with Path(path).open('rb') as f:
        for line in f:
            if not line.endswith(b'\n'):
                break
            if b' [replica] ' in line and b' ready' in line:
                roles.append(line.split()[2].decode())
            if b' [glide] ' not in line:
                continue
            w=line.split()
            if len(w)!=19 or w[1]!=b'[glide]':
                raise ValueError('Malformed draw')
            if not all(isfinite(float(x)) for x in w[2:]):
                raise ValueError('Non-finite draw')
            row=Draw(int(w[2]),float(w[3]),int(w[4]),int(w[5]),float(w[6]),int(w[7]),
                     tuple(map(float,w[10:13])),tuple(map(float,w[16:19])))
            if not row.epoch or not row.serial:
                continue
            if row.published>row.time or not row.hp or row.hp>99999:
                raise ValueError('Invalid draw clock or live HP')
            if rows and (row.time<=rows[-1].time or row.frame<=rows[-1].frame):
                raise ValueError('Unordered drawing stream')
            epochs.add(row.epoch)
            rows.append(row)
    if roles!=[role] or len(epochs)!=1 or not rows:
        raise ValueError('Expected one active role and quest epoch')
    return rows


def summary(pairs,key):
    gaps=sorted(x[key] for x in pairs if x[key] is not None)
    if not gaps:
        return None
    return dict(pairs=len(gaps),median=gaps[len(gaps)//2],p95=gaps[int(.95*(len(gaps)-1))],
                maximum=gaps[-1],over_1400=sum(x>1400 for x in gaps))


def compare(host,guest):
    if not host or not guest or host[0].epoch!=guest[0].epoch:
        raise ValueError('Different or missing epochs')
    clocks=[r.time for r in host]
    pairs=[]
    for g in guest:
        j=bisect_left(clocks,g.time)
        h=min(host[max(0,j-1):j+1],key=lambda h:abs(h.time-g.time))
        if h.epoch!=g.epoch or abs(h.time-g.time)>.0100001:
            continue
        # -500000 is a hidden marker. Exclude it from the map comparison.
        chart=None if g.marker[0]<-100000 else round(dist(h.native[::2],g.marker[::2]),3)
        pairs.append(dict(host_frame=h.frame,guest_frame=g.frame,owner=h.serial,committed=g.serial,
                          host_time=h.time,guest_time=g.time,skew_ms=round(1000*(g.time-h.time),3),
                          gap=round(dist(h.native,g.native),3),vertical=round(abs(h.native[1]-g.native[1]),3),
                          chart=chart,hp=[h.hp,g.hp],height=[h.native[1],g.native[1]]))
    if not pairs:
        raise ValueError('No near-simultaneous local samples')
    groups=[]
    for s in pairs:
        if s['gap']<=1400:
            continue
        if not groups or s['guest_time']-groups[-1][-1]['guest_time']>.35:
            groups.append([])
        groups[-1].append(s)
    large=[dict(first=g[0]['guest_time'],last=g[-1]['guest_time'],samples=len(g),
                worst=max(g,key=lambda row:row['gap'])) for g in groups]
    # A sharp native drop may straddle two neighboring draws. Measure when
    # each client first drew the low pose, separately from the spatial error.
    def falls(rows):
        return [(x,y) for x,y in zip(rows,rows[1:]) if x.native[1]>5000 and
                y.native[1]<1500 and 0<y.time-x.time<.25]
    others=falls(guest)
    drops=[]
    for a,b in falls(host):
        match=[(x,y) for x,y in others if -.25<y.time-b.time<5 and
               abs(y.hp-b.hp)<=1 and dist(y.native,b.native)<480]
        item=dict(before=a.frame,after=b.frame,owner_serial=b.serial,
                  owner_at=b.time,owner_position=b.native,guest=None)
        if len(match)==1:
            x,y=match[0]
            item['guest']=dict(before=x.frame,after=y.frame,delay_ms=round(1000*(y.time-b.time),3),
                                position=y.native,gap=round(dist(y.native,b.native),3))
        drops.append(item)
    return dict(owner_draws=len(host),guest_draws=len(guest),epoch=host[0].epoch,
                space=summary(pairs,'gap'),height=summary(pairs,'vertical'),map_xz=summary(pairs,'chart'),
                excursions=large,sharp_drops=drops,
                limit='Nearest host draw per guest draw within 10 ms. Draws can share a host sample. '
                      'The map uses horizontal position only. A gap across a sharp drop does not measure '
                      'its duration. Draw observations do not prove frame presentation.')


def measure(folder,pair):
    return compare(*(read(Path(folder)/f'{pair}{i}/log.txt',role)
                     for i,role in enumerate(('publisher','follower'))))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('pair')
    args=cli.parse_args()
    print(json.dumps(measure(args.folder,args.pair),indent=2,allow_nan=False))
