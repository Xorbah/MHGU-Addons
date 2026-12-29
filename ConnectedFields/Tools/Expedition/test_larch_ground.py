"""Compare ordinary ground tracking with an offline candidate after a stall."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class LarchGroundTest(unittest.TestCase):
    def test_modeled_recovery(self):
        cc = os.environ.get('CC')
        if cc:
            compiler = [cc] if Path(cc).is_file() else shlex.split(cc, posix=os.name != 'nt')
        elif shutil.which("zig"):
            compiler = ["zig", "cc"]
        else:
            compiler = [next((c for c in ("cc", "clang", "gcc") if shutil.which(c)), "")]
        if not compiler[0]:
            self.skipTest("A C11 compiler or Zig is required")
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work)/('larch.exe' if os.name=='nt' else 'larch')
            args = [*compiler,'-std=c11','-O1','-UNDEBUG','-I',str(HERE),
                    str(HERE/'test_larch_ground.c'),'-o',str(exe),'-lm']
            subprocess.run(args,cwd=work,check=True)
            output = subprocess.check_output([str(exe)],cwd=work,text=True)
            self.assertIn('candidate 13800',output)
            self.assertIn('candidate 13809',output)
            self.assertIn('baseline 0; modeled approvals 2; safety controls passed',output)

    def test_observation_only(self):
        # The installed observer records evidence. The hypothetical ground
        # decisions stay in a separate executable and cannot alter a pose.
        code = (HERE/'larch_build.py').read_text(encoding='utf8')
        for tag in ['pause','sample','accepted']:
            self.assertEqual(code.count('[larch-ground] '+tag+' '),1)
        self.assertNotIn('rowan_',code)
        self.assertNotIn('test_larch_ground',code)
        self.assertNotIn('rowan_', (HERE/'larch_flight.h').read_text(encoding='utf8'))


if __name__=='__main__':
    unittest.main()
