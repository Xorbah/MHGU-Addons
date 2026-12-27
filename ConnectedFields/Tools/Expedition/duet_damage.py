"""Read-only damage and timing audit for a single two-hunter Duet trace."""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import sys

from drift_metrics import _delta, _ms
from settle_finish import EVENT, RECAP, STAMP, TRACK, _finisher, _lines, _receipts


def _elapsed(later, earlier):
    return _delta(_ms(later['time']), _ms(earlier['time']))


def _snapshot(path, size):
    # A live guest log advances by several packets while the owner log is
    # parsed. Capture both byte limits before parsing either side.
    if size is None:
        yield from _lines(path)
        return
    with path.open('rb') as stream:
        while size:
            raw = stream.readline(size)
            if not raw or not raw.endswith(b'\n'):
                break
            size -= len(raw)
            yield raw.decode('utf-8',errors='replace')


def _read(path, seat, issues, size=None):
    tracks, packets, recaps, contacts, stalls, draws = {}, {}, [], [], [], []
    role = ('publisher','follower')[seat]
    evidence = dict(present=path.is_file(),role=role,ready=False,two_hunters=False)
    previous = None
    for row,line in enumerate(_snapshot(path,size),1):
        if not STAMP.match(line):
            continue
        stamp = line[:14]
        if f'[replica] {role} ready' in line:
            evidence['ready'] = True
        if 'quest 10106, 2 hunter(s): monster 0,' in line:
            evidence['two_hunters'] = True
        w = line.split()
        if len(w)<3:
            continue
        tag = w[1]
        item = dict(time=stamp,line=row)
        try:
            if tag=='[glide]':
                draws.append((row,int(w[2]),float(w[3]),int(w[7]),stamp))
            elif tag=='[field-track]':
                match = TRACK.search(line)
                if not match or match[1]!=('sent','used')[seat] or int(match[2]) in tracks:
                    raise ValueError()
                tracks[int(match[2])] = (stamp,int(match[3]))
            elif tag=='[field-recap]':
                match = RECAP.search(line)
                if not match or not seat:
                    raise ValueError()
                recaps.append(tuple(map(int,match.groups())))
            elif tag=='[duet-contact]':
                item.update(frame=int(w[3]),shot=int(w[5]),amount=int(w[7]),target=w[9],
                            hp=int(w[11]),clock=float(w[13]))
                contacts.append(item)
            elif tag=='[duet-stall]':
                if seat:
                    raise ValueError()
                item.update(source=w[2],event=w[3],attempt=int(w[5]),skips=int(w[7]),
                            clock=float(w[9]),actor=w[11],info=w[13],id=int(w[15]),
                            hp=int(w[17]),pending=int(w[19]),amount=int(w[21]),elapsed=float(w[23]))
                stalls.append(item)
            elif tag in ('[field-hit]','[field-loss]','[damage]'):
                if tag=='[damage]':
                    item.update(kind=w[2],amount=int(w[3]),target=w[5],tone=int(w[-1]))
                else:
                    match = EVENT.search(line)
                    if not match or match[2]!=('sent','received')[seat]:
                        raise ValueError()
                    seq = int(match[3])
                    if seq in packets or not seq or int(match[4])<=0:
                        raise ValueError()
                    item.update(seq=seq,type=match[1],amount=int(match[4]))
                    packets[seq] = item
                # queue_number logs after send_number on the host and before
                # the receive trace on the guest. Never search past a second hit.
                if previous and 0<=_elapsed(item,previous)<=10:
                    packet,display = (item,previous) if seat else (previous,item)
                    if ('seq' in packet and 'kind' in display and
                        packet['amount']==display['amount'] and
                        (packet['type']=='loss')==(display['kind']=='unassigned')):
                        packet['display'] = display
                previous = item
        except (ValueError,IndexError):
            issues.append(f'{role} invalid or repeated {tag} at line {row}')
            previous = None
    return evidence,tracks,packets,recaps,contacts,stalls,draws


