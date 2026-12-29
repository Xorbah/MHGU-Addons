"""Independent, read-only check of one final one-HP owner hit.

This supplemental result never replaces the original release verdict.
No inferred rows or revised timestamps. Times in observations.csv are poll
midpoints. A bounded observation interval is not a measured game tick.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

KEYS = ('Gunnar.txt', 'Lyra.txt', 'observations.csv', 'actions.csv')
ROLES = ('host','guest')
MAX_MS = 200

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def clock(s):
    m = re.fullmatch(r'\[(\d\d):(\d\d):(\d\d)\.(\d{3})\]',s)
    need(m, 'missing millisecond clock')
    h,n,t,ms = map(int,m.groups())
    need(h<24 and n<60 and t<60,'invalid clock')
    return ((h*60+n)*60+t)*1000+ms

def parse_log(data, seat, frames):
    role = ('publisher','follower')[seat]
    hit = ('sent','received')[seat]
    marker = ('sent','used')[seat]
    hits,tracks,exits,ready,controls = [],[],[],[],{}
    quest=False
    pending=None
    for line_no,line in enumerate(io.StringIO(data.decode('utf8',errors='replace')),1):
        if '[' not in line:
            continue
        if '[hpscale] quest 10106, 2 hunter(s)' in line: quest=True
        if not any(t in line for t in ('[replica]','[control]','[peek]','[field-hit]',
                                            '[field-track]','[exit]','[field-neutral]')):
            continue
        w=line.split()
        if len(w)<3: continue
        tag=w[1]
        if tag=='[replica]' and w[-1]=='ready': ready.append(w[2])
        if tag=='[exit]':
            need(line.rstrip().endswith('[exit] code 0 (closed normally)'), 'abnormal exit')
            exits.append((line_no,clock(w[0])))
        if tag=='[control]' and w[2]=='frame' and len(w)==4 and w[3].isdigit():
            pending=None
            if int(w[3]) in frames:
                key=int(w[3])
                need(key not in controls,'duplicate terminal control frame')
                pending=[];controls[key]=(clock(w[0]),pending)
        if tag=='[peek]' and pending is not None and len(pending)<8:
            pending.append((int(w[2][:-1],16),int(w[3],16),clock(w[0])))
        if tag in ('[field-hit]','[field-neutral]'):
            need(tag=='[field-hit]' and len(w)==6 and w[2]==hit and w[4]=='amount',
                 'ambiguous or non-hit receipt stream')
            hits.append((int(w[3]),int(w[5]),clock(w[0]),line_no))
        if tag=='[field-track]':
            need(w[2]==marker and w[4]=='hp' and w[6]=='pos' and
                 len(w)==(15 if seat else 10), 'unexpected marker direction or format')
            tracks.append((int(w[3]),int(w[5]),clock(w[0]),line_no,
                           tuple(map(int,w[7:10])),int(w[11]) if seat else None))
    need(ready==[role] and quest,'role/quest evidence missing or ambiguous')
    need(len(exits)==1 and hits and tracks,'missing hit, marker or unique normal exit')
    need([r[0] for r in hits]==list(range(1,len(hits)+1)) and all(r[1]>0 for r in hits),
         'incomplete hit sequence')
    need(all(a[0]<b[0] for a,b in zip(tracks,tracks[1:])),'reordered marker sequence')
    zero=next((i for i,r in enumerate(tracks) if r[1]==0),None)
    need(zero is not None and zero>0 and all(r[1]==0 for r in tracks[zero:]),
         'zero marker missing, initially zero or later positive')
    prev,z=tracks[zero-1],tracks[zero]
    need(prev[1]==1 and prev[3]<hits[-1][3]<z[3] and prev[2]<=hits[-1][2]<=z[2],
         'last one-HP marker, final hit and first zero are not ordered')
    need(tracks[-1][3]<exits[0][0] and tracks[-1][2]<=exits[0][1], 'exit before marker')
    need(set(controls)==frames,'missing native control frames')
    return hits,z,controls,exits[0][1]

def read_csv(blob):
    stream=csv.DictReader(io.StringIO(blob.decode('utf-8-sig')))
    need(len(set(stream.fieldnames))==len(stream.fieldnames),'duplicate CSV fields')
    rows=list(stream)
    need(all(None not in r and None not in r.values() for r in rows),'damaged CSV row')
    return rows

def verify_bytes(manifest,files):
    report=json.loads(manifest)
    need(not report['missing'] and report['identity']['matches'] is True,'original evidence incomplete')
    for key in KEYS:
        pin=report['snapshots'][key]
        need(not pin['partial_final_line'] and pin['bytes_read']==len(files[key]) and
             pin['sha256']==sha(files[key]) and files[key].endswith(b'\n'), 'snapshot mismatch '+key)
    obs,acts=(read_csv(files[k]) for k in KEYS[2:])
    need(len(obs)==len(acts) and len(obs)>=3,'missing paired action or observation rows')
    hp=[];last=[(-1,-1),(-1,-1)]
    for n,(row,act) in enumerate(zip(obs,acts),2):
        pair=[]
        for i,seat in enumerate(ROLES):
            p=seat+'_'
            t=float(row[p+'time']);fr=int(row[p+'frame']);width=float(row[p+'interval'])
            need(math.isfinite(t) and t>last[i][0] and fr>=last[i][1] and fr>0 and
                 math.isfinite(width) and width>=0,'bad clock or frame at row '+str(n))
            need(all(row[p+k]==act[p+k] for k in ('time','frame')), 'action row mismatch')
            need((int(row[p+'runs']),int(row[p+'room']),int(row[p+'monsterRoom']))==
                 (1-i,1,1),'role or room changed at row '+str(n))
            number=int(row[p+'monsterHP']);need(0<=number<=6000,'invalid HP')
            pair.append(number);last[i]=(t,fr)
        hp.append(pair)
    first=next((i for i,pair in enumerate(hp) if 0 in pair),None)
    need(first is not None and first>0 and hp[first-1]==[1,1], 'no common one-HP predecessor')
    split=hp[first]==[0,1]
    need(hp[first:]==([[0,1],[0,0]] if split else [[0,0]]),
         'expected one terminal poll or exactly one owner-first split and next joint zero')
    tail=obs[first-1:]
    logs=[]
    for i,seat in enumerate(ROLES):
        frames={int(r[seat+'_frame']) for r in tail}
        need(len(frames)==len(tail),'terminal frame did not advance')
        logs.append(parse_log(files[KEYS[i]],i,frames))
    (sent,zero_h,_,_),(recv,zero_g,_,_)=logs
    need([r[:2] for r in sent]==[r[:2] for r in recv] and sent[-1][1]==1,
         'owner hit / delivery mismatch or non-one-HP finisher')
    need(zero_h[:2]==zero_g[:2] and zero_h[4]==zero_g[4] and
         (zero_g[5]==1 if split else zero_g[5] in (0,1)),'zero marker identity or native state mismatch')
    need(sent[-1][2]<=recv[-1][2]<=zero_h[2]<=zero_g[2]<=sent[-1][2]+MAX_MS,
         'final receipt or zero marker order/timing')
    points=[];bases=[None,None]
    for j,row in enumerate(tail):
        pt=[]
        for i,seat in enumerate(ROLES):
            p=seat+'_';fr=int(row[p+'frame']);stamp,words=logs[i][2][fr]
            need(len(words)==8,'incomplete raw terminal read')
            actor=words[3][0]-64
            if bases[i] is None:bases[i]=actor
            amt=int(row[p+'monsterHP'])
            need(actor==bases[i] and words[4][0]==actor+0x1054 and words[4][1]&255==1 and
                 words[6][0]==actor+0x7420 and words[6][1]&255==1-i and
                 words[5][1]==amt and words[5][0]==logs[i][2][int(tail[0][p+'frame'])][1][5][0],
                 'native raw HP, ownership or actor mismatch')
            mid=float(row[p+'time'])*1000;width=float(row[p+'interval'])*1000
            need(0<=width<=100 and 0<=words[5][2]-stamp<=100 and
                 words[5][2]<logs[i][3], 'unbounded terminal read')
            pt.append(dict(frame=fr,hp=amt,mid_ms=round(mid,3),width_ms=round(width,3),
                           peek_ms=words[5][2]))
        # The last live poll is context, not a zero observation. Its two
        # native samples may be separated by up to a full read interval.
        need(abs(pt[0]['mid_ms']-pt[1]['mid_ms'])<=50 and
             abs(pt[0]['peek_ms']-pt[1]['peek_ms'])<=(100 if j==0 else 50),
             'terminal readings too far apart')
        points.append(pt)
    need(max(k['peek_ms'] for k in points[0])<=sent[-1][2] and
         zero_h[2]<=points[1][0]['peek_ms'] and zero_g[2]<=points[1][1]['peek_ms'],
         'raw actor readings do not bracket the marker transition')
    for before,after in zip(points,points[1:]):
        for a,b in zip(before,after):
            need(0<b['peek_ms']-a['peek_ms']<=MAX_MS and
                 0<b['mid_ms']-a['mid_ms']<=MAX_MS,'terminal polls too far apart')
    initial,last=points[1][0],points[-1][1]
    delay=last['mid_ms']-initial['mid_ms']
    bound=delay+(last['width_ms']+initial['width_ms'])/2
    need((not split or delay>0) and bound<=MAX_MS and
         0<=last['peek_ms']-zero_h[2]<=MAX_MS,'native zero outside bounded window')
    canonical=report['native_actor_samples'];receipts=report['receipts']
    need(canonical['rows']==len(obs) and canonical['valid_rows']==len(obs) and
         canonical['invalid_rows']==0 and not canonical['role_changes'] and
         canonical['split_zero_rows']==int(split) and not canonical['positive_after_zero'] and
         canonical['first_joint_zero']['frames']==[a['frame'] for a in points[-1]],
         'raw rows disagree with original audit')
    need(receipts['owner_events']==len(sent)==receipts['received'] and
         receipts['owner_sequence_complete'] and not receipts['missing'] and not receipts['wrong']
         and not receipts['recaps'] and not receipts['marker_conflicts'] and
         receipts['damage']==receipts['guest_total']==sum(r[1] for r in sent) and
         receipts['end']==receipts['marker_end']==0 and report['quest']['both_clean_exits'] is True,
         'original delivery or exit audit mismatch')
    terminal=report['terminal'];owner_zero=terminal['first_owner_zero'];finisher=terminal['last_before_zero']
    need(owner_zero['serial']==zero_h[0] and clock(owner_zero['time'])==zero_h[2] and
         owner_zero['line']==zero_h[3] and not terminal['owner_positive_after_zero'] and
         not terminal['post_zero_owner_hits'] and not terminal['post_zero_neutral'] and
         finisher['kind']=='hit' and finisher['seq']==sent[-1][0] and finisher['amount']==1 and
         clock(finisher['time'])==sent[-1][2] and finisher['line']==sent[-1][3],
         'terminal order contradicts the original report')
    need((not split and canonical['first_split'] is None) or
         (split and canonical['first_split']['hp']==[0,1] and
          canonical['first_split']['frames']==[a['frame'] for a in points[1]]),
         'original split evidence differs')
    return dict(scope='supplemental terminal timeline only',
        classification='one_owner_first_split' if split else 'same_zero_poll',
        source_sha256=sha(manifest),snapshots=report['snapshots'],
        original_status=report['status'],original_quest=report['quest']['quest_clear_supported'],
        original_native_kill=report['quest']['native_kill'],original_reconciled=receipts['reconciled'],
        original_receipts=receipts,rows=len(obs),terminal_polls=points,
        hit=dict(serial=sent[-1][0],amount=sent[-1][1],sent_ms=sent[-1][2],received_ms=recv[-1][2]),
        zero_marker=dict(serial=zero_h[0],sent_ms=zero_h[2],used_ms=zero_g[2],guest_native=zero_g[5]),
        poll_midpoint_delta_ms=round(delay,3),poll_outer_span_ms=round(bound,3),
        raw_hp_read_delta_ms=last['peek_ms']-initial['peek_ms'],exit_ms=[v[3] for v in logs],
        limits='Log times are local milliseconds since midnight. A poll gap bounds observations, not exact death timing. No claim of synchronized death, action attribution, HP reconciliation, reward collection or release acceptance.')

def verify(manifest, folder):
    return verify_bytes(Path(manifest).read_bytes(), {k:(Path(folder)/k).read_bytes() for k in KEYS})


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest', type=Path)
    ap.add_argument('folder', type=Path, help='Archive containing both named logs and CSVs')
    args = ap.parse_args()
    print(json.dumps(verify(args.manifest, args.folder), indent=2))
