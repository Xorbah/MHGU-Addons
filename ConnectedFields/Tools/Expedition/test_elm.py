"""The three slope replays use inferred stale poses and modeled receipt timing."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_hazel_flight import compiler
import elm_ground as elm

HERE=Path(__file__).resolve().parent

class ElmTest(unittest.TestCase):
    def test_slope(self):
        cc=compiler()
        if not cc:
            self.skipTest('C11 compiler or Zig required')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'replica_actual.h').write_bytes((HERE/'cedar_replica.h').read_bytes())
            lf=(HERE/'cedar_flight.h').read_text()
            (root/'timing.h').write_text(lf[lf.index('static bool larch_fresh('):lf.index('static bool larch_forward(')])
            (root/'check.inc').write_text(elm.PLAN+'''
    bool accepted=!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated,permission);
    if(!accepted)return 0;
    if(bad==FINAL_SNAPSHOT_CHANGED)mock.seq++;
'''+elm.CHECK+'''
    if(hp!=before)native_hp=hp;
    if(bad==FINAL_VERSION_CHANGED)++local_page->version;
'''+elm.COMMIT)
            case=root/'test_elm.c'
            case.write_bytes((HERE/case.name).read_bytes())
            exe=root/('elm.exe' if os.name=='nt' else 'elm')
            subprocess.run(cc+['-std=c11','-O0','-UNDEBUG','-I',str(HERE),str(case),
                               '-o',str(exe),'-lm'],check=True)
            out=subprocess.check_output([str(exe)],text=True)
            for owner,witness in [(34011,33976),(34024,33977),(34036,33978)]:
                self.assertIn(f'owner {owner} witness {witness} ',out)
            self.assertEqual(out.count('corrected 0.00'),3)
            self.assertIn('150 total',out)

if __name__=='__main__':
    unittest.main()