def _contacts(packets, contacts, guest):
    """Require unique evidence in both directions. No nearest-time tie breaks."""
    choices = {}
    for p in packets:
        d = p['display']
        want = p.get('guest_display') if guest else d
        choices[p['seq']] = [
            c for c in contacts if c['amount']==p['amount'] and want and
            c['target']==want['target'] and c['shot'] in (0,1) and
            (c['line']<want['line'] if guest else not c['shot'] and c['line']<p['line']) and
            0<=_elapsed(p,c)<=(100 if guest else 10) and
            0<=_elapsed(d,c)<=(100 if guest else 10)]
    uses = Counter(c['line'] for group in choices.values() for c in group)
    matched, ambiguous, unknown = {}, [], []
    for seq,options in choices.items():
        if len(options)==1 and uses[options[0]['line']]==1:
            matched[seq] = options[0]
        elif options:
            ambiguous.append(seq)
        else:
            unknown.append(seq)
    return matched,dict(unique=len(matched),ambiguous=ambiguous,unmatched=unknown,
                        positive_contacts_without_unique_match=sum(c['amount']>0 for c in contacts)-len(matched))


def _bracket(packet,draws,rows):
    i = bisect_right(rows,packet['display']['line'])
    if 0<i<len(rows):
        a,b = draws[i-1:i+1]
        if b[1]==a[1]+1 and 0<b[2]-a[2]<=.100001:
            return [a[1],b[1]]


def _sequence(draws,rows,start_line,amounts):
    """Return independently read HP changes, including partial or divergent runs."""
    i = bisect_right(rows,start_line)
    if not i:
        return None
    window = draws[i-1:i+7]
    result = []
    for idx,(line,frame,clock,hp,stamp) in enumerate(window):
        if idx and (frame!=window[idx-1][1]+1 or not 0<clock-window[idx-1][2]<=.100001
                    or clock-window[0][2]>.200001):
            break
        if not result or result[-1]['hp']!=hp:
            result.append(dict(frame=frame,hp=hp,time=stamp))
        if len(result)>=3:
            break
    if not result:
        return None
    # Include the last stable frame before the first change for a compact trail.
    if len(result)>1:
        last = next(d for d in window if d[1]==result[1]['frame']-1)
        result[0].update(frame=last[1],time=last[4])
    changes = [a['hp']-b['hp'] for a,b in zip(result,result[1:])]
    return dict(readings=result,changes=changes,ordered_amounts_match=changes==amounts)


