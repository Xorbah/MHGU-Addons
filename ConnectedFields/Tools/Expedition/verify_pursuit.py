"""Check steering against measured walks, without a running game."""
from field import HERE,LAB
from pathlib import Path
import csv,json,subprocess,tempfile
review=HERE.parents[1]/'Review/Expedition'

def check():
    hud=(LAB/'hud_src/hud.c').read_text()
    classifier=hud[hud.index('static const float centres[][2]'):hud.index('static void chart(')]
    source=(HERE/'pursuit.h').read_text()
    assert source in hud
    helper=source.replace('0x10000000000ull+','(uintptr_t)ram+')
    code='#include <stdio.h>\n#include <stdint.h>\n#include <stdbool.h>\n#include <math.h>\n#include <assert.h>\n'
    code+=classifier+r'''
#include <string.h>
static unsigned char ram[0x20000];
static uint32_t word(uint32_t addr){
    uint32_t v;
    assert(addr+4<=sizeof ram);
    memcpy(&v,ram+addr,4);
    return v;
}
static int guest(uint32_t addr,void *out,size_t bytes){
    assert(addr+bytes<=sizeof ram);
    memcpy(out,ram+addr,bytes);
    return 1;
}
static void put(uint32_t addr,uint32_t v){memcpy(ram+addr,&v,4);}
static int trace;
static uint64_t now,*frame=&now;
static struct { void (*log)(const char*,...); } *host;
'''+helper+r'''
/* Run the actual guide on a synthetic owner and a copy of the same actor.
   A permitted run may move laterally by up to 24 units and turn by up to
   728/65536 revolutions. Never write to the copy or to other actions. */
static void test_guard(void){
    uint32_t en=0x1000,info=0xa000;
    Foot runner={6020,-45,3100},live,mirror;
    for(int i=0;i<22;i++)
        mark_step(steps,1,(Foot){5150+160*i,-160+15*i,2700-6*i});
    memcpy(ram+info+0x40,&runner,12);
    memcpy(ram+en+0x40,&runner,12);
    put(en+0x1054,1);
    put(info+0x370,860);
    put(en+0x73e0,0x0202);
    unsigned char before[sizeof ram];
    for(int i=0;i<6;i++){
        put(en+0x7420,i!=0);
        put(en+0x73e0,i==1?0x0101:0x0202);
        put(info+0x370,i==2?0:860);
        put(info+0x1b6,i==3?10000:1);
        put(en+0x1054,i==4?0:1);
        if(i==5)mark_step(steps+1,2,runner);
        memcpy(before,ram,sizeof ram);
        guide_turn(en,info);
        assert(!memcmp(before,ram,sizeof ram));
    }
    mark_step(steps+1,0,runner);
    for(int i=0;i<2;i++){
        memcpy(ram+info+0x40,&runner,12);
        memcpy(ram+en+0x40,&runner,12);
        put(info+0x54,0);
        put(en+0x73e0,i?0x0802:0x0202);
        guide_turn(en,info);
        guest(info+0x40,&live,12);
        guest(en+0x40,&mirror,12);
        assert(!memcmp(&live,&mirror,12));
        assert(live.y==runner.y && live.z<runner.z && distance2(live,runner)<=576.1f);
        assert(word(info+0x54)>0 && word(info+0x54)<=728 && word(info+0x370)==860);
    }
    memset(steps,0,sizeof steps);
    /* Recorded Area 6 to 2 stall. Require an inward correction with no
       change of height, then resume the usual small alignment steps. */
    const Foot track[]={TRACKS};
    for(unsigned i=0;i<sizeof track/sizeof *track;i++)mark_step(steps,1,track[i]);
    runner=(Foot){13957.03f,-93.97f,-6520.21f};
    memcpy(ram+info+0x40,&runner,12);
    memcpy(ram+en+0x40,&runner,12);
    put(en+0x73e0,0x0202);
    put(en+0x7420,0);
    memcpy(before,ram,sizeof ram);
    guide_turn(en,info);
    assert(!memcmp(before,ram,sizeof ram));
    put(en+0x7420,1);
    guide_turn(en,info);
    guest(info+0x40,&live,12);
    guest(en+0x40,&mirror,12);
    assert(!memcmp(&live,&mirror,12) && live.y==runner.y);
    assert(live.x>14380.f && live.x<14680.f && fabsf(live.z-runner.z)<50.f);
    assert(distance2(live,runner)<=541.f*541.f);
    runner=live;
    guide_turn(en,info);
    guest(info+0x40,&live,12);
    assert(distance2(live,runner)<=576.1f);
    memset(steps,0,sizeof steps);
}
int main(void){
    test_guard();
    int a,b,prior=-1,ok=0,n=0,total=0;
    Foot p,history[1000],aim;
    while(scanf("%d %d %f %f %f",&a,&b,&p.x,&p.y,&p.z)==5){
        if(100*a+b!=prior){
            if(prior>=0)printf("%d %d %d\n",prior,ok,total);
            mark_step(steps,0,p);
            assert(!steps[0].used);
            prior=100*a+b;n=ok=total=0;
        }
        mark_step(steps,1,p);
        assert(n<1000);
        history[n]=p;
        int j=n-1;
        while(j>=0 && distance2(history[j],p)<2100.f*2100.f)j--;
        n++;
        if(j<0)continue;
        total++;
        if(!pursuit_goal(steps,history[j],&aim))continue;
        assert(a!=0 && b!=0 && distance2(history[j],aim)<=1390.f*1390.f);
        ok++;
    }
    if(prior>=0)printf("%d %d %d\n",prior,ok,total);
    mark_step(steps,1,(Foot){1e5f,0,0});
    assert(steps[0].used==1 && !pursuit_goal(steps,p,&aim));
    mark_step(steps,2,p);
    assert(steps[0].used==1);
    return 0;
}
'''
    with (review/'Polish/Blocked 6-2.csv').open(newline='') as f:
        points=','.join('{' + ','.join(r[key] for key in ('x','y','z')) + '}' for r in csv.DictReader(f))
    code=code.replace('TRACKS',points)
    with (review/'Traversal/Route samples.csv').open(newline='') as f:
        data=''.join(r['phase'].replace('-',' ')+f" {r['x']} {r['y']} {r['z']}\n" for r in csv.DictReader(f))
    with tempfile.TemporaryDirectory(dir=LAB) as d:
        (Path(d)/'test.c').write_text(code)
        subprocess.run(['wsl.exe','--cd',d,'--exec','x86_64-w64-mingw32-gcc',
                        '-O2','test.c','-o','test.exe','-lm'],check=True)
        result=subprocess.run([str(Path(d)/'test.exe')],input=data,capture_output=True,text=True,check=True)
    rows=[]
    for line in result.stdout.splitlines():
        edge,goals,total=map(int,line.split())
        a,b=divmod(edge,100)
        rows.append(dict(direction=[a,b],vectors=goals,probes=total))
        assert (goals>0)==(a!=0 and b!=0),rows[-1]
    assert len(rows)==35
    report={'scope':'Compiled helper only. A virtual observer trails recorded hunter coordinates by about 2100 units. No live monster or networking in this test.',
            'directions_with_targets':sum(row['vectors']>0 for row in rows),'camp_excluded':True,
            'guard_tests':['ownership','action','health','monster type','room','close hunter','lateral and turn limits','recorded Area 6 to 2 rail recovery and non-owner exclusion'],
            'player_change_and_discontinuity_reset':True,'routes':rows}
    (review/'Continuity/Steering replay.json').write_text(json.dumps(report,indent=2))
    print('Trail directions with at least one steering target:',report['directions_with_targets'])

if __name__=='__main__':check()
