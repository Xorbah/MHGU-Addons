"""Synthetic controls. No trial folders, game assets or native execution."""
import io
import json
import unittest
import verify_critical as v


def fixture(*,surface_bit=1,override=0,maximum=1000,hp=180):
    h,g=v.Log(),v.Log()
    obs,actions=[],[]
    for log in (h,g):
        log.parse(io.StringIO("[00:00:00.001] [hpscale] quest 10106, 2 hunter(s): monster 0, HP x1\n"))
    def state(f,amount,bit):
        h.record("trek-state",f"f {f} en 0c1202e0 id 0 hp {amount} weak {bit} override {override} act 3c02 max {maximum}",f*33)
    state(70,maximum,0)
    state(75,190,0)
    state(85,hp,surface_bit)
    state(100,hp,surface_bit)
    h.record("trek-ai",f"f 100 request 100 flags 0016ff05 from 2 logical 1 chosen 1 hp {hp} p 15000 0 0 target 0 0 0",3300)
    h.record("trek",f"request f 100 2/100 flags 0016ff05 from 2 to 1 p 15000 0 0 target 0 0 0 selected 0",3300)
    for i in range(70,261):
        x=max(0,min(16000,(260-i)*100))
        amount=maximum if i<75 else 190 if i<85 else hp
        for log,j in ((h,i),(g,i+400)):
            log.record("glide",f"{j} 1.50 525 {i+6} 1.49 {amount} 0 0 {x} 0 0 0 0 0 {x} 0 0",i*33)
        if not i%5:
            r={}
            for seat,k,flag in (("host",i,1),("guest",i+400,0)):
                r.update({seat+"_"+name:str(value)for name,value in dict(frame=k,hp=100,
                    runs=flag,room=1,monsterRoom=1,monsterHP=amount,mx=x,my=0,mz=0).items()})
            obs.append(r)
            actions.append(dict(host_frame=i,host_act=2 if i>=100 else 0x3c02,guest_act=2))
        if i<100:continue
        event="begin native-run" if i==100 else "step arrived" if i==260 else "step road"
        fields=(f"f {i} en 0c1202e0 id 0 serial 12 act 0002 from 2 to 1 p {x} 0 0 "
                f"road 1 s {47724.7-x} left {x} hp {hp}")
        h.record("trek",event+" "+fields,i*33)
        g.record("trek-peer",f"f {i+400} tick {i+6} act 0002 serial 12 yaw 0 owner 0 left {x}",i*33)
        if i==260:h.record("trek","end native-action "+fields,i*33)
    h.record("control","X 5 at frame 89",2900)
    g.record("control","A 4 at frame 491",2925)
    orders=[dict(boss=hp,host_frame=89,guest_frame=489,host_hp=100,guest_hp=100,host="X 5",guest="STICK_UP 4|A 4 2")]
    for seq,kind,t in [(1,"melee",3050),(2,"report",3110),(3,"unassigned",3150)]:
        tag="field-loss"if kind=="unassigned"else "field-hit"
        guest=kind if kind=="unassigned"else "confirmed"
        for log,k,role,verb,addr,at in ((h,kind,"owner","sent","0c1202e0",t),(g,guest,"guest","received","0c1402f0",t+15)):
            log.record(tag,f"{verb} {seq} amount 3",at)
            log.record("damage",f"{k} 3 target {addr} tone 0",at)
            log.record("alder-label",f"queued role {role} epoch 525 seq {seq} target {addr} kind {k} amount 3 tone 0",at)
    return h,g,obs,actions,orders


