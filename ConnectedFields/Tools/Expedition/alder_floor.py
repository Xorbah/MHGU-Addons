"""Supplement a closed same-PC 10106 trace with a measured one-HP plateau.

Read-only. No installed game or project modules required. Validate independent
hashes in the original archived report, retain every packet, and never claim
the original receipt reconciliation passed or a queued value reached the screen.
"""
import argparse
from bisect import bisect_right
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re

DAY = 86400000
TIMESTAMP = re.compile(r"\[([01]\d|2[0-3]):([0-5]\d):([0-5]\d)\.(\d{3})\]")
TONE = {"melee": (0, 1), "projectile": (0, 1), "report": (1, 0), "peer": (1, 0),
        "blast": (2, 2), "explosion": (2, 2), "unassigned": (3, 3)}


class Incomplete(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Incomplete(message)


def ms(text):
    m = TIMESTAMP.fullmatch(text)
    need(m, "invalid clock")
    h, m, s, u = map(int, m.groups())
    return ((h*60 + m)*60 + s)*1000 + u


def delta(a, b):
    return (ms(a) - ms(b) + DAY // 2) % DAY - DAY // 2


def xyz(w):
    v = tuple(map(float, w))
    need(len(v) == 3 and all(math.isfinite(x) and abs(x) < 150000 for x in v), "bad XYZ")
    return v


def residual(center, offset, world):
    return round(max(abs(a + b - c) for a, b, c in zip(center, offset, world)), 6)


@dataclass(frozen=True)
class Row:
    line: int
    stamp: str
    tag: str
    words: tuple


def parse(lines, guest):
    side = "follower" if guest else "publisher"
    packets, rows, draws, anchors, identified = [], [], [], [], set()
    roles, quests, exits = [], set(), []
    for k, raw in enumerate(lines, 1):
        if "[replica]" in raw and " ready" in raw:
            roles.append(raw.split()[2])
        if "[hpscale] quest " in raw:
            quests.add(raw.split(": monster",1)[0][15:])
        if "[exit]" in raw:
            exits.append("code 0 " in raw)
        if not any(key in raw for key in ("[field-hit]", "[field-loss]", "[damage]",
                                          "[field-anchor]", "[glide]")):
            continue
        w = raw.split()
        tag = w[1]
        ms(w[0])
        item = Row(k, w[0], tag, tuple(w))
        if tag == "[glide]":
            identified.add(int(w[4]))
            draws.append(item)
            continue
        if tag == "[field-anchor]":
            need(guest and len(w) == 11 and w[3] == "center" and w[7] == "offset", "bad anchor")
            anchors.append(int(w[2]))
        elif tag == "[damage]":
            need(len(w) == 17 and w[4] == "target" and w[6] == "world" and w[10] == "screen"
                 and w[13] == "camera" and w[15] == "tone" and re.fullmatch(r"[0-9a-fA-F]{8}", w[5])
                 and int(w[5], 16) and 0 < int(w[3]) <= 99999, "bad queue trace")
        else:
            need(tag in ("[field-hit]", "[field-loss]") and len(w) == 6 and w[4] == "amount"
                 and w[2] == ("received" if guest else "sent")
                 and int(w[3]) == len(packets) + 1 and 0 < int(w[5]) <= 99999, "packet count/order")
            packets.append(len(rows))
        rows.append(item)
    need(roles == [side] and quests == {"[hpscale] quest 10106, 2 hunter(s)"} and
         exits == [True],
         "not one archived two-hunter quest and clean exit")
    need(packets and len(identified) == 1 and 0 not in identified, "missing events or mixed epochs")
    need(not guest or anchors == list(range(1, len(packets) + 1)), "anchor count/order")
    selected, targets, used = [], set(), set()
    for i in packets:
        need((i >= 2 if guest else i + 1 < len(rows)), "incomplete queue chain")
        packet = rows[i]
        display = rows[i-1 if guest else i+1]
        need(display.tag == "[damage]" and display.line not in used, "nonadjacent or reused label")
        need(int(display.words[3]) == int(packet.words[5]), "label amount mismatch")
        targets.add(display.words[5])
        used.add(display.line)
        anchor = rows[i-2] if guest else None
        if guest:
            need(anchor.tag == "[field-anchor]" and anchor.words[2] == packet.words[3],
                 "anchor ID or order")
        selected.append((packet, display, anchor))
    need(len(targets) == 1, "ambiguous large target")
    need(not any(row.tag == "[damage]" and row.words[5] in targets and row.line not in used
                 for row in rows), "unpaired target queue trace")
    return selected, draws, identified.pop()



def evidence(row):
    return dict(time=row.stamp, line=row.line)


def hp(row):
    return int(row.words[7])


def draw(row):
    return dict(**evidence(row), frame=int(row.words[2]), serial=int(row.words[5]), hp=hp(row))


def mark(row):
    return dict(**evidence(row), serial=int(row.words[3]), hp=int(row.words[5]))


def sequences(owner, guest):
    need(len(owner)==len(guest), "different event counts")
    records=[]
    for (p,d,_),(q,r,anchor) in zip(owner,guest):
        need((p.tag,p.words[3:])==(q.tag,q.words[3:]) and p.tag=="[field-hit]", "non-hit or mismatched receipt")
        kind=d.words[2]
        need(kind in TONE and kind!="unassigned" and r.words[2]=="confirmed"
             and (int(d.words[-1]),int(r.words[-1]))==TONE[kind], "kind or tone mismatch")
        need(0<=delta(d.stamp,p.stamp)<=10 and 0<=delta(q.stamp,r.stamp)<=10
             and 0<=delta(r.stamp,anchor.stamp)<=10 and 0<=delta(q.stamp,p.stamp)<=750,
             "ambiguous delivery or queue timing")
        error=residual(xyz(anchor.words[4:7]),xyz(anchor.words[8:11]),xyz(r.words[7:10]))
        need(error<=.6001, "numbered guest anchor and world position disagree")
        records.append(dict(seq=int(p.words[3]),kind=kind,amount=int(p.words[5]),
            sent=evidence(p), received=evidence(q), owner_queue_line=d.line,guest_queue_line=r.line,
            guest_anchor_line=anchor.line, delivery_ms=delta(q.stamp,p.stamp)))
    return records


def capture(lines, actor, guest):
    tracks,peeks,travel,rises=[],[],[],[]
    # 0.22.2 collection layout. Resolve each address from its own process' actor.
    health_address=f"{actor+0x17b0:08x}:"
    action_address=f"{actor+0x73e0:08x}:"
    for k,line in enumerate(lines,1):
        if not any(s in line for s in ("[field-track]", "[peek]", "[hop-source]")):
            continue
        w=line.split()
        if w[1]=="[field-track]":
            need(w[2]==("used" if guest else "sent") and w[4]=="hp" and w[6]=="pos"
                 and len(w)==(15 if guest else 10) and int(w[3])>0 and int(w[5])>=0,
                 "malformed marker")
            if guest:need(w[10]=="native","guest marker lacks native HP")
            tracks.append(Row(k,w[0],w[1],tuple(w)))
        elif w[1]=="[peek]" and w[2] in (health_address,action_address):
            need(len(w)==4 and re.fullmatch("[0-9a-fA-F]{8}",w[3]),"malformed native peek")
            value=int(w[3],16)
            item=Row(k,w[0],w[1],tuple(w))
            if w[2]==health_address:peeks.append((item,value))
            elif value&65535==0x6402:travel.append(item)
        elif w[1]=="[hop-source]" and w[3]=="action" and int(w[4])==0x6402:
            if float(w[8])-float(w[6])>290 and int(w[-1])==1:
                rises.append(Row(k,w[0],w[1],tuple(w)))
    need(tracks and peeks, "missing marker or native peek channel")
    return tracks,peeks,travel,rises


def floor_bounds(rows, getter, name):
    # Identify the floor using HP alone, independently of the receipt stream.
    one=next((i for i,r in enumerate(rows) if getter(r)==1),None)
    zero=next((i for i,r in enumerate(rows) if getter(r)==0),None)
    need(one is not None and zero is not None and 0<one<zero and getter(rows[one-1])>1,
         "missing floor transition in "+name)
    need(all(getter(r)==1 for r in rows[one:zero]) and all(getter(r)==0 for r in rows[zero:]),
         "HP rebound in "+name)
    return one,zero


def per_seat(lines, events, draws, guest):
    actor=int(events[0][1].words[5],16)
    tracks,peeks,travel,rises=capture(lines,actor,guest)
    m,z=floor_bounds(tracks,lambda v:int(v.words[5]),"markers")
    u,v=floor_bounds(peeks,lambda e:e[1],"peeks")
    left=next((i for i,x in enumerate(draws) if hp(x)==1),None)
    need(left is not None and left>0 and hp(draws[left-1])>1 and
         all(hp(d)==1 for d in draws[left:]),"missing consecutive final native one-HP draws")
    observed=draws[left:]
    before=tracks[m-1]
    first,zero=tracks[m],tracks[z]
    last=observed[-1]
    need(before.line < observed[0].line and first.line<zero.line and
         abs(delta(first.stamp,observed[0].stamp))<=150 and
         abs(delta(peeks[u][0].stamp,observed[0].stamp))<=250 and
         abs(delta(last.stamp,zero.stamp))<=150 and last.line<peeks[v][0].line,
         "marker, draw and peek clocks disagree")
    need(hp(draws[left-1])==int(before.words[5])==peeks[u-1][1],"entry HP mismatch")
    need(all(int(y.words[2])==int(x.words[2])+1 and 0<float(y.words[3])-float(x.words[3])<=.100
             and 0<=delta(y.stamp,x.stamp)<=100
             and (guest or int(y.words[5])==int(x.words[5])+1)
             for x,y in zip(draws[left-1:],observed)), "missing or stale native frame")
    band=tracks[m-1:z+1]
    need(all(int(y.words[3])==int(x.words[3])+1 and 0<=delta(y.stamp,x.stamp)<=250
             for x,y in zip(band,band[1:])), "plateau marker gap")
    need(all(0<=delta(y[0].stamp,x[0].stamp)<=250 for x,y in zip(peeks[u-1:v],peeks[u:v+1])),
         "native peek gap")
    if guest:
        need(all(int(x.words[11])==1 for x in tracks[m:z] if x.line>=observed[0].line),
             "guest native marker disagrees with plateau")
    else:
        need(all(int(t.words[3])==i for i,t in enumerate(tracks,1)), "owner marker continuity")
    # The entry event must explain the step to one HP. The final one-point
    # receipt must be followed by an independently read zero on each side.
    start=bisect_right([e[0].line for e in events],observed[0].line)
    need(0<start<len(events)-1,"no candidate plateau events between entry and terminal")
    entry=events[start-1][0]
    need(entry.line < first.line and 0<=delta(first.stamp,entry.stamp)<=250 and
         int(entry.words[5])==int(before.words[5])-1 and
         0<=delta(observed[0].stamp,entry.stamp)<=250,"ambiguous entry to one HP")
    terminal=events[-1][0]
    need(tracks[z-1].line<terminal.line<zero.line and int(terminal.words[5])==1 and
         0<=delta(zero.stamp,terminal.stamp)<=100 and
         any(item.line<terminal.line and 0<=delta(terminal.stamp,item.stamp)<=250 for item,_ in peeks[u:v]) and
         terminal.line<peeks[v][0].line and
         0<=delta(peeks[v][0].stamp,terminal.stamp)<=250,"ambiguous final receipt")
    draw_rows=[d.line for d in observed]
    track_rows=[t.line for t in tracks]
    proof=[]
    for j in range(start,len(events)):
        p,d,_=events[j]
        s=bisect_right(draw_rows,p.line)
        need(0<s<len(observed), "missing before/after native draws")
        a,b=observed[s-1:s+1]
        need(a.line<min(p.line,d.line) and max(p.line,d.line)<b.line and
             0<=delta(p.stamp,a.stamp)<=100 and 0<=delta(b.stamp,p.stamp)<=100,
             "unbracketed event")
        k=bisect_right(track_rows,p.line)
        need(m<k<=z,"unbracketed marker")
        t0,t1=tracks[k-1:k+1]
        final=j==len(events)-1
        need(int(t0.words[5])==1 and int(t1.words[5])==(0 if final else 1)
             and 0<=delta(p.stamp,t0.stamp)<=250 and 0<=delta(t1.stamp,p.stamp)<=250,
             "wrong HP or stale marker at queued event")
        need(p.tag=="[field-hit]" and int(p.words[5])==1,"not a one-point hit")
        proof.append(dict(before=draw(a),after=draw(b),markers=[mark(t0),mark(t1)]))
    summary=dict(target=f"{actor:08x}",entry_marker=mark(first),first_draw=draw(observed[0]),
        last_draw=draw(last),one_hp_draws=len(observed),one_hp_markers=z-m,one_hp_peeks=v-u,
        max_draw_gap_ms=round(max(float(y.words[3])-float(x.words[3]) for x,y in zip(observed,observed[1:]))*1000,3),
        last_one_marker=mark(tracks[z-1]),zero_marker=mark(zero),first_zero_peek=evidence(peeks[v][0]),
        last_one_peek=evidence(peeks[v-1][0]),first_marker_hp=int(tracks[0].words[5]))
    return dict(start=start,proof=proof,band=band,summary=summary,rises=rises,travel=travel,
                observed=observed,zero=zero,first=first)


def audit(owner,guest):
    p,draws,epoch=parse(owner,False)
    q,remote,other_epoch=parse(guest,True)
    need(epoch==other_epoch,"different owner epochs")
    raw=sequences(p,q)
    a=per_seat(owner,p,draws,False)
    b=per_seat(guest,q,remote,True)
    start=a["start"]
    need(start==b["start"] and len(a["band"])==len(b["band"]),"different floor boundaries")
    need(all(x.words[3:10]==y.words[3:10] and 0<=delta(y.stamp,x.stamp)<=250
             for x,y in zip(a["band"],b["band"])), "paired HP marker mismatch")
    initial=a["summary"]["first_marker_hp"]
    need(initial==b["summary"]["first_marker_hp"]==hp(draws[0])==hp(remote[0]) and initial>1,
         "starting HP disagreement")
    total=sum(e["amount"] for e in raw)
    through_entry=sum(e["amount"] for e in raw[:start])
    excess=sum(e["amount"] for e in raw[start:-1])
    need(through_entry==initial-1 and excess==total-initial and excess>0,
         "other unexplained discrepancy before or within the plateau")
    need(all(e["kind"]=="melee" and e["amount"]==1 for e in raw[start:]),"unsupported terminal attack")
    proof=[dict(**e,owner=a["proof"][j],guest=b["proof"][j]) for j,e in enumerate(raw[start:])]
    # A repeated read during travel is not takeoff. Require the physical
    # vertical rise and the next consecutive owner sample as well.
    rises=[r for r in a["rises"] if a["first"].line<r.line<a["zero"].line]
    need(rises,"no takeoff marker at one HP")
    rise=rises[0]
    own={int(d.words[5]):d for d in a["observed"]}
    n=int(rise.words[2])
    need(n-1 in own and n in own and n+1 in own and
         abs(float(own[n-1].words[11])-float(rise.words[6]))<=.02 and
         abs(float(own[n].words[11])-float(rise.words[8]))<=.02 and
         float(own[n+1].words[11])>float(own[n].words[11]) and
         proof[-2]["sent"]["line"]<rise.line<proof[-1]["sent"]["line"] and
         proof[-2]["owner"]["after"]["line"]<rise.line and
         0<delta(rise.stamp,proof[-2]["received"]["time"]) and
         delta(proof[-1]["sent"]["time"],rise.stamp)>0,
         "takeoff does not separate queued plateau hits from terminal hit")
    travel=next((x for x in a["travel"] if a["first"].line<x.line<rise.line),None)
    need(travel is not None,"missing native travel action")
    high=next((d for d in a["observed"] if rise.line<d.line<proof[-1]["sent"]["line"]
               and float(d.words[11])>1800),None)
    need(high and any(high.line<d.line<proof[-1]["sent"]["line"] and float(d.words[11])<1250
                      for d in a["observed"]), "missing ascent or descent before terminal event")
    totals={}
    for e in raw:
        t=totals.setdefault(e["kind"],dict(events=0,amount=0))
        t["events"]+=1
        t["amount"]+=e["amount"]
    return dict(status="supplemental_one_hp_plateau",epoch=epoch,raw_event_count=len(raw),
        raw_total=total, native_start=initial,native_end=0,observed_loss=initial,
        raw_minus_observed=total-initial,raw_by_kind=totals,entry_event=raw[start-1],
        through_entry_amount=through_entry,plateau_events=proof[:-1],plateau_raw_amount=excess,
        terminal_event=proof[-1],owner=a["summary"],guest=b["summary"],
        travel_action=dict(**evidence(travel),value=0x6402),
        rise=dict(**evidence(rise),serial=n,action=0x6402,y_before=float(rise.words[6]),y_after=float(rise.words[8])),
        raw_events=raw,limit="Sampled native readings and matching queue traces support a one-HP plateau. "
            "No raw event was dropped or reassigned. Queued amounts are not measured HP loss. "
            "The last paired receipt immediately precedes zero. The logs do not prove the engine's "
            "reason for the floor, continuous unsampled HP, on-screen pixels or unique causation.")


def validate_report(result, report):
    r=report["receipts"]
    end=report["terminal"]
    d=report["damage"]
    last=result["terminal_event"]
    need(report["identity"]["matches"] is True and r["owner_sequence_complete"] is True and
         not r["wrong"] and not r["missing"] and not r["recaps"] and not r["marker_conflicts"],
         "archived identity or receipt stream incomplete")
    need(result["raw_event_count"]==r["owner_events"]==r["received"] and
         result["raw_total"]==r["damage"]==r["guest_total"]==r["attributable"] and
         r["neutral"]==0 and result["observed_loss"]==r["observed_hp_loss"]==r["start"] and
         r["end"]==r["marker_end"]==0 and r["raw_loss_minus_damage"]==-result["raw_minus_observed"] and
         r["unexplained"]==-result["raw_minus_observed"] and r["reconciled"] is False and r["finisher"] is None,
         "different receipt ledger or original reconciliation")
    need(result["raw_by_kind"]==d["verified_by_kind"]==d["owner_by_kind"] and
         not d["unverified_display_ids"],"original category totals differ")
    need(end["native_finish_supported"] and not end["owner_positive_after_zero"] and
         not end["post_zero_owner_hits"] and not end["post_zero_neutral"] and
         not end["earlier_numbers_received_after_zero"] and
         end["last_before_zero"]==dict(**last["sent"],kind="hit",amount=last["amount"],seq=last["seq"]) and
         end["first_owner_zero"]=={k:v for k,v in result["owner"]["zero_marker"].items() if k!="hp"},
         "final receipt, marker or terminal sequence differs")
    result["legacy"]=dict(status=report["status"],terminal_status=end["status"],
        reconciled=r["reconciled"],unexplained=r["unexplained"],finisher=r["finisher"])


def analyze(owner,guest,clear):
    data=Path(clear).read_bytes()
    ref=json.loads(data.decode("utf-8-sig"))
    lines=[]
    pins={}
    for label,path in (("Gunnar.txt",owner),("Lyra.txt",guest)):
        raw=Path(path).read_bytes()
        snapshot=ref["snapshots"][label]
        pin=hashlib.sha256(raw).hexdigest()
        need(raw.endswith(b"\n") and len(raw)==snapshot["bytes_read"] and
             snapshot["partial_final_line"] is False and pin==snapshot["sha256"],
             "wrong, modified or truncated original log")
        pins[label]=pin
        lines.append(raw.decode("utf-8-sig",errors="replace").splitlines())
    result=audit(*lines)
    validate_report(result,ref)
    result.update(log_sha256=pins, original_report_sha256=hashlib.sha256(data).hexdigest())
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("owner","guest","clear"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--full",action="store_true",help="include all queued events in the JSON")
    args=parser.parse_args()
    try:
        result=analyze(args.owner,args.guest,args.clear)
    except (OSError,ValueError,KeyError,TypeError,IndexError) as error:
        parser.exit(1,"Insufficient or conflicting evidence: "+str(error)+"\n")
    if not args.full:
        result.pop("raw_events")
    print(json.dumps(result,indent=None if args.full else 2,allow_nan=False))
