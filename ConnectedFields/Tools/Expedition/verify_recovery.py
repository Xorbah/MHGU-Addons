"""Audit the combined flight, ground replay and damage ledger build for quest 10106."""
from bisect import bisect_left
from pathlib import Path
import json
import math

from field import ROOT
from glide_draws import read_draws
from verify_hop import read, sha, settle_release, pool_integrate
from verify_landing import BASE, MODULE
from verify_settle_live import check_trial, check_build as flight_build
from verify_echo import replay as echo
from verify_settled_loss import replay as stall

DEST = BASE/'Recovery'
STAGE = ROOT/'echo-test'
REFERENCE = BASE/'Settle/Reef'


def build():
    pilot = flight_build()
    manifest = read(DEST/'Pool/Build.json')
    staging = read(DEST/'Pool/Staging.json')
    for k,v in staging.items():
        if k!='sources':
            assert manifest[k] == v
    for k,v in staging['sources'].items():
        assert sha(REFERENCE/'Source'/k) == v, k
    for k,v in pilot['sources'].items():
        if k not in ('pair_hits.py','local_pair.h'):
            assert manifest['sources'][k] == v, k
    for key in ('chart','collision','quest','stage','shader'):
        assert pilot[key] == manifest[key]
    assert manifest['hud'] != pilot['hud']
    assert manifest['combat'] != pilot['combat']
    for name, key in [('hud_src/combat.h','combat'),('hud_src/hud.c','chart'),
                      ('hud_src/CircularHUD.dll','hud'),(MODULE+'/CircularHUD.dll','hud'),
                      (MODULE+'/circular.frag','shader')]:
        assert sha(STAGE/name)==manifest[key], name
    assert (STAGE/'hud_src/combat.h').read_text()==pool_integrate((ROOT/'frontier/hud_src/combat.h').read_text())
    dll = (STAGE/MODULE/'CircularHUD.dll').read_bytes()
    assert all(tag in dll for tag in (b'[ground-echo]',b'[echo-start]',b'[runout-ground]'))
    assert b'[test-delay]' not in dll
    settle_release(read(BASE/'Landing/Installed.json'))
    return manifest


def ground_events(folder):
    """Count only explicit commits. An arm without a commit remains unconfirmed."""
    host, guest = [read_draws(folder/(name+'.txt')) for name in ('HunterA','HunterB')]
    times = [d.now for d in guest]
    index = {d.serial:d for d in host if d.serial}
    starts, commits = {}, []
    with (folder/'HunterB.txt').open(errors='replace') as stream:
        for line in stream:
            if '[echo-start]' in line:
                w = line.split()
                assert w[3::2]==['gap','hp','age']
                starts.setdefault(int(w[2]),dict(gap=float(w[4]),hp=int(w[6]),age=float(w[8])))
            elif '[ground-echo]' in line:
                w = line.split()
                assert w[3:10:2]==['gap','hp','age','at']
                serial, gap, hp, age = int(w[2]),float(w[4]),int(w[6]),float(w[8])
                start = starts[serial-1]
                target = list(map(float,w[10:13]))
                h, prior = index[serial],index[serial-1]
                assert hp==h.hp==prior.hp==start['hp']>0 and prior.epoch==h.epoch
                assert 0<=age<=.05 and 0<=start['age']<=.05
                assert 1400<=gap<=2900 and 1400<=start['gap']<=2900
                assert math.dist(h.actor,target)<.03 and math.dist(h.actor,prior.actor)<=12.02
                at = h.published+age
                dt = at-prior.published-start['age']
                assert .01498<=dt<=.08002
                next_draw = guest[bisect_left(times,at)]
                assert h.epoch==next_draw.epoch
                commits.append(dict(serial=serial,gap=gap,hp=hp,at=at,target=target,
                    confirmation_ms=round(1000*dt,3),next_frame=next_draw.frame,
                    error_to_target=round(math.dist(next_draw.actor,target),3)))
    return dict(starts=starts, commits=commits)



def check_finisher():
    """A mismatched total alone can never serve as proof of overkill."""
    from settle_finish import _finisher, _receipts
    from tempfile import TemporaryDirectory
    sent = {1:('loss',5), 2:('hit',5)}
    track = {1:('[23:59:59.914]',8), 2:('[23:59:59.999]',3), 3:('[00:00:00.032]',0)}
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'strike.txt'
        path.write_text('[23:59:59.999] [field-hit] sent 2 amount 5\n')
        result = _finisher(path,sent,sent,track)
        assert result and result['excess']==2 and result['time_to_zero_ms']==33
        assert _receipts(sent,sent,[],track,track,result)['reconciled']
        assert not _receipts(sent,sent,[],track,track)['reconciled']
        cases = {
            'missing last receipt': (sent, {1:sent[1]}, track),
            'different guest amount': (sent, {**sent,2:('hit',6)}, track),
            'unassigned last loss': ({**sent,2:('loss',5)}, {**sent,2:('loss',5)}, track),
            'missing positive marker': (sent, sent, {1:track[1],3:track[3]}),
            'delayed death': (sent, sent, {**track,3:('[00:00:00.150]',0)}),
            'hit after death': (sent, sent, {**track,3:('[23:59:59.998]',0)}),
            'previous deficit': (sent, sent, {**track,1:(track[1][0],9)}),
            'negative health': (sent, sent, {**track,2:(track[2][0],-1)}),
            'positive after zero': (sent, sent, {**track,4:('[00:00:00.055]',1)}),
            'no death': (sent, sent, {**track,3:(track[3][0],1)}),
        }
        for label, args in cases.items():
            assert _finisher(path,*args) is None, label
        return dict(cross_midnight=result,negative_tests=list(cases))

def verify():
    info = build()
    ground = echo(REFERENCE)
    loss = stall(REFERENCE)
    assert ground['policy']==info['sources']['echo.h']
    assert len(ground['negative_tests'])==26
    assert loss['recorded']['unexplained']==7
    assert loss['whole_marker_stream']['candidate_neutral']==407 and loss['guards_passed']
    result = dict(build=info,ground_replay=ground,stall_replay=loss,finishing_tests=check_finisher(),trials={})
    for folder in sorted(DEST.iterdir()):
        if not folder.is_dir() or not (folder/'HunterA.txt').exists():
            continue
        trial = check_trial(folder,info)
        trial['replay_events']=ground_events(folder)
        result['trials'][folder.name]=trial
        (folder/'Verification.json').write_text(json.dumps(trial,indent=2,allow_nan=False)+'\n')
    assert 'Pool' in result['trials']
    return result


if __name__=='__main__':
    result = verify()
    (DEST/'Verification.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Ground replay',len(result['ground_replay']['actual_approvals']))
    print('Recovered damage',result['stall_replay']['recorded']['unexplained'])
    for name,t in result['trials'].items():
        print(name,t['presentation'],t['damage'],t['movement']['marker'])
        print(t['replay_events'])