class Critical(unittest.TestCase):
    def test_distinct_onsets_pressure_vs_run(self):
        d=v.audit(*fixture())
        json.dumps(d,allow_nan=False)
        self.assertEqual(d["first_observed_hp_bands"]["20"]["frame"],75)
        self.assertEqual(d["ground_record_bit13_set_samples"],2)
        a=d["migrations"][0]
        self.assertEqual(a["ground_record_bit13"],1)
        self.assertEqual(a["from_first_20pct_frames"],25)
        self.assertTrue(a["paired_arrival_at_low_hp"])
        self.assertEqual(a["attacks_preceding_5s"]["closest"]["delta_ms"],60)
        self.assertEqual(d["paired_arrivals_with_both_hits_prior_5s"],1)
        self.assertEqual(d["paired_arrivals_with_both_hits_after_20pct_before_request"],1)
        self.assertEqual(d["paired_arrivals_with_both_hits_during_run"],0)
        self.assertEqual(d["controls"]["positive_overlap_pairs"],1)
        self.assertEqual(d["receipts"]["paired_by_kind"]["unassigned"],1)

    def test_older_telemetry_unverified_maximum(self):
        x=fixture()
        x[0].states=[]
        d=v.audit(*x)
        self.assertTrue(d["migrations"][0]["within_20pct"])
        self.assertIsNone(d["migrations"][0]["ground_record_bit13"])
        self.assertEqual(d["qualified_departures"],0)

    def test_wrong_state_and_context(self):
        for args in (dict(override=1),dict(hp=201)):
            with self.subTest(args=args):
                self.assertEqual(v.audit(*fixture(**args))["qualified_departures"],0)
        for field,value in [("max",999),("hp",185),("en","another"),("f",99)]:
            x=fixture()
            x[0].states[-1][field]=value
            self.assertEqual(v.audit(*x)["qualified_departures"],0)
        x=fixture()
        x[1].quests=[]
        self.assertEqual(v.audit(*x)["qualified_departures"],0)

    def test_patrol_unsupported_and_interrupt(self):
        x=fixture()
        x[0].ai[0]["request"]=61
        self.assertEqual(v.audit(*x)["migrations"],[])
        x=fixture()
        x[0].ai[0]["flags"]=0x13ff05
        self.assertEqual(v.audit(*x)["qualified_departures"],0)
        x=fixture()
        x[0].runs[0][-1]["event"]="cancel"
        result=v.audit(*x)
        self.assertEqual(result["qualified_departures"],1)
        self.assertEqual(result["paired_arrivals"],0)

    def test_nonconvergence_is_not_clearance(self):
        for key in ("owner","guest","jump","exchange","constant_offset"):
            x=fixture()
            if key=="owner":del x[0].runs[0][23]
            if key=="guest":del x[1].hints[57]
            if key=="jump":
                t,e,n,h,p=x[1].draw[577]
                x[1].draw[577]=(t,e,n,h,(-1000,9000,0))
            if key=="exchange":x[1].epochs.add(9)
            if key=="constant_offset":
                for f,(t,e,n,h,p) in x[1].draw.items():
                    x[1].draw[f]=(t,e,n,h,(p[0]+500.,p[1],p[2]))
            self.assertEqual(v.audit(*x)["paired_arrivals"],0)

    def test_request_outside_exact_same_frame_evidence(self):
        x=fixture()
        x[0].states[-1]["t"]-=1300
        self.assertEqual(v.audit(*x)["qualified_departures"],0)

    def test_observation_hold_is_not_dual_attack(self):
        x=fixture()
        for log in x[:2]:
            for rows in log.labels.values():
                rows[0]["t"]-=700
            for k,rows in log.wire.items():
                a,b,c,d=rows[0]
                rows[0]=(a,b,c-700,d)
        d=v.audit(*x)
        self.assertEqual(d["paired_arrivals"],1)
        self.assertEqual(d["paired_arrivals_with_both_hits_prior_5s"],1)
        self.assertEqual(d["paired_arrivals_with_both_hits_after_20pct_before_request"],0)

    def test_no_credit_from_controls_or_neutral_receipts(self):
        for mode in ("duplicate","wrong_amount","missing","wrong_kind","wrong_target"):
            x=fixture()
            if mode=="duplicate":x[1].wire[2]*=2
            if mode=="wrong_amount":x[1].labels[2][0]["amount"]=9
            if mode=="wrong_kind":x[1].labels[2][0]["kind"]="report"
            if mode=="missing":del x[1].wire[2]
            if mode=="wrong_target":x[0].labels[2][0]["target"]="0c999900"
            d=v.audit(*x)
            self.assertEqual(d["controls"]["positive_overlap_pairs"],1)
            self.assertEqual(d["paired_arrivals_with_both_hits_prior_5s"],0)
        x=fixture()
        x[4][0]["guest"]="X 5|B 4"
        d=v.audit(*x)
        self.assertEqual(d["controls"]["guest_requested"],0)
        self.assertTrue(d["all_combat"]["both_accepted"])

    def test_midnight_and_ambiguous_acks(self):
        log=v.Log().parse(["[23:59:59.801] [control] A 5 at frame 505",
                           "[00:00:00.011] [control] A 5 at frame 513"])
        self.assertEqual(log.acks["A",5][1][1]-log.acks["A",5][0][1],210)
        x=fixture()
        x[0].record("control","X 5 at frame 90",2920)
        self.assertEqual(v.audit(*x)["controls"]["positive_overlap_pairs"],0)

    def test_ground_record_bit_never_changes_qualification(self):
        for bit in (0,1):
            arrived=v.audit(*fixture(surface_bit=bit))
            self.assertEqual(arrived["paired_arrivals"],1)
            self.assertEqual(arrived["migrations"][0]["ground_record_bit13"],bit)
            self.assertEqual(v.audit(*fixture(surface_bit=bit,hp=250))["qualified_departures"],0)
        x=fixture()
        x[0].states.append(dict(x[0].states[-1],ground_record_bit13=0))
        r=v.audit(*x)
        self.assertIsNone(r["migrations"][0]["ground_record_bit13"])
        self.assertEqual(r["qualified_departures"],1)

    def test_repeated_probe_and_duplicate_requests_never_count(self):
        x=fixture()
        x[0].ai.append(x[0].ai[0].copy())
        self.assertEqual(v.audit(*x)["paired_arrivals"],0)
        x=fixture()
        x[0].select[100]=[("2/100",0x16ff05,2,2,20)]
        x[0].ai[0]["chosen"]=2
        result=v.audit(*x)
        self.assertEqual(result["request_100_counts"]["same_region"],1)
        self.assertEqual(result["request_100_counts"]["matched_starts"],0)
        self.assertEqual(result["bounded_single_epoch_arrivals"],0)

    def test_no_data(self):
        d=v.audit(v.Log(),v.Log(),[],[],[])
        self.assertEqual(d["qualified_departures"],0)
        self.assertFalse(d["all_combat"]["both_accepted"])

    def test_reused_sequences_require_epoch_and_unique_wire(self):
        h,g,*_=fixture()
        for log in (h,g):
            log.epochs.add(700)
            old=log.labels[1][0]
            log.labels[1].append(dict(old,epoch=700,t=old["t"]+5000))
            verb,n,t,tag=log.wire[1][0]
            log.wire[1].append((verb,n,t+5000,tag))
        accepted,r=v.receipts(h,g)
        self.assertEqual((r["sequences"],r["paired"]),(4,4))
        self.assertEqual({x["epoch"]for x in accepted if x["seq"]==1},{525,700})
        g.wire[1].pop()
        _,r=v.receipts(h,g)
        self.assertEqual((r["sequences"],r["paired"]),(4,3))
        self.assertEqual(r["by_epoch"][1]["excluded"][0]["seq"],1)
        self.assertEqual(r["by_epoch"][0]["paired"],3)

    def test_ambiguous_cross_epoch_wire_excluded(self):
        h,g,*_=fixture()
        for log in (h,g):
            log.epochs.add(700)
            old=log.labels[1][0]
            log.labels[1].append(dict(old,epoch=700,t=old["t"]+15))
        accepted,r=v.receipts(h,g)
        self.assertEqual((r["sequences"],r["paired"]),(4,2))
        self.assertNotIn(1,[x["seq"]for x in accepted])

    def test_epoch_boundaries_do_not_upgrade_whole_hunt(self):
        x=fixture()
        for j,log in enumerate(x[:2]):
            log.epochs.add(333)
            for f in range(70+400*j,75+400*j):
                t,e,n,h,p=log.draw[f]
                log.draw[f]=(t,333,n,h,p)
        result=v.audit(*x)
        self.assertFalse(result["context"]["one_identity_same_epoch"])
        self.assertEqual(result["paired_arrivals"],0)
        local=result["migrations"][0]["bounded_epoch"]
        self.assertTrue(local["verified_arrival_in_one_epoch"])
        self.assertIsNone(local["attacks_preceding_5s"])
        self.assertEqual(local["epoch"],525)
        # An intervening change invalidates the bounded claim too.
        for f in range(190,261):
            t,e,n,h,p=x[0].draw[f]
            x[0].draw[f]=(t,700,n,h,p)
        x[0].epochs.add(700)
        self.assertIsNone(v.audit(*x)["migrations"][0]["bounded_epoch"])

    def test_zero_epoch_is_never_a_shared_session(self):
        x=fixture()
        x[1].epochs.add(0)
        for f in (470,471):
            t,e,n,h,p=x[1].draw[f]
            x[1].draw[f]=(t,0,0,h,p)
        result=v.audit(*x)
        self.assertFalse(result["context"]["one_identity_same_epoch"])
        self.assertEqual(result["context"]["transport_spans"]["guest"][0]["epoch"],0)
        self.assertEqual(result["paired_arrivals"],0)

    def test_neutral_recap_independent_of_attacks(self):
        for mistake in ("none","wrong_epoch","wrong_amount","duplicate","already_paired","missing_resume","report"):
            h,g,*_=fixture()
            seq=2 if mistake=="report" else 3
            if mistake!="already_paired":
                del g.labels[seq]
                del g.wire[seq]
            amt=7 if mistake=="wrong_amount"else 3
            ep=620 if mistake=="wrong_epoch"else 525
            msg=f"[00:00:04.000] [field-recap] through {seq} count 1 total {amt} values {amt} 0 0 0"
            g.parse([msg])
            if mistake=="duplicate":g.parse([msg])
            if mistake!="missing_resume":
                g.parse([f"[00:00:04.015] [thicket] resumed recap 1 total {amt} epoch {ep}"])
            accepted,r=v.receipts(h,g)
            self.assertEqual(r["aggregate_only_amount"],3 if mistake=="none"else 0)
            if mistake=="none":
                self.assertEqual(r["paired"],2)
                self.assertEqual(r["unaccounted_owner_amount"],0)
                self.assertEqual(len(accepted),2)


if __name__=="__main__":
    unittest.main()
