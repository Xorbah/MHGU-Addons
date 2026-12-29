"""Synthetic positive cases and altered-record checks. No dependency on an installation."""
from copy import deepcopy
import unittest
import json
import hashlib
from alder_damage import audit, delta, Incomplete, analyze


def pair():
    role = "[00:00:00.000] [replica] {} ready"
    quest = "[00:00:00.001] [hpscale] quest 10106, 2 hunter(s): monster 0"
    draw = ("[00:00:01.000] [glide] 100 11.000000 7 12 10.99 123 0 0 "
            "100.00 50.00 150.00 0 0 0 100 50 150")
    next_draw = draw.replace("01.000", "02.352").replace("100 11.000000 7 12 10.99", "101 12.352000 7 13 12.34")
    close = "[00:00:10.401] [exit] code 0 (closed normally)"
    return [
        [role.format("publisher"),quest,draw,
         "[00:00:01.022] [field-hit] sent 1 amount 2",
         "[00:00:02.345] [damage] melee 2 target 0c178100 world 103 56 148 screen .5 .6 camera 0c100060 tone 0",
         next_draw,close],
        [role.format("follower"),quest,draw,
         "[00:00:01.041] [field-anchor] 1 center 200.0 60.0 160.0 offset 3.0 6.0 -2.0",
         "[00:00:01.041] [damage] confirmed 2 target 0c2400b0 world 203 66 158 screen .5 .2 camera 0c100060 tone 1",
         "[00:00:01.041] [field-hit] received 1 amount 2",close]]


def ordinary():
    owner,guest=pair()
    owner[4]=owner[4].replace("02.345","01.022")
    owner[5]=owner[5].replace("02.352","01.032").replace("12.352000","11.032000").replace(" 12.34 ", " 11.03 ")
    return [owner,guest]


