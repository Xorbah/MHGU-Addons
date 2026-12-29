"""Portable tests for the paired last-hit settlement."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE=Path(__file__).resolve().parent


class BirchTests(unittest.TestCase):
    def test_modeled_observations(self):
        env=os.environ.get('CC')
        if env:
            cc=[env] if Path(env).is_file() else shlex.split(env,posix=os.name!='nt')
        elif shutil.which('zig'):
            cc=['zig','cc']
        else:
            cc=[next((c for c in ('cc','clang','gcc') if shutil.which(c)),'')]
        if not cc[0]:
            self.skipTest('C11 compiler or Zig required')
        with tempfile.TemporaryDirectory() as work:
            inputs=['test_birch_floor.c','test_birch_chart.c','test_birch_end.c']
            for source in inputs:
                with self.subTest(source=source):
                    exe=Path(work)/(Path(source).stem+('.exe' if os.name=='nt' else ''))
                    subprocess.run([*cc,'-std=c11','-O1','-UNDEBUG','-I',str(HERE),
                                    str(HERE/source),'-o',str(exe),'-lm'],check=True,cwd=work)
                    subprocess.run([str(exe)],check=True,cwd=work)

    def test_scoping(self):
        from birch_floor import integrate
        body=(HERE/'birch_floor.h').read_text()
        for denied in ('memcpy((void*)','native_apply(', 'call_next(', 'local_page->'):
            self.assertNotIn(denied,body)
        for unsupported in ('', '#include "birch_floor.h"'):
            with self.assertRaises(ValueError):
                integrate(unsupported)


if __name__ == '__main__':
    unittest.main()
