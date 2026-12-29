"""Small synthetic tests. No captured profiles, packed maps or runtime required."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import verify_sylvan_pair as pair


META = dict(archive_sha256='a'*64,routes_sha256='b'*64)


def capture(name,seat,frame):
    point,bearing = pair.POSES[name]
    target = np.array(point)+[0,170,0]
    backward = np.array([bearing[0],0,bearing[1]])
    backward /= np.linalg.norm(backward)
    native = {'FiveBank':341.1,'EightRight':257.35}.get(name,490.)
    expected = {'SevenLip':183.,'SevenBank':183.,'EightLeft':310.,'DropLip':185.}.get(name)
    v = dict(frame=frame,feet=list(point),room=1,hp=100,eye=(target+native*backward).tolist(),
             target=target.tolist(),up=[0.,1.,0.],fov=50.,near=16.,aspect=16/9,camera=f'private{seat}')
    records = [] if expected is None else [dict(frame=frame-10,native=native,rendered=expected)]
    return dict(name=name,seat=seat,native=v,after=dict(v,frame=frame+2),boom=native,
                corrections=records,image_sha256=sha256(b'test').hexdigest(),image='Try'+name+'.png',
                observation='do not trust this label',log_start=123,log_end=217)


def report():
    names = list(pair.POSES)
    schedule = [[name,names[(i+2)%6]] for i,name in enumerate(names)]
    rounds = [dict(names=keys,skipped={},captures=[capture(k,i,(n+1)*60+10) for i,k in enumerate(keys)])
              for n,keys in enumerate(schedule)]
    return dict(pair='sylvan',initial=[dict(slot=i,lens=f'private{i}') for i in (0,1)],
                pids=[999998,999999],path='D:/private/archive',complete=True,schedule=schedule,rounds=rounds)


def scene(depth):
    v = capture('SevenLip',0,70)['native']
    eye = np.array(v['eye'])
    forward = (np.array(v['target'])-eye)/490.
    side = np.cross(forward,[0.,1.,0.])
    t = eye+depth*forward
    tri = np.array([[t-20*side-[0,20,0],t+[0,20,0],t+20*side-[0,20,0]]])
    lo,hi = tri.min(1),tri.max(1)
    return tri,lo,hi,pair.cs._tiles(lo,hi),[0],[1],[
        dict(id='7/1',solid=True,visible=True,raster='RSMeshCN')]


class PairTests(unittest.TestCase):
    def test_complete_and_sanitized(self):
        rows = pair.extract(report())
        data = pair.audit(rows,scene(155),META)
        self.assertTrue(data['verified'])
        self.assertEqual(data['counts']['corrections'],8)
        self.assertEqual(data['counts']['native_controls'],4)
        self.assertGreaterEqual(data['counts']['native']['solid_poses'],2)
        self.assertEqual(data['counts']['modeled']['solid_poses'],0)
        encoded = json.dumps(data,allow_nan=False)
        for marker in ('private','pids','999998','TrySeven','log_start','observation','D:/'):
            self.assertNotIn(marker,encoded)
        self.assertEqual(pair.audit(data['views'],scene(155),META),data)

    def test_static_visibility_and_missing_controls(self):
        rows = pair.extract(report(),[1])
        complete = pair.audit(rows,scene(155),META)
        self.assertTrue(complete['selected_verified'])
        self.assertFalse(complete['verified'])
        self.assertEqual(len(complete['missing']),10)
        remaining = pair.audit(rows,scene(380),META)
        self.assertFalse(remaining['selected_verified'])
        self.assertEqual(remaining['counts']['modeled']['solid_poses'],1)

    def test_round_selection_and_duplicates(self):
        r = report()
        r['complete'] = False
        with self.assertRaises(ValueError):
            pair.extract(r)
        rows = pair.extract(r,[2,4,6])+pair.extract(report(),[1,3,5],source=2)
        self.assertTrue(pair.audit(rows,scene(155),META)['verified'])
        with self.assertRaises(ValueError):
            pair.audit(rows+[rows[0]],scene(155),META)

    def test_guard_failure_or_stale_evidence(self):
        rows = pair.extract(report())
        for event in ([],[dict(frame=1,native=490.,rendered=183.)],
                      [dict(frame=60,native=490.,rendered=188.)],
                      [dict(frame=60,native=421.,rendered=183.)]):
            bad = deepcopy(rows[0])
            bad['corrections'] = event
            self.assertEqual(pair.inspect_view(bad)['status'],'missing or mismatched correction')
        control = next(v for v in rows if v['name']=='FiveBank')
        control['corrections'] = rows[0]['corrections']
        self.assertEqual(pair.inspect_view(control)['status'],'control did not stay native')

    def test_reject_wrong_slot_hunter_or_projection(self):
        for key,value in (('room',2),('near',14),('camera','other'),('hp',0)):
            r = report()
            r['rounds'][0]['captures'][0]['native'][key] = value
            with self.assertRaises(ValueError):
                pair.extract(r)
        r = report()
        r['initial'][1]['slot'] = 0
        with self.assertRaises(ValueError):
            pair.extract(r)
        row = pair.extract(report())[0]
        for key,value in (('feet',[0,0,0]),('target',[1,2,3]),('eye',[float('nan'),0,0]),
                          ('up',[0,-1,0])):
            bad = deepcopy(row)
            bad['native'][key] = value
            with self.assertRaises(ValueError):
                pair.inspect_view(bad)

    def test_optional_raw_window_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            r = report()
            v = r['rounds'][0]['captures'][0]
            row = pair.extract(r)[0]
            target = ' '.join(f'{x:.1f}' for x in v['native']['target'])
            log = (f'[verdant] frame 60 follow 490.000 -> 183.000 focus {target}\n'
                   '[vk] saved shots/TrySevenLip.png\n').encode()
            (home/'log.txt').write_bytes(log)
            (home/'shots').mkdir()
            (home/'shots'/v['image']).write_bytes(b'test')
            v.update(log_start=0,log_end=len(log))
            pair.verify_files(home,v,row)
            (home/'log.txt').write_bytes(log.replace(b'183.',b'182.'))
            with self.assertRaises(ValueError):
                pair.verify_files(home,v,row)
            path = home/'test.json'
            path.write_text(json.dumps(r))
            selected = pair.read_reports([str(path)+'#1,3,5',str(path)+'#2,4,6'])
            fixture = pair.audit(selected,scene(155),META)
            path.write_text(json.dumps(fixture))
            with patch.object(pair,'geometry',return_value=(scene(155),META)):
                self.assertTrue(pair.replay(home,path)['verified'])
                fixture['views'][0]['modeled_boom'] = 199.
                path.write_text(json.dumps(fixture))
                with self.assertRaises(ValueError):
                    pair.replay(home,path)


if __name__=='__main__':
    unittest.main()