def _overlap(host,guest,contacts,remote,draws,guest_draws):
    rows = [d[0] for d in draws]
    guest_rows = [d[0] for d in guest_draws]
    for seq,p in host.items():
        q = guest.get(seq,{})
        d,r = p.get('display',{}),q.get('display',{})
        if (d and r and (q['type'],q['amount'])==(p['type'],p['amount']) and
            r['kind']==('unassigned' if p['type']=='loss' else 'confirmed') and
            r['tone']==dict(melee=1,report=0,unassigned=3).get(d['kind'],r['tone']) and
            0<=_elapsed(q,p)<=750):
            p['guest_display'] = r
            p['received'] = q['time']
    def hits(kind,tone):
        return [p for p in host.values() if p['type']=='hit' and
                p.get('display',{}).get('kind')==kind and p['display']['tone']==tone]
    melee,reports = hits('melee',0),hits('report',1)
    local,mc = _contacts(melee,contacts,False)
    other,rc = _contacts(reports,remote,True)
    def totals(items):
        return dict(events=len(items),amount=sum(p['amount'] for p in items))
    def verified(p,matched):
        return p['seq'] in matched and 'guest_display' in p
    bullets = [p for p in reports if verified(p,other) and other[p['seq']]['shot']==1]
    chains = []
    for p in reports:
        seq = p['seq']
        c = other.get(seq)
        chains.append(dict(seq=seq,amount=p['amount'],host_report=p['display']['time'],
                           guest_receipt=p.get('received'),guest_contact=c,
                           contact_to_report_ms=_elapsed(p['display'],c) if c else None,
                           evidence=('shot' if c['shot'] else 'nonshot') if c else
                           'ambiguous' if seq in rc['ambiguous'] else 'unmatched'))
    attribution = dict(owner_melee=totals(melee),guest_reports=totals(reports),
                       owner_melee_with_contact_and_receipt=totals([p for p in melee if verified(p,local)]),
                       guest_shots_with_contact_and_receipt=totals(bullets),reports=chains,
                       other_hit_sequences=[p['seq'] for p in host.values()
                           if p['type']=='hit' and p not in melee and p not in reports])
    pairs = []
    for r in reports:
        for m in melee:
            gap = _elapsed(r['display'],m['display'])
            if abs(gap)>100 or r['display']['target']!=m['display']['target']:
                continue
            a,b = m.get('guest_display'),r.get('guest_display')
            delivered = bool(a and b and a['target']==b['target'])
            c,g = local.get(m['seq']),other.get(r['seq'])
            bracket = _bracket(m,draws,rows)
            common = bracket if bracket and bracket==_bracket(r,draws,rows) else None
            hp = None
            if delivered and c and g:
                first,last = sorted((m,r),key=lambda p:p['line'])
                amounts = [first['amount'],last['amount']]
                owner = _sequence(draws,rows,first['line'],amounts)
                follower = _sequence(guest_draws,guest_rows,g['line'],amounts)
                hp = dict(owner=owner,guest=follower,
                    both_match=bool(owner and follower and owner['ordered_amounts_match']
                                    and follower['ordered_amounts_match']
                                    and owner['readings'][0]['hp']==follower['readings'][0]['hp']))
            pairs.append(dict(melee=m['seq'],report=r['seq'],host_difference_ms=gap,
                melee_time=m['display']['time'],report_time=r['display']['time'],
                melee_amount=m['amount'],report_amount=r['amount'],same_draw_interval=common,
                both_receipts=delivered,receipt_times=[m.get('received'),r.get('received')],
                host_contact=c,guest_contact=g,guest_to_report_ms=_elapsed(r['display'],g) if g else None,
                contact_difference_ms=_elapsed(g,c) if g and c else None,
                corroborated=bool(delivered and c and g),draw_hp=hp))
    strong = [p for p in pairs if p['corroborated']]
    strong.sort(key=lambda p:(not p['same_draw_interval'],not p['draw_hp']['both_match'],
                              abs(p['host_difference_ms'])))
    return attribution,dict(host_melee=len(melee),host_reports=len(reports),
                melee_contacts=mc,report_contacts=rc,host_pairs_within_100ms=len(pairs),
                pairs_with_both_receipts=sum(p['both_receipts'] for p in pairs),
                corroborated_pairs=len(strong),distinct_melees=len({p['melee'] for p in strong}),
                distinct_reports=len({p['report'] for p in strong}),
                both_contacts_within_100ms=sum(abs(p['contact_difference_ms'])<=100 for p in strong),
                shared_draw_intervals=sum(bool(p['same_draw_interval']) for p in strong),
                both_hp_sequences_match=sum(p['draw_hp']['both_match'] for p in strong),
                exact_same_frame=None,best=strong[0] if strong else None,pairs=pairs)


def _stall_report(stalls,host):
    confirmations = []
    cancellations = []
    for i,s in enumerate(stalls):
        if s['event']=='credit':
            nearby = [p for p in host.values() if p['line']>s['line'] and 0<=_elapsed(p,s)<=300
                      and p.get('display',{}).get('target')==s['actor']]
            cancellations.append(dict(attempt=s['attempt'],time=s['time'],pending=s['pending'],
                next_300ms=[dict(seq=p['seq'],amount=p['amount'],kind=p['display']['kind'],
                                guest_received='guest_display' in p) for p in nearby],
                nearby_neutral=sum(p['amount'] for p in nearby if p['type']=='loss')))
        if s['event']!='confirmed':
            continue
        candidates = [p for p in host.values() if p['type']=='loss' and p['amount']==s['amount']
                      and p['line']>s['line'] and 0<=_elapsed(p,s)<=10 and
                      p.get('display',{}).get('target')==s['actor']]
        packet = candidates[0] if len(candidates)==1 else None
        trial = [q for q in stalls[:i] if q['attempt']==s['attempt']]
        injected = s['source']=='injected'
        expected = ['armed','withheld','resumed'] if injected else ['resumed']
        history = trial[-len(expected):]
        valid = ([q['event'] for q in history]==expected and s['amount']==s['pending']>0 and
                 history[-1]['source']==s['source'] and
                 all(q[k]==s[k] for q in history for k in ('actor','info','id','hp','pending')) and
                 .5<history[-1]['elapsed']<=2 and 0<s['clock']-history[-1]['clock']<=.500001 and
                 (s['skips']>0 if injected else s['skips']==0))
        confirmations.append(dict(source=s['source'],time=s['time'],attempt=s['attempt'],
            amount=s['amount'],sequence=packet['seq'] if packet else None,
            evidence_consistent=valid,guest_received=bool(packet and 'guest_display' in packet)))
    return dict(events=stalls,counts=dict(Counter(s['event'] for s in stalls)),
                confirmations=confirmations,credit_cancellations=cancellations)


