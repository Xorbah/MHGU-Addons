/* Stand-alone contract tests. Reads and writes are confined to a fixed
 * synthetic actor. No running game, game files, saves or live hooks. */
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <math.h>
#include "trek_route.h"
typedef struct { uint32_t r[16]; } GuestCpu;
static uint64_t tick=60,*frame=&tick;
#include "trek_hint.h"
typedef long LONG;
typedef struct {uint32_t serial,health,id;float pos[3];double time;} FieldSample;
typedef struct {LONG version;uint32_t action,epoch;FieldSample sample;TrekHint trek;} TestPage;
static TestPage page,*local_page=&page;
static double clock_rate=1;
static double test_now=10.;
static double seconds(void){return test_now;}
#define MemoryBarrier() ((void)0)
static bool publisher=true,pair_mode=true,trace=false,linked=true,quest=true,single=true;
static unsigned calls,actual,registered,fail_index,mutate;
static struct { int (*log)(const char *,...); } logger={printf},*host=&logger;
enum { EN=0x1000, INFO=EN+0x1440 };
static unsigned char ram[0x12000];
static uint32_t failed_read;
static bool guest(uint32_t a,void *v,size_t n){
    if(failed_read && a==failed_read)return false;
    if(a>=sizeof ram||n>sizeof ram-a)return false;
    memcpy(v,ram+a,n);return true;
}
static uint32_t word(uint32_t a){
    if(a==0x019fe578+125*4)return 0x128ef2c;
    uint32_t v=0;guest(a,&v,4);return v;
}
static void set(uint32_t a,uint32_t x){assert(a+4<sizeof ram);memcpy(ram+a,&x,4);}
static void *copy_checked(void *dst,const void *src,size_t n){
    uintptr_t a=(uintptr_t)dst;
    if(a>=0x10000000000ull && a<0x20000000000ull){
        a-=0x10000000000ull;
        assert(((a==EN+0x44 || a==INFO+0x44) && n==4) || ((a==EN+0x40 || a==INFO+0x40) && n==12) || (a==INFO+0x1d0 && n==12) || (a==INFO+0x1f0 && n==4));
        dst=ram+a;
    }
    return memcpy(dst,src,n);
}
static bool field_link(void){return linked;}
static bool local_quest(void){return quest;}
static bool birch_single(uint32_t a,uint32_t b){return a==EN&&b==INFO&&single;}
static int region(float x,float y,float z){
    (void)y;
    return z< -7500?5:x>24500?4:x<7700?1:2;
}
static unsigned register_callback(const char *name,void (*p)(GuestCpu *)){
    assert(name&&p);return ++registered;
}
static bool install_outer(unsigned a,unsigned n){assert(a);return n!=fail_index;}
static void call_next(GuestCpu *,uint32_t);
#define memcpy copy_checked
#include "trek.h"
#undef memcpy
static void call_next(GuestCpu *cpu,uint32_t fn){
    calls++;
    if(fn==TREK_SET){
        actual=cpu->r[2];set(EN+0x73e0,cpu->r[1]+(actual<<8));
        set(EN+0x73e8,word(EN+0x73e8)+1);set(INFO+0x1a1,0);
    }else if(fn==TREK_STOP){set(INFO+0x208,INFO+0x1d0);set(INFO+0x1a1,1);}
    else if(fn==TREK_RANGE){assert(cpu->r[2]>0);cpu->r[0]=0;}
    if(mutate)set(INFO+0x1d0,0x41200000);
}
static void reset(void){
    memset(ram,0,sizeof ram);memset(&trek,0,sizeof trek);
    local_page=&page;trek_enabled=publisher=pair_mode=linked=quest=single=true;
    mutate=registered=fail_index=calls=actual=0;tick=60;
    set(EN,0x019fe578);set(EN+0x1428,INFO);set(EN+0xb5f4,85);set(EN+0x1054,1);
    set(EN+0x7420,1);set(INFO+0x370,720);set(INFO+0x230,0x0016ff05);set(INFO+0x1b6,31);
    float p[3];trek_sample(0,p);memcpy(ram+EN+0x40,p,12);
    trek_sample(TREK_TWO,p);memcpy(ram+INFO+0x1d0,p,12);
}
static void action(unsigned n){
    unsigned before=calls;
    GuestCpu c={.r={[0]=EN,[1]=2,[2]=n,[14]=0x2755ac}};trek_set(&c);
    assert(calls==before+1);
}
static void native_step(bool start){
    unsigned before=calls;
    GuestCpu c={.r={[0]=EN,[2]=start?0:128,[14]=start?0x2a5cc0:0x1291cfc}};
    if(start)trek_stop(&c);else trek_range(&c);
    assert(calls==before+1);
}
/* Reconstruct a single update with the observed run, identity, bearing,
 * timestamps and poses. Consecutive spill tests start one frame earlier. */
#include "trek/aloe_steps.h"
static bool aloe_update(unsigned f,int fault){
    const AloeStep *b=aloe_at(f),*a=aloe_at(f-1);
    assert(b && a && a->serial==b->serial);
    unsigned start=f==10500?f-1:f;
    a=aloe_at(start-1);
    reset();tick=a->frame;
    TrekRoute r={.from=a->from,.to=a->to,.direction=1,.joined=true,
        .station=a->station,.finish=TREK_ONE,.remaining=TREK_ONE-a->station,
        .offset=a->offset,.gap=a->gap};
    memcpy(r.aim,a->aim,12);
    trek=(Trek){.path=r,.actor=EN,.info=INFO,.id=31,.serial=a->serial,
        .cmd=2,.active=true,.start=tick,.progress=tick,.last=tick,.timestamp=10.+a->ms*.001};
    set(EN+0x73e8,a->serial);set(EN+0x73e0,2);
    memcpy(trek.lastpos,a->p,12);memcpy(trek.anchor,a->p,12);
    const AloeStep *m=aloe_at(start-2),*n=aloe_at(start-3);
    if(m && m->serial==a->serial && m->frame+1==a->frame){
        trek.elapsed=.001*(a->ms-m->ms);
        if(n && n->serial==a->serial)trek.prior_elapsed=.001*(m->ms-n->ms);
    }
    for(unsigned frame_no=start;frame_no<=f;frame_no++){
        const AloeStep *v=aloe_at(frame_no);
        tick=v->frame;test_now=10.+v->ms*.001;
        float foot[3];memcpy(foot,v->p,12);
        if(frame_no==f){
            switch(fault){
                case 1:trek.path.aim[2]+=3.f;break;
                case 2:trek.unspent=0;break;
                case 3:trek.prior_elapsed=.601;break;
                case 4:tick++;break;
                case 5:foot[1]-=25.f;break;
                case 6:set(EN+0x73e8,a->serial+1);break;
                case 7:trek.prior_elapsed=.033;break;
            }
        }
        memcpy(ram+EN+0x40,foot,12);
        bool ok=trek_update(EN,INFO);
        assert(!memcmp(ram+EN+0x40,foot,12));
        if(frame_no==f){
            if(ok)assert(trek.unspent==0);
            return ok;
        }
        assert(ok && trek.unspent>0.);
    }
    return false;
}

