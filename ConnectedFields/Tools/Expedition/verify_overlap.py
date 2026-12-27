"""Match observed retry and recovery events to actual impacts from both hunters."""
import json
from pathlib import Path
from conversion_readiness import _actual_pair, trial
from drift_metrics import _ms, _delta


def compare(data):
    combat=data['combat']
    summary=trial(data)
    patch={(p['melee'],p['report']):p['both_in_patch'] for p in combat['overlap_patch']}
    pairs=[]
    for p in combat['damage']['overlap']['pairs']:
        if not _actual_pair(p):
            continue
        ids=p['melee'],p['report']
        pairs.append(dict(credits=ids,contacts=[p[k+'_contact']['time'] for k in ('host','guest')],
                          accepted=[p['melee_time'],p['report_time']],receipts=p['receipt_times'],
                          amounts=[p['melee_amount'],p['report_amount']],
                          contact_gap_ms=abs(p['contact_difference_ms']),
                          owner_gap_ms=abs(p['host_difference_ms']),in_region=patch.get(ids)))
    attempts=[]
    for name,success in [('flight_retry','retry_advances'),('ground_echo','verified_ground')]:
        for event in combat[name]:
            clock=_ms(event['time'])
            credited={row['seq'] for row in event.get('owner_numbers',[])
                      if row['type']=='hit' and abs(row['offset_ms'])<=100}
            nearby=[p['credits'] for p in pairs
                    if credited.issuperset(p['credits'])
                    and all(abs(_delta(_ms(stamp),clock))<=100
                           for stamp in p['contacts']+p['accepted'])
                    and (name=='flight_retry' or p['in_region'])]
            attempts.append(dict(kind=name,time=event['time'],serial=event['serial'],
                                 advanced_on_draw=event['serial'] in summary[success],
                                 simultaneous_pairs=nearby))
    assert len(pairs)==summary['actual_pairs']
    return dict(scope='Contacts and acceptance timestamps within 100 ms of each other per pair. '
                      'During a correction, all four timestamps must also be within 100 ms of the '
                      'specific guest event. Both hit IDs must occur in its owner records. '
                      'Ground events require both monster readings in the region. '
                      'Timing is from two clients on a shared clock. The simulation frames may differ.',
                attacks=pairs,events=attempts,
                simultaneous_verified=[e for e in attempts if e['advanced_on_draw'] and e['simultaneous_pairs']])


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    data=compare(json.loads((args.folder/'Verification.json').read_text()))
    (args.folder/'Overlap.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print(len(data['attacks']),len(data['events']),len(data['simultaneous_verified']))
