"""Portable tests for the paired ground guard and read-only HP observer."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE=Path(__file__).resolve().parent


class AlderTests(unittest.TestCase):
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
            for source,expected in (
                    ('test_alder_ground.c',['Alder rejected 46 altered decision inputs',
                                            'position-only decision 13800 proofs 13707 13710',
                                            'no endpoint-only retry, no HP change']),
                    ('test_coppice.c',['Conditional candidate #13610.', 'refusals passed.']),
                    ('test_alder_hp.c',['17 events, 5 conditional grants, 210 negative checks'])):
                with self.subTest(source=source):
                    exe=Path(work)/(Path(source).stem+('.exe' if os.name=='nt' else ''))
                    subprocess.run([*cc,'-std=c11','-O1','-UNDEBUG','-I',str(HERE),
                                    str(HERE/source),'-o',str(exe),'-lm'],check=True,cwd=work)
                    output=subprocess.check_output([str(exe)],text=True,cwd=work)
                    for message in expected:
                        self.assertIn(message,output)

    def test_ground_write_scope(self):
        from alder_ground_build import _ACTIVE, _SHADOW, integrate
        self.assertEqual(_ACTIVE.count('memcpy('),2)
        self.assertEqual(_ACTIVE.count('+0x40),p.pos,sizeof p.pos);'),2)
        self.assertNotIn('0x370',_ACTIVE)
        self.assertNotIn('memcpy(',_SHADOW)
        for header in ('alder_ground.h','alder_hp.h','alder_hook.h','coppice.h','coppice_build.py'):
            body=(HERE/header).read_text(encoding='utf8')
            self.assertNotIn('0x10000000000',body)
            self.assertNotIn('memcpy((void*)',body)
        with self.assertRaises(ValueError):
            integrate('#include "alder_ground.h"')

    def test_hp_instrumentation(self):
        from alder_transform import transform
        original='static void observe_apply(GuestCpu *cpu){\n    native_apply(cpu);\n}'
        revised=transform(original)
        self.assertEqual(revised.count('native_apply(cpu);'),1)
        self.assertIn('trace ? alder_hp_enter',revised)
        self.assertIn('if(trace)alder_hp_leave',revised)
        self.assertNotIn('memcpy',revised)
        for source in (revised,original+original,''):
            with self.assertRaises(ValueError):
                transform(source)


if __name__=='__main__':
    unittest.main()
