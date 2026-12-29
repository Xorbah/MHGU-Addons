"""Offline audit, one 10106 hunt per pair. Standard library, Python 3.10+.

Read two native logs exactly once. A numerical low-HP band, an opaque ground-record bit,
AI request, paired traversal, input overlap and accepted damage are distinct.
No polling, profile access, process handles or game/launcher dependencies.
"""
import argparse
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
import csv
import json
import math
from pathlib import Path
import re
import peer_trace

DAY=86_400_000
TAGS=re.compile(r'^\[(\d\d):(\d\d):(\d\d)\.(\d\d\d)\] \[(glide|trek|trek-state|trek-ai|trek-peer|field-hit|field-loss|field-recap|thicket|alder-label|control|hpscale|damage)\] (.*)')
ACK=re.compile(r'([XA]) (\d+) at frame (\d+)$')
BUTTON=re.compile(r'([XA]) (\d+)(?: (\d+))?$')
Q=re.compile(r'quest (\d+), (\d+) hunter\(s\): monster (\d+),')
STATION={5:0.,4:15235.204483,2:31830.687108,1:47724.736975}
SIDES=("host","guest")


def iso(t):
    if t is None:return None
    t%=DAY
    return f"{t//3600000:02}:{t//60000%60:02}:{t//1000%60:02}.{t%1000:03}"


def short(rows):
    r=rows[0] if rows else None
    return None if not r else {"frame":r["f"],"time":iso(r["t"]),"hp":r["hp"]}


def moment(r):
    return dict(frame=r["f"],hp=r["hp"],time=iso(r["t"]),ground_record_bit13=r["ground_record_bit13"],
                override=r["override"],action=r["act"],maximum=r["max"])


class Log:
    def __init__(self):
        self.draw={}
        self.published={}
        self.repeat=set()
        self.epochs=set()
        self.quests=[]
        self.acks=defaultdict(list)
        self.labels=defaultdict(list)
        self.wire=defaultdict(list)
        self.recaps=[]
        self.resumes=[]
        self.damage=[]
        self.states=[]
        self.ai=[]
        self.select=defaultdict(list)
        self.runs=[]
        self.turns=[]
        self.hints=[]
        self.bad=Counter()
        self.start=None

    def parse(self,source):
        offset=0
        last=None
        for line in source:
            m=TAGS.match(line)
            if not m:continue
            h,mi,s,ms=map(int,m.groups()[:4])
            t=((h*60+mi)*60+s)*1000+ms
            if last is not None and t<last-DAY//2:offset+=DAY
            last=t
            if self.start is None:self.start=t
            try:self.record(m[5],m[6].strip(),t+offset)
            except (ValueError,IndexError,KeyError):self.bad[m[5]]+=1
        return self

    def record(self,tag,text,t):
        if tag=="control":
            m=ACK.match(text)
            if m:self.acks[m[1],int(m[2])].append((int(m[3]),t))
            return
        if tag=="hpscale":
            m=Q.match(text)
            if m and int(m[3])<10000:self.quests.append(tuple(map(int,m.groups())))
            return
        if tag=="alder-label" and not text.startswith("queued "):return
        s=text.split()
        def v(name,start=0):return s[s.index(name,start)+1]
        def n(name,start=0):return int(v(name,start))
        def xyz(k):
            j=s.index(k)+1
            x=tuple(map(float,s[j:j+3]))
            if len(x)!=3 or not all(map(math.isfinite,x)):raise ValueError("coordinates")
            return x
        if tag=="glide":
            if len(s)!=17:raise ValueError("draw schema")
            f,ep,u,hp=map(int,(s[0],s[2],s[3],s[5]))
            if f in self.draw:self.repeat.add(f)
            pos=tuple(map(float,s[8:11]))
            if not all(map(math.isfinite,pos)):raise ValueError("nonfinite")
            self.epochs.add(ep)
            self.published[f]=float(s[4])
            self.draw[f]=(t,ep,u,hp,pos)
        elif tag=="trek-state":
            z=dict(t=t,f=n("f"),en=v("en"),id=n("id"),hp=n("hp"),ground_record_bit13=n("weak"),
                   override=n("override"),act=v("act"),max=n("max") if "max" in s else None)
            if z["ground_record_bit13"] not in (0,1) or z["override"] not in (0,1):raise ValueError("bit")
            self.states.append(z)
        elif tag=="trek-ai":
            self.ai.append(dict(t=t,f=n("f"),request=n("request"),flags=int(v("flags"),16),
                                source=n("from"),logical=n("logical"),chosen=n("chosen"),hp=n("hp")))
        elif tag=="trek-peer" and s[0]=="f" and v("act")=="0002":
            self.hints.append(peer_trace.parse_hint(text))
        elif tag=="trek":
            if s[0]=="request":
                self.select[n("f")].append((s[3],int(v("flags"),16),n("from"),n("to"),n("selected")))
            elif s[0]=="turn":self.turns.append((n("f"),int(s[3]),int(s[5])))
            elif s[0] in ("begin","step","end","cancel"):
                z=dict(event=s[0],reason=s[1],t=t,f=n("f"),actor=v("en"),id=n("id"),serial=n("serial"),
                       act=v("act"),src=n("from"),dst=n("to"),p=xyz("p"),road=n("road",2),station=float(v("s")),hp=n("hp"))
                if s[0]=="begin":self.runs.append([z])
                elif self.runs and self.runs[-1][-1]["event"] in ("begin","step"):self.runs[-1].append(z)
                else:self.bad["orphan_trek"]+=1
        elif tag=="alder-label":
            self.labels[n("seq")].append(dict(t=t,role=v("role"),epoch=n("epoch"),
                  target=v("target"),kind=v("kind"),amount=n("amount"),tone=n("tone")))
        elif tag in ("field-hit","field-loss") and s[0] in ("sent","received"):
            self.wire[int(s[1])].append((s[0],n("amount"),t,tag))
        elif tag=="field-recap" and s[0]=="through":
            self.recaps.append((t,n("through"),n("count"),n("total"),tuple(map(int,s[s.index("values")+1:]))))
        elif tag=="thicket" and s[:2]==["resumed","recap"]:
            self.resumes.append((t,int(s[2]),n("total"),n("epoch")))
        elif tag=="damage" and "target" in s:
            self.damage.append((t,s[0],int(s[1]),v("target")))