static void two_patrol_gaps(void){
    reset();set(INFO+0x230,0x13ff05);action(61);
    assert(trek.active && !trek.patrol_restart);
    tick+=7; assert(!trek_update(EN,INFO) && trek.retry);
    tick++;action(61);assert(trek.active && trek.patrol_restart);
    tick+=7; assert(!trek_update(EN,INFO) && trek.retry);
}
static void test_patrol_restart(void){
    two_patrol_gaps();uint64_t stopped=tick;
    for(int k=1;k<=12;k++){
        tick++;action(61);
        assert(!trek.active && actual==20 && trek.last==stopped);
    }
    tick++;action(61);assert(trek.active && !trek.patrol_restart);
    two_patrol_gaps();tick++;set(INFO+0x230,0x16ff05);action(100);
    assert(trek.active && !trek.patrol && actual==0);
    two_patrol_gaps();tick++;set(INFO+0x1b6,32);action(61);
    assert(trek.active && !trek.patrol_restart);
    two_patrol_gaps();tick++;float q[3];trek_sample(TREK_ONE,q);
    memcpy(ram+INFO+0x1d0,q,sizeof q);action(61);
    assert(trek.active && trek.path.to==1 && !trek.patrol_restart);
    two_patrol_gaps();trek_reset();action(61);
    assert(trek.active && !trek.patrol_restart);
    reset();set(INFO+0x230,0x13ff05);action(61);tick+=7;trek_update(EN,INFO);
    tick++;action(61);tick+=13;trek_update(EN,INFO);tick++;action(61);
    assert(trek.active && actual==0);
    reset();float bank[3]={11272.79f,101.52f,1982.11f};
    memcpy(ram+EN+0x40,bank,12);memcpy(ram+INFO+0x1d0,q,12);
    for(int i=0;i<14;i++){
        set(INFO+0x370,1289-i*8);tick++;
        action(100);assert(actual==0 && trek.active && trek.path.from==2 && trek.path.to==1);
        assert(trek.path.aim[0]==11400.f && trek.path.aim[2]==2000.f);
        assert(!memcmp(ram+EN+0x40,bank,12) && word(INFO+0x370)==(unsigned)(1289-i*8));
    }
    reset();
    puts("PASS: Area 2 bank and bounded patrol retries with immediate escape, new actor, destination and reset");
}
/* Iris, guest draw 44215 -> 44216. The first point is the last guest
   pose. The native point is reconstructed from the 90% blend and the
   matching host publication, rounded to the original trace precision. */
static void test_late_origin(void){
    /* Orchid guest draws 10642-44. The local action was sampled as idle
       before the reset and running afterward. Exercise that transition
       and counterexamples without inventing exact inter-frame actions. */
    const float a[3]={31760.76f,676.24f,-11590.34f};
    const float b[3]={31763.17f,672.50f,-11430.40f};
    const float reset_pos[3]={32378.32f,734.61f,-12499.61f};
    const FieldSample p[3]={
        {.serial=638,.id=31,.health=1280,.time=10.,.pos={31750.79f,670.67f,-11355.39f}},
        {.serial=639,.id=31,.health=1280,.time=10.03286,.pos={31766.18f,668.34f,-11230.03f}},
        {.serial=640,.id=31,.health=1280,.time=10.100831,.pos={31771.02f,667.64f,-11189.32f}}
    };
    for(int fault=0;fault<=28;fault++){
        reset();trek_reset();publisher=false;tick=10642;
        TrekHint h={.tick=638,.serial=55074,.frames=27,.remaining=45000.f,
                    .origin={32378.50f,734.63f,-12499.47f},.aim={31789.83f,664.51f,-11031.47f}};
        set(EN+0x7420,0);set(INFO+0x370,1280);set(EN+0x73e0,fault==19?0x5607:0);
        unsigned ep=2032326875;
        memcpy(ram+EN+0x40,a,12);memcpy(ram+INFO+0x40,a,12);
        failed_read=fault==25?EN+0x73e0:fault==26?EN+0x73e8:0;
        if(fault!=1)trek_lag_note(EN,INFO,ep,p[0],h,10.002,a);
        failed_read=0;
        tick++;h.frames++;h.tick++;
        memcpy(ram+EN+0x40,b,12);memcpy(ram+INFO+0x40,b,12);
        if(fault==2)set(EN+0x73e8,91);
        if(fault==21)set(EN+0x73e0,2);
        if(fault==22)memcpy(ram+INFO+0x40,a,12);
        trek_lag_note(EN,INFO,ep,p[1],h,10.072,b);
        tick++;h.frames++;h.tick++;
        set(EN+0x73e0,2);set(EN+0x73e8,3781);
        float native[3],base[3],predicted[3];
        memcpy(native,reset_pos,12);
        FieldSample next=p[2];double now=10.106931;
        switch(fault){
        case 3:tick++;break;
        case 4:ep++;break;
        case 5:next.health--;break;
        case 6:next.id++;break;
        case 7:next.serial=h.tick=644;break;
        case 8:h.serial++;break;
        case 9:h.frames=38;break;
        case 10:h.origin[2]++;break;
        case 11:now+=.20;break;
        case 12:set(EN+0x73e0,0x5607);break;
        case 13:publisher=true;break;
        case 14:next.pos[1]+=36;break;
        case 15:next.pos[2]+=25;break;
        case 16:native[0]+=5;break;
        case 17:trek_reset();break;
        case 18:next.time=10.01;break;
        case 20:next.pos[2]=NAN;break;
        case 23:next.pos[0]+=30.f;break;
        case 24:set(EN+0x7420,1);break;
        }
        memcpy(ram+EN+0x40,native,12);memcpy(ram+INFO+0x40,native,12);
        uint16_t serial=0;
        failed_read=fault==27?EN+0x73e0:fault==28?EN+0x73e8:0;
        bool accept=trek_lag_begin(EN,INFO,ep,next,h,now,native,base,&serial);
        failed_read=0;
        if(accept){
            assert(serial==3781 && trek_lag_matches(EN,serial));
            set(EN+0x73e8,3782);assert(!trek_lag_matches(EN,serial));set(EN+0x73e8,3781);
        }
        if(fault){assert(!accept);continue;}
        assert(accept && !memcmp(base,b,12));
        float span=trek_span(b,next.pos);
        for(int k=0;k<3;k++)predicted[k]=b[k]+160.f/span*(next.pos[k]-b[k]);
        assert(trek_lag_end(base,next.pos,predicted));
        assert(fabsf(trek_span(predicted,b)-156.f)<.01f && trek_span(predicted,next.pos)<86.f);
        assert(!memcmp(ram+EN+0x40,native,12) && word(INFO+0x370)==1280);
        printf("PASS: late origin %.2f back -> %.2f forward, %.2f residual\n",
               trek_span(native,b),trek_span(predicted,b),trek_span(predicted,next.pos));
        predicted[0]+=4;assert(!trek_lag_end(base,next.pos,predicted));
        assert(!trek_lag_end(base,next.pos,base));
    }
    reset();trek_reset();
}
static void test_first_stride(void){
    /* Poppy 15307-08. Observed start, aim, owner and drawn target.
       The native position is inferred from the accepted blend length. */
    const float start[3]={30653.62f,780.50f,-13481.34f};
    const float native[3]={30665.445f,780.735f,-13482.253f};
    const float draw[3]={30824.81f,775.54f,-13495.51f};
    uint32_t actors[10]={EN};
    for(int fault=0;fault<=25;fault++){
        reset();trek_reset();publisher=false;tick=15307;test_now=10.;
        set(EN+0x7420,0);set(EN+0x73e0,2);set(EN+0x73e8,2217);
        set(INFO+0x208,INFO+0x1d0);set(INFO+0x370,1400);
        memcpy(ram+EN+0x40,start,12);memcpy(ram+INFO+0x40,start,12);
        page.version=4;page.epoch=2033916695;page.action=2;
        page.sample=(FieldSample){.serial=855,.health=1400,.time=9.96,.id=31,
            .pos={30797.f,779.f,-13496.f}};
        page.trek=(TrekHint){.serial=2217,.frames=4,.tick=855,.remaining=47000.f,
            .aim={30900.f,772.25f,-13500.f}};
        memcpy(page.trek.origin,start,12);
        if(fault==1)page.version++;
        if(fault==2)page.trek.origin[1]+=2;
        if(fault==3)memcpy(ram+INFO+0x40,native,12);
        if(fault!=4)trek_note_origin(actors);
        page.version=6;
        tick++;page.trek.frames++;page.trek.tick=856;
        page.sample=(FieldSample){.serial=856,.health=1400,.time=9.99,.id=31,
            .pos={30830.46f,777.49f,-13500.66f}};
        test_now=10.0215;
        float aim[3],distance;
        assert(trek_follow(EN,INFO,aim,&distance));trek_gate.armed=true;
        memcpy(ram+EN+0x40,native,12);memcpy(ram+INFO+0x40,native,12);
        FieldSample p={.serial=857,.id=31,.time=10.008,.health=1400,
                       .pos={30880.95f,773.71f,-13500.18f}};
        TrekHint h=page.trek;h.tick=857;h.frames++;
        float pos[3];memcpy(pos,draw,12);test_now=10.035206;
        switch(fault){
        case 5:trek_gate.armed=false;break;
        case 6:trek_peer.epoch++;break;
        case 7:trek_gate.start[1]+=3;break;
        case 8:p.health--;break;
        case 9:h.serial++;break;
        case 10:h.tick++;break;
        case 11:tick++;break;
        case 12:set(EN+0x73e0,0x5607);break;
        case 13:set(EN+0x73e8,111);break;
        case 14:test_now+=.12;break;
        case 15:p.pos[0]+=150;break;
        case 16:publisher=true;break;
        case 17:trek_reset();break;
        case 18:memcpy(ram+EN+0x40,start,12);break;
        case 19:h.origin[0]++;break;
        case 20:set(EN+0x7420,1);break;
        case 21:trek_gate.aim[1]=NAN;break;
        case 22:p.id++;break;
        case 23:failed_read=EN+0x73e8;break;
        case 24:trek_gate.hp--;break;
        case 25:h.frames=25;break;
        }
        trek_limit_guest(EN,INFO,page.epoch,p,2,h,test_now,native,pos);failed_read=0;
        if(fault){assert(!memcmp(pos,draw,12));continue;}
        assert(fabsf(trek_span(pos,start)-156.f)<.01f && trek_span(pos,p.pos)<73.f);
        assert(word(INFO+0x370)==1400 && !memcmp(ram+EN+0x40,native,12));
        printf("PASS: initial guest steering %.3f -> %.3f, residual %.3f and 25 refusals\n",
               trek_span(start,draw),trek_span(start,pos),trek_span(pos,p.pos));
    }
    reset();trek_reset();test_now=10.;
}

