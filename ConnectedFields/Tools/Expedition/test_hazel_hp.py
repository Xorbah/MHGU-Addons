"""Exercise the installed stationary check with no process, packet or native memory."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_hazel_flight import compiler
from hazel_build import render

HERE=Path(__file__).resolve().parent


class HazelHPTest(unittest.TestCase):
    def test_update(self):
        cc=compiler()
        if not cc:
            self.skipTest("C11 compiler required")
        with tempfile.TemporaryDirectory() as temp:
            exe=Path(temp)/("guard.exe" if os.name=="nt" else "guard")
            subprocess.run([*cc,"-O1","-std=c11","-UNDEBUG",str(HERE/"test_hazel_hp.c"),
                            "-I",str(HERE),"-o",str(exe),"-lm"],check=True,cwd=temp)
            output=subprocess.check_output([exe],cwd=temp,text=True)
            print(output.strip())
            self.assertIn("45 refusals passed",output)

    def test_scope(self):
        for bad in ("", '#include "hazel_hp.h"'):
            with self.assertRaises(ValueError):
                render(bad)
        text=(HERE/"hazel_hp.h").read_text()
        self.assertEqual(text.count("InterlockedCompareExchange("),1)
        self.assertEqual(text.count("0x10000000000ull+info+0x370"),1)
        for unsafe in ("memcpy(", "native_apply(", "send_number(", "queue_number(", "transmit("):
            self.assertNotIn(unsafe,text)


if __name__=="__main__":
    unittest.main()