def align(t,other):
    return t+round((other-t)/DAY)*DAY


def indexed_hits(log,role):
    """A wire log lacks epoch. Bind only a unique nearby same-sequence label.

    Mismatched amount/tag/role, duplicated labels in an epoch, wire reuse
    and unresolvable wire records all stay excluded.
    """
    results={}
    orphaned=[]
    for seq in sorted(set(log.labels)|set(log.wire)):
        labels=log.labels.get(seq,[])
        wires=log.wire.get(seq,[])
        by_epoch=defaultdict(list)
        for lab in labels:by_epoch[lab["epoch"]].append(lab)
        bucket=defaultdict(list)
        unresolved=False
        for item in wires:
            near=[x for x in labels if abs(x["t"]-item[2])<=100]
            if len(near)==1:
                bucket[near[0]["epoch"]].append(item)
            else:
                orphaned.append((seq,item[2]))
                unresolved=True
                # Multiple labels in reach must not borrow another wire.
                for x in near:bucket[x["epoch"]].append(None)
        for ep,ls in by_epoch.items():
            key=(ep,seq)
            results[key]=None
            ws=bucket.get(ep,[])
            if unresolved or seq<=0 or not ep or ep not in log.epochs or len(ls)!=1 or len(ws)!=1 or not ws[0]:continue
            x=ls[0]
            if x["role"]!=role or x["amount"]<=0:continue
            if ws[0][:2]!=("sent" if role=="owner" else "received",x["amount"]):continue
            if ws[0][3]!=("field-loss" if x["kind"]=="unassigned" else "field-hit"):continue
            results[key]=x
    return results,orphaned


