"""Synthetic owner/guest traces. No personal archives or game assets."""
import io
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from runpy import run_path
from unittest.mock import patch

import audit
import peer_trace
import test_critical
import verify_critical


class PairedRuns(unittest.TestCase):
    def setUp(self):
        self.owner = [(f, 3, f+100, (f,0,0)) for f in range(10,40)]
        self.draw = [(f+40, e, t, xyz) for f,e,t,xyz in self.owner]
        self.hints = [(f, t, 71, 82, e) for f,e,t,xyz in self.draw]
        self.old = [(f, t, 82) for f,e,t,xyz in self.draw]

    def check(self, ok, **changes):
        data = dict(owner=self.owner, peer=self.draw, hints=self.hints)
        r = audit.native_window({'frames':[10,39]},82,**{**data,**changes})
        self.assertEqual(r['native_guest_run_verified'],ok,r)
        return r['peer_evidence']

    def test_exact_wire_format(self):
        old='f 52 tick 112 act 0002 serial 71 yaw 10 owner 132 left 23.4'
        new=old+' owner_serial 82 epoch 3'
        self.assertEqual(peer_trace.parse_hint(old),(52,112,71))
        self.assertEqual(peer_trace.parse_hint(new),(52,112,71,82,3))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'guest.txt'
            path.write_text('[01:02:03.000] [trek-peer] '+new+'\n',encoding='utf8')
            self.assertEqual(list(audit.peer_runs(path)),[(52,112,71,82,3)])
            log=verify_critical.Log().parse(path.read_text().splitlines())
            self.assertEqual(log.hints,[(52,112,71,82,3)])
        for bad in (old+' epoch 3', old+' owner_serial 82',new+' epoch 3',
                    new.replace('epoch 3','epoch 0'),new.replace('serial 71','serial 65536'),
                    new.replace('act 0002','act 0000'),new.replace('owner_serial 82','owner_serial -1')):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                peer_trace.parse_hint(bad)

    def test_old_requires_equal_serial_new_separates_both(self):
        self.assertEqual(self.check(True,hints=self.old)['format'],'legacy_equal_serial')
        self.check(False,hints=[x[:3] for x in self.hints])
        self.assertEqual(self.check(True)['guest_serials'],[71])
        self.assertEqual(self.check(True)['owner_serial'],82)

    def test_bad_identity_on_first_or_last_cannot_be_trimmed(self):
        for i in (0,14,29):
            f,t,g,h,e=self.hints[i]
            for corrupt in ((f,t,g+1,h,e),(f,t,g,h+1,e),(f,t,g,h,e+1),(f,t,h),(f,t,g,h)):
                with self.subTest(i=i,bad=corrupt):
                    hh=self.hints.copy()
                    hh[i]=corrupt
                    self.assertTrue(self.check(False,hints=hh)['identity_conflicts'])

    def test_independent_witness_diagnostics(self):
        report=self.check(False,hints=self.hints[:9]+self.hints[10:])
        self.assertEqual(report['draw_without_hint'],1)
        self.assertEqual(report['hint_without_guest_draw'],0)
        report=self.check(False,peer=self.draw[:9]+self.draw[10:])
        self.assertEqual(report['hint_without_guest_draw'],1)
        self.assertEqual(report['draw_without_hint'],0)
        report=self.check(False,hints=self.hints[:9]+self.hints[10:],peer=self.draw[:9]+self.draw[10:])
        self.assertEqual(report['interior_without_in_window_evidence'],1)
        report=self.check(False,owner=self.owner[:9]+self.owner[10:])
        self.assertEqual(report['owner_frames_without_publication'],1)
        # A guest draw can advance by exactly one valid publication while
        # retaining the original steering publication and frame guard.
        later=self.draw.copy()
        for delta,ok in [(1,True),(2,False),(-1,False)]:
            f,e,t,p=self.draw[9]
            later[9]=(f,e,t+delta,p)
            report=self.check(ok,peer=later)
            if not ok:self.assertEqual(report['unmatched_hints']['draw_tick_mismatch'],1)

    def test_duplicate_frames_or_publications_are_not_resolved_by_last_value(self):
        self.check(False,owner=self.owner+[self.owner[0]])
        self.check(False,peer=self.draw+[self.draw[-1]])
        self.check(False,hints=self.hints+[self.hints[0]])
        owner=self.owner.copy()
        owner[0]=(10,3,111,(10,0,0))
        self.check(False,owner=owner)
        self.check(False,owner=[(f,0,t,p) for f,e,t,p in self.owner])

    def test_unchanged_timing_and_coverage(self):
        self.assertEqual(self.check(True,hints=self.hints[6:-6])['first_matched_steering_delay_owner_frames'],6)
        self.check(False,hints=self.hints[7:])
        self.check(False,hints=self.hints[:-7])
        self.check(False,hints=self.hints[:11])
        # Every guest frame present, but publication jumps 7 host frames.
        modified=[(50+i,110+i+(6 if i>=9 else 0),71,82,3) for i in range(24)]
        self.check(False,hints=modified,peer=[(f,e,t,(f,0,0)) for f,t,g,h,e in modified])

    def test_critical_path_preserves_distances_and_epoch(self):
        x=test_critical.fixture()
        h,g=x[:2]
        g.hints=[(f,t,32,s,525) for f,t,s in g.hints]
        result=verify_critical.audit(*x)
        self.assertEqual(result['paired_arrivals'],1)
        run=result['migrations'][0]['run']
        self.assertEqual(run['guest_max_native_step'],100)
        self.assertEqual(run['guest_max_same_publication_error'],0)
        self.assertEqual(run['peer_evidence']['guest_serials'],[32])
        g.hints[-1]=(*g.hints[-1][:4],526)
        self.assertEqual(verify_critical.audit(*x)['paired_arrivals'],0)

    def test_critical_malformed_extension_and_duplicate_frame_rejected(self):
        x=test_critical.fixture()
        guest=x[1]
        guest.parse(io.StringIO('[00:00:12.000] [trek-peer] f 500 tick 106 act 0002 serial 12 yaw 0 owner 0 left 23.0 owner_serial 12\n'))
        self.assertEqual(guest.bad['trek-peer'],1)
        self.assertEqual(verify_critical.audit(*x)['paired_arrivals'],0)
        for side,frame in ((0,100),(1,500)):
            x=test_critical.fixture()
            x[side].repeat.add(frame)
            self.assertEqual(verify_critical.audit(*x)['paired_arrivals'],0)

    def test_cli_sampled_shortcut_cannot_hide_ambiguous_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            host,guest,actions=p/'owner',p/'guest',p/'actions'
            x=test_critical.fixture()
            h,g=x[:2]
            own=[]; remote=[]
            for i in range(100,261):
                event='begin native-run' if i==100 else 'step arrived' if i==260 else 'step road'
                q=h.draw[i][4][0]
                fields=f'f {i} en aa id 0 serial 12 act 0002 from 2 to 1 p {q} 0 0 road 1 s {47724.7-q} left {q} hp 180'
                own.append('[trek] '+event+' '+fields)
                if i==260:own.append('[trek] end native-action '+fields)
                for a,j in ((own,i),(remote,i+400)):
                    a.append(f'[glide] {j} 1.50 525 {i+6} 1.49 180 0 0 {q} 0 0 0 0 0 {q} 0 0')
                remote.append(f'[trek-peer] f {i+400} tick {i+6} act 0002 serial 32 yaw 0 owner 0 left {q} owner_serial 12 epoch 525')
            host.write_text('\n'.join(own),encoding='utf8')
            actions.write_text('host_frame,host_act,guest_frame,guest_act\n'+
                               ''.join(f'{i},2,{i+400},2\n' for i in range(100,261,5)),encoding='utf8')
            for corrupt in (False,True):
                log='\n'.join(remote)
                if corrupt:log=log.replace('epoch 525','epoch 529',1)
                guest.write_text(log,encoding='utf8')
                with patch('sys.argv',['audit.py',str(host),str(guest),'--actions',str(actions)]),redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as ex:
                        run_path(audit.__file__,run_name='__main__')
                self.assertEqual(ex.exception.code,int(corrupt))


if __name__=='__main__':
    unittest.main()
