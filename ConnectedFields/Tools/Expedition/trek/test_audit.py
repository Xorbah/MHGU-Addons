"""Check travel evidence with synthetic log records and action samples."""
import csv
import tempfile
import unittest
from pathlib import Path

import audit


class AuditTest(unittest.TestCase):
    def rows(self, frames, hp=54, route=(1,5)):
        for i,frame in enumerate(frames):
            yield dict(event='begin' if i==0 else 'step', reason='arrived' if i==len(frames)-1 else 'road',
                       frame=frame, actor='abcd', id=0, serial=37, cmd='0002', source=route[0], goal=route[1],
                       p=[80-i*40,12,55], joined=1, station=float(80-i*40), left=80-i*40, hp=hp)
        yield dict(event='end', reason='native-action',frame=frames[-1],actor='abcd',id=0,
                   serial=37,cmd='0002',source=route[0],goal=route[1])

    def test_rejects_broken_runs(self):
        rows=list(self.rows([123,124,125]))
        for field,value in [('frame',126),('p',[800,12,55]),('p',[40,230,55]),
                            ('serial',38),('actor','bcde'),('hp',0),('cmd','0005')]:
            with self.subTest(field=field,value=value):
                altered=[dict(r) for r in rows]
                altered[1][field]=value
                self.assertFalse(audit.inspect(altered,[],[])['arrival_verified'])
        rows[-1]['event']='cancel'
        rows[-1].update(frame=126,p=[237,14,55])
        report=audit.inspect(rows,[],[])
        self.assertFalse(report['arrival_verified'])
        self.assertEqual(report['cancel_sample']['horizontal'],237)
        self.assertEqual(report['cancel_sample']['frame_gap'],1)

    def test_request_must_match(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'owner.log'
            start='[trek] begin native-run f 123 en abcd id 0 serial 37 act 0002 from 1 to 5 p 80 12 55 road 1 s 80 left 80 hp 54\n'
            q='[trek-ai] f 123 request 100 flags 0016ff05 from 1 logical 1 chosen 5 hp 54 p 80 12 55 target 10 11 12\n'
            for s,accept in [(q,True),(q.replace('123','122'),False),(q.replace('54','55'),False),
                             (q.replace('chosen 5','chosen 2'),False),('',False)]:
                p.write_text(s+start+start,encoding='utf8')
                first,second=audit.marks(p)
                self.assertEqual(bool(first['ai']),accept)
                self.assertIsNone(second['ai'])

    def test_native_window(self):
        owner=[(f,7,f+10,[]) for f in range(50,80)]
        guest=[(f+200,7,f+10,[]) for f in range(50,80)]
        hints=[(f+200,f+10,42) for f in range(53,79)]
        def ok(rows,samples=guest):
            return audit.native_window({'frames':[50,79]},42,owner,samples,rows)['native_guest_run_verified']
        self.assertTrue(ok(hints))
        later=guest.copy()
        later[16]=(266,7,77,[])
        self.assertTrue(ok(hints,later))
        later[16]=(266,7,78,[])
        self.assertFalse(ok(hints,later))
        later[16]=(266,7,75,[])
        self.assertFalse(ok(hints,later))
        self.assertFalse(ok(hints[:8]+hints[9:]))
        self.assertFalse(ok(hints[7:]))
        self.assertFalse(ok(hints[:-9]))
        self.assertFalse(ok([(f,t,41) for f,t,s in hints]))
        self.assertFalse(ok(hints,[(f,8,t,p) for f,e,t,p in guest]))

    def test_action_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'actions.csv'
            for middle,want in [(2,True),(0,False)]:
                with p.open('w',newline='',encoding='utf8') as stream:
                    w=csv.writer(stream)
                    w.writerow(['host_frame','host_act','guest_frame','guest_act'])
                    for f,act in [(123,2),(124,middle),(125,2)]:w.writerow([f,2,f+4,act])
                self.assertEqual(audit.replication({'frames':[123,125]},p,None)['continuous_sampled_run'],want)


if __name__=='__main__':
    unittest.main()