static void test_bridge_rise(void){
    /* Orchid guest 20726-27. Inputs before follow were reconstructed
       from the recorded bridge length and direction. Also play the pair
       in sequence with the first changed step feeding the second. */
    const float before[3][3]={{10567.4364f,37.9671f,2810.9728f},
        {10718.0922f,40.0607f,2864.7647f},{10717.9980f,40.0574f,2864.7311f}};
    const float prior[3][3]={{10567.45f,37.74f,2810.98f},
        {10718.10f,35.45f,2864.77f},{10718.0058f,40.0527f,2864.7364f}};
    const float after[3][3]={{10718.1f,35.45f,2864.77f},
        {10868.75f,37.18f,2918.56f},{10868.6558f,37.1771f,2918.5264f}};
    for(int i=0;i<3;i++){
        float pos[3],floor;
        memcpy(pos,after[i],12);
        assert(trek_rise_step(before[i],prior[i],pos));
        assert(trek_rise_floor(pos[0],pos[2],&floor) && fabsf(pos[1]-floor)<.005f);
        assert(trek_span(pos,prior[i])<160.f && trek_span(pos,before[i])<160.f);
        printf("PASS: paired bank %d Y %.2f -> %.2f, from native %.3f, previous %.3f\n",
               i,after[i][1],pos[1],trek_span(pos,before[i]),trek_span(pos,prior[i]));
    }
    for(int fault=0;fault<=23;fault++){
        reset();trek_reset();publisher=false;tick=20725;
        set(EN+0x7420,0);set(INFO+0x370,422);set(EN+0x73e0,0x5b07);set(EN+0x73e8,90);
        FieldSample sample={.serial=10591,.id=31,.health=422,.time=10.,.pos={12628.10f,3.54f,3546.77f}};
        uint32_t epoch=31;
        float pos[3],native[3],expected[3];
        memcpy(pos,prior[0],12);memcpy(native,before[0],12);
        memcpy(ram+EN+0x40,native,12);memcpy(ram+INFO+0x40,native,12);
        if(fault!=1)trek_rise_follow(EN,INFO,epoch,sample,10.02,native,pos);
        tick++;sample.serial++;sample.time+=.03;
        memcpy(pos,after[0],12);
        double at=10.08;
        switch(fault){
        case 2:set(EN+0x73e0,0x5607);break;
        case 3:set(EN+0x73e8,89);break;
        case 4:set(EN+0x7420,1);break;
        case 5:publisher=true;break;
        case 6:sample.health--;break;
        case 7:epoch++;break;
        case 8:tick++;break;
        case 9:sample.serial+=3;break;
        case 10:at+=.11;break;
        case 11:sample.id++;break;
        case 12:trek_reset();break;
        case 13:pos[1]=40.f;break;
        case 14:pos[1]=8.f;break;
        case 15:pos[2]+=25.f;break;
        case 16:pos[0]-=200.f;break;
        case 17:pos[1]=NAN;break;
        case 18:native[1]+=2;memcpy(ram+EN+0x40,native,12);memcpy(ram+INFO+0x40,native,12);break;
        case 19:memcpy(ram+INFO+0x40,prior[1],12);break;
        case 20:failed_read=EN+0x73e8;break;
        case 21:sample.pos[0]=11600.f;break;
        case 22:set(EN+0xb5f4,84);break;
        case 23:sample.serial--;break;
        }
        memcpy(expected,pos,12);trek_rise_follow(EN,INFO,epoch,sample,at,native,pos);failed_read=0;
        assert(word(INFO+0x370)==422);
        if(fault){assert(!memcmp(expected,pos,12));continue;}
        assert(fabsf(pos[1]-40.0527f)<.02f);
        tick++;sample.serial++;sample.time+=.04;memcpy(native,before[2],12);
        memcpy(ram+EN+0x40,native,12);memcpy(ram+INFO+0x40,native,12);
        memcpy(pos,after[2],12);trek_rise_follow(EN,INFO,epoch,sample,10.12,native,pos);
        assert(fabsf(pos[1]-62.547f)<.03f && !memcmp(native,ram+EN+0x40,12));
    }
    reset();trek_reset();
}