def audit(folder):
    """Accept an archive or the lab parent containing duet0/log.txt and duet1/log.txt."""
    folder = Path(folder)
    paths = [folder/(name+'.txt') for name in ('HunterA','HunterB')]
    if not any(p.exists() for p in paths) and (folder/'duet0').is_dir():
        paths = [folder/f'duet{i}/log.txt' for i in range(2)]
    issues = []
    sizes = [path.stat().st_size if path.is_file() else None for path in paths]
    h,tracks,host,_,local,stalls,draws = _read(paths[0],0,issues,sizes[0])
    g,markers,guest,recaps,remote,_,guest_draws = _read(paths[1],1,issues,sizes[1])
    def amounts(packets):
        return {seq:(p['type'],p['amount']) for seq,p in packets.items()}
    sent,seen = amounts(host),amounts(guest)
    finisher = _finisher(paths[0],sent,seen,tracks)
    health = _receipts(sent,seen,recaps,tracks,markers,finisher)
    if issues or health['marker_conflicts']:
        health['reconciled'] = False
    attribution,overlap = _overlap(host,guest,local,remote,draws,guest_draws)
    def summary(contacts):
        valid = [c for c in contacts if c['amount']>0]
        return dict(positive=len(valid),nonpositive=len(contacts)-len(valid),
                    positive_shots=sum(bool(c['shot']) for c in valid))
    neutral = [p for p in host.values() if p['type']=='loss']
    recapped = {seq for r in health['recaps'] if r['valid'] for seq in r['ids']}
    direct = [p for p in neutral if 'guest_display' in p]
    return dict(scope='Snapshot only. Overlaps are pairs, not distinct hits. Times share a PC clock. '
                'A shared draw interval does not establish the game simulation frame. '
                'Guest contacts corroborate existing credits. The shot flag includes projectile-class '
                'attacks and cannot identify ammunition. Neutral numbers may split or combine HP drops. '
                'No clear inferred.',
                limits_ms=dict(packet_display=10,local_contact=10,guest_contact_to_report=100,
                               owner_overlap=100,draw_interval=100,receipt=750),
                host=h,guest=g,issues=issues,health=health,host_contacts=summary(local),
                guest_contacts=summary(remote),overlap=overlap,attribution=attribution,
                host_numbers=dict(Counter(p.get('display',{}).get('kind','unknown') for p in host.values())),
                unverified_displays=[n for n,p in host.items() if 'guest_display' not in p],
                neutral=dict(sent=len(neutral),total=sum(p['amount'] for p in neutral),
                             direct_receipts=len(direct),direct_amount=sum(p['amount'] for p in direct),
                             recapped=[p['seq'] for p in neutral if p['seq'] in recapped],
                             unverified=[p['seq'] for p in neutral
                                         if 'guest_display' not in p and p['seq'] not in recapped]),
                stalls=_stall_report(stalls,host))


if __name__=='__main__':
    default = Path(__file__).resolve().parents[2]/'Review/Expedition/Duet/Live'
    print(json.dumps(audit(sys.argv[1] if len(sys.argv)>1 else default),indent=2))
