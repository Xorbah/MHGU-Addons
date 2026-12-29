"""Bounded, read-only measurements of the two local observers and game logs."""
import csv
from collections import Counter
import io
import math
from pathlib import Path
import re
import statistics


def complete(path):
    raw = Path(path).read_bytes()
    return raw[:raw.rfind(b'\n')+1].decode('utf-8-sig',errors='replace').splitlines()


def native(log):
    rolls=[]
    flights=[]
    releases=[]
    current=None
    previous=None
    frames=0
    for row in log:
        bits=row.split()
        if len(bits)>=3 and bits[1]=='[larch]':
            if bits[2]=='flight':
                flights.append((int(bits[3]),int(bits[5])))
            if bits[2]=='release':
                releases.append(row)
        if len(bits)!=19 or bits[1]!='[glide]':
            continue
        now=float(bits[3])
        hp=int(bits[7])
        if previous is not None and previous==0 and hp>0:
            raise ValueError('new hunt in snapshot')
        if previous is not None and hp>previous and not current:
            current=dict(time=bits[0],start=now,prior=previous,peak=hp,frame=int(bits[2]))
        if current:
            current['peak']=max(current['peak'],hp)
            if hp<=current['prior']:
                current['elapsed']=round(now-current.pop('start'),6)
                rolls.append(current)
                current=None
        previous=hp
        frames+=1
    if current:
        current.pop('start')
        current['elapsed']=None
        rolls.append(current)
    return dict(draws=frames,rises=len(rolls),episodes=rolls,flight_phases=dict(Counter(k for n,k in flights)),
                flight_first=flights[0][0] if flights else None,flight_last=flights[-1][0] if flights else None,
                releases=releases)


def measure(root,pair):
    host,guest=[Path(root)/(pair+str(i)) for i in range(2)]
    ro=list(csv.reader(complete(host/'observations.csv')))[1:]
    acts=list(csv.reader(complete(host/'actions.csv')))[1:]
    snapshots=[]
    if abs(len(ro)-len(acts))>1:
        raise ValueError('inconsistent sample counts')
    for row,action in zip(ro,acts):
        if len(row)!=28 or len(action)!=8 or row[0:3:2]+row[14:17:2]!=[action[0],action[1],action[3],action[4]]:
            raise ValueError('unpaired sample')
        x=list(map(float,row))
        if not all(map(math.isfinite,x)) or (x[13],x[27])!=(1,0):
            raise ValueError('invalid or changed roles')
        if not (x[11]==x[25]==1):
            raise ValueError('monster room transition')
        skew=abs(x[0]-x[14])
        good=skew<=.050001 and max(x[1],x[15])<=.100001
        snapshots.append(dict(t=x[0],g=x[14],dt=round(skew,5),ok=good,
              hpos=x[8:11],gpos=x[22:25],hp=[int(x[12]),int(x[26])],
              gap=round(math.dist(x[8:11],x[22:25]),3),
              number=int(action[-2]),event=action[-1],motion=[int(action[2]),int(action[5])]))
    out=[]
    for number in sorted({s['number'] for s in snapshots if s['event']=='Takeoff'}):
        split=[s for s in snapshots if s['number']==number]
        land=next((s for s in split if s['event']=='Touchdown'),None)
        air=[s for s in split if not land or s['t']<=land['t']]
        take=air[0]
        at=next((s for s in split if land and s['t']>=land['t'] and s['ok'] and s['gap']<=1 and s['hp'][0]==s['hp'][1]),None)
        eligible=[s for s in split if s['ok'] and (not at or s['t']<=at['t'])]
        first_air=[next((s[k] for s in split if s[p][1] > take['hpos'][1]+280 and (not land or s['t']<=land['t']+3)),None)
                   for k,p in (('t','hpos'),('g','gpos'))]
        out.append(dict(number=number,travel_start=take,peak=max(s['hpos'][1] for s in air),
            first_rise=first_air,observed_rise_lag=round(first_air[1]-first_air[0],5) if None not in first_air else None,
            touchdown=land,first_within_one=at,after_landing=round(at['t']-land['t'],5) if at else None,
            worst=max(eligible,key=lambda s:s['gap']) if eligible else None))
    strict=[s for s in snapshots if s['ok'] and s['dt']<=.010001]
    return dict(pair=pair,rows=len(snapshots),flights=out,
           host=native(complete(host/'log.txt')),guest=native(complete(guest/'log.txt')),
           first=snapshots[0],last=snapshots[-1],
           closely_timed=dict(count=len(strict),over1400=sum(s['gap']>1400 for s in strict),
                               worst=max(strict,key=lambda s:s['gap']) if strict else None),
           limit='Event rows are observations and may have clock skew. Follow-up pairs require skew <=50 ms, '
                 'both reads <=100 ms, same HP and gap <=1. Closely timed samples require skew <=10 ms. '
                 'Draw-log health rises are independent of attributed damage. Missing data never qualifies as a correction.')


if __name__=='__main__':
    import json,sys
    print(json.dumps(measure(Path(sys.argv[1]),sys.argv[2]),indent=2,allow_nan=False))