static void test_bank_attack(void){
    const float track[2][5][3]={
        {{10371.57,38.99,3044.11},{10477.83,39.56,3061.06},{10583.93,45.50,3077.99},
         {10689.74,55.46,3094.87},{10798.30,424.99,3112.18}},
        {{10360.95,38.93,3042.42},{10466.14,39.55,3059.20},{10582.78,44.96,3077.81},
         {10688.88,50.90,3094.73},{10796.46,215.68,3111.88}}
    };
    uint32_t actors[10]={EN};
    for(int side=0;side<2;side++)for(int trial=0;trial<=10;trial++){
        reset();trek_reset();publisher=!side;set(EN+0x7420,publisher);
        set(EN+0x73e0,trial==1?0x5607:0x5b07);
        float peak=0.f;
        for(int j=0;j<5;j++){
            float pos[3],after[3],floor=0.f;
            memcpy(pos,track[side][j],12);tick++;
            if(j==4)set(EN+0x73e0,0x5607);
            switch(trial){
            case 2:set(EN+0x73e0,2);break;
            case 3:tick++;break;
            case 4:set(EN+0x73e8,j);break;
            case 5:pos[1]+=60;break;
            case 6:pos[2]+=85;break;
            case 7:pos[1]-=32;break;
            case 8:trek_reset();break;
            case 9:set(INFO+0x370,0);break;
            case 10:pos[2]-=15*j;break;
            }
            memcpy(ram+EN+0x40,pos,12);memcpy(ram+INFO+0x40,pos,12);
            trek_combat_floor(actors);
            memcpy(after,ram+EN+0x40,12);
            assert(!memcmp(ram+INFO+0x40,after,12));
            assert(pos[0]==after[0] && pos[2]==after[2]);
            if(trial>1 || !j || j==4)assert(pos[1]==after[1]);
            else{
                assert(trek_bank_support(pos[0],pos[2],&floor));
                assert(fabsf(after[1]-floor)<.01f);
                peak=fmaxf(peak,floor-pos[1]);
            }
        }
        if(!trial)printf("PASS: bank %s projected undercut %.3f -> 0, launch unchanged\n",
                         side?"guest":"owner",peak);
    }
    trek_reset();reset();
}
static void test_swept_steps(void){
    /* Adjacent native guest positions and published owner aims. Mallow's
       first row and Lilac's last row repeat a tick. No new blend is due. */
    static const struct {
        unsigned frame,tick,advance;
        float a[3],b[3],owner[3],aim[3];
    } test[]={
        {7969,296,0,{33327.59,561.9,-5176.66},{33338.21,552.96,-5010.6},
         {33327.81,561.84,-5175.46},{33337.18,553.83,-5026.81}},
        {8147,481,2,{28752.8,324.31,3218.89},{28608.29,352.9,3320.19},
         {28562.19,363.64,3353.6},{28487,378.92,3405.18}},
        {11049,905,0,{10273.2,38.43,2596.62},{10104.63,36.50,2593.61},
         {10219.27,37.8,2595.26},{10059.3,36,2592.78}}
    };
    for(unsigned n=0;n<sizeof test/sizeof *test;n++)for(int i=0;i<=19;i++){
        reset();trek_reset();publisher=false;test_now=10.;tick=test[n].frame-1;
        set(EN+0x7420,0);set(EN+0x73e0,2);set(EN+0x73e8,42);
        set(INFO+0x208,INFO+0x1d0);set(INFO+0x370,1340);
        unsigned prev=test[n].tick-test[n].advance;
        page=(TestPage){.version=2,.action=2,.epoch=18,
            .sample={.serial=prev,.id=31,.health=1340,.time=9.99},
            .trek={.serial=21295,.tick=prev,.remaining=5000.f}};
        memcpy(page.sample.pos,test[n].a,12);memcpy(page.trek.aim,test[n].aim,12);
        memcpy(ram+EN+0x40,test[n].a,12);memcpy(ram+INFO+0x40,test[n].a,12);
        native_step(false);trek_remember_guest();tick++;test_now=10.06;
        page.trek.tick=page.sample.serial=test[n].tick;
        if(test[n].advance)page.sample.time=10.04;
        memcpy(page.sample.pos,test[n].owner,12);
        if(i==19)mutate=1;
        native_step(false);
        memcpy(ram+EN+0x40,test[n].b,12);memcpy(ram+INFO+0x40,test[n].b,12);
        switch(i){
        case 1:tick++;break;
        case 2:page.epoch++;break;
        case 3:set(EN+0x73e0,0x5607);break;
        case 4:set(EN+0x73e8,43);break;
        case 5:page.trek.serial++;break;
        case 6:page.sample.health--;break;
        case 7:page.version++;break;
        case 8:page.action=0;break;
        case 9:test_now+=.23;break;
        case 10:memcpy(ram+INFO+0x40,test[n].a,12);break;
        case 11:trek_gate.aim[0]=NAN;break;
        case 12:trek_gate.start[1]+=3.f;break;
        case 13:publisher=true;break;
        case 14:trek_reset();break;
        case 15:trek_gate.armed=false;break;
        case 16:page.trek.remaining=120;break;
        case 17:page.sample.serial++;break;
        case 18:for(int k=0;k<3;k++)trek_gate.aim[k]=2*test[n].a[k]-test[n].b[k];break;
        }
        trek_guard_stride();
        float actual[3];memcpy(actual,ram+EN+0x40,12);
        if(!i){
            float length=trek_span(test[n].a,actual);
            assert(fabsf(length-156.f)<.01f && !memcmp(ram+INFO+0x40,actual,12));
            assert(!trek_gate.armed);
            printf("PASS: guest frame %u measured %.3f -> %.3f, 19 refusals\n",
                test[n].frame,trek_span(test[n].a,test[n].b),length);
        }else assert(!memcmp(actual,test[n].b,12));
        assert(word(INFO+0x370)==1340);
    }
    float v[3],p[]={0,0,0},q[]={170,0,0},u[]={300,0,0};
    assert(!trek_prefix(p,q,u,v));
    assert(!trek_prefix(test[1].a,test[1].a,test[1].aim,v));
    trek_reset();reset();
}
static void test_guest_restart(void){
    /* Lilac 10303-04. The replicated action reset to 0.45 units from
       the start of owner run 62395 after the guest had followed it.
       The sampled actions bracket the change at 10302 and 10305. Model
       the handoff between adjacent draws 10303-04. Times are relative. */
    reset();trek_reset();publisher=false;
    float old[]={31773.76f,680.55f,-11767.19f};
    float native[]={32020.38f,712.64f,-12479.27f};
    float blend[]={31969.96f,706.f,-12327.57f};
    FieldSample p={.serial=136,.health=1400,.id=0,.pos={31771.82f,680.18f,-11756.25f},.time=10.0};
    FieldSample next={.serial=137,.health=1400,.id=0,.pos={31766.87f,679.27f,-11716.47f},.time=10.033131};
    TrekHint hint={.tick=136,.serial=62395,.frames=20,.remaining=46194.2f,
                   .origin={32020.66f,712.66f,-12479.61f},.aim={31750.11f,676.85f,-11620.52f}};
    set(EN+0x7420,0);set(INFO+0x1b6,0);set(INFO+0x370,1400);
    for(int i=0;i<=22;i++){
        float out[3],last[3],current[3];
        memcpy(out,blend,sizeof out);memcpy(last,old,sizeof last);memcpy(current,native,sizeof current);
        FieldSample n=next;TrekHint h=hint;uint32_t epoch=2029306422;double now=10.044191;
        tick=10303;publisher=false;set(EN+0x73e0,i==1?2:0x1402);
        if(i==2)last[1]+=50;
        trek_run_start(EN,INFO,epoch,p,h,10.009,native,last);
        tick++;h.tick++;h.frames++;set(EN+0x73e0,2);set(EN+0x73e8,h.serial);
        h.aim[0]=31747.23f;h.aim[1]=675.04f;h.aim[2]=-11559.10f;h.remaining=46132.6f;
        memcpy(ram+EN+0x40,native,sizeof native);
        switch(i){
        case 3:tick++;break;
        case 4:epoch++;break;
        case 5:set(EN+0x73e0,0x5607);break;
        case 6:set(EN+0x73e8,h.serial+1);break;
        case 7:h.serial++;break;
        case 8:h.tick--;break;
        case 9:n.id++;break;
        case 10:n.health--;break;
        case 11:n.time=9;break;
        case 12:now+=.15;break;
        case 13:current[0]+=10;memcpy(ram+EN+0x40,current,sizeof current);break;
        case 14:h.origin[2]+=.1f;break;
        case 15:n.pos[2]+=200;break;
        case 16:publisher=true;break;
        case 17:h.frames=45;break;
        case 18:n.pos[2]=NAN;break;
        case 19:trek_reset();break;
        case 20:n.pos[1]+=50;break;
        case 21:h.tick=n.serial=144;break;
        case 22:memcpy(ram+EN+0x40,old,sizeof old);break;
        }
        trek_run_start(EN,INFO,epoch,n,h,now,current,out);
        if(i==0){
            assert(!memcmp(out,n.pos,sizeof out) && trek_span(old,out)<52.f);
            printf("PASS: guest delayed start %.3f -> %.3f, 22 refusal cases\n",
                   trek_span(old,blend),trek_span(old,out));
        }else assert(!memcmp(out,blend,sizeof out));
        assert(word(INFO+0x370)==1400);
    }
    publisher=true;trek_reset();reset();
}
static void test_guest_step(void){
    reset();trek_reset();
    float last[]={4929.34f,-201.31f,2703.52f};
    float native[]={4880.06f,-211.03f,2704.47f};
    float goal[]={4743.56f,-237.73f,2707.17f};
    float candidate[3],out[3],aim[3],left;
    for(int k=0;k<3;k++)candidate[k]=native[k]+.9f*(goal[k]-native[k]);
    assert(fabsf(trek_span(last,candidate)-175.44f)<.04f);
    publisher=false;tick=44215;test_now=10.;
    set(EN+0x7420,0);set(EN+0x73e0,2);set(EN+0x73e8,40);
    set(INFO+0x370,180);set(INFO+0x208,INFO+0x1d0);
    memcpy(ram+EN+0x40,last,sizeof last);
    page=(TestPage){.version=2,.epoch=27,.action=2,
        .sample={.serial=28156,.health=180,.id=31,.pos={4936.45f,-200.f,2703.f},.time=9.98},
        .trek={.tick=28156,.serial=61603,.remaining=5061.f,.aim={4740.f,-238.f,2707.f}}};
    assert(trek_follow(EN,INFO,aim,&left));
    trek_remember_guest();tick++;
    FieldSample p={.serial=28158,.id=31,.health=180,.time=10.065};
    memcpy(p.pos,goal,sizeof goal);
    TrekHint h=page.trek;h.tick=p.serial;
    for(int i=0;i<=14;i++){
        FieldSample v=p;TrekHint w=h;unsigned epoch=27,act=2;double now=10.091;
        tick=44216;publisher=false;set(EN+0x73e8,40);set(EN+0x73e0,2);
        switch(i){
        case 1:tick++;break;
        case 2:epoch++;break;
        case 3:w.serial++;break;
        case 4:w.tick--;break;
        case 5:act=0;break;
        case 6:now+=.2;break;
        case 7:v.id++;break;
        case 8:set(EN+0x73e8,41);break;
        case 9:set(EN+0x73e0,0x5607);break;
        case 10:v.health=0;break;
        case 11:v.time=9.95;break;
        case 12:publisher=true;break;
        case 13:w.tick=v.serial=28172;break;
        case 14:trek_reset();break;
        }
        memcpy(out,candidate,sizeof out);
        trek_limit_guest(EN,INFO,epoch,v,act,w,now,native,out);
        if(i)assert(!memcmp(out,candidate,sizeof out));
        else{
            float d=trek_span(last,out);
            assert(d>155.97f && d<=156.f && trek_span(out,goal)<34.f);
            assert(trek_span(native,out)<trek_span(native,candidate));
            assert(!memcmp(last,ram+EN+0x40,sizeof last)&&word(INFO+0x370)==180);
            printf("PASS: guest stride %.3f -> %.3f (residual %.3f)\n",
                   trek_span(last,candidate),d,trek_span(out,goal));
        }
    }
    /* A native overshoot is never pulled back to a historical pose. */
    float zero[3]={0},fast[]={197,0,0},closer[]={177,0,0},farther[]={280,0,0};
    assert(!trek_bound_step(zero,fast,closer) && closer[0]==177.f);
    assert(trek_bound_step(zero,fast,farther) && farther[0]==197.f);
    float lateral[]={0,0,100},corners[]={100,90,146};
    assert(trek_bound_step(zero,lateral,corners)&&trek_span(zero,corners)<=156.f);
    float ordinary[]={19,4,2};
    assert(!trek_bound_step(zero,zero,ordinary)&&ordinary[0]==19.f);
    trek_reset();reset();
}
#include "trek/mallow_steps.h"
/* Rebuild each aim from the shipped ground table. Feed the delayed pose
 * only after all eight independent intervals have passed through the
 * real owner update. Do not prefill the estimator with a desired speed. */
