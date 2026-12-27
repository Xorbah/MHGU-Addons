"""Read-only audit of Cairn's pre-follow checks. Print JSON to stdout.

Run with python -B verify_cairn_pond.py [path/to/Review/Expedition/Cairn].
All evidence comes from the archived run, manifests, logs and CSV captures.
"""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path


ARCHIVE=Path(__file__).resolve().parents[2]/'Review/Expedition/Cairn'
ACTIONS=(22023,7687,23303)


def _require(test,message):
    if not test:raise ValueError(message)


def _inside(v):
    x,y,z=v
    return -2200<=x<=2300 and -425<=y<=-235 and -1000<=z<=1700


def _metric(values):
    a=sorted(values)
    n=len(a)
    if not n:return {'count':0}
    return dict(count=n,median=round(a[(n-1)//2],4),mean=round(sum(a)/n,4),
                p95=round(a[math.ceil(n*.95)-1],4),p99=round(a[math.ceil(n*.99)-1],4),peak=round(a[-1],4))


def _action_counts(values):
    count=Counter(values)
    return {str(k):count[k] for k in ACTIONS}


def _draw(w):
    return dict(stamp=w[0],frame=int(w[2]),now=float(w[3]),epoch=int(w[4]),serial=int(w[5]),
        published=float(w[6]),hp=int(w[7]),fresh=int(w[9])==1,pos=list(map(float,w[10:13])))


def _sample(w):
    return dict(stamp=w[0],serial=int(w[2]),age_ms=round(float(w[4])*1000,3),
        before=float(w[6]),after=float(w[8]),direct=bool(int(w[10])),valid=bool(int(w[12])),
        bridge=int(w[14]),guest_hp=int(w[16]),owner_hp=int(w[18]))


def _json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def _polls(path):
    values=[]
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            if (row['host_runs']!='1' or row['guest_runs']!='0' or
                int(row['host_monsterHP'])<=0 or row['host_monsterHP']!=row['guest_monsterHP'] or
                abs(float(row['host_time'])-float(row['guest_time']))>.0100001):continue
            a,b=[[float(row[seat+'_m'+axis]) for axis in 'xyz'] for seat in ('host','guest')]
            if _inside(a) and _inside(b):values.append(math.dist(a,b))
    return values


def analyze(folder=ARCHIVE):
    """Verify archive integrity, then independently recompute both stages of the measurement."""
    root=Path(folder)
    live=root/'Live'
    run=_json(root/'Run.json')
    manifest=_json(root/'HuntBuild.json')
    files={s['who']+'.txt':s['logs'] for s in run['seats']}
    _require(set(files)=={'HunterA.txt','HunterB.txt'},'Unexpected seats')
    files.update({f:run[f] for f in ('observations.csv','actions.csv')})
    for f,digest in files.items():
        _require(hashlib.sha256((live/f).read_bytes()).hexdigest()==digest,'Archive hash mismatch for '+f)
    _require(run['test']==manifest['instrumented']['hud'] and run['release']==manifest['release']['hud']
             and run['test']!=run['release'] and run['stage']==manifest['stage'],'Unexpected build provenance')

    owner={};contacts=Counter()
    with (live/'HunterA.txt').open(encoding='utf-8-sig',errors='replace') as stream:
        for line in stream:
            if '[duet-contact]' in line:contacts['HunterA']+=1
            if '[glide] ' not in line:continue
            h=_draw(line.split())
            if not h['serial']:continue
            _require(h['serial'] not in owner,'Duplicate owner serial')
            owner[h['serial']]=h
    epochs={h['epoch'] for h in owner.values()}
    _require(len(epochs)==1 and 0 not in epochs,'Ambiguous owner epoch')
    pond={k:h for k,h in owner.items() if h['hp']>0 and _inside(h['pos'])}
    _require(pond,'No live pond observations')
    first=pond[min(pond)]
    frame_to_serial={h['frame']:k for k,h in pond.items()}
    _require(len(frame_to_serial)==len(pond),'Ambiguous pond frames')
    actions={}
    with (live/'actions.csv').open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            k=frame_to_serial.get(int(row['host_frame']))
            if k is None:continue
            _require(k not in actions,'Repeated action poll on the same owner frame')
            actions[k]=int(row['host_act'])

    traces=Counter();other=Counter();checks=[];after=[];landing=None
    # Checking the full pre-follow log also finds large distinct gaps that
    # bypassed the normal every-third-publication sampling interval.
    tags={'[migration]':3,'[rollback]':2,'[glide-ground]':2,'[glide-flight]':2,
          '[touch-ground]':2,'[settle-ground]':2,'[runout-ground]':2,'[ledge]':3}
    with (live/'HunterB.txt').open(encoding='utf-8-sig',errors='replace') as stream:
        for line in stream:
            w=line.split()
            if len(w)<3:continue
            tag=w[1]
            if tag=='[duet-contact]':contacts['HunterB']+=1
            elif tag in ('[echo-live]','[echo-start]','[ground-echo]'):
                traces[tag]+=1
                if tag=='[echo-live]':
                    traces['armed']+=int(w[w.index('armed')+1])
                    traces['approved']+=int(w[w.index('approved')+1])
            elif tag=='[glide]':
                g=_draw(w);h=pond.get(g['serial'])
                if (h and g['fresh'] and _inside(g['pos']) and h['hp']==g['hp'] and
                       h['epoch']==g['epoch'] and g['published']==h['published']):
                    after.append(math.dist(h['pos'],g['pos']))
            elif tag=='[replica-check]':
                c=_sample(w);k=c['serial']
                traces['all_checks']+=1
                traces['all_above_350']+=int(c['before']>350)
                traces['all_at_least_1400']+=int(c['before']>=1400)
                if k not in pond:continue
                _require(c['owner_hp']==pond[k]['hp'],'Check and owner health disagree')
                c.update(host_frame=pond[k]['frame'],host_action=actions.get(k))
                checks.append(c)
            elif tag in tags and w[tags[tag]].isdigit():
                k=int(w[tags[tag]])
                if k in pond:other[tag]+=1
                if (tag=='[migration]' and w[2]=='landing' and k in owner and
                        k<first['serial'] and (landing is None or k>landing['serial'])):landing=owner[k]
    unique={c['serial'] for c in checks}
    _require(len(unique)==len(checks) and checks,'Repeated or missing pond samples')
    eligible=[c for c in checks if c['host_action'] in ACTIONS]
    available=sum(n%3==0 for n in pond)
    baseline=_json(root/'Pond.json')
    polls=_polls(live/'observations.csv')
    post=dict(same_publication_xyz=_metric(after),polls_within_10ms_xyz=_metric(polls),
              observed_poll_gaps_1400_or_more=sum(v>=1400 for v in polls))
    _require(all(baseline[k]==v for k,v in post.items()),'Post-follow measurements differ from Pond.json')
    motion=_json(root/'Motion.json')['ground']
    _require(motion['live_checks']==traces['[echo-live]'] and motion['commits']==traces['[ground-echo]'],
             'Logged echo events differ from Motion.json')
    elapsed=round(first['now']-landing['now'],3) if landing else None
    return dict(scope='Cairn, quest 10106. Distances are GU world units. Host pond bounds are X -2200 to '
        '2300, Y -425 to -235, Z -1000 to 1700. The pre-follow sample requires only a living host in '
        'that volume. The post-follow comparisons require both actors inside at equal living HP.',
        provenance=dict(stage=run['stage'],instrumented_hud=run['test'],release_hud=run['release'],
            run_matches_hunt_manifest=True,verified_sha256=files,
            note='Run and hunt-time build manifests agree. The audit does not inspect a live process or DLL.'),
        diagnostics=dict(duet_contact_rows=dict(contacts),echo_live_rows=traces['[echo-live]'],
            echo_start_rows=traces['[echo-start]'],armed_rows=traces['armed'],approved_rows=traces['approved'],
            ground_echo_rows=traces['[ground-echo]'],matches_motion_report=True,
            predicate='The trace records an armed or approved echo, or a gap of at least 1400 at a '
                'pond owner pose when the echo branch runs. It does not log every policy invocation.',
            meaning='No qualifying event was observed. The counter is not a measure of instrumentation '
                'availability or proof that recovery succeeded.' if not sum(traces[k] for k in
                ('[echo-live]','[echo-start]','[ground-echo]')) else 'Inspect the logged recovery events.'),
        owner=dict(epoch=first['epoch'],living_pond_poses=len(pond),first_serial=first['serial'],
            last_serial=max(pond),previous_landing=landing['serial'] if landing else None,
            seconds_after_landing=elapsed,postflight_window_seconds=105,
            beyond_postflight_window=elapsed>105 if elapsed is not None else None,
            pond_action_polls=len(actions),eligible_action_polls=sum(a in ACTIONS for a in actions.values()),
            by_action=_action_counts(actions.values())),
        pre_follow=dict(sampling='Distinct publications reaching ordinary follow are logged at multiples of '
            'three or when the incoming gap exceeds 350. This sample is neither every draw nor every '
            'callback. Early returns and duplicate publications cannot be ruled out.',
            all_check_rows=traces['all_checks'],all_above_350=traces['all_above_350'],
            all_at_least_1400=traces['all_at_least_1400'],pond_multiples_of_three=available,
            unsampled_multiples_of_three=available-sum(k%3==0 for k in unique),
            observed_pond_checks=len(checks),off_cadence=sum(k%3!=0 for k in unique),
            direct=sum(c['direct'] for c in checks),valid=sum(c['valid'] for c in checks),
            equal_hp=sum(c['guest_hp']==c['owner_hp'] for c in checks),
            bridge=sum(bool(c['bridge']) for c in checks),competing_events={k:other[k] for k in tags},
            above_350=sum(c['before']>350 for c in checks),at_least_1400=sum(c['before']>=1400 for c in checks),
            observed_gaps=_metric([c['before'] for c in checks]),peak=max(checks,key=lambda c:c['before']),
            exact_action_matches=len(eligible),eligible_equal_hp=sum(c['guest_hp']==c['owner_hp'] for c in eligible),
            by_action=_action_counts(c['host_action'] for c in eligible),
            eligible_peak=max(eligible,key=lambda c:c['before'],default=None)),
        post_follow=dict(**post,matches_pond_report=True,
            meaning='Fresh native draws with equal publication identity, and independent polls within '
                    '10 ms. These observations do not reveal the gap before ordinary follow.'))


if __name__=='__main__':
    import sys
    print(json.dumps(analyze(Path(sys.argv[1]) if len(sys.argv)>1 else ARCHIVE),indent=2,allow_nan=False))
