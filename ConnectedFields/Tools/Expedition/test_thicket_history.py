"""Portable tests of the Area 5 and 4-5 trail policy. Set CC to a C11 compiler or 'zig cc'.

The replay endpoint pairs are measured. The intervening continuous walk, clock
spacing, prior match, actor/status agreement and live party proof are simulated.
No game files, client or recorded player identity are required.
"""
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
#include "replica.h"
#include "migration.h"
#include "thicket_history.h"

static ThicketHistory history,copy;
static const float visible[3]={31686.10f,686.31f,-11976.85f};
static const float current[3]={34506.58f,702.23f,-13679.85f};
static const float hidden[3]={34203.41f,769.06f,-12885.21f};
static const float delayed[3]={34203.11f,768.96f,-12883.48f};
static const float south[3]={31601.32f,758.09f,-17030.30f};
static FieldSample seed(const float old[3],const float target[3],unsigned oldhp,
                        unsigned hp,double seconds,unsigned hz,bool anchored){
    thicket_clear(&history);
    unsigned n=(unsigned)(seconds*hz);
    FieldSample p={.id=73,.health=oldhp};
    for(unsigned i=0;i<=n;i++){
        p.serial=i+1;p.time=10.+seconds*i/n;
        p.health=i<5?oldhp:hp;
        for(int j=0;j<3;j++)p.pos[j]=old[j]+(target[j]-old[j])*(float)i/n;
        if(i==n)break;
        bool close=(i==0 || (i%hz==0 && hp!=oldhp));
        float guest[3]={p.pos[0]+(close?0.f:210.f),p.pos[1],p.pos[2]};
        assert(!thicket_replay(&history,91,p,p.time+.01,7682,guest,p.health,
                                anchored && close,true,true));
    }
    return p;
}
#define CHECK(e,pp,t,act,v,h,party,owner) \
    thicket_replay(&history,(e),(pp),(t),(act),(v),(h),false,(party),(owner))