def receipts(host,peer):
    """Only identical (epoch, sequence) pairs can establish acceptance."""
    backed=[]
    reasons=Counter()
    amounts=Counter()
    owner,oh=indexed_hits(host,"owner")
    guest,gh=indexed_hits(peer,"guest")
    allkeys=set(owner)|set(guest)
    summaries=[]
    for epoch in sorted({k[0] for k in allkeys}):
        seqs=sorted(q for e,q in allkeys if e==epoch)
        accepted=[]
        excluded=[]
        sent=0
        for seq in seqs:
            a,b=owner.get((epoch,seq)),guest.get((epoch,seq))
            if a:
                amounts[a["kind"]]+=a["amount"]
                sent+=a["amount"]
            reason=""
            if not a or not b:reason="incomplete_or_duplicate"
            elif (a["amount"]!=b["amount"] or
                  b["kind"]!=("unassigned" if a["kind"]=="unassigned" else "confirmed") or
                  not -10<=align(b["t"],a["t"])-a["t"]<=750):
                reason="inconsistent_or_delayed"
            if reason:
                reasons[reason]+=1
                excluded.append(dict(seq=seq,reason=reason,owner_kind=a["kind"] if a else None,
                                     amount=a["amount"] if a else None,time=iso(a["t"]) if a else None))
                continue
            accepted.append(dict(seq=seq,kind=a["kind"],amount=a["amount"],t=a["t"],target=a["target"],epoch=epoch))
        backed.extend(accepted)
        summaries.append(dict(epoch=epoch,sequences=len(seqs),paired=len(accepted),
                  continuous_from_one=seqs==list(range(1,len(seqs)+1)),
                  owner_amount=sent,paired_amount=sum(r["amount"]for r in accepted),
                  accepted_by_kind=dict(Counter(r["kind"]for r in accepted)),excluded=excluded))
    # A replayed aggregate is not an individual receipt. Only credit a
    # uniquely identified one-item neutral recap, and only in its own tally.
    candidates=defaultdict(list)
    for t,seq,count,total,values in peer.recaps:
        if count!=1 or total<=0 or values!=(total,0,0,0):continue
        resumed=[r for r in peer.resumes if 0<=r[0]-t<=1000 and r[1:3]==(1,total)]
        if len(resumed)!=1:continue
        stamp,_,_,ep=resumed[0]
        if sum(0<=stamp-r[0]<=1000 and r[2:4]==(1,total) for r in peer.recaps)!=1:continue
        key=(ep,seq)
        x=owner.get(key)
        if (not x or key in guest or any(k==seq for k,_ in gh) or ep not in peer.epochs or
            x["kind"]!="unassigned" or x["amount"]!=total or not 0<=align(t,x["t"])-x["t"]<=5000):continue
        candidates[key].append(dict(epoch=ep,seq=seq,amount=total,owner=iso(x["t"]),
                                    recap=iso(t),resumed=iso(stamp)))
    aggregate=[r[0]for r in candidates.values()if len(r)==1]
    return backed,dict(sequences=len(allkeys),paired=len(backed),excluded=dict(reasons),
                       guest_recap_records=len(peer.recaps),aggregate_only_neutral=aggregate,
                       aggregate_only_amount=sum(x["amount"]for x in aggregate),
                       unaccounted_owner_amount=sum(amounts.values())-sum(x["amount"]for x in backed+aggregate),
                       unattributed_owner_wires=len(oh),unattributed_guest_wires=len(gh),
                       continuous_from_one=bool(summaries and not (oh or gh) and all(s["continuous_from_one"]for s in summaries)),
                       by_epoch=summaries,owner_amounts=dict(amounts),paired_amount=sum(x["amount"] for x in backed),
                       paired_by_kind=dict(Counter(x["kind"] for x in backed)),
                       owner_health_loss_sum=sum(amounts.values()))


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f)


def observations(rows):
    out=[]
    rejected=0
    for row in rows:
        try:
            if tuple(int(row[s+"_runs"]) for s in SIDES)!=(1,0):raise ValueError
            if any(int(row[s+"_"+k])!=1 for s in SIDES for k in ("room","monsterRoom")):raise ValueError
            v=[(int(row[s+"_frame"]),int(row[s+"_monsterHP"]),int(row[s+"_hp"]),
                tuple(float(row[s+"_m"+k])for k in "xyz")) for s in SIDES]
            if not all(x[0]>0 and 0<=x[1]<100000 and all(map(math.isfinite,x[3])) for x in v):raise ValueError
            out.append((v[0][0],v[1][0],v[0][1],v[1][1],v[0][2],v[1][2],math.dist(v[0][3],v[1][3])))
        except (ValueError,TypeError,KeyError):rejected+=1
    return out,rejected