static bool mallow_update(unsigned fault){
    reset();trek_reset();tick=mallow_steps[0].f;test_now=10.;
    set(EN+0x73e8,14712);set(EN+0x73e0,2);set(INFO+0x370,1340);
    trek=(Trek){.actor=EN,.info=INFO,.serial=14712,.id=31,.active=true,.cmd=2,
                .start=tick,.progress=tick,.last=tick,.timestamp=test_now};
    memcpy(trek.lastpos,mallow_steps[0].p,12);memcpy(trek.anchor,trek.lastpos,12);
    assert(trek_plan(&trek.path,5,1,trek.lastpos));
    for(unsigned i=1;i<12;i++){
        tick=mallow_steps[i].f;test_now=10.+mallow_steps[i].ms*.001;
        float p[3];memcpy(p,mallow_steps[i].p,12);
        if(fault==14 && i==6)trek.pace=(TrekPace){0};
        if(fault==15 && i==5)test_now+=.015;
        if(i==11){
            if(fault!=14 && fault!=15)assert(trek.pace.count==8);
            TrekRoute legacy=trek.path;
            assert(!trek_long_stride(&legacy,trek.lastpos,p,trek.prior_elapsed,0));
            switch(fault){
                case 1:trek.pace.count=7;break;
                case 2:trek.prior_elapsed=.033;break;
                case 3:trek.prior_elapsed=.42;break;
                case 4:trek.path.aim[2]+=5.f;break;
                case 5:p[1]+=2.f;break;
                case 6:trek.path.direction=-1;break;
                case 7:trek.path.from=4;break;
                case 8:set(EN+0x73e8,14713);break;
                case 9:tick++;break;
                case 10:trek.pace.distance[2]+=4.f;break;
                case 11:trek.path.offset=2.1f;break;
                case 12:test_now+=.16;break;
                case 13:trek.unspent=60;break;
                case 16:trek.path.remaining=510.f;break;
                case 17:trek.path.joined=false;break;
                case 18:trek.elapsed=.13;break;
                case 19:trek.pace.seconds[1]=NAN;break;
                case 20:set(INFO+0x370,0);break;
                case 21:linked=false;break;
                case 22:set(EN+0x73e0,0x6402);break;
                case 23:trek.path.gap=1.1f;break;
                case 24:for(unsigned k=0;k<3;k++)p[k]=trek.lastpos[k]+(p[k]-trek.lastpos[k])*1.06f;break;
                case 25:for(unsigned k=0;k<3;k++)p[k]=trek.lastpos[k]+(p[k]-trek.lastpos[k])*.97f;break;
                case 26:publisher=false;set(EN+0x7420,0);break;
                case 27:trek.path.to=2;break;
                case 28:trek.path.station=TRAVEL_4_S-100.f;break;
            }
        }
        memcpy(ram+EN+0x40,p,12);
        bool accepted=trek_update(EN,INFO);
        assert(!memcmp(ram+EN+0x40,p,12));
        if(i<11){assert(accepted);continue;}
        if(accepted){
            assert(trek.active && trek.path.joined && !trek.path.arrived && !trek.unspent);
            assert(!trek.pace.count && fabsf(trek.path.station-3580.7f)<.2f && trek.path.offset<.5f);
            assert(trek_hint(EN,INFO,196).serial==14712);
        }else assert(!trek.active);
        return accepted;
    }
    return false;
}
int main(void){
    assert(mallow_update(0));
    for(unsigned i=1;i<=28;i++)assert(!mallow_update(i));
    puts("PASS: Mallow native 308.13 stride on measured 5 to 4 sweep and 28 refusals");
    trek_reset();reset();test_now=10.;
    test_first_stride();
    test_bridge_rise();
    test_late_origin();
    test_bank_attack();
    test_swept_steps();
    test_guest_restart();
    test_guest_step();
    test_patrol_restart();
    for(unsigned i=1;i<=4;i++){reset();fail_index=i;trek_init();assert(!trek_enabled);}
    reset();trek_init();assert(trek_enabled);
    for(unsigned i=0;i<10;i++){
        reset();
        switch(i){
        case 0:publisher=false;break;case 1:linked=false;break;case 2:quest=false;break;
        case 3:set(EN+0x7420,0);break;case 4:set(EN+0xb5f4,84);break;case 5:set(INFO+0x370,0);break;
        case 6:single=false;break;case 7:set(EN+0x1054,2);break;case 8:local_page=NULL;break;
        case 9:set(EN,0);break;
        }
        action(100);assert(!trek.active&&actual==100);
    }
    reset();set(INFO+0x230,0x0013ff05);action(61);assert(trek.active&&actual==0);
    reset();set(INFO+0x230,0x0002ff01);action(61);assert(!trek.active&&actual==61);
    reset();set(INFO+0x230,0x00131605);action(100);assert(!trek.active&&actual==20);
    reset();action(7);assert(!trek.active&&actual==7);
    reset();set(EN+0x40,0x7fc00000);action(100);assert(!trek.active&&actual==20);
    reset();action(100);assert(trek.active&&actual==0);native_step(true);
    float dest[3];trek_sample(TREK_TWO,dest);assert(!memcmp(dest,ram+INFO+0x1d0,12));
    for(unsigned i=1;i<TREK_N52;i++){
        tick++;float p[3];trek_sample(travel_52[i].s,p);
        memcpy(ram+EN+0x40,p,12);native_step(false);
        assert(trek.active&&!memcmp(p,ram+EN+0x40,12));
        assert(!memcmp(dest,ram+INFO+0x1d0,12)&&word(INFO+0x370)==720);
        if(trek.path.arrived)break;
    }
    assert(trek.path.arrived && word(INFO+0x1f0)==0);
    action(7);assert(!trek.active && actual==7);
    reset();action(100);native_step(true);tick++;mutate=1;native_step(false);
    assert(word(INFO+0x1d0)==0x41200000);
    reset();action(100);native_step(true);tick++;set(INFO+0x370,0);native_step(false);
    assert(!trek.active&&!word(INFO+0x370));
    reset();action(100);native_step(true);tick++;set(EN+0x73e8,443);native_step(false);
    assert(!trek.active);
    reset();action(100);native_step(true);tick++;set(INFO+0x208,INFO+0x1e0);native_step(false);
    assert(!trek.active);
    reset();action(100);native_step(true);
    for(int i=0;i<44;i++){tick++;native_step(false);}assert(!trek.active);
    reset();action(100);native_step(true);tick++;memcpy(ram+EN+0x40,dest,12);native_step(false);
    assert(!trek.active && !trek.path.arrived);
    reset();action(100);native_step(true);
    page=(TestPage){.version=2,.epoch=42,.action=2,.sample={.serial=3,.time=9.98,.id=31,.health=720}};
    memcpy(page.sample.pos,ram+EN+0x40,12);
    page.trek=trek_hint(EN,INFO,3);assert(page.trek.tick==3);
    publisher=false;set(EN+0x7420,0);trek.active=false;trek_init();assert(trek_enabled);
    float aim[3],remaining=0.f;
    assert(trek_follow(EN,INFO,aim,&remaining)&&remaining==620.f);
    native_step(false);memcpy(&remaining,ram+INFO+0x1f0,4);assert(remaining==620.f);
    assert(!memcmp(ram+INFO+0x1d0,dest,12));
    assert(!memcmp(ram+EN+0x40,page.sample.pos,12));
    TestPage good=page;
    for(unsigned i=0;i<10;i++){
        page=good;
        switch(i){
        case 0:page.version=3;break;case 1:page.sample.time=9.5;break;
        case 2:page.sample.time=10.01;break;case 3:page.sample.id++;break;
        case 4:page.sample.pos[0]+=900;break;case 5:page.trek.tick++;break;
        case 6:page.trek.serial++;break;case 7:page.action=0;break;
        case 8:page.sample.health=0;break;case 9:page.trek.aim[0]=NAN;break;
        }
        assert(!trek_follow(EN,INFO,aim,&remaining));
    }
    page=good;set(EN+0x73e0,0);assert(!trek_follow(EN,INFO,aim,&remaining));
    reset();
    float launch[3]={30608.57f,745.09f,-17794.92f},terminal[3]={187.79f,-333.04f,2239.24f};
    memcpy(ram+EN+0x40,launch,12);memcpy(ram+INFO+0x1d0,terminal,12);
    action(100);assert(trek.active && trek.path.from==5 && trek.path.to==1);
    /* A hunter interrupted the first patrol in 1. Only the real escape
       request can turn that incomplete run into a homeward journey. */
    trek_release("native-action");
    assert(trek_destination(EN,INFO,1,1,false)==1);
    assert(trek_destination(EN,INFO,1,1,true)==5);
    assert(trek_destination(EN+4,INFO,1,1,true)==1);
    assert(trek_destination(EN,INFO,1,4,true)==4);
    float arrival[3];trek_sample(TREK_ONE,arrival);
    memcpy(ram+EN+0x40,arrival,12);set(INFO+0x370,54);
    action(100);assert(trek.active && trek.path.direction==-1 && trek.path.to==5);
    native_step(true);
    for(unsigned i=TREK_N-1;i-->0;){
        tick++;float p[3];trek_sample(trek_point(i).s,p);
        memcpy(ram+EN+0x40,p,12);native_step(false);
        assert(trek.active&&!memcmp(p,ram+EN+0x40,12));
        assert(!memcmp(terminal,ram+INFO+0x1d0,12)&&word(INFO+0x370)==54);
        if(trek.path.arrived)break;
    }
    assert(trek.path.arrived && word(INFO+0x1f0)==0);
    trek_reset();assert(!trek.active && !trek.actor);
    assert(trek_destination(EN,INFO,1,1,true)==1);
    reset();memcpy(ram+INFO+0x1d0,terminal,12);set(INFO+0x230,0x13ff05);
    action(61);assert(trek.active && trek.path.to==1);
    trek.path.arrived=true;trek_release("native-action");
    float west[3]={-357.f,-329.f,2215.f};memcpy(ram+EN+0x40,west,12);
    action(61);assert(trek.active && trek.path.to==5 && trek.path.direction==-1);
    /* A slow frame broke an actual 5 -> 1 run just after station 4.
       A fresh 4 -> 1 request must retain the observed Area 5 origin. */
    reset();set(INFO+0x230,0x13ff05);memcpy(ram+INFO+0x1d0,terminal,12);
    action(61);native_step(true);
    float middle[3];trek_sample(TRAVEL_4_S+290.f,middle);
    memcpy(ram+EN+0x40,middle,12);tick++;native_step(false);
    assert(!trek.active && trek.retry && trek.away);
    tick+=12;action(61);
    assert(trek.active && trek.away && trek.path.from==4);
    trek.path.arrived=true;trek_release("native-action");
    memcpy(ram+EN+0x40,west,12);action(61);
    assert(trek.path.to==5 && trek.active && trek.away);
    memcpy(ram+EN+0x40,middle,12);tick++;native_step(false);
    assert(!trek.active && trek.retry);
    assert(trek_destination(EN,INFO,4,1,false)==5);
    tick+=91;assert(trek_destination(EN,INFO,4,1,false)==1);
    trek_reset();action(61);assert(trek.active && !trek.away);
    trek.path.arrived=true;trek_release("native-action");
    assert(trek_destination(EN,INFO,1,1,false)==1);
    /* Measured owner at frame 9625 and its reciprocal approach. */
    float low[3]={1688.53f,-358.63f,2444.64f};
    assert(trek_lower_floor(46010.f,0.f,-338.63f,-358.63f));
    assert(!trek_lower_floor(45100.f,0.f,-338.63f,-358.63f));
    assert(!trek_lower_floor(46010.f,0.f,-338.63f,-361.f));
    assert(!trek_lower_floor(46010.f,0.f,-338.63f,-318.63f));
    assert(!trek_lower_floor(46010.f,7.f,-338.63f,-358.63f));
    assert(!trek_lower_floor(46010.f,0.f,-335.63f,-358.63f));
    TrekRoute lr={.station=45957.f,.joined=true,.direction=1,.finish=TREK_ONE};
    assert(trek_advance(&lr,low) && lr.offset<1.f && fabsf(lr.gap+20.f)<.1f);
    for(int sign=-1;sign<=1;sign+=2){
        for(int i=0;i<=15;i++){
            float s=sign<0?46280-i*40.f:45680+i*40.f;
            trek_sample(s,low);low[1]=-358.63f;
            lr=(TrekRoute){.station=s-sign*45.f,.joined=true,.direction=sign,.finish=sign<0?0.f:TREK_ONE};
            assert(trek_advance(&lr,low) && fabsf(lr.station-s)<1.f && lr.offset<1.f);
        }
    }
    /* The host had just moved into 2 on this real retreat. Check
       the whole native step, including the path between observations. */
    float prev[3]={8381.35f,130.16f,2552.26f},next[3]={8546.33f,117.43f,2552.26f};
    assert(trek_plan(&lr,1,5,prev));
    TrekRoute before=lr;
    assert(trek_long_stride(&lr,prev,next,0.,0.) && lr.station<before.station-160.f);
    assert(trek_advance(&lr,next) && lr.remaining<before.remaining);
    for(int i=0;i<7;i++){
        lr=before;float bad[3];memcpy(bad,next,sizeof bad);
        switch(i){
        case 0:bad[2]+=14.f;break;
        case 1:bad[0]+=100.f;break;
        case 2:bad[1]+=20.f;break;
        case 3:lr.joined=false;break;
        case 4:lr.direction=1;break;
        case 5:lr.remaining=220.f;break;
        case 6:lr.offset=11.f;break;
        }
        float station=lr.station;
        assert(!trek_long_stride(&lr,prev,bad,0.,0.) && lr.station==station);
    }
    reset();set(INFO+0x230,0x13ff05);memcpy(ram+INFO+0x1d0,terminal,12);
    action(61);trek_release("native-action");
    set(INFO+0x230,0x16ff05);
    float first_escape[3]={3373.18f,-274.11f,4312.93f};
    memcpy(ram+EN+0x40,first_escape,12);action(100);
    assert(trek.active && trek.path.to==5);trek_release("native-action");
    tick+=2398;
    assert(trek_destination(EN,INFO,1,1,false)==1);
    assert(trek_destination(EN,INFO,1,1,true)==5);
    assert(trek_destination(EN,INFO,2,1,true)==1);
    float second_escape[3]={3624.51f,-260.67f,4117.13f};
    memcpy(ram+EN+0x40,second_escape,12);set(INFO+0x370,645);action(100);
    assert(trek.active && trek.path.to==5 && trek.path.direction==-1);
    trek.path.arrived=true;trek_release("native-action");
    assert(trek_destination(EN,INFO,1,1,true)==1);
    assert(!trek.away);
    /* Reject a skipped update, even when both end points are valid. */
    reset();memcpy(ram+EN+0x40,prev,12);
    float home[3];trek_sample(0,home);memcpy(ram+INFO+0x1d0,home,12);
    action(100);assert(trek.active && trek.path.to==5);
    memcpy(ram+EN+0x40,next,12);tick+=2;
    assert(!trek_update(EN,INFO) && !trek.active);
    /* Another paired hunt, in the live order. A departure on a
       different shelf must fail safely. A later, ordinary request at
       the new feet must be free to take the complete path. */
    reset();set(INFO+0x230,0x13ff05);memcpy(ram+INFO+0x1d0,terminal,12);
    action(61);trek_release("native-action");set(INFO+0x230,0x16ff05);
    float shelf[]={4421.96f,-227.33f,3519.38f},drop[]={4373.11f,-298.76f,3471.57f};
    memcpy(ram+EN+0x40,shelf,12);set(INFO+0x370,787);action(100);
    assert(trek.active && trek.path.to==5);native_step(true);
    memcpy(ram+EN+0x40,drop,12);tick++;native_step(false);
    assert(!trek.active && !trek.path.arrived && trek.away);
    float retry[]={4166.96f,-240.30f,3613.53f};
    memcpy(ram+EN+0x40,retry,12);set(INFO+0x370,608);tick+=3934;action(100);
    assert(trek.active && trek.path.to==5 && trek.path.direction==-1);
    assert(word(INFO+0x370)==608 && !memcmp(ram+EN+0x40,retry,12));
    /* A real sequence from Area 4. Only the delayed, centered native
       stride can continue. No extra game positions are invented. */
    float sage_path[][3]={
        {28385.25f,399.37f,3472.66f},{28322.71f,411.96f,3514.35f},
        {28269.13f,422.75f,3550.04f},{28038.87f,469.09f,3703.32f}
    };
    for(int trial=0;trial<9;trial++){
        reset();test_now=10.;memcpy(ram+EN+0x40,sage_path[0],12);
        memcpy(ram+INFO+0x1d0,terminal,12);action(100);
        assert(trek.active && trek.path.joined);native_step(true);
        for(int j=1;j<=3;j++){
            float foot[3];memcpy(foot,sage_path[j],12);tick++;
            double interval=j==1?.413:j==2?.035:.047;
            if(j==1 && trial==1)interval=.033;
            if(j==1 && trial==2)interval=.189;
            if(j==1 && trial==3)interval=1.25;
            if(j==2 && trial==4)tick++;
            if(j==2 && trial==5)interval=-.056;
            if(j==3 && trial==6)foot[2]+=23.f;
            if(j==3 && trial==7)foot[1]-=50.f;
            if(j==3 && trial==8)tick++;
            test_now+=interval;
            memcpy(ram+EN+0x40,foot,12);native_step(false);
            assert(!memcmp(ram+EN+0x40,foot,12));
            if(j<3)assert(trek.active);
        }
        assert(trek.active==(trial==0));
        if(!trial)assert(trek.path.station>19200 && trek.path.station<19230);
    }
    reset();trek_reset();test_now=10.;
    set(INFO+0x370,193);set(INFO+0x374,1220);
    set(EN+0x1068,1<<13);set(EN+0x1408,0);
    unsigned char saved[sizeof ram];memcpy(saved,ram,sizeof saved);
    trek_observe(EN,INFO,true);assert(!observed.en);
    trace=true;trek_observe(EN,INFO,true);
    assert(observed.en==EN && observed.ground_bit && !observed.force &&
           observed.hp==193 && observed.max_hp==1220 && !memcmp(saved,ram,sizeof ram));
    tick++;trek_observe(EN,INFO,false);assert(observed.frame==tick-1);
    tick++;trek_observe(EN,INFO,true);assert(observed.frame==tick);
    set(EN+0x1068,0);set(EN+0x1408,1<<10);tick++;
    trek_observe(EN,INFO,false);assert(observed.force && !observed.ground_bit && observed.frame==tick);
    trace=false;trek_reset();assert(!observed.frame);
    const unsigned recover[]={10500,10503,10513,10627,10841};
    for(unsigned j=0;j<sizeof recover/sizeof *recover;j++){
        unsigned f=recover[j];
        assert(aloe_update(f,0));
        assert(!aloe_update(f,1));
        assert(!aloe_update(f,4));
        assert(!aloe_update(f,5));
        assert(!aloe_update(f,6));
    }
    assert(!aloe_update(10500,2));
    assert(!aloe_update(10513,3) && !aloe_update(10513,7));
    assert(!aloe_update(10509,0) && !aloe_update(10528,0));
    assert(!aloe_update(10663,0) && !aloe_update(10767,0));
    puts("PASS: one split stall, capped lag, recentering, grade, serial and sweep guards");
    puts("PASS: read-only health and state observations, distinct override, reset");
    puts("PASS: 276.61-unit native stall recovery and timing/terrain refusals");
    puts("PASS: shelf rejection and subsequent 608 HP retry");
    puts("PASS: delayed native step, invalid sweep, post-combat retreat reselection");
    puts("PASS: measured Area 1 lower support in both directions and out-of-band refusals");
    puts("PASS: no phantom home, same-actor route history, bounded reverse retry");
    puts("PASS: patrol return, low-HP escape direction, reverse traversal and quest reset");
    puts("PASS: arrival selection, paired run, stale data, interrupted motion");
    puts("PASS: native delegation, owner guards, route, retarget, death, serial, slot, stall, discontinuity");
    return 0;
}