int main(void){
    (void)follow_sample;(void)migration;
    /* Visible guest 20092 repeats owner publication 10516. */
    FieldSample p=seed(visible,current,1024,968,15.810,30,true);
    double now=p.time+.0202;
    copy=history;
    assert(CHECK(91,p,now,44810,visible,1024,true,true));
    assert(history.proof.health==1024 && history.proof.serial<=5);
    assert(!CHECK(91,p,now,44810,visible,1024,true,true));
    assert(!CHECK(91,p,now+.003,44810,visible,1024,false,true));
    assert(!CHECK(91,p,now+.004,44810,visible,968,true,true));
    assert(!CHECK(91,p,now+.005,44810,current,1024,true,true));
    assert(CHECK(91,p,now+.01,44810,visible,1024,true,true));
    assert(!CHECK(91,p,now+.02,44810,visible,1024,true,true));
    float wrong[3]={visible[0]+120.f,visible[1],visible[2]};
    float outside[3]={29500.f,700.f,-15000.f};
    float high[3]={34000.f,1800.f,-13300.f};
#define REJECT(...) do { history=copy;assert(!CHECK(__VA_ARGS__)); } while(0)
    REJECT(92,p,now,44810,visible,1024,true,true);
    REJECT(91,p,now,GU_TRAVEL,visible,1024,true,true);
    REJECT(91,p,now,44810,wrong,1024,true,true);
    REJECT(91,p,now,44810,outside,1024,true,true);
    REJECT(91,p,now,44810,high,1024,true,true);
    REJECT(91,p,now,44810,visible,1023,true,true);
    REJECT(91,p,now,44810,visible,0,true,true);
    REJECT(91,p,now,44810,visible,1024,false,true);
    REJECT(91,p,now,44810,visible,1024,true,false);
    REJECT(91,p,p.time-.001,44810,visible,1024,true,true);
    REJECT(91,p,p.time+.061,44810,visible,1024,true,true);
    FieldSample q=p;q.id++;
    REJECT(91,q,now,44810,visible,1024,true,true);
    q=p;q.serial--;
    REJECT(91,q,now,44810,visible,1024,true,true);
    q=p;q.health=0;
    REJECT(91,q,now,44810,visible,1024,true,true);
    q=p;q.time+=.30;
    REJECT(91,q,now+.30,44810,visible,1024,true,true);
    q=p;q.pos[0]-=1500.f;
    REJECT(91,q,now,44810,visible,1024,true,true);
    q=p;q.pos[1]=1520.f;
    REJECT(91,q,now,44810,visible,1024,true,true);
    thicket_clear(&history);
    assert(!CHECK(91,p,now,44810,visible,1024,true,true));
    /* Hidden guest 33411 matches the tuple from 32081, 52.922 s earlier. */
    for(unsigned hz=30;hz<=60;hz+=30){
        p=seed(hidden,south,230,189,52.922,hz,true);
        assert(CHECK(91,p,p.time+.0162,7682,delayed,230,true,true));
        p=seed(hidden,south,230,189,52.922,hz,false);
        assert(!CHECK(91,p,p.time+.0162,7682,delayed,230,true,true));
        p=seed(hidden,south,230,189,91.,hz,true);
        assert(!CHECK(91,p,p.time+.0162,7682,delayed,230,true,true));
        p=seed(hidden,south,500,189,52.922,hz,true);
        assert(!CHECK(91,p,p.time+.0162,7682,delayed,500,true,true));
    }
    /* A guest near Area 4 replayed this pose 60.80 seconds late while
       the owner was already on the way back up the trail. */
    const float approach[3]={32814.45f,590.23f,-6062.06f};
    const float repeated[3]={32815.07f,589.85f,-6058.80f};
    const float uphill[3]={31771.44f,643.79f,-9640.31f};
    const float shelf[3]={32814.45f,730.f,-6062.06f};
    const float shoulder[3]={32600.f,590.23f,-6062.06f};
    const float buried[3]={32814.45f,540.f,-6062.06f};
    const float beyond[3]={33365.f,532.f,-4600.f};
    assert(thicket_ground(shelf) && !thicket_deck(shelf));
    assert(!thicket_ground(shoulder) && !thicket_ground(buried) && !thicket_ground(beyond));
    p=seed(approach,uphill,514,459,60.807,30,true);
    copy=history;
    assert(CHECK(91,p,p.time+.01,514,repeated,514,true,true));
    REJECT(91,p,p.time+.01,GU_TRAVEL,repeated,514,true,true);
    REJECT(91,p,p.time+.01,514,repeated,514,false,true);
    REJECT(91,p,p.time+.01,514,repeated,514,true,false);
    REJECT(91,p,p.time+.01,514,repeated,513,true,true);
    q=p;q.pos[1]+=90.f;
    REJECT(91,q,q.time+.01,514,repeated,514,true,true);
    p=seed(shelf,uphill,514,459,60.807,30,true);
    assert(!CHECK(91,p,p.time+.01,514,shelf,514,true,true));
    /* A fresh near tuple is mandatory for equal-HP evidence. */
    p=seed(hidden,south,230,230,10.,30,true);
    assert(!CHECK(91,p,p.time+.01,7682,delayed,230,true,true));
    p.serial++;p.time+=.033;
    assert(!thicket_replay(&history,91,p,p.time+.01,7682,south,230,true,true,true));
    p.serial++;p.time+=.033;
    assert(CHECK(91,p,p.time+.01,7682,delayed,230,true,true));
    return 0;
}
'''


class ThicketHistory(unittest.TestCase):
    def test_recorded_endpoints_and_guards(self):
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
            source = Path(tmp) / "history.c"
            exe = Path(tmp) / ("history.exe" if os.name == "nt" else "history")
            source.write_text(HARNESS, encoding="utf-8")
            subprocess.run([*compiler, "-std=c11", "-O0", "-I", str(HERE),
                            str(source), "-o", str(exe), "-lm"], check=True, cwd=tmp)
            subprocess.run([str(exe)], check=True, cwd=tmp)


if __name__ == "__main__":
    unittest.main()