def windows(rows,h,g):
    """Match per-seat ACKs without reusing an ambiguous delayed command."""
    queue=[[],[]]
    pair_rows=0
    bad=0
    for ri,row in enumerate(rows):
        try:
            if int(row["boss"])<=0:continue
            present=[]
            for seat,k in enumerate(SIDES):
                frame=int(row[k+"_frame"])
                yes=False
                if int(row[k+"_hp"])>0:
                    for tok in row[k].split("|"):
                        m=BUTTON.fullmatch(tok.strip())
                        if not m or (seat==1 and m[1]!="A"):continue
                        queue[seat].append((ri,(m[1],int(m[2])),frame+int(m[3] or 0)))
                        yes=True
                present.append(yes)
            pair_rows+=all(present)
        except (KeyError,ValueError,TypeError):bad+=1
    both=[]
    output=[]
    base=h.start or 0
    for seat,log in enumerate((h,g)):
        spans=[]
        used=set()
        index=defaultdict(list)
        for key,acks in log.acks.items():
            for fr,t in acks:index[(key,fr)].append(t)
        for i,(ri,key,expected) in enumerate(queue[seat]):
            bound=expected+12
            nxt=next((q[2]for q in queue[seat][i+1:i+6]if q[1]==key),None)
            if nxt is not None:bound=min(bound,nxt)
            options=[(fr,ts[0])for fr in range(expected,bound+1)
                     if len(ts:=index.get((key,fr),[]))==1 and (key,fr) not in used]
            if len(options)!=1:continue
            fr,t=options[0]
            used.add((key,fr))
            end=fr+key[1]
            if any(f not in log.draw or f in log.repeat for f in range(fr,end+1)):continue
            ts=[log.draw[f][0]for f in range(fr,end+1)]
            if not all(0<=b-a<=200 for a,b in zip(ts,ts[1:])) or not 0<ts[-1]-ts[0]<=1000:continue
            if not -50<=ts[0]-t<=1500:continue
            shift=align(ts[0],base)-ts[0]
            spans.append((ts[0]+shift,ts[-1]+shift,fr,ri))
        output.append(sorted(spans))
    i=0
    for a,b,f,ri in output[0]:
        while i<len(output[1]) and output[1][i][1]<=a:i+=1
        for c,d,k,rj in output[1][i:]:
            if c>=b:break
            if min(d,b)>max(a,c):both.append((max(a,c),min(d,b),f,k))
    both=sorted(set(both))
    return dict(control_rows_with_both=pair_rows,bad_control_rows=bad,
                owner_requested=len(queue[0]),guest_requested=len(queue[1]),
                owner_ack_draw_spans=len(output[0]),guest_ack_draw_spans=len(output[1]),
                positive_overlap_pairs=len(both)),both

def attack(hits,overlap,lo,hi,actor=None):
    use=[x for x in hits if lo<=x["t"]<hi and (actor is None or x["target"]==actor)]
    blade=[x for x in use if x["kind"]=="melee"]
    remote=[x for x in use if x["kind"]=="report"]
    pairs=[(abs(a["t"]-b["t"]),a["seq"],b["seq"],a["t"],b["t"]) for a in blade for b in remote
           if a["epoch"]==b["epoch"] and a["target"]==b["target"] and abs(a["t"]-b["t"])<=100]
    shared=[(max(a,lo),min(b,hi),x,y)for a,b,x,y in overlap if min(b,hi)>max(a,lo)]
    example=None
    if pairs:
        gap,na,nb,ta,tb=min(pairs)
        example=dict(owner_seq=na,remote_seq=nb,delta_ms=gap,owner_time=iso(ta),report_time=iso(tb),
                     epoch=next(x["epoch"]for x in blade if x["seq"]==na and x["t"]==ta))
    def tally(lst):return dict(n=len(lst),amount=sum(x["amount"] for x in lst))
    return dict(melee=tally(blade),report=tally(remote),both_accepted=bool(blade and remote),
                input_overlap_pairs=len(shared),within_100ms_pairs=len(pairs),closest=example)


