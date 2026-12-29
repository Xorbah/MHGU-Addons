"""Replay the paired takeoffs and every recorded predecessor with the new header."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from cedar_flight import HANDOFF, render
from test_hazel_flight import compiler

HERE=Path(__file__).resolve().parent

class Ascent(unittest.TestCase):
    def test_flight(self):
        old=(HERE/'hazel_flight.h').read_text()
        code=render(old)
        self.assertEqual(code,(HERE/'cedar_flight.h').read_text())
        self.assertEqual(code.count('*ceiling='),old.count('*ceiling='))
        for bad in (code,old+'\n'):
            with self.assertRaises(ValueError):
                render(bad)
        cc=compiler()
        if not cc:
            self.skipTest('C11 compiler or Zig required')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            # The integrated follower takes one more argument than replica.h.
            # Use the version extracted from the pinned combat source.
            (root/'replica.h').write_bytes((HERE/'cedar_replica.h').read_bytes())
            (root/'cedar_handoff.h').write_text(HANDOFF)
            (root/'larch_flight.h').write_text(code)
            for name,src,flags,want in [
                ('cedar','test_cedar_flight.c',[],'No HP change.'),
                ('hazel','test_hazel_flight.c',[],'33 negative cases'),
                ('four','test_larch_flight.c',[],'36 negative cases'),
                ('two','test_larch_flight.c',['-DLARCH_SECOND'],'34 negative cases')]:
                with self.subTest(lane=name):
                    case=root/(name+'.c')
                    case.write_bytes((HERE/src).read_bytes())
                    exe=root/(name+('.exe' if os.name=='nt' else ''))
                    subprocess.run(cc+['-std=c11','-UNDEBUG','-O0','-I',str(HERE),*flags,
                                       str(case),'-o',str(exe),'-lm'],check=True)
                    result=subprocess.check_output([str(exe)],text=True)
                    self.assertIn(want,result)

if __name__=='__main__':
    unittest.main()