class NumberEvidence(unittest.TestCase):
    def reject(self, rows):
        with self.assertRaises(Incomplete):
            audit(*rows)

    def test_ordinary(self):
        self.assertEqual(audit(*ordinary())["exceptions"], [])

    def test_queued_after_lifetime_does_not_credit_twice(self):
        r=audit(*pair())
        self.assertEqual((r["events"], r["total"]), (1,2))
        e=r["exceptions"][0]
        self.assertEqual(e["reason"],"owner_log_delay")
        self.assertTrue(e["owner_trace_after_lifetime"])
        self.assertEqual(e["queue_log_delta_ms"],1323)

    def test_small_owner_delay(self):
        p=ordinary()
        p[0][4]=p[0][4].replace("01.022","01.039")
        p[0][5]=p[0][5].replace("01.032","01.049").replace("11.032000","11.049000")
        e=audit(*p)["exceptions"][0]
        self.assertFalse(e["owner_trace_after_lifetime"])
        self.assertEqual(e["queue_log_delta_ms"],17)

    def test_inversion_only_one_ms(self):
        p=ordinary()
        p[1]=[x.replace("01.041","01.021") for x in p[1]]
        self.assertEqual(audit(*p)["exceptions"][0]["reason"],"one_ms_log_inversion")
        p[1]=[x.replace("01.021","01.020") for x in p[1]]
        self.reject(p)

    def test_not_crossing_midnight_wrongly(self):
        self.assertEqual(delta("[00:00:00.009]","[23:59:59.991]"),18)
        self.assertEqual(delta("[23:59:59.999]","[00:00:00.000]"),-1)

    def test_reject_disputed_chains(self):
        for seat,i,old,new in [
            (0,0,"publisher","follower"),(0,1,"10106","10108"),(0,5,"7 13","8 13"),
            (0,5,"101 12.352","103 12.352"),(0,5,"7 13","7 15"),
            (0,5,"12.352000","11.352000"),(0,5,"02.352","02.340"),
            (0,4,"103 56","105 56"),(0,4,"melee","projectile"),(0,4,"tone 0","tone 1"),
            (0,4,"0c178100","00000000"),(0,4,"melee 2","melee 3"),
            (0,3,"sent 1","sent 2"),(0,3,"01.022","01.190"),
            (1,2,"7 12","8 12"),(1,3,"anchor] 1","anchor] 2"),
            (1,3,"200.0","201.0"),(1,3,"offset 3.0","offset 3.8"),
            (1,4,"203","205"),(1,4,"tone 1","tone 0"),(1,4,"confirmed","unassigned"),
            (1,5,"received 1","received 4"),(1,5,"amount 2","amount 3"),
            (1,5,"01.041","01.061"),(1,6,"code 0","code 1")]:
            with self.subTest(seat=seat,line=i,change=old):
                p=pair()
                self.assertIn(old,p[seat][i])
                p[seat][i]=p[seat][i].replace(old,new)
                self.reject(p)

    def test_reject_forged_offset_and_matching_guest_world(self):
        p=pair()
        p[1][3]=p[1][3].replace("3.0 6.0","5.0 6.0")
        p[1][4]=p[1][4].replace("203 66","205 66")
        self.reject(p)

    def test_reject_extraneous_or_missing_evidence(self):
        for seat,where in ((0,3),(0,4),(1,3),(1,4),(1,5)):
            for duplicate in (True,False):
                with self.subTest(seat=seat,where=where,duplicate=duplicate):
                    p=pair()
                    if duplicate:
                        p[seat].insert(where,p[seat][where])
                    else:
                        del p[seat][where]
                    self.reject(p)
        for seat,idx in ((0,4),(1,4),(1,5)):
            p=pair()
            p[seat].insert(idx,"[00:00:01.041] [other] intervening")
            self.reject(p)

    def test_reject_missing_owner_frame(self):
        p=pair()
        del p[0][5]
        self.reject(p)

    def test_reject_late_or_reversed_delivery(self):
        for clock in ("01.773","01.021"):
            p=pair()
            p[1]=[x.replace("01.041",clock) for x in p[1]]
            self.reject(p)

    def test_loss_must_remain_unassigned(self):
        p=ordinary()
        p[0]=[x.replace("field-hit","field-loss").replace("melee","unassigned").replace("tone 0","tone 3") for x in p[0]]
        p[1]=[x.replace("field-hit","field-loss").replace("confirmed","unassigned").replace("tone 1","tone 3") for x in p[1]]
        self.assertEqual(audit(*p)["paired_queue_traces"], {"unassigned":{"events":1,"amount":2}})
        p[0][4]=p[0][4].replace("unassigned","melee")
        self.reject(p)

    def test_stable_target_required(self):
        p=ordinary()
        second=deepcopy(p)
        second[0][4]=second[0][4].replace("0c178100","0c178200")
        p[0][-1:-1]=[x.replace("sent 1","sent 2") for x in second[0][3:5]]
        p[1][-1:-1]=[x.replace("received 1","received 2").replace("anchor] 1","anchor] 2") for x in second[1][3:6]]
        self.reject(p)

    def test_provisional_does_not_certify_unfinished_hunt(self):
        p=ordinary()
        for side in p:
            side.pop()
        self.reject(p)
        self.assertEqual(audit(*p,require_closed=False)["events"],1)


    def test_final_hashes_and_receipt_totals(self):
        class Memory:
            def __init__(self, data):
                self.data=data
            def read_bytes(self):
                return self.data
            def read_text(self,encoding):
                return self.data.decode(encoding)
        data=[Memory(("\n".join(lines)+"\n").encode()) for lines in pair()]
        snapshots={seat:dict(sha256=hashlib.sha256(src.data).hexdigest(),
                             bytes_read=len(src.data),partial_final_line=False)
                   for seat,src in zip(("Gunnar.txt","Lyra.txt"),data)}
        rec=dict(snapshots=snapshots,identity=dict(matches=True),
                 damage=dict(verified_by_kind={},unverified_display_ids=[1]),
                 receipts=dict(owner_sequence_complete=True,missing=[],wrong=[],recaps=[],
                               owner_events=1,received=1,damage=2,start=2,guest_total=2,end=0))
        report=lambda x:Memory(json.dumps(x).encode())
        self.assertEqual(analyze(*data,report(rec))["status"],"closed_archive")
        for field,name,value in [("receipts","start",1),("receipts","end",1),
                                 ("receipts","received",2),("receipts","wrong",[1]),
                                 ("receipts","recaps",[1]),("identity","matches",False),
                                 ("damage","unverified_display_ids",[]),
                                 ("damage","verified_by_kind",{"melee":{"events":1,"amount":2}})]:
            tampered=deepcopy(rec)
            tampered[field][name]=value
            with self.subTest(field=field,name=name), self.assertRaises(Incomplete):
                analyze(*data,report(tampered))
        for field,value in [("bytes_read",0),("sha256","0"*64),("partial_final_line",True)]:
            tampered=deepcopy(rec)
            tampered["snapshots"]["Lyra.txt"][field]=value
            with self.subTest(field=field), self.assertRaises(Incomplete):
                analyze(*data,report(tampered))
        with self.assertRaises(Incomplete):
            analyze(*reversed(data),report(rec))

    def test_never_reuse_events(self):
        p=ordinary()
        p[0][-1:-1]=p[0][3:5]
        p[1][-1:-1]=p[1][3:6]
        self.reject(p)

    def test_negative_and_nonfinite_world_values(self):
        p=pair()
        p[1][3]=p[1][3].replace("offset 3.0","offset nan")
        self.reject(p)
        p=pair()
        p[0][3]=p[0][3].replace("amount 2","amount -2")
        self.reject(p)

if __name__=="__main__":
    unittest.main()