def traversal(rows,host,peer,acts,obs):
    start,end=rows[0],rows[-1]
    steps=[r for r in rows if r["event"] in ("begin","step")]
    a,b=steps[0]["f"],steps[-1]["f"]
    same=all(all(r[k]==start[k]for k in ("actor","id","serial","src","dst","act"))for r in rows)
    gaps=sum(y["f"]!=x["f"]+1 for x,y in zip(steps,steps[1:]))
    pos=[r["p"]for r in steps]
    dx=max((math.dist(x[::2],y[::2])for x,y in zip(pos,pos[1:])),default=0)
    dy=max((abs(x[1]-y[1])for x,y in zip(pos,pos[1:])),default=0)
    roads=[r["station"]for r in steps if r["road"]==1]
    src,dst=start["src"],start["dst"]
    reached=bool(roads and dst in STATION and abs(roads[-1]-STATION[dst])<=110 and
                 (roads[-1]-roads[0])*(src-dst)>0)
    arrival=bool(same and not gaps and dx<=160 and dy<=100 and start["act"]=="0002" and reached
                 and steps[-1]["reason"]=="arrived" and end["event"]=="end" and len(steps)>=2 and
                 min(r["hp"] for r in rows)>0 and src!=dst and 0<=end["f"]-b<=1)
    def draws(log):
        return ((f,h[1],h[2],h[4]) for f,h in log.draw.items())
    matched,diag=peer_trace.join(a,b,start["serial"],draws(host),draws(peer),peer.hints,
                                host.repeat,peer.repeat)
    peer_frames=[(f,pf,math.dist(q,p),p) for f,_,pf,p,q,_ in matched]
    consecutive=all(y[0]==x[0]+1 and 0<=y[1]-x[1]<=6 for x,y in zip(peer_frames,peer_frames[1:]))
    motions=[math.dist(x[3],y[3])for x,y in zip(peer_frames,peer_frames[1:])if y[0]==x[0]+1]
    peer_ready=bool(not diag['identity_conflicts'] and len(peer_frames)>=12 and consecutive
                    and peer_frames[0][1]-a<=6 and b-peer_frames[-1][1]<=6)
    sampled=[r for r in acts if a<=r[0]<=b]
    paired=[r for r in sampled if r[1]==r[2]==2]
    observed=[o for o in obs if a<=o[0]<=b]
    return dict(start=a,last_step=b,termination=end["event"],reason=end["reason"],steps=len(steps),
                stable_actor_and_action=same,frame_gaps=gaps,peak_owner_xz=round(dx,2),peak_owner_y=round(dy,2),
                owner_arrival_verified=arrival,guest_matched_native_frames=len(peer_frames),guest_native_run=peer_ready,
                peer_evidence=diag,
                guest_max_native_step=round(max(motions),2) if motions else None,
                guest_max_same_publication_error=round(max(r[2] for r in peer_frames),2) if peer_frames else None,
                guest_over_160=sum(d>160 for d in motions),
                guest_publication_errors_over_160=sum(r[2]>160 for r in peer_frames),
                sampled_actions=len(sampled),sampled_both_running=len(paired),
                sampled_observations=len(observed),both_hunters_alive_samples=sum(min(o[4],o[5])>0 for o in observed),
                peak_csv_xyz=round(max(o[-1] for o in observed),2) if observed else None,
                hp_at_last_step=steps[-1]["hp"])


def epoch_spans(log):
    """Runs of the same transport epoch, including an unbound guest prefix."""
    groups=[]
    last_time=None
    last_tick=None
    for f,(t,ep,tick,hp,p) in log.draw.items():
        stamp=log.published.get(f)
        if not groups or ep!=groups[-1]["epoch"]:
            groups.append(dict(epoch=ep,first_frame=f,first_time=iso(t),start=t,first_tick=tick,draws=0,
                         previous_publication_gap_ms=round((stamp-last_time)*1000,3)
                         if stamp is not None and last_time is not None and last_tick and tick else None))
        groups[-1].update(last_frame=f,last_time=iso(t),stop=t,last_tick=tick,draws=groups[-1]["draws"]+1)
        last_time=stamp
        last_tick=tick
    return groups


