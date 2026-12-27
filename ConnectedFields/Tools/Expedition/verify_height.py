"""Verify vertical movement against packed floors and timestamp-matched clients."""
import json
import math

from drift_metrics import _read, _delta
from height_metrics import assess_height
from survey_layers import REVIEW, TRACE, BACKUP, records, sha
from verify_drift import audit, validate_run
from verify_layers import FIRST, LAST, Floors, INSTALLED, target
from field import entries, sbc

DEST=REVIEW/'Height'


def read(file):
    return json.loads(file.read_text())


def compare(archive):
    report=read(DEST/'Layer checks.json')
    assert report['passed'] and sha(archive)==report['sha256']
    old=read(TRACE/'Build.json')
    assert old['collision']==report['before_sha256']==sha(BACKUP/'Night.arc')
    # Byte-for-byte comparison of all other entries, including all walls,
    # quest spawns, zone metadata and gathering records.
    before,after=entries(BACKUP/'Night.arc'),entries(archive)
    assert len(before)==len(after)
    changed=[]
    for (name,kind,b),(other,t,c) in zip(before,after):
        assert (name,kind)==(other,t)
        if b==c:continue
        assert kind==sbc.T_SBC and 'm01a01d' in name and name.endswith(('g00','g00-shell')),name
        changed.append(name)
    assert len(changed)==2
    packed=Floors(archive)
    previous=[]
    corrected=[]
    rows=[]
    for key,time,owner,guest in records():
        if key<FIRST or key>LAST:continue
        ys=[]
        for x,y,z in [owner,guest]:
            hits=packed.heights(x,z)
            assert hits and max(hits)-min(hits)<.1,(key,hits)
            ys.append(sum(hits)/len(hits))
        previous.append(abs(owner[1]-guest[1]))
        corrected.append(abs(ys[0]-ys[1]))
        rows.append(dict(marker=key,time=time,original=previous[-1],
                         host_surface=round(ys[0],3),guest_surface=round(ys[1],3),
                         projected_gap=round(corrected[-1],3)))
    assert len(rows)==LAST-FIRST+1 and max(previous)>1000 and max(corrected)<100
    def summary(values):
        v=sorted(values)
        return dict(samples=len(v),median=round(v[math.ceil(.5*len(v))-1],3),
                    p95=round(v[math.ceil(.95*len(v))-1],3),peak=round(max(v),3),
                    over_500=sum(k>500 for k in v))
    bands=report['nearby_approaches']
    assert len(bands)==12 and all(r['max_step']<=report['vertical_limit'] and
            not (r['after_split'] or r['after_missing']) for r in bands)
    assert report['landing']['before_missing']>0 and report['landing']['after_missing']==0
    return dict(scope='Recorded horizontal positions on both clients, with vertical values projected onto the rebuilt ground. This is an offline geometry check.',
                before=summary(previous),projected=summary(corrected),markers=rows,
                changed_entries=changed,offset_probes=sum(r['points'] for r in bands),
                center_probes=sum(r['sweep']['points'] for r in report['tracks'].values()),
                largest_offset_step=max(r['max_step'] for r in bands),landing=report['landing'],
                sha256=report['sha256'])


def live(folder):
    build=read(folder/'Build.json')
    old=read(TRACE/'Build.json')
    assert all(build[key]==old[key] for key in ['combat','hud','shader','stage','quest'])
    assert build['collision']==read(DEST/'Layer checks.json')['sha256']
    for seat in ['HunterA','HunterB']:
        log=(folder/(seat+'.txt')).read_text(errors='replace')
        assert 'height-night/mods/Connected Frontier/romfs' in log
        assert 'height-test/engine_modules/CircularHUD/CircularHUD.dll' in log
    result=audit(folder)
    validate_run(result)
    damage=result['damage']
    assert damage['loss']==damage['damage']==damage['guest_total']
    assert not damage['missing'] and damage['end']==damage['marker_end']
    heights=assess_height(folder)
    for metric in ['marker','paired']:
        assert heights[metric]['vertical']['samples']==result['movement'][metric]['samples']
    host=_read(folder/'HunterA.txt','sent')[1]
    guest=_read(folder/'HunterB.txt','used')[1]
    old=Floors(BACKUP/'Night.arc')
    new=Floors(target())
    # Retain a short sequence around the worst height discrepancy, even if it
    # occurred elsewhere. A jump can put an actor above a single sound floor.
    peak=heights['marker']['vertical']['worst']['marker']
    context=[]
    for key in range(peak-2,peak+7):
        if key not in host or key not in guest:continue
        at,_,p,native=guest[key]
        def support(pos):
            return [round(v,2) for v in new.heights(pos[0],pos[2])]
        context.append(dict(marker=key,ms_from_peak=_delta(at,guest[peak][0]),
                            age_ms=_delta(at,host[key][0]),host=p,guest=native,
                            dy=abs(p[1]-native[1]),host_floors=support(p),guest_floors=support(native)))
    result['worst_height_context']=context
    bend=[]
    for key,(at,hp,p,native) in guest.items():
        x,y,z=p
        if key not in host or not 0<=_delta(at,host[key][0])<=50:continue
        # Filter only on X and Z. A height ceiling could hide the exact failure
        # this test is intended to measure.
        if not (13500<=x<=18900 and -5730<=z<=-1340):continue
        prior=old.heights(x,z)
        floors=new.heights(x,z)
        replica=new.heights(native[0],native[2])
        bend.append(dict(marker=key,host=p,guest=native,dy=abs(y-native[1]),
                         distance_from_previous_peak=round(math.hypot(x-14722,z+2411),2),
                         unsupported=not floors or not replica,
                         old_competing=bool(prior and prior[-1]-prior[0]>50),
                         new_competing=any(h and h[-1]-h[0]>50 for h in [floors,replica])))
    result.update(height=heights,bend=dict(samples=len(bend),old_competing=sum(q['old_competing'] for q in bend),
                   new_competing=sum(q['new_competing'] for q in bend),
                   unsupported=sum(q['unsupported'] for q in bend),
                   closest_to_previous_peak=min((q['distance_from_previous_peak'] for q in bend),default=None),
                   over_500=sum(q['dy']>500 for q in bend),
                   peak=max((q['dy'] for q in bend),default=None),readings=bend))
    return result


if __name__=='__main__':
    floor=compare(target())
    current=live(DEST/'Local')
    bend=current['bend']
    assert bend['samples'] and bend['old_competing'], 'No live exposure to the prior overlap'
    assert not (bend['new_competing'] or bend['unsupported'] or bend['over_500']), bend['peak']
    assert not current['height']['owner_vertical_steps']['count']
    for label in ('Day','Night'):
        checks=read(DEST/label/'Archive checks.json')
        assert checks['map_sha256']==floor['sha256']==sha(target(label))
        if INSTALLED.exists():
            assert read(INSTALLED)[label]['collision']==floor['sha256']
            report=REVIEW if label=='Day' else REVIEW/'Nightfall'
            assert checks==read(report/'Archive checks.json')
        assert checks['supported_ends']==36 and not checks['raised_floor_hits'] and not checks['camera_corridor_intrusions']
    previous=assess_height(TRACE)
    result=dict(terrain=floor,current=current,previous=previous)
    (DEST/'Verification.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Ground projection',floor['before'],floor['projected'])
    print('Live hunt',current['damage'],current['height']['marker']['vertical'])
    print('Live bend',{k:v for k,v in current['bend'].items() if k!='readings'})
