"""Audit complete or interrupted private hunts. Never relabel an attempted correction as a draw."""
import argparse, json
from build_duet import BASE
import tandem_combat, tandem_end, tandem_motion, verify_summit_live
from conversion_readiness import trial
import glide_flight, verify_duet, settle_draws


def pond_coverage(folder):
    """Count comparable draws and independent polls. Neither proves a qualifying replay."""
    import csv, math
    from glide_draws import read_draws, metric
    def inside(p):
        x,y,z=p
        return -2200<=x<=2300 and -425<=y<=-235 and -1000<=z<=1700
    owner = {(d.epoch,d.serial,d.published,d.hp):d for d in read_draws(folder/'HunterA.txt')
             if d.serial and d.hp and inside(d.actor)}
    gaps = []
    for d in read_draws(folder/'HunterB.txt'):
        h=owner.get((d.epoch,d.serial,d.published,d.hp))
        if h and d.fresh and inside(d.actor):
            gaps.append(math.dist(h.actor,d.actor))
    samples = []
    with (folder/'observations.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            def pose(key):
                return tuple(float(row[key+'_m'+v]) for v in 'xyz')
            a,b=pose('host'),pose('guest')
            if (row['host_runs']=='1' and row['guest_runs']=='0'
                and int(row['host_monsterHP'])>0 and row['host_monsterHP']==row['guest_monsterHP']
                and abs(float(row['host_time'])-float(row['guest_time']))<=.0100001
                and inside(a) and inside(b)):
                samples.append(math.dist(a,b))
    return dict(scope='Area 1 in quest 10106 only. Both living actors in the same ground volume at equal HP. '
                      'Draws and sample polls are after movement. Similar positions do not verify a recovery.',
                same_publication_xyz=metric(gaps),polls_within_10ms_xyz=metric(samples),
                observed_poll_gaps_1400_or_more=sum(v>=1400 for v in samples))


def review(root, flight_analyzer=verify_summit_live.analyze):
    folder = root/'Live'
    (root/'Pond.json').write_text(json.dumps(pond_coverage(folder),indent=2,allow_nan=False)+'\n')
    result = {}
    for key, analyze in [('flights',flight_analyzer), ('motion',tandem_motion.analyze),
                         ('combat',tandem_combat.analyze), ('end',tandem_end.analyze),
                         ('landings',settle_draws.analyze),
                         ('routes',lambda p:verify_duet.movement(p,glide_flight.analyze(p),
                             departures=result['flights'].get('departures',())))]:
        report = result[key] = analyze(folder)
        (root/(key.title()+'.json')).write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
        print('audited',key,flush=True)
    result['trial'] = dict(stage='m01',mode='natural_local_pair',quest=10106,run=root.name)
    summary = trial(result)
    (root/'Verification.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')
    (root/'Summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    return summary


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trial',choices=('Summit','Ridgeway','Cairn'))
    trial_name=cli.parse_args().trial
    if trial_name=='Cairn':
        from verify_cairn_live import analyze
    else:
        analyze=verify_summit_live.analyze
    print(json.dumps(review(BASE/trial_name,analyze),indent=2,allow_nan=False))
