"""Separate vertical and horizontal error in a same-PC two-hunter trace."""
import csv
import json
import math
from pathlib import Path

from drift_metrics import MAX_SKEW_MS, _delta, _read

THRESHOLDS = (100, 300, 500, 900)


def _clock(ms):
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'


def _sample(index, host_ms, guest_ms, host, guest, **metadata):
    if not all(math.isfinite(v) for v in (*host, *guest)):
        raise ValueError(f'Non-finite position at observation {index}')
    return dict(index=index, host_ms=host_ms, guest_ms=guest_ms, host=list(host), guest=list(guest),
                vertical=abs(host[1]-guest[1]),
                horizontal=math.hypot(host[0]-guest[0], host[2]-guest[2]), **metadata)


def _axis(samples, axis, max_gap):
    values=sorted(r[axis] for r in samples)
    n=len(values)
    def percentile(q):
        return round(values[math.ceil(n*q)-1],4) if n else None
    result=dict(samples=n,median=percentile(.5),p95=percentile(.95),
                p99=percentile(.99),max=percentile(1),worst_timestamp=None,worst=None)
    if n:
        peak=max(samples,key=lambda r:r[axis])
        result['worst_timestamp']=_clock(peak['guest_ms'])
        result['worst']=dict(peak,host_timestamp=_clock(peak['host_ms']),
                             skew_ms=abs(_delta(peak['guest_ms'],peak['host_ms'])),
                             horizontal=round(peak['horizontal'],4),vertical=round(peak['vertical'],4))
    for threshold in THRESHOLDS:
        above=[r for r in samples if r[axis]>threshold]
        spans=[]
        previous=None
        for row in above:
            # A skipped marker, excluded CSV row or long interval breaks the
            # run. Count only observed time, with no extrapolated last frame.
            if (previous is not None and row['index']==previous['index']+1
                    and 0<=_delta(row['guest_ms'],previous['guest_ms'])<=max_gap
                    and 0<=_delta(row['host_ms'],previous['host_ms'])<=max_gap):
                spans[-1]+=_delta(row['guest_ms'],previous['guest_ms'])
            else:
                spans.append(0)
            previous=row
        result[f'over_{threshold}']=len(above)
        result[f'longest_over_{threshold}_ms']=max(spans,default=0)
        result[f'sustained_over_{threshold}']=sum(t>=500 for t in spans)
        result[f'sustained_over_{threshold}_ms']=sum(t for t in spans if t>=500)
    return result


def _report(samples, max_gap, **metadata):
    return dict(samples=len(samples),max_interval_ms=max_gap,
                vertical=_axis(samples,'vertical',max_gap),
                horizontal=_axis(samples,'horizontal',max_gap),**metadata)


def _markers(sent,used,start):
    records=[]
    missing=late=0
    for seq,(at,hp,pos,native) in used.items():
        if not 0<hp<start:continue
        if seq not in sent:
            missing+=1
            continue
        timestamp,owner_hp,owner,_=sent[seq]
        if owner_hp!=hp or owner!=pos:
            raise ValueError(f'Marker {seq} differs between host and guest')
        if not 0<=_delta(at,timestamp)<=MAX_SKEW_MS:
            late+=1
            continue
        records.append(_sample(seq,timestamp,at,owner,native,marker=seq))
    return _report(records,250,missing_owner_marker=missing,outside_age_window=late)


def _paired(path,host,guest,start):
    if not path.is_file():return None
    records=[]
    eligible=missing=late=0
    with path.open(encoding='utf-8-sig',newline='') as fp:
        for index,row in enumerate(csv.DictReader(fp),start=1):
            if not 0<int(row['host_monsterHP'])<start:continue
            if row['host_runs']!='1' or row['guest_runs']!='0':
                raise ValueError('Actor ownership changed. Split the trial at the handoff.')
            if not row['host_room']==row['guest_room']==row['host_monsterRoom']==row['guest_monsterRoom']:
                continue
            if max(float(row[s+'_interval']) for s in ('host','guest'))>.1:continue
            if abs(float(row['host_time'])-float(row['guest_time']))>.05:continue
            eligible+=1
            h,g=int(row['host_frame']),int(row['guest_frame'])
            if h not in host or g not in guest:
                missing+=1
                continue
            if abs(_delta(host[h],guest[g]))>MAX_SKEW_MS:
                late+=1
                continue
            positions=[tuple(float(row[s+'_m'+a]) for a in 'xyz') for s in ('host','guest')]
            records.append(_sample(index,host[h],guest[g],*positions,host_frame=h,guest_frame=g))
    return _report(records,500,polling_eligible=eligible,missing_frame=missing,
                   outside_frame_window=late)


def _owner_steps(sent,start):
    # Diagnose source instability separately. Fast takeoffs are also possible,
    # so the count alone is not evidence of a collision or geometry defect.
    steps=[]
    for seq,(at,hp,p,_) in sent.items():
        if seq-1 not in sent or not 0<hp<start:continue
        prev,old_hp,q,_=sent[seq-1]
        if not 0<old_hp<start or not 0<_delta(at,prev)<=250:continue
        if abs(p[1]-q[1])>500 and math.hypot(p[0]-q[0],p[2]-q[2])<=200:
            steps.append((seq,at,p[1]-q[1]))
    return dict(scope='Adjacent combat markers within 250 ms. Vertical step >500, horizontal step <=200.',
                count=len(steps),up=sum(v>0 for _,_,v in steps),down=sum(v<0 for _,_,v in steps),
                markers=[seq for seq,_,_ in steps],max_step=max((abs(v) for _,_,v in steps),default=None))


def assess_height(folder):
    """Use the same combat and timestamp windows as drift_metrics.assess."""
    folder=Path(folder)
    host,sent=_read(folder/'HunterA.txt','sent')
    guest,used=_read(folder/'HunterB.txt','used')
    if not sent:raise ValueError('No owner markers in HunterA.txt')
    start=next(iter(sent.values()))[1]
    return dict(starting_hp=start,max_skew_ms=MAX_SKEW_MS,
                scope='Vertical is absolute Y difference. Horizontal is distance in XZ. '
                      'Marker compares owner send with displayed native guest position. '
                      'Paired compares direct reads with both polling and game timestamps checked. '
                      'Timestamps use the guest clock. Sustained runs span at least 500 ms on '
                      'consecutive eligible observations within each stream’s interval limit.',
                marker=_markers(sent,used,start),paired=_paired(folder/'observations.csv',host,guest,start),
                owner_vertical_steps=_owner_steps(sent,start))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    print(json.dumps(assess_height(parser.parse_args().folder),indent=2,allow_nan=False))
