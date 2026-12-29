"""Read one paired Larch archive or a snapshot of the private lab logs.

Compile replay_alder.c once alongside this script, with the paired HUD and
Expedition headers on the include path. No writes are made by this script.
"""
from collections import Counter
from pathlib import Path
import argparse
import json
import math
import os
import subprocess

HERE = Path(__file__).resolve().parent
LAB = Path(os.environ['MHGU_DEV'])/'work/connected-field-0222' if 'MHGU_DEV' in os.environ else None
EXE = HERE / ('replay_alder.exe' if os.name == 'nt' else 'replay_alder')


def _complete(path):
    # A growing log may end halfway through the current row.
    with Path(path).open('rb') as f:
        data = f.read(os.fstat(f.fileno()).st_size)
    for line in data.splitlines(keepends=True):
        if line.endswith(b'\n'):
            yield line.decode(errors='replace')


def analyze(host, guest, exe=EXE):
    records, accepted, count = [], {}, Counter()
    for line in _complete(guest):
        if '[larch-ground]' not in line:
            continue
        w = line.split()
        if w[1] != '[larch-ground]':
            continue
        if w[2] == 'accepted' and len(w) == 18:
            if records and records[-1][2:4] == ['sample', w[3]]:
                accepted[len(records)-1] = w
            else:
                count['unmatched_accepted'] += 1
        elif (w[2],len(w)) in {('sample',48),('pause',24)}:
            records.append(w)
        else:
            count['unparsed'] += 1
    if not records:
        raise ValueError('No paired Larch ground records in this log')
    poses = {}
    for line in _complete(host):
        if '[glide]' not in line:
            continue
        w = line.split()
        if len(w) == 19 and w[1] == '[glide]':
            poses.setdefault((w[4],w[5],w[6]),w)
    payload, pauses, large = [], [], []
    last_received, marker = None, 0
    for i,w in enumerate(records):
        if w[2] == 'pause':
            event = dict(zip(('serial','epoch','last','n','age','live','marker_age','receipt_age',
                              'status','confirmed','near'),w[3::2]))
            tip = accepted.get(i-1)
            if tip and tip[3] == w[3]:
                event['tip_accepted'] = {'strong':int(tip[5]),'bridge':int(tip[7]),
                                         'wrote':int(tip[9]),'native_gap':float(tip[11])}
            if i+1<len(records) and records[i+1][2]=='sample':
                nxt = records[i+1]
                event['first_resumed'] = {
                    'serial':int(nxt[3]),'party':int(nxt[23]),'status':int(nxt[25]),
                    'native_gap':round(math.dist(tuple(map(float,nxt[37:40])),
                                                 tuple(map(float,nxt[43:46]))),3)}
            for j in range(i+1,min(i+25,len(records))):
                if records[j][2]=='pause':
                    break
                if j in accepted and accepted[j][7]=='0':
                    event['first_nonbridge_accept'] = int(accepted[j][3])
                    break
            pauses.append(event)
            payload.append('P '+' '.join(w[3::2]))
            continue
        a = accepted.get(i)
        received = float(w[15])+float(w[17])-float(w[19])
        if last_received is None or received-last_received > .00001:
            marker += 1
            last_received = received
        elif last_received-received > .00001:
            count['marker_clock_decrease'] += 1
        g, p = tuple(map(float,w[37:40])), tuple(map(float,w[43:46]))
        gap = math.dist(g,p)
        h = poses.get((w[5],w[3],w[15]))
        if h:
            count['same_publication_host_draw'] += 1
            count['same_host_hp'] += int(w[47] == h[7])
            count['same_host_pose'] += int(math.dist(p,tuple(map(float,h[10:13]))) <= .03)
        for key,ix in [('party',23),('status',25),('confirmed',29),('near',31),('prior_replay',35)]:
            count[key] += int(w[ix])
        count['accepted'] += int(bool(a))
        count['age_le_60ms'] += int(0 <= float(w[17]) <= .060)
        count['equal_hp'] += int(w[41] == w[47])
        if gap >= 1400.:
            count['gap_ge_1400'] += 1
            if len(large)<20:
                large.append({'serial':int(w[3]),'gap':round(gap,2),'hp':[int(w[41]),int(w[47])],
                              'party':int(w[23]),'status':int(w[25]),'bridge':int(w[33])})
        fields = [*w[3:22:2],str(marker),*w[23:36:2],*w[37:40],w[41],*w[43:46],w[47]]
        fields += (['1',a[5],a[7],a[9],*a[13:16],a[17]] if a else ['0']*8)
        if len(fields)!=34:
            raise AssertionError(fields)
        payload.append('S '+' '.join(fields))
    trace = subprocess.run([str(exe)],input='\n'.join(payload)+'\n',text=True,
                           check=True,capture_output=True).stdout.splitlines()
    keys = ['samples','verified_near_proxies','seals','armed_ticks','ordered_first_points',
            'modeled_approvals','expired']
    if not trace or trace[-1].split()[0]!='summary':
        raise ValueError('Missing C replay summary')
    result = dict(zip(keys,map(int,trace[-1].split()[1:]),strict=True))
    if result['samples'] != len(records)-len(pauses):
        raise ValueError('Incomplete C playback')
    return {'first':records[0][0],'last':records[-1][0],'measured':dict(count),
            'first_large_gaps':large,'pauses':pauses,'c_replay':result,'events':trace[:-1],
            'limits':[
                'The logs were read separately. Unmatched latest or skipped host draws remain unverified.',
                'The recorded Larch party and owner status bits are real. Marker changes are inferred from the reported receive clock.',
                'An accepted strong non-writing endpoint is a proxy for the proposed guest readback. Simultaneous publication stability and unlogged callbacks cannot be reconstructed.',
                'The C policy only evaluates the recorded paths. No injected poses or actual writes. A modeled approval is not a successful live correction.',
            ]}


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',nargs='?',type=Path,help='Archived Gunnar.txt and Lyra.txt')
    ap.add_argument('--pair',default='willow',help='Private lab pair prefix')
    ap.add_argument('--exe',type=Path,default=EXE)
    args=ap.parse_args()
    if args.folder is None and LAB is None:ap.error('Use a paired archive or set MHGU_DEV for --pair')
    h,g=((args.folder/name for name in ('Gunnar.txt','Lyra.txt')) if args.folder else
         (LAB/f'{args.pair}{i}'/'log.txt' for i in range(2)))
    print(json.dumps(analyze(h,g,args.exe),indent=2))