def common_period(host,peer,groups,start,end,first,last):
    """Independent support for a bounded run. Never repairs whole-log identity."""
    def containing(ranges):
        return [r for r in ranges if r["epoch"]>0 and r["start"]<=align(start,r["start"]) and
                align(end,r["stop"])<=r["stop"]]
    hs,gs=map(containing,groups)
    if len(hs)!=1 or len(gs)!=1 or hs[0]["epoch"]!=gs[0]["epoch"]:return None
    ep=hs[0]["epoch"]
    if any(sum(s["epoch"]==ep for s in spans)!=1 for spans in groups):return None
    # Verify every owner draw in the attempt, plus an actual paired peer span.
    if hs[0]["first_frame"]>first or hs[0]["last_frame"]<last or last<first:return None
    if any(f not in host.draw or f in host.repeat or host.draw[f][1]!=ep for f in range(first,last+1)):return None
    if any(gs[0]["first_frame"]<=f<=gs[0]["last_frame"] for f in peer.repeat):return None
    return ep


def audit(host,peer,obs,actions,controller):
    valid,invalid=observations(obs)
    acts=[]
    rejected=0
    for row in actions:
        try:acts.append((int(row["host_frame"]),int(row["host_act"]),int(row["guest_act"])))
        except (KeyError,TypeError,ValueError):rejected+=1
    hpgood=bool(valid and valid[0][2]==valid[0][3] and valid[0][2]>0)
    maxes={r["max"] for r in host.states if r["max"] is not None}
    measured=len(maxes)==1 and 0<next(iter(maxes))<=99999
    maximum=next(iter(maxes)) if measured else valid[0][2] if hpgood and not maxes else None
    runs={rows[0]["f"]:rows for rows in host.runs}
    actor={(r["en"],r["id"])for r in host.states}|{(r[0]["actor"],r[0]["id"])for r in host.runs}
    quest=all(z.quests==[(10106,2,0)] for z in (host,peer))
    single_actor=bool(len(actor)==1 and
                      all(r["hp"]>=0 and (maximum is None or r["hp"]<=maximum)for r in host.states))
    stable=bool(len(host.epochs)==1 and host.epochs==peer.epochs and 0 not in host.epochs and single_actor)
    spans=epoch_spans(host),epoch_spans(peer)
    stages=[dict(t=t,f=f,hp=hp)for f,(t,ep,n,hp,p) in host.draw.items()]
    basis=host.states or stages
    def threshold(pct):
        return short([x for x in basis if maximum and 0<x["hp"]*100<=pct*maximum])
    transitions=[]
    for r in host.states:
        if not transitions or (r["ground_record_bit13"],r["override"])!=(transitions[-1]["ground_record_bit13"],transitions[-1]["override"]):
            transitions.append(r)
    attackable,account=receipts(host,peer)
    orders,overlaps=windows(controller,host,peer)
    opening=next((x for x in basis if x["hp"]>0),None)
    low=next((x for x in basis if maximum and 0<x["hp"]*5<=maximum),None)
    first_zero=min((x for x in [*host.states,*stages] if x["hp"]==0),key=lambda x:x["t"],default=None)
    af=opening["t"] if opening else 0
    bf=first_zero["t"]+1 if first_zero else 10**18
    live_actor=next(iter(actor))[0] if len(actor)==1 else None
    if maximum and valid:
        account["loss_through_last_observation"]=maximum-valid[-1][2]
        account["observation_loss_minus_owner_sum"]=maximum-valid[-1][2]-account["owner_health_loss_sum"]
    accepted=attack(attackable,overlaps,af,bf,live_actor)
    context=dict(paired_quest_10106=quest,one_identity_same_epoch=stable,paired_opening_hp=hpgood,
                 one_actor=single_actor,transport_spans=dict(owner=spans[0],guest=spans[1]),
                 observation_records=len(valid),invalid_observations=invalid,action_records=len(acts),
                 invalid_actions=rejected,owner_malformed=dict(host.bad),guest_malformed=dict(peer.bad),
                 duplicate_owner_draws=len(host.repeat),duplicate_guest_draws=len(peer.repeat))
    attempts=[]
    counts=Counter()
    request_frames=Counter(a["f"]for a in host.ai)
    begin_frames=Counter(r[0]["f"]for r in host.runs)
    for a in host.ai:
        kind=a["request"]
        f=a["f"]
        counts[str(kind)]+=1
        if kind!=100:continue
        exact=[r for r in host.states if r["f"]==f and r["hp"]==a["hp"] and 0<=a["t"]-r["t"]<=100]
        state=exact[-1] if exact and len({(r["override"],r["en"],r["id"],r["max"])for r in exact})==1 else None
        native=a["flags"]&0xffffff==0x16ff05
        docs=host.select.get(f,[])
        selected=bool(native and request_frames[f]==1 and begin_frames[f]<=1 and docs==[("2/100",a["flags"],a["source"],a["chosen"],0)])
        rows=runs.get(f)
        first=rows[0] if rows else None
        linked=bool(selected and first and (first["src"],first["dst"],first["hp"],first["act"])==
                    (a["source"],a["chosen"],a["hp"],"0002") and first["src"]!=first["dst"])
        matching=bool(state and first and (state["en"],state["id"])==(first["actor"],first["id"]))
        late=bool(maximum and 0<a["hp"]*5<=maximum)
        no_observed_override=bool(state and not state["override"])
        ground_bits={r["ground_record_bit13"]for r in exact}
        run=traversal(rows,host,peer,acts,valid) if linked else None
        t=a["t"]
        actor_id=first["actor"] if first else live_actor
        attack_pre=attack(attackable,overlaps,max(t-5000,af),t,actor_id)
        attack_low=attack(attackable,overlaps,low["t"],t,actor_id) if low and low["t"]<=t else None
        attack_run=attack(attackable,overlaps,t,rows[-1]["t"]+1,actor_id) if linked else None
        near=[o for o in valid if abs(o[0]-f)<=15]
        near_alive=any(min(o[2:6])>0 for o in near)
        appropriate=bool(quest and single_actor and measured and native and matching and late and no_observed_override and linked and near_alive
                       and (not first_zero or t<first_zero["t"])
                       and not host.bad and not peer.bad and state["max"]==maximum)
        qualified=bool(stable and appropriate)
        successful_run=bool(appropriate and run["owner_arrival_verified"] and run["guest_native_run"] and
                       run["guest_over_160"]==0 and run["guest_publication_errors_over_160"]==0 and
                       run["sampled_both_running"]>=2 and run["sampled_observations"]>=2)
        traversed=bool(qualified and successful_run)
        ep=common_period(host,peer,spans,t,rows[-1]["t"],f,rows[-1]["f"]) if linked else None
        bounded=None
        if ep:
            local=[event for event in attackable if event["epoch"]==ep]
            public=common_period(host,peer,spans,t-5000,rows[-1]["t"],f,rows[-1]["f"])
            bounded=dict(epoch=ep,verified_arrival_in_one_epoch=successful_run,
                         attacks_during_run=attack(local,overlaps,t,rows[-1]["t"]+1,actor_id),
                         attacks_preceding_5s=attack(local,overlaps,t-5000,t,actor_id) if public==ep else None)
        attempts.append(dict(frame=f,time=iso(t),hp=a["hp"],pct=round(100*a["hp"]/maximum,3) if maximum else None,
            source=a["source"],native_goal=a["logical"],chosen=a["chosen"],correct_flag=native,selected_run=selected,
            bounded_epoch=bounded,
            matched_start=linked,within_20pct=late,ground_record_bit13=next(iter(ground_bits)) if len(ground_bits)==1 else None,
            override_at_request=None if not state else bool(state["override"]),state_action=state["act"] if state else None,
            both_live_near_request=near_alive,observed_turn_2_60=any(f-120<=fr<=f and oa==0x3c02 for fr,oa,ga in acts),
            from_first_20pct_frames=f-low["f"] if low else None,
            qualified_low_hp_departure=qualified,paired_arrival_at_low_hp=traversed,
            attacks_preceding_5s=attack_pre,attacks_during_run=attack_run,
            attacks_first_20pct_to_request=attack_low,run=run))
    result=dict(context=context,maximum=maximum,maximum_source="native +0x374" if measured else
             "paired opening estimate" if maximum else "unknown",hp_source="trek-state" if host.states else "glide",
             first_observed_hp_bands={str(p):threshold(p) for p in (25,20,10)},
             ground_record_bit13_set_samples=sum(s["ground_record_bit13"] for s in host.states),
             state_changes=[moment(s) for s in transitions],first_zero=short([first_zero]) if first_zero else None,
             state_samples=len(host.states),peak_state_gap_frames=max((b["f"]-a["f"]for a,b in zip(host.states,host.states[1:])),default=None),
             first_both_observed_zero=next((dict(owner_frame=o[0],guest_frame=o[1])for o in valid if o[2]==o[3]==0),None),
             final_observed_hp=[*valid[-1][2:4]] if valid else None,ai_request_counts=dict(counts),migrations=attempts,
             controls=orders,receipts=account,all_combat=accepted,
             combat_after_20pct=attack(attackable,overlaps,low["t"],bf,live_actor) if low else None,
             request_100_counts=dict(total=len(attempts),
                within_20pct=sum(r["within_20pct"] for r in attempts),
                same_region=sum(r["source"]==r["chosen"] for r in attempts),
                matched_starts=sum(r["matched_start"] for r in attempts),
                within_20pct_matched_starts=sum(r["within_20pct"] and r["matched_start"] for r in attempts)),
             bounded_single_epoch_arrivals=sum(bool(r["bounded_epoch"] and r["bounded_epoch"]["verified_arrival_in_one_epoch"]) for r in attempts),
             qualified_departures=sum(r["qualified_low_hp_departure"]for r in attempts),
             paired_arrivals=sum(r["paired_arrival_at_low_hp"]for r in attempts),
             paired_arrivals_with_both_hits_prior_5s=sum(r["paired_arrival_at_low_hp"] and r["attacks_preceding_5s"]["both_accepted"] for r in attempts),
             paired_arrivals_with_both_hits_after_20pct_before_request=sum(bool(r["paired_arrival_at_low_hp"] and r["attacks_first_20pct_to_request"] and r["attacks_first_20pct_to_request"]["both_accepted"]) for r in attempts),
             paired_arrivals_with_both_hits_during_run=sum(r["paired_arrival_at_low_hp"] and r["attacks_during_run"]["both_accepted"] for r in attempts),
             limits=["20% is a trial threshold. The legacy weak field is an opaque bit in the ground record and never determines health or migration.",
                     "Request 100 is migration. Request 61 is patrol. Chosen destinations may differ from native goals.",
                     "Top-level paired_arrivals requires a single whole-hunt epoch. bounded_single_epoch_arrivals checks a local window separately and must not be added to it.",
                     "Control windows use per-seat scheduled X/A vs A with intervening draws. They do not prove damage.",
                     "Paired melee and accepted remote report are owner labels corroborated by both receipts. A report alone does not identify a projectile.",
                     "Hit timing uses the owner label, not impact chronology. Per-run windows include boundary milliseconds.",
                     "An override of zero at request cannot rule out an earlier consumed override. No assertion of causation or clear."])
    return result

