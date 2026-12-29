"""Replay both recorded marker draws without running a game."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_hazel_flight import compiler

HERE = Path(__file__).resolve().parent

class Touchdown(unittest.TestCase):
    def test_display_only(self):
        body=(HERE/'cedar_chart.h').read_text()
        for banned in ('word(', 'memcpy(', 'commit_pose(', 'host->', 'guest('):
            self.assertNotIn(banned,body)
        cc=compiler()
        if not cc:
            self.skipTest('C11 compiler or Zig required')
        with tempfile.TemporaryDirectory() as temp:
            exe=Path(temp)/('arrival.exe' if os.name=='nt' else 'arrival')
            subprocess.run(cc+['-std=c11','-O0','-UNDEBUG',str(HERE/'test_cedar_chart.c'),
                               '-o',str(exe),'-lm'],check=True)
            result=subprocess.check_output([str(exe)],text=True)
            self.assertIn('2 touchdowns, 72 vetoes',result)

if __name__=='__main__':
    unittest.main()
