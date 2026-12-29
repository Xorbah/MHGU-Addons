"""Compile the receipt summary policy without the game, Vulkan or Windows."""
from pathlib import Path
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HARNESS = r'''
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdbool.h>
typedef struct {
    unsigned count,total,values[4],detail;
    double start;
} Recap;
#include "thicket_events.h"

int main(void) {
    ThicketLabels q={0};
    Recap out={0};
    thicket_note(&q,7,13,0.1);
    assert(!thicket_presented(&q,7,0.14,&out));
    assert(!thicket_presented(&q,7,9.,&out));
    /* Simulate more hidden events than the old queue or the label ring. */
    for(int i=0;i<166;i++)thicket_note(&q,7,3,10.+i*0.50);
    thicket_note(&q,7,20,94.8);
    assert(thicket_presented(&q,7,95.,&out));
    assert(out.count==166 && out.total==498 && out.start==95. && !out.detail);
    assert(!thicket_presented(&q,7,96.,&out));
    thicket_note(&q,7,15,97.);
    thicket_note(&q,7,2,97.1);
    thicket_note(&q,7,7,98.5);
    assert(thicket_presented(&q,7,98.7,&out));
    assert(out.count==2 && out.total==17 && out.detail==2 && out.values[1]==2);
    thicket_note(&q,7,4,100.);
    assert(!thicket_presented(&q,8,102.,&out));
    thicket_note(&q,8,10,103.);
    thicket_note(&q,9,16,108.);
    assert(thicket_presented(&q,9,110.,&out) && out.count==1 && out.total==16);
    for(int i=0;i<130;i++)thicket_note(&q,9,1,112.);
    assert(!thicket_presented(&q,9,114.,&out));
    thicket_note(&q,9,99999,116.);
    thicket_note(&q,9,2,118.);
    assert(!thicket_presented(&q,9,120.,&out));
    return 0;
}
'''

class ThicketLabels(unittest.TestCase):
    def test_live_expired_and_replaced_epochs(self):
        cc = os.environ.get("CC")
        if cc:
            compiler = [cc] if Path(cc).is_file() else shlex.split(cc, posix=os.name != "nt")
        elif shutil.which("zig"):
            compiler = ["zig", "cc"]
        else:
            compiler = [next((c for c in ("cc", "clang", "gcc") if shutil.which(c)), "")]
        if not compiler[0]:
            self.skipTest("A C11 compiler or Zig is required")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "labels.c"
            exe = Path(tmp) / ("labels.exe" if os.name == "nt" else "labels")
            source.write_text(HARNESS, encoding="utf-8")
            subprocess.run([*compiler, "-std=c11", "-O0", "-I", str(HERE),
                            str(source), "-o", str(exe), "-lm"], check=True, cwd=tmp)
            subprocess.run([str(exe)], check=True, cwd=tmp)


if __name__ == "__main__":
    unittest.main()
