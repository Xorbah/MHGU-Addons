"""Compile the actual policy with the new recording and both prior recorded routes.

In a shared Expedition directory no path settings are required. For a separate
staging folder set HAZEL_EXPEDITION to the directory holding the original
Larch sources. CC may name a C11 compiler or a command such as 'zig cc'.
"""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

from hazel_flight import render

HERE=Path(__file__).resolve().parent
EXP=Path(os.environ.get('HAZEL_EXPEDITION',HERE)).resolve()


def compiler():
    cc=os.environ.get('CC')
    if cc:
        return [cc] if Path(cc).is_file() else shlex.split(cc,posix=os.name!='nt')
    if shutil.which('zig'):
        return ['zig','cc']
    for cmd in ('cc','clang','gcc'):
        if shutil.which(cmd):
            return [cmd]
    return []


class HazelTest(unittest.TestCase):
    def test_locked_source(self):
        old=(EXP/'larch_flight.h').read_text(encoding='utf8')
        patch=render(old)
        self.assertEqual(render(old.replace('\n','\r\n')),patch)
        for invalid in (patch,old+'\n',old.replace('250.f','280.f')):
            with self.assertRaises(ValueError):
                render(invalid)
        for banned in ('memcpy(', 'word(', 'guest(', 'host->', '0x10000000000'):
            self.assertNotIn(banned,patch)
        self.assertEqual(old.count('*ceiling='),patch.count('*ceiling='))
        self.assertEqual(old.count('larch_fresh('),patch.count('larch_fresh('))

    def test_replay(self):
        cc=compiler()
        if not cc:
            self.skipTest('C11 compiler or Zig required')
        old=(EXP/'larch_flight.h').read_text(encoding='utf8')
        new=render(old)
        # Quoted C includes resolve beside the test file first. Compile
        # temporary copies with our intentionally selected header to avoid
        # silently testing the unmodified policy on the old recordings.
        with tempfile.TemporaryDirectory() as folder:
            temp=Path(folder)
            for name,source,header,flags,expected in [
                ('baseline',HERE/'test_hazel_flight.c',old,['-DBASELINE_ONLY'],
                 ['first 0 air 0 contact 0']),
                ('willow',HERE/'test_hazel_flight.c',new,[],
                 ['case 0 first 39051 air 101 contact 39153',
                  'case 1 first 39051 air 101 contact 39153',
                  'case 2 first 39051 air 101 contact 39153',
                  'withheld 1 held 1','33 negative cases, zero HP changes']),
                ('four',EXP/'test_larch_flight.c',new,[],
                 ['First 16383, air 86, contact 16470','rollback 16403 (111 stale inputs)',
                  '36 negative cases and a missed first rise passed']),
                ('two',EXP/'test_larch_flight.c',new,['-DLARCH_SECOND'],
                 ['First 18188, air 74, contact 18261','rollback 0 (0 stale inputs)',
                  '34 negative cases and a missed first rise passed']),
            ]:
                with self.subTest(case=name):
                    (temp/'larch_flight.h').write_text(header,encoding='utf8')
                    src=temp/(name+'.c')
                    src.write_bytes(source.read_bytes())
                    exe=temp/(name+('.exe' if os.name=='nt' else ''))
                    command=[*cc,'-std=c11','-O1','-UNDEBUG',*flags,'-I',str(EXP),
                             '-I',str(HERE),str(src),'-o',str(exe),'-lm']
                    subprocess.run(command,cwd=temp,check=True)
                    output=subprocess.check_output([str(exe)],cwd=temp,text=True)
                    print(name,output.strip())
                    for marker in expected:
                        self.assertIn(marker,output)


if __name__=='__main__':
    unittest.main()
