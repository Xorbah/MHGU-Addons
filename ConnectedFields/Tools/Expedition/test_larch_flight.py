"""Offline test of the recorded 4-to-1 departure and its integration guards."""
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class LarchFlightTest(unittest.TestCase):
    def test_recorded_pair(self):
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
            # Each recording has its own owner serial range, arc and landing.
            for defines,first,touch,old,negatives in [
                ([],16383,16470,16403,36), (['-DLARCH_SECOND'],18188,18261,0,34),
            ]:
                with self.subTest(takeoff=first):
                    args = [*compiler,'-std=c11','-O1','-UNDEBUG',*defines,'-I',str(HERE),
                            str(HERE/'test_larch_flight.c'),'-o',str(exe),'-lm']
                    subprocess.run(args,cwd=work,check=True)
                    output = subprocess.check_output([str(exe)],cwd=work,text=True)
                    self.assertIn(f"First {first},",output)
                    self.assertIn(f"contact {touch},",output)
                    self.assertIn(f"rollback {old} (",output)
                    self.assertIn(f"{negatives} negative cases and a missed first rise passed",output)

    def test_duplicate_install_is_rejected(self):
        from larch_build import integrate
        with self.assertRaisesRegex(ValueError, 'already installed'):
            integrate('#include "larch_flight.h"')

    def test_no_other_writes(self):
        # Check the additional writes in the transform itself. Shared pose
        # writes, game hooks, and the transport protocol stay in Thicket.
        text = (HERE/'larch_build.py').read_text(encoding='utf8')
        self.assertEqual(re.findall(r'memcpy\([^;]+;',text),[
            'memcpy((void*)(0x10000000000ull+info+0x370),&larch_hp,sizeof larch_hp);'])
        for check in ['larch_hp<before','larch_hp==p.health && larch_hp',
                      'word(info+0x370)==before','!(word(en+0x7420)&255)',
                      'version!=local_page->version','word(en+0x1428)==info']:
            self.assertIn(check,text)
        policy = (HERE/'larch_flight.h').read_text(encoding='utf8')
        for banned in ['memcpy(', '0x10000000000','word(','guest(','host->','sleep(']:
            self.assertNotIn(banned,policy)


if __name__=='__main__':
    unittest.main()
