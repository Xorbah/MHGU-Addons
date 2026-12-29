"""Synthetic altered-trace regressions. Run with python -B test_alder_floor.py."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import tempfile
import unittest

from alder_floor import Incomplete, analyze, audit, delta


def trace(guest=False, extra=1,initial=2):
    target=0xb000 if guest else 0x8000
    lines=[]
    def add(t,msg):
        lines.append((t,f"[00:00:00.{t:03d}] {msg}"))
    def marker(time,seq,hp):
        side="used" if guest else "sent"
        tail=f" native {max(1,hp)} 0 0 0" if guest else ""
        add(time+guest,f"[field-track] {side} {seq} hp {hp} pos 0 0 0"+tail)
    def packet(t,n,amount):
        left=f"[field-hit] sent {n} amount {amount}"
        right=f"[field-hit] received {n} amount {amount}"
        if guest:
            add(t+1,f"[field-anchor] {n} center 100.0 10.0 2.0 offset 3.0 4.0 5.0")
        else:add(t,left)
        kind="confirmed" if guest else "melee"
        add(t+guest,f"[damage] {kind} {amount} target {target:08x} world 103 14 7 screen .5 .5 camera 00000008 tone {int(guest)}")
        if guest:add(t+1,right)
    add(0,"[replica] "+("follower" if guest else "publisher")+" ready")
    add(0,"[hpscale] quest 10106, 2 hunter(s): monster 0")
    for num,(at,y) in enumerate(((10,100),(35,100),(67,100),(100,100),(133,425),
                                  (166,2400),(199,100),(232,100),(265,100)),1):
        add(at,f"[glide] {num} {5+at/1000:.6f} 992 {num} 5.0 {initial if num==1 else 1} 0 0 0 {y} 0 0 0 0 0 0 0")
    for t,value in ((11,initial),(40,1),(205,1),(295,0)):
        add(t,f"[peek] {target+0x17b0:08x}: {value:08x}")
    for seq,(at,hp) in enumerate(((8,initial),(30,1),(60,1),(150,1),(225,1),(275,0)),1):
        marker(at,seq,hp)
    packet(20,1,initial-1)
    for idx in range(extra):
        packet(78+idx*6,2+idx,1)
    packet(247,2+extra,1)
    add(105,f"[peek] {target+0x73e0:08x}: 3c026402")
    if not guest:add(126,"[hop-source] 5 action 25602 from 100.00 to 425.00 pos 0 0 hp 1")
    add(350,"[exit] code 0 (closed normally)")
    return [x for _,x in sorted(lines,key=lambda p:p[0])]


def pair(**kw):
    return [trace(False,**kw),trace(True,**kw)]


def edit(data,seat,key,old=None,new=None):
    indexes=[i for i,x in enumerate(data[seat]) if key in x]
    if len(indexes)!=1:raise AssertionError((seat,key,indexes))
    idx=indexes[0]
    if old is None:data[seat].pop(idx)
    else:
        assert old in data[seat][idx]
        data[seat][idx]=data[seat][idx].replace(old,new)


class FloorEvidence(unittest.TestCase):
    def test_detect_unknown_sequence_and_totals(self):
        for extra,initial in ((1,2),(2,3),(3,9)):
            r=audit(*pair(extra=extra,initial=initial))
            self.assertEqual(r["raw_event_count"],extra+2)
            self.assertEqual(r["raw_total"],initial+extra)
            self.assertEqual(len(r["raw_events"]),r["raw_event_count"])
            self.assertEqual(r["through_entry_amount"],initial-1)
            self.assertEqual([p["seq"] for p in r["plateau_events"]],list(range(2,extra+2)))
            self.assertEqual(r["terminal_event"]["seq"],extra+2)

    def test_reject_missing_or_duplicate_packets(self):
        for seat,needle in [(0,"sent 2 amount"),(1,"received 3 amount"),(1,"anchor] 2"),
                            (1,".079] [damage]"),(0,".078] [damage]")]:
            for duplicate in (True,False):
                with self.subTest(seat=seat,needle=needle,duplicate=duplicate):
                    p=pair()
                    if duplicate:p[seat].append(next(x for x in p[seat] if needle in x))
                    else:edit(p,seat,needle)
                    with self.assertRaises(Incomplete):audit(*p)

    def test_reject_missing_channels(self):
        for seat,key in [(0,"[glide] 4 "),(1,"[glide] 6 "),(1,"[field-track] used 3 "),
                         (0,"[field-track] sent 6 "),(0,".295] [peek]"),(1,".295] [peek]"),
                         (0,"[hop-source]"),(0,"3c026402"),(0,"[exit]")]:
            with self.subTest(seat=seat,key=key):
                p=pair()
                edit(p,seat,key)
                with self.assertRaises(Incomplete):audit(*p)

    def test_reject_conflicting_evidence(self):
        cases=[
            (0,".078] [damage]","melee","projectile"),
            (1,".079] [damage]","confirmed","projectile"),
            (1,".079] [damage]","tone 1","tone 0"),
            (1,"anchor] 2","3.0 4.0","9.0 4.0"),
            (1,"received 2 amount","amount 1","amount 3"),
            (0,".247] [damage]","00008000","00006000"),
            (0,".247] [field-hit]","00.247","00.107"),
            (1,".248] [field-hit]","00.248","00.245"),
            (1,"used 4 hp","hp 1","hp 2"),
            (1,"used 4 hp","native 1","native 2"),
            (1,"used 4 hp","pos 0","pos 2"),
            (0,"[glide] 3 ","992 3 5.0 1","992 3 5.0 3"),
            (1,"[glide] 4 ","992 4","993 4"),
            (0,"[glide] 6 ","2400","550"),
            (0,"hop-source]","425.00","175.00"),
            (1,".205] [peek]","00000001","00000002"),
            (0,".295] [peek]","00000000","00000001"),
            (1,".295] [peek]","00.295","00.650"),
            (0,".247] [field-hit]","sent 3","sent 4"),
            (0,"[exit]","code 0","code 1"),
            (1,"[hpscale]","10106","10107")]
        for case in cases:
            with self.subTest(case=case):
                p=pair()
                edit(p,*case)
                with self.assertRaises(Incomplete):audit(*p)

    def test_reject_prior_unexplained_damage(self):
        p=pair()
        for i in (0,1):
            p[i]=[x.replace("1 amount 1","1 amount 2").replace("melee 1 target","melee 2 target").replace("confirmed 1 target","confirmed 2 target")
                  if ".020]" in x or ".021]" in x else x for x in p[i]]
        with self.assertRaises(Incomplete):audit(*p)

    def test_clock_rollover(self):
        self.assertEqual(delta("[00:00:00.004]","[23:59:59.989]"),15)

    def test_reject_clear_without_plateau(self):
        with self.assertRaises(Incomplete):audit(*pair(extra=0))

    def test_report_is_not_reconciled_or_silently_changed(self):
        logs=pair()
        result=audit(*logs)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            tmp=Path(tmp)
            paths=[tmp/"owner",tmp/"guest"]
            report=tmp/"clear"
            snapshots={}
            for seat,path,lines in zip(("Gunnar.txt","Lyra.txt"),paths,logs):
                data=("\n".join(lines)+"\n").encode()
                path.write_bytes(data)
                snapshots[seat]=dict(bytes_read=len(data),sha256=hashlib.sha256(data).hexdigest(),partial_final_line=False)
            zero=dict(result["owner"]["zero_marker"]);zero.pop("hp")
            term=result["terminal_event"]
            prior=dict(status="incomplete",identity=dict(matches=True),snapshots=snapshots,
                receipts=dict(owner_sequence_complete=True,wrong=[],missing=[],recaps=[],marker_conflicts=[],
                    owner_events=3,received=3,damage=3,guest_total=3,attributable=3,neutral=0,observed_hp_loss=2,
                    start=2,end=0,marker_end=0,raw_loss_minus_damage=-1,unexplained=-1,reconciled=False,finisher=None),
                damage=dict(verified_by_kind=result["raw_by_kind"],owner_by_kind=result["raw_by_kind"],
                    unverified_display_ids=[]),
                terminal=dict(status="unreconciled",native_finish_supported=True,owner_positive_after_zero=False,
                    post_zero_owner_hits=[],post_zero_neutral=[],earlier_numbers_received_after_zero=[],
                    last_before_zero=dict(**term["sent"],seq=3,amount=1,kind="hit"),first_owner_zero=zero))
            report.write_text(json.dumps(prior))
            got=analyze(*paths,report)
            self.assertFalse(got["legacy"]["reconciled"])
            self.assertIsNone(got["legacy"]["finisher"])
            self.assertEqual(got["legacy"]["unexplained"],-1)
            for section,key,value in [("receipts","reconciled",True),("receipts","damage",2),
                     ("identity","matches",False),("terminal","last_before_zero",{}),
                     ("damage","unverified_display_ids",[1]),("terminal","owner_positive_after_zero",True)]:
                changed=deepcopy(prior)
                changed[section][key]=value
                report.write_text(json.dumps(changed))
                with self.assertRaises(Incomplete):analyze(*paths,report)
            report.write_text(json.dumps(prior))
            paths[1].write_bytes(paths[1].read_bytes()+b"\n")
            with self.assertRaises(Incomplete):analyze(*paths,report)


if __name__=="__main__":unittest.main()