def verify(owner,guest,actions,observations_path,controls=()):
    def parse(path):
        with Path(path).open(encoding="utf-8",errors="replace")as f:
            return Log().parse(f)
    controllers=(row for path in controls for row in read_csv(path))
    return audit(parse(owner),parse(guest),read_csv(observations_path),read_csv(actions),controllers)


def analyze(folder,prefix=None,controls=None):
    root=Path(folder)
    if (root/"Gunnar.txt").is_file():
        module=root
        owner=root/"Gunnar.txt"
        guest=root/"Lyra.txt"
    else:
        prefix=prefix or root.name.removesuffix("-pair")
        module=root/(prefix+"0")
        owner=module/"log.txt"
        guest=root/(prefix+"1")/"log.txt"
    if controls is None:
        controls=sorted({x for sub in [module,root/"Gunnar"]for x in sub.glob("*.csv")
                         if re.fullmatch(r"(?:First|Return)\d+\.csv",x.name)})
    result=verify(owner,guest,module/"actions.csv",module/"observations.csv",controls)
    result["controls"]["csv_sessions"]=len(controls)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--prefix")
    parser.add_argument("--controls",type=Path,nargs="+")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report=analyze(args.folder,args.prefix,args.controls)
    data=json.dumps(report,indent=2,allow_nan=False)+"\n"
    if args.output:args.output.write_text(data,encoding="utf-8")
    else:print(data,end="")
