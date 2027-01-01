// SPDX-License-Identifier: GPL-3.0-or-later
// Offline fixture. No game or save is opened. Run in a scratch directory.
#include <assert.h>
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mmsystem.h>
#undef ReadProcessMemory
#define ReadProcessMemory read_fixture
#define PlaySoundA record_sound
static ULONGLONG test_clock=10000;
#define GetTickCount64() test_clock
static BOOL WINAPI read_fixture(HANDLE,LPCVOID,LPVOID,SIZE_T,SIZE_T *);
static BOOL WINAPI record_sound(LPCSTR,HMODULE,DWORD);
#include "feedback.c"

static Draw local;
static int strikes;
static unsigned hp=100,energy=0x44160000;
static bool in_party;
static unsigned extras,observer_area;
static uint32_t *fixture_hp;
static uint32_t remote_yaw,remote_drawn,actor_area=4;
static float remote_pos[3];
static uint32_t remote_hp=100,remote_group=16,remote_air,remote_action=2;
static const float contact_point[3]={303.f,85.f,-125.f};
static float monster_pos[3]={300.f,60.f,-150.f};
static uint32_t test_area=4;
static uint32_t gear=26|(26<<16),slot;
static BOOL WINAPI read_fixture(HANDLE handle,LPCVOID addr,LPVOID out,SIZE_T n,SIZE_T *got){
    (void)handle;
    uint32_t a=(uint32_t)(uintptr_t)addr,v=0;
    if(in_party && a==0x8100040){
        assert(n==12);memcpy(out,remote_pos,n);
    }else if(a==0x8100000){
        assert(n==sizeof contact_point);memcpy(out,contact_point,n);
    }else if(a==0x8300040){
        assert(n==12);memcpy(out,monster_pos,n);
    }else if(a==0x02fd5000+172984+396*slot){
        assert(n==sizeof local);memcpy(out,&local,n);
    }else{
        assert(n==4);
        if(in_party && a==0x1a8ad90)v=0x500000;
        else if(in_party && a==0x5000a4)v=0x600000;
        else if(in_party && a==0x600008)v=10101;
        else if(in_party && a==0x400024 && extras)v=0x8800000;
        else if(in_party && a==0x400028 && extras>1)v=0x8900000;
        else if(in_party && a==0x8001054 && observer_area)v=observer_area;
        else if(in_party && a==0x400020)v=0x8100000;
        else if(in_party && a==0x81013c4)v=0x9100000;
        else if(in_party && a==0x81013d6)v=remote_hp;
        else if(in_party && a==0x8100fec)v=remote_yaw;
        else if(in_party && a==0x810114c)v=remote_drawn;
        else if(in_party && a==0x8102506)v=remote_group;
        else if(in_party && a==0x810250a)v=remote_action;
        else if(in_party && a==0x8102505)v=remote_air;
        else if(in_party && a==0x910001c)v=26|(5<<16);
        else if(in_party && a==0x8200010)v=1;
        else if(in_party && a==0x820006d)v=1;
        else if(in_party && a==0x820000c)v=0x8400000;
        else if(in_party && a==0x8400000)v=0x1961870;
        else if(in_party && a==0x840136c)v=0x8201000;
        else if(in_party && a==0x820100c)v=0x8100000;
        else if(in_party && a==0x8200070)v=0x8100000;
        else if(in_party && a==0x8301428)v=0x8500000;
        else if(in_party && a==0x1a51fe0)v=0x8600000;
        else if(in_party && a==0x860001c)v=0x8300000;
        else if(in_party && a==0x830b5f4)v=85;
        else if(in_party && a==0x8301054)v=test_area;
        else if(in_party && (a==0x8001054 || a==0x8101054))v=actor_area;
        else if(in_party && a==0x85001b6)v=62;
        else if(in_party && a==0x8500370 && fixture_hp)v=*fixture_hp;
        else if(a==0x1a8ca48)v=0x300000;
        else if(a==0x1a85b58)v=0x400000;
        else if(a==0x300030)v=slot;
        else if(a==0x40001c+4*slot)v=0x8000000;
        else if(a==0x80013c4)v=0x9000000;
        else if(a==0x900001c)v=gear;
        else if(a==0x80013d6)v=hp;
        else if(a==0x80013e0)v=energy;
        else return FALSE;
        memcpy(out,&v,n);
    }
    *got=n;return TRUE;
}
static BOOL WINAPI record_sound(LPCSTR data,HMODULE module,DWORD flags){
    (void)module;
    assert(data==(LPCSTR)&chime && (flags&SND_ASYNC));strikes++;return TRUE;
}
static bool settings(const char *key,char *out,size_t cap){
    assert(!strcmp(key,"Volume"));snprintf(out,cap,"100");return true;
}
static unsigned sparks;
static void count_spark(Cpu *c,uint32_t addr){
    assert(c && addr==SPARK);
    sparks++;
}
static void test_remote_spark(void){
    Cpu c={0};
    in_party=true;game.mgr=0x400000;game.actor=0x8000000;
    Contact contact={1,5,62,0x8200000,0x8300000};
    game.me=0;
    next_handler=count_spark;
    c.r[1]=contact.at;c.r[2]=0x8100000;
    on_spark(&c); // Outside a Greatarrow collision.
    assert(sparks==1);
    current=&contact;
    on_spark(&c);
    RemoteShot *shot=shot_entry(&sources[1],5);
    assert(sparks==1 && shot->predicted && !shot->consumed);
    assert(shot->predicted_target==62 && !memcmp(shot->point,contact_point,sizeof contact_point));
    shot->confirmed=true;shot->contact_area=4;shot->target=61;
    on_spark(&c);
    assert(sparks==1 && !shot->consumed);
    shot->target=62;
    on_spark(&c);on_spark(&c);
    assert(sparks==2 && shot->consumed);
    contact.number=9; // Reuse of the same ring entry must lose the old confirmation.
    on_spark(&c);
    assert(sparks==2 && !shot->confirmed && !shot->consumed);
    c.r[1]++;
    on_spark(&c);
    assert(sparks==3);
    current=NULL;
    next_handler=NULL;
    puts("PASS: remote spark blocked on miss, wrong target, duplicate and slot reuse. Matching and unrelated sparks passed.");
}
static bool yes(void){return true;}
static bool no(void){return false;}
static unsigned dust_calls, sound_calls;
static unsigned hit_calls;
static void hit_stub(Cpu *c,uint32_t addr){
    if(addr==SPARK){count_spark(c,addr);return;}
    assert(addr==HIT_TEST && current && current->number==13 && current->slot==1);
    hit_calls++;
    assert(bow(1)->records[0].power.motion==210);
    on_spark(c);
}
static void update_stub(Cpu *c,uint32_t addr){
    assert(c->r[0]==0x8100000 && addr==UPDATE);
}
static void effect_stub(Cpu *c,uint32_t addr){
    assert(c->r[0]==0x8100000);
    assert(!memcmp((void*)(uintptr_t)(0x10000000000ull+c->r[2]),contact_point,12));
    if(addr==GB_BASE+native_map->dirt){assert(c->r[1]==2801);dust_calls++;}
    else {assert(addr==GB_BASE+native_map->sound && c->r[1]==6);sound_calls++;}
    memset(c,0xcc,sizeof *c); // Presentations must restore the caller's context.
}
static unsigned commits;
static bool decline;
static void commit_stub(Cpu *c,uint32_t addr){
    assert(addr==COMMIT_ACTION);
    ++commits;
    Bow *b=bow(1);
    if(!decline && c->r[0]==b->actor && c->r[1]==16 && c->r[2]==2 && !b->phase)
        b->phase=1;
}
static void test_overlap(void){
    Bow *b=bow(1);
    Bow original=*b;
    Cpu c={0};
    c.r[0]=b->actor;c.r[1]=16;c.r[2]=2;
    next_handler=commit_stub;
    for(unsigned i=0;i<11;i++){
        *b=original;b->phase=4;b->tick=15;b->launched=1;
        c.r[0]=b->actor;c.r[2]=2;
        remote_hp=100;remote_group=16;remote_air=0;decline=false;
        uint64_t seen=sources[1].seen;
        switch(i){
            case 1: c.r[0]=game.actor;break;
            case 2: c.r[2]=12;break;
            case 3: b->launched=0;break;
            case 4: remote_group=64;break;
            case 5: remote_hp=0;break;
            case 6: remote_air=2;break;
            case 7: sources[1].seen=test_clock-LINK_TTL;break;
            case 8: b->phase=2;break;
            case 9: decline=true;break;
            case 10: b->records[(b->count-1)&3].shell=0;break;
        }
        Bow expected=*b;
        if(!i){expected.phase=1;expected.tick=0;}
        commit_action(&c);
        assert(commits==i+1 && !memcmp(b,&expected,sizeof expected));
        sources[1].seen=seen;
    }
    *b=original;
    puts("PASS: overlapping remote draw accepted once, shooter and interrupted or unlaunched actions preserved.");
}
static unsigned retries;
static void landing_stub(Cpu *c,uint32_t addr){
    assert(addr==SET_ACTION && c->r[0]==bow(1)->actor && c->r[1]==16 && c->r[2]==2 && !c->r[3]);
    ++retries;bow(1)->phase=1;c->r[0]=0;
}
static void test_landing_retry(void){
    Bow *b=bow(1),original=*b;
    Source *s=sources+1,saved=*s;
    invoke=landing_stub;
    for(unsigned n=0;n<11;n++){
        *b=original;*s=saved;
        b->phase=0;b->count=13;b->records[0].shell=1;
        s->keyed=true;s->cursor=s->latest=s->bound=s->count=13;s->seen=test_clock;
        remote_group=16;remote_action=22;remote_air=2;remote_hp=100;
        Cpu c={0};c.r[0]=b->actor;c.r[1]=16;c.r[2]=2;
        decline=n!=1;
        if(n==2)remote_action=12;
        if(n==3)c.r[0]=game.actor;
        if(n==4)remote_air=0;
        commit_action(&c);
        assert(!!s->landing_request==(n==0 || n>=5));
        Cpu before=c;
        retry_landing(&c,1,b,s,test_clock+100);
        remote_group=1;remote_action=0;remote_air=0;
        switch(n){
            case 5:remote_group=64;break;
            case 6:remote_hp=0;break;
            case 7:s->landing_area++;break;
            case 8:s->latest++;break;
            case 9:b->count++;break;
        }
        retry_landing(&c,1,b,s,test_clock+(n==10?1200:570));
        remote_group=1;remote_hp=100;
        retry_landing(&c,1,b,s,test_clock+1300);
        assert(!s->landing_request && retries==1 && !memcmp(&c,&before,sizeof c));
    }
    *b=original;*s=saved;decline=false;remote_group=16;remote_action=2;invoke=effect_stub;
    puts("PASS: rejected jumping-shot replant retried once at idle, stale and interrupted requests dropped.");
}
static void test_draw_sync(void){
    // Observer draw ticks sampled at the four missed releases in salvo1.
    const unsigned ticks[]={91,93,115,116};
    for(unsigned n=0;n<4;n++){
        Bow b={.actor=0x8100000,.phase=2,.tick=ticks[n],.count=3,.plant_yaw=123};
        Source s={.actor=b.actor,.quest=10101,.family=5,.session=7,.slot=1,
                  .count=3,.keyed=true,.cursor=3,.latest=3,.seen=test_clock};
        uint32_t key=release_key(&b);
        sync_draw(1,&b,&s,test_clock);
        assert(b.phase==2 && !b.queued_release);
        ShotMessage m={.magic=SHOT_MAGIC,.session=7,.quest=10101,.slot=1,
            .family=5,.power={165,32,0},.kind=LINK_STATE,.target=key,.sequence=1,.shot=4};
        assert(accept_message(&s,&m,0,10101,b.actor,5,3,test_clock));
        for(unsigned k=0;k<9;k++){
            Bow copy=b;Source peer=s;
            unsigned i=1;
            switch(k){
                case 0: i=0;break;
                case 1: remote_group=64;break;
                case 2: copy.plant_yaw++;break;
                case 3: copy.tick=12;break;
                case 4: copy.launched=1;break;
                case 5: peer.pending[4].queued-=1200;break;
                case 6: peer.drawing=0;break;
                case 7: peer.before_draw=4;break;
                case 8: peer.cursor=4;break;
            }
            sync_draw(i,&copy,&peer,test_clock);
            assert(copy.phase==2 && !copy.queued_release);
            remote_group=16;
        }
        sync_draw(1,&b,&s,test_clock);
        assert(b.phase==3 && b.queued_release && b.tick==0 && b.count==3);
        b.queued_release=0;
        sync_draw(1,&b,&s,test_clock);
        assert(!b.queued_release);
        s.count=4;
        RemoteShot *a=shot_entry(&s,4);a->plant=key;
        assert(bind_plant(&s,test_clock)==a && a->owner==4);
        assert(!bind_plant(&s,test_clock) && !a->confirmed);
    }
    puts("PASS: four late draws, once per plant, no action on stale, wrong, interrupted or local draws.");
}
static void test_guest_tempo(void){
    // The first three are the observed slow draws on release 1. For 2 and
    // 4 the old observer was still drawing when the next plant arrived.
    const unsigned ticks[]={33,43,19,31,24,50,88};
    for(unsigned n=0;n<sizeof ticks/sizeof ticks[0];n++){
        Bow b={.actor=0x8100000,.phase=2,.tick=ticks[n],.count=8,
               .anchor={-2399.03f,0,1076.52f},.plant_yaw=59505};
        Source s={.actor=b.actor,.quest=10101,.family=5,.session=7,.slot=1,
                  .count=8,.keyed=true,.cursor=8,.latest=8,.seen=test_clock,.bound=8};
        sync_draw(1,&b,&s,test_clock);
        PlantOrigin origin=bow_origin(&b);
        if(n==6){origin.x=-2403.56f;origin.z=1083.46f;}
        ShotMessage m={.magic=SHOT_MAGIC,.session=7,.quest=10101,.slot=1,
            .family=5,.power={165,32,0},.kind=LINK_STATE,.sequence=1,.shot=9,
            .target=plant_key(origin.x,origin.z,origin.yaw,origin.area)};
        assert(accept_message(&s,&m,0,10101,b.actor,5,8,test_clock));
        m.kind=LINK_ORIGIN;m.sequence=2;
        memcpy(&m.power,&origin,sizeof origin);
        ShotMessage bad=m;
        bad.target^=1;
        assert(!accept_message(&s,&bad,0,10101,b.actor,5,8,test_clock));
        assert(accept_message(&s,&m,0,10101,b.actor,5,8,test_clock));
        assert(!accept_message(&s,&m,0,10101,b.actor,5,8,test_clock));
        for(int k=0;k<6;k++){
            Bow copy=b;Source peer=s;
            unsigned i=1;
            switch(k){
                case 0: i=0;break;
                case 1: copy.anchor[0]+=20;break;
                case 2: copy.plant_yaw++;break;
                case 3: peer.before_draw=9;break;
                case 4: peer.pending[9].queued-=1200;break;
                case 5: copy.phase=1;break;
            }
            sync_draw(i,&copy,&peer,test_clock);
            assert(!copy.queued_release);
        }
        sync_draw(1,&b,&s,test_clock);
        assert(b.queued_release && b.phase==3 && b.count==8);
        b.queued_release=0;
        sync_draw(1,&b,&s,test_clock);
        assert(!b.queued_release);
        s.count=9;
        RemoteShot *a=shot_entry(&s,9);
        a->origin=bow_origin(&b);a->launched_at=test_clock;a->before_draw=s.before_draw;
        a->plant=release_key(&b);
        if(n==6){
            assert(a->plant!=m.target);
            for(int k=0;k<6;k++){
                Source copy=s;
                RemoteShot *r=shot_entry(&copy,9);
                switch(k){
                    case 0:r->origin.area++;break;
                    case 1:r->origin.yaw++;break;
                    case 2:r->origin.x+=20;break;
                    case 3:r->before_draw--;break;
                    case 4:r->launched_at-=1200;break;
                    case 5:copy.latest++;break;
                }
                assert(!bind_plant(&copy,test_clock));
            }
        }
        assert(bind_plant(&s,test_clock)==a && a->owner==9 && a->plant==m.target);
        assert(!bind_plant(&s,test_clock));
    }
    puts("PASS: slow observer draws, consecutive releases and bounded drift. No cross-plant or duplicate binding.");
}
static ShotMessage outgoing;
static void capture_point(const void *data,uint32_t len){
    assert(len==sizeof outgoing);
    memcpy(&outgoing,data,len);
}
// Observer samples from network-review-rc2 and network-review-hp2, in ms.
static void test_backlog(void){
    static const struct {
        unsigned shot,yaw,key,previous;
        uint64_t queued,launched,now;
        float from[3],to[3];
    } cases[]={
        {9,364,492143752,1158276278,1774238765,1774240593,1774248703,
         {-1190.7406f,4.46484375f,-1657.22168f},{-1186.57788f,15.7421875f,-1538.01294f}},
        {10,24940,254926460,3952154526u,1774283281,1774293625,1774295500,
         {-959.01947f,-21.646484375f,-1828.04089f},{-926.472473f,-23.630859375f,-1862.94275f}},
        {2,33132,3413564174u,479104454,1804496359,1804482968,1804500359,
         {-861.570923f,28.427734f,-3983.29028f},{-44.422039f,28.267578f,-3831.45337f}},
        {2,49516,937526816,1527527687,1804498109,1804481640,1804501531,
         {-813.3533325f,26.785156f,-3862.00317f},{-1455.68103f,27.40039f,-3606.7229f}}
    };
    Bow *b=bow(1),saved=*b;
    actor_area=5;
    invoke=landing_stub;
    for(unsigned k=0;k<sizeof cases/sizeof cases[0];k++){
        unsigned n=cases[k].shot;
        uint64_t now=cases[k].now;
        *b=(Bow){.actor=0x8100000,.count=n-1,.plant_yaw=cases[k].yaw};
        b->records[(n-2)&3].shell=0x8400000;
        memcpy(b->anchor,cases[k].from,12);
        if(k>=2)b->plant_yaw=k==2?57703:49518;
        assert(release_key(b)==cases[k].previous);
        b->plant_yaw=cases[k].yaw;
        Source s={.actor=b->actor,.quest=10101,.family=5,.session=7,.slot=1,
                  .count=n-1,.keyed=true,.cursor=n-1,.latest=n-1,.bound=n-1,.seen=cases[k].queued};
        RemoteShot *last=shot_entry(&s,n-1);
        last->owner=n-1;last->plant=cases[k].previous;
        ShotMessage m={.magic=SHOT_MAGIC,.session=7,.quest=10101,.slot=1,.family=5,
            .power={165,32,0},.kind=LINK_STATE,.target=cases[k].key,.sequence=1,.shot=n};
        assert(accept_message(&s,&m,0,10101,b->actor,5,n-1,cases[k].queued));
        memcpy(remote_pos,cases[k].to,12);
        remote_yaw=cases[k].yaw;
        PlantOrigin origin={remote_pos[0],remote_pos[2],(uint16_t)remote_yaw,5,1};
        m.kind=LINK_ORIGIN;m.sequence++;
        memcpy(&m.power,&origin,sizeof origin);
        assert(accept_message(&s,&m,0,10101,b->actor,5,n-1,cases[k].queued));
        s.seen=now;last->launched_at=cases[k].launched;
        if(k==1){
            Cpu c={0};c.r[0]=37;
            Cpu before=c;
            remote_action=12;remote_drawn=1;retries=0;
            for(unsigned j=0;j<12;j++){
                Source copy=s;
                PendingShot *p=&copy.pending[n%LINK_AHEAD];
                switch(j){
                    case 0: remote_group=64;break;
                    case 1: remote_air=2;break;
                    case 2: remote_drawn=0;break;
                    case 3: remote_yaw++;break;
                    case 4: actor_area=4;break;
                    case 5: remote_pos[0]+=1.f;break;
                    case 6: p->queued=now-LINK_WAIT;break;
                    case 7: p->plant=last->plant;break;
                    case 8: copy.cursor--;break;
                    case 9: by_owner(&copy,n-1)->launched_at=now-3000;break;
                    case 10: copy.retried_plant=n;break;
                    case 11: break;
                }
                retry_replant(&c,j==11?0:1,b,&copy,now);
                assert(!retries && !b->phase);
                remote_group=16;remote_air=0;remote_drawn=1;actor_area=5;
                remote_yaw=cases[k].yaw;remote_pos[0]=origin.x;
            }
            retry_replant(&c,1,b,&s,now);
            assert(retries==1 && b->phase==1 && !memcmp(&before,&c,sizeof c));
            b->phase=0;
            retry_replant(&c,1,b,&s,now);
            assert(retries==1 && !b->phase);
            b->phase=1;
        }else b->phase=2;
        remote_action=2;
        memcpy(b->anchor,remote_pos,12);
        assert(release_key(b)==cases[k].key);
        if(k>=2){
            b->phase=1;
            s.seen=now-600;
            sync_draw(1,b,&s,now-600);
            assert(s.before_draw==n && b->phase==1 && !b->queued_release);
            b->phase=2;
            for(unsigned j=0;j<12;j++){
                Source copy=s;Bow pose=*b;
                switch(j){
                    case 0: pose.phase=0;break;
                    case 1: copy.before_draw--;break;
                    case 2: pose.anchor[0]+=.01f;break;
                    case 3: pose.plant_yaw++;break;
                    case 4: copy.pending[n].queued=now-LINK_WAIT;break;
                    case 5: copy.replayed=n;break;
                    case 6: remote_group=64;break;
                    case 7: copy.seen=now-LINK_TTL;break;
                    case 8: copy.pending[n].origin.version=0;break;
                    case 9: copy.bound=0;break;
                    case 10: by_owner(&copy,n-1)->plant=cases[k].key;break;
                    case 11: break;
                }
                sync_draw(j==11?0:1,&pose,&copy,now);
                assert(!pose.queued_release && !pose.launched && pose.count==1);
                remote_group=16;
            }
        }
        sync_draw(1,b,&s,now);
        assert(b->phase==3 && !b->tick && b->queued_release && s.replayed==n);
        assert(!memcmp(b->anchor,remote_pos,12) && b->count==n-1 && s.cursor==n-1);
        b->tick=1;
        sync_draw(1,b,&s,now+1);
        assert(b->tick==1);
        s.count=++b->count;
        RemoteShot *next=shot_entry(&s,n);
        next->plant=release_key(b);
        assert(bind_plant(&s,now+2)==next && next->owner==n && !next->confirmed);
        assert(!bind_plant(&s,now+3) && s.cursor==n);
    }
    *b=saved;actor_area=4;remote_drawn=remote_yaw=0;invoke=effect_stub;
    puts("PASS: queued draw 9 and aimed-idle replant 10, single binding and retry guards");
    puts("PASS: both HP trial second shots before draw, exact native pose, once only, no idle retry");
}

static void original_roll(Cpu *c,uint32_t address){
    assert(address==FLIGHT_ROLL);
    c->r[0]=17;
}
static void test_roll(Bow *b){
    Cpu c={0};
    void (*next)(Cpu *,uint32_t)=next_handler;
    next_handler=original_roll;
    c.r[2]=7; // Already in flight. Only the drag and lateral rolls apply.
    c.r[3]=0x3045;
    c.r[0]=0x8400000;flight_roll(&c);assert(c.r[0]==0x8000);
    c.r[3]=0x147f;
    c.r[0]=0x8400000;flight_roll(&c);assert(c.r[0]==8000);
    c.r[0]=0x8400004;flight_roll(&c);assert(c.r[0]==17);
    c.r[3]=0x3121;
    c.r[0]=0x8400000;flight_roll(&c);assert(c.r[0]==17);
    c.r[3]=0x147f;
    linked=false;
    c.r[0]=0x8400000;flight_roll(&c);assert(c.r[0]==17);
    linked=true;
    unsigned count=b->count;b->count=0;
    c.r[0]=0x8400000;flight_roll(&c);assert(c.r[0]==17);
    b->count=count;
    next_handler=next;
    puts("PASS: multiplayer Greatarrow rolls, unrelated rolls, inactive link and unknown shell");
}
static void test_placement(Cpu *c){
    Bow *b=bow(1);
    // The preceding gap test bound owner 12 to native 11.
    assert(b->count==11);
    Source *s=&sources[1];
    next_handler=update_stub;
    send_aux=capture_point;
    bow(0)->actor=game.actor;
    gear=26|(3<<16);
    publish_point(13,62,0x8300000,0x8100000);
    gear=17|(26<<16); // Observer is using a regular Bow.
    assert(message_ok(&outgoing) && outgoing.kind==LINK_WORLD);
    ShotMessage m=outgoing;
    m.session=s->session;m.slot=1;m.family=5;m.sequence=s->sequence+1;
    ShotMessage state=m;
    unsigned meta=m.target & ~16383u;
    state.idle=0;state.kind=LINK_STATE;state.target=release_key(b);state.power=(ShotPower){165,32,0};
    receive_aux(&state,sizeof state);update_bow(c);
    m.sequence++;receive_aux(&m,sizeof m);update_bow(c);
    assert(!s->pending[1].confirmed && !s->pending[1].placement.point.version);
    state.kind=LINK_CONTACT;state.target=62;state.sequence=++m.sequence;
    receive_aux(&state,sizeof state);
    m.sequence++;m.target=meta|61;receive_aux(&m,sizeof m);update_bow(c);
    assert(!s->pending[1].placement.point.version);
    m.target=meta|62;m.sequence++;receive_aux(&m,sizeof m);update_bow(c);
    assert(s->pending[1].placement.point.version && dust_calls==2);
    // Guest shot 8, second Boot to the Head hunt. Its confirmed contact
    // waited 4485 ms for native playback while the source stayed connected.
    uint64_t received=s->pending[1].placement.received;
    state.kind=LINK_STATE;state.target=release_key(b);
    for(int i=0;i<3;i++){
        test_clock+=1495;
        state.sequence=++m.sequence;
        receive_aux(&state,sizeof state);update_bow(c);
        assert(!by_owner(s,13) && dust_calls==2 && sound_calls==2);
        assert(s->pending[1].placement.received==received);
    }
    b->count=12;b->records[3].shell=0x8400000;test_area=5;
    test_roll(b);
    update_bow(c);
    RemoteShot *a=by_owner(s,13);
    assert(a && !a->consumed && dust_calls==2);
    test_area=4;
    float point[3];
    monster_pos[0]+=50.f;
    assert(a->contact_area==4);
    a->contact_area=6;
    assert(!place_impact(a,b->actor,test_clock,point));
    a->contact_area=4;
    assert(place_impact(a,b->actor,test_clock,point) && !memcmp(point,contact_point,12));
    assert(place_impact(a,b->actor,test_clock+1199,point));
    monster_pos[0]-=50.f;
    assert(!place_impact(a,b->actor,test_clock+1200,point));
    a->placement.point.species++;
    assert(!place_impact(a,b->actor,test_clock,point));
    a->placement.point.species--;
    Cpu saved=*c;
    update_bow(c);m.sequence++;receive_aux(&m,sizeof m);update_bow(c);
    assert(a->consumed && !a->predicted && !memcmp(c,&saved,sizeof saved));
    assert(dust_calls==3 && sound_calls==3 && hit_calls==1);
    Contact hit={1,12,62,c->r[1],0x8300000};
    unsigned before=sparks;
    current=&hit;next_handler=count_spark;on_spark(c);current=NULL;
    assert(sparks==before);
    puts("PASS: confirmed moving-target effect once without collision. Wrong area, species, target, stale and duplicate effects suppressed.");

    // One relay leg for the host and two for guest-to-guest. Rounded transit
    // times from the seven contacts in Four hunter combat.json. New synthetic
    // contacts deliberately have no local collision on any of the 21 paths.
    const unsigned delays[][3]={{828,828,828},{826,1661,1660},{838,1666,1666},
        {825,1655,1654},{828,1654,1655},{825,1650,1651},{830,1668,1668}};
    next_handler=update_stub;
    for(unsigned n=0;n<21;n++){
        b->count++;
        b->anchor[0]+=12;
        Record *row=b->records+((b->count-1)&3);
        *row=(Record){.shell=0x8400000,.power={132,32,0}};
        state.kind=LINK_STATE;state.shot=b->count+1;state.target=release_key(b);
        state.sequence=s->sequence+1;
        receive_aux(&state,sizeof state);update_bow(c);
        a=by_owner(s,state.shot);
        assert(a && !a->confirmed && !a->consumed);
        test_clock+=delays[n/3][n%3];
        state.kind=LINK_CONTACT;state.target=62;state.sequence++;
        receive_aux(&state,sizeof state);update_bow(c);
        assert(a->confirmed && !a->consumed);
        m.shot=state.shot;m.sequence=state.sequence+1;
        receive_aux(&m,sizeof m);receive_aux(&m,sizeof m);
        update_bow(c);update_bow(c);
        assert(a->consumed && !a->predicted && hit_calls==1 && sparks==before);
        assert(dust_calls==n+4 && sound_calls==n+4 && !memcmp(c,&saved,sizeof saved));
    }
    puts("PASS: 21 one- and two-leg delays, one effect pair each, no hit calls or replays.");
}
static void test_late_contact(void){
    // Reserve scratch memory only inside this standalone fixture. No game runs here.
    uintptr_t page=(uintptr_t)bow(1)&~(uintptr_t)0xffff;
    void *scratch=VirtualAlloc((void*)page,0x20000,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    assert(scratch==(void*)page);
    in_party=true;linked=true;up=compensated=yes;cross=no;invoke=effect_stub;
    Bow *s=bow(1);
    s->actor=0x8100000;s->count=5;
    Cpu c={0};c.r[0]=s->actor;c.r[13]=(uint32_t)page+0x1f000;
    c.r[1]=0x8200000;c.r[2]=0x8100000;
    Cpu saved=c;
    ShotMessage m={.magic=SHOT_MAGIC,.session=22,.quest=10101,.slot=1,
                   .family=5,.power={165,32,0},.target=62};
    const unsigned delays[]={825,1199,1200,1500};
    for(unsigned i=0;i<4;i++){
        s->count=m.shot=5+i;
        m.kind=LINK_STATE;m.sequence++;m.target=0;
        receive_aux(&m,sizeof m);next_handler=update_stub;update_bow(&c);
        Contact hit={1,m.shot,62,c.r[1],0x8300000};
        current=&hit;next_handler=count_spark;
        unsigned before=sparks;
        on_spark(&c);current=NULL;assert(sparks==before);
        next_handler=update_stub;
        update_bow(&c);
        test_clock+=delays[i];
        m.kind=LINK_CONTACT;m.sequence++;m.target=62;
        receive_aux(&m,sizeof m);
        update_bow(&c);
        assert(!memcmp(&c,&saved,sizeof c));
        update_bow(&c);
        unsigned expected=i<2 ? i+1 : 2;
        assert(dust_calls==expected && sound_calls==expected);
    }
    // Shot 12 arrives while the observer still has shot 8 in the same slot.
    // Give 8 a sentinel power so an early write is visible.
    Record *row=&s->records[3];
    row->shell=123;row->power=(ShotPower){101,20,0};
    unsigned before=sparks;
    m.shot=12;m.kind=LINK_STATE;m.sequence++;m.target=0;m.power=(ShotPower){200,22,1};
    receive_aux(&m,sizeof m);
    m.kind=LINK_CONTACT;m.sequence++;m.target=62;
    receive_aux(&m,sizeof m);receive_aux(&m,sizeof m);
    update_bow(&c);
    assert(row->power.motion==165 && sources[1].ring[3].number==8);
    for(unsigned i=0;i<25;i++){
        test_clock+=2000;
        m.kind=LINK_STATE;m.sequence++;m.target=0;
        receive_aux(&m,sizeof m);update_bow(&c);
        assert(row->power.motion==165 && sources[1].ring[3].number==8);
    }
    s->count=12;row->shell=456;
    update_bow(&c);
    assert(row->power.motion==200 && sources[1].ring[3].confirmed);
    Contact hit={1,12,62,c.r[1],0x8300000};
    RemoteShot *split=shot_entry(sources+1,12);
    assert(split->contact_area==4);
    observer_area=6;
    current=&hit;next_handler=count_spark;on_spark(&c);current=NULL;
    assert(!split->consumed && sparks==before);
    observer_area=0;
    split->contact_area=6;
    current=&hit;on_spark(&c);current=NULL;
    assert(!split->consumed && sparks==before);
    split->contact_area=4;test_area=6;
    current=&hit;on_spark(&c);current=NULL;
    assert(!split->consumed && sparks==before);
    test_area=4;
    puts("PASS: native spark suppressed for observer away, return after split contact and target away.");
    current=&hit;next_handler=count_spark;on_spark(&c);current=NULL;
    assert(sparks==before+1);
    row->power.motion=111;
    m.kind=LINK_CONTACT;m.sequence++;m.target=62;receive_aux(&m,sizeof m);
    next_handler=update_stub;update_bow(&c);
    current=&hit;next_handler=count_spark;on_spark(&c);current=NULL;
    assert(sparks==before+1 && row->power.motion==111);
    assert(dust_calls==2 && sound_calls==2);
    puts("PASS: 50 s early contact survived heartbeats, ring wrap and duplicates. One apply and one spark.");
    // A collision can precede update_bow. Deliver the same contact again
    // after the collision. No network message may invoke the hit handler.
    m.shot=13;m.power.motion=210;m.sequence++;
    receive_aux(&m,sizeof m);next_handler=update_stub;update_bow(&c);
    assert(hit_calls==0);
    s->count=13;s->records[0]=(Record){.shell=0x8400000,.power={105,20,0}};
    c.r[2]=0x8300000;next_handler=hit_stub;on_hit(&c);
    assert(hit_calls==1 && !current && sparks==before+2);
    receive_aux(&m,sizeof m);m.sequence++;receive_aux(&m,sizeof m);
    next_handler=update_stub;update_bow(&c);update_bow(&c);
    assert(hit_calls==1 && sparks==before+2 && dust_calls==2 && sound_calls==2);
    puts("PASS: hit before update, one native hit call, no replay from repeated confirmations.");
    // The live observer never instantiated the final host arrow. Repeated
    // sender heartbeats must not start a new wait or restore a prior contact.
    m.sequence++;m.shot=14;
    receive_aux(&m,sizeof m);update_bow(&c);
    PendingShot *waiting=&sources[1].pending[14%LINK_AHEAD];
    assert(waiting->number==14 && waiting->confirmed);
    for(unsigned i=1;i<=80;i++){
        test_clock+=1000;
        m.kind=LINK_STATE;m.sequence++;m.target=0;
        receive_aux(&m,sizeof m);update_bow(&c);
        assert((waiting->number==14)==(i<75));
    }
    assert(recent(&sources[1],test_clock));
    s->count=14;s->records[1]=(Record){.shell=777,.power={100,20,0}};
    m.sequence++;m.kind=LINK_CONTACT;
    receive_aux(&m,sizeof m);update_bow(&c);
    assert(s->records[1].power.motion==100 && !sources[1].ring[1].applied &&
           !sources[1].ring[1].confirmed && !sources[1].ring[1].power.motion);
    assert(hit_calls==1 && sparks==before+2 && dust_calls==2 && sound_calls==2);
    puts("PASS: missing release expires once, no revival after 80 heartbeats or delayed contact.");
    // The first live trace skipped owner #11. Native #11 actually came
    // from the plant of #12. Never transfer #11's contact to that shell.
    test_clock+=4000;s->count=10;
    m.session++;m.sequence=1;m.shot=11;m.kind=LINK_STATE;
    m.target=plant_key(-1072,-2483,16748,0);
    m.power=(ShotPower){165,32,0};
    receive_aux(&m,sizeof m);
    m.sequence++;m.kind=LINK_CONTACT;m.target=62;
    receive_aux(&m,sizeof m);update_bow(&c);
    s->count=11;s->anchor[0]=-1087;s->anchor[2]=-2746;s->plant_yaw=16748;
    s->records[2]=(Record){.shell=123,.power={190,20,0}};
    update_bow(&c);
    assert(s->records[2].power.motion==190 && !sources[1].ring[2].confirmed);
    m.sequence++;m.kind=LINK_STATE;m.shot=12;m.target=release_key(s);
    m.power=(ShotPower){132,32,0};
    receive_aux(&m,sizeof m);update_bow(&c);
    assert(s->records[2].power.motion==132 && sources[1].ring[2].owner==12);
    assert(!sources[1].ring[2].confirmed && !sources[1].pending[11].number);
    m.sequence++;m.kind=LINK_CONTACT;m.target=62;m.shot=11;
    receive_aux(&m,sizeof m);update_bow(&c);
    assert(!sources[1].ring[2].confirmed);
    m.sequence++;m.shot=12;receive_aux(&m,sizeof m);update_bow(&c);
    assert(admit_flash(&sources[1].ring[2],62));
    m.sequence++;receive_aux(&m,sizeof m);update_bow(&c);
    assert(!admit_flash(&sources[1].ring[2],62) && hit_calls==1);
    puts("PASS: missing middle release, realigned later shell, stale impact discarded, no damage replay.");
    test_overlap();
    test_landing_retry();
    test_draw_sync();
    test_guest_tempo();
    test_backlog();
    test_placement(&c);
    assert(VirtualFree(scratch,0,MEM_RELEASE));
    puts("PASS: delayed effects once at 825/1199 ms, suppressed at 1200/1500 ms. Context restored.");
}
static HpMessage hp_packet;
static void capture_hp(const void *p,uint32_t n){
    assert(n==sizeof hp_packet);
    memcpy(&hp_packet,p,n);
    assert(hp_valid(&hp_packet));
}
static void test_transit(void){
    char packet[28]="MHGD";
    const uintptr_t sites[]={0x11d9b2,0x11dca2,0x11ddbb,0x11dfd3};
    for(unsigned i=0;i<4;i++){
        assert(game_datagram(sites[i],packet,28));
        assert(!game_datagram(sites[i]+1,packet,28));
        assert(!game_datagram(sites[i],packet,27));
        packet[8]=1;assert(!game_datagram(sites[i],packet,28));packet[8]=0;
        packet[0]=0;assert(!game_datagram(sites[i],packet,28));packet[0]='M';
    }
    in_party=true;game.mgr=0x400000;game.me=slot=0;game.session=7;game.quest=10106;
    transit_base=1;transit_tick(1000);
    transit_rx[1]=1200;transit.aux[1]=2000;
    transit_tick(2200);assert(!transit_lease); // quest loading
    transit_rx[1]=3100;transit.aux[1]=3520;
    transit_tick(3560);assert(!transit_lease); // observed 453 ms loading gap
    transit_tick(3949);assert(!transit_lease);
    transit_rx[1]=4400;transit_tick(5300);assert(!transit_lease);
    transit.aux[1]=4500;transit_tick(5400);assert(!transit_lease);
    transit.aux[1]=5450;transit_tick(5500);assert(transit_lease==7000);
    transit_rx[1]=5600;transit_tick(5700);assert(transit_lease==7200);
    game.session++;transit_tick(5750);assert(!transit_lease && !transit.aux[1]);
    transit_rx[1]=7900;transit.aux[1]=8400;transit_tick(8800);assert(transit_lease);
    in_party=false;transit_tick(8900);assert(!transit_lease);
    in_party=true;
    for(extras=1;extras<=2;extras++){
        uint64_t start=10000*extras;
        transit_tick(start);assert(!transit_lease);
        transit_note(0xa9fe0101,0xa9fe0102,start+2300);
        transit_note(0xa9fe0101,0xa9fe0202,start+3190); // another subnet
        transit_note(0xa9fe0101,0xa9fe0103,start+3190); // another guest
        transit.aux[1]=start+3100;
        transit_tick(start+3200);assert(!transit_lease);
        transit.aux[2]=transit.aux[3]=start+3100;
        transit_tick(start+3200);assert(transit_lease==(LONG64)start+4700);
    }
    extras=1;transit_tick(24000);assert(!transit_lease);
    extras=0;transit_tick(25000);
    transit_note(0xa9fe0103,0xa9fe0102,25200);
    assert(transit_rx[0]==25200);
    transit_base=0;
    puts("PASS: three and four hunters, independent receive clocks, partial outage, roster change and forwarded traffic.");
    puts("PASS: game-only route, probe exclusion, stalled UDP, stale reliable channel, session and departure");
}
static void test_health(void){
    void *base=(void*)((uintptr_t)bow(1)&~(uintptr_t)0xffff);
    assert(VirtualAlloc(base,0x20000,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE)==base);
    void *page=VirtualAlloc((void*)0x10008500000ull,65536,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    assert(page==(void*)0x10008500000ull);
    fixture_hp=(uint32_t*)((char*)page+0x370);
    slot=0;game.me=1;game.session=123;game.mgr=0x400000;game.quest=10106;
    memset(sources,0,sizeof sources);
    bow(1)->actor=0x8100000;
    hosting=no;send_aux=capture_hp;
    *fixture_hp=451;hp_tick(test_clock);
    HpMessage request=hp_packet;
    assert(request.slot==1 && request.species==85 && !request.reply);
    request.reply=1;request.authority=456;request.hp=436;
    for(unsigned k=0;k<10;k++){
        HpMessage bad=request;
        switch(k){
            case 0:bad.quest++;break;
            case 1:bad.session++;break;
            case 2:bad.species++;break;
            case 3:bad.index++;break;
            case 4:bad.target++;break;
            case 5:bad.serial++;break;
            case 6:bad.slot++;break;
            case 7:bad.hp=0;break;
            case 8:bad.hp=0xffffffff;break;
            case 9:bad.authority=0;break;
        }
        receive_aux(&bad,sizeof bad);hp_tick(test_clock+30);
        assert(*fixture_hp==451 && !health.accepted[0]);
    }
    assert(!hp_matches(&request,&health.pending[0][1],&health.pending[0][1].monster,
                       0,0,test_clock+HP_LIMIT));
    receive_aux(&request,sizeof request);hp_tick(test_clock+160);
    assert(*fixture_hp==436);
    request.hp=410;
    receive_aux(&request,sizeof request);hp_tick(test_clock+170);
    assert(*fixture_hp==436);
    hp_tick(test_clock+500);
    *fixture_hp=451;hp_tick(test_clock+550);
    assert(*fixture_hp==436);
    request.serial=hp_packet.serial;request.hp=452;
    receive_aux(&request,sizeof request);hp_tick(test_clock+630);
    assert(*fixture_hp==436);
    // A rejected reply cannot extend the previous 450 ms correction.
    *fixture_hp=440;hp_tick(test_clock+650);
    assert(*fixture_hp==440);
    hp_tick(test_clock+1000);
    request.serial=hp_packet.serial;request.hp=445;
    receive_aux(&request,sizeof request);hp_tick(test_clock+1040);
    assert(*fixture_hp==445);
    hp_tick(test_clock+1500);
    *fixture_hp=410;request.serial=hp_packet.serial;request.hp=448;
    receive_aux(&request,sizeof request);hp_tick(test_clock+1540);
    assert(*fixture_hp==410);
    *fixture_hp=0;
    receive_aux(&request,sizeof request);hp_tick(test_clock+1590);
    assert(!*fixture_hp);
    *fixture_hp=436;hosting=yes;game.me=0;game.session=456;
    test_clock+=1700;
    receive_aux(&hp_packet,sizeof hp_packet);hp_tick(test_clock+10);
    assert(hp_packet.reply && hp_packet.hp==436 && hp_packet.authority==456);
    assert(*fixture_hp==436);
    fixture_hp=NULL;assert(VirtualFree(page,0,MEM_RELEASE));
    assert(VirtualFree(base,0,MEM_RELEASE));
    puts("PASS: 451 -> 436, native rollback, regeneration, bounds, local hit, duplicate, session and death guards.");
}
static void test_pivot(void){
    Bow planted={.plant_yaw=65530,.rotation={.1f,.5f,.1f,.8f}};
    align_plant(&planted);
    assert(planted.rotation[0]==0 && planted.rotation[2]==0);
    assert(fabsf(2*planted.rotation[1]*planted.rotation[3]+.00057524f)<.00001f);
    planted.plant_yaw=16384;align_plant(&planted);
    assert(fabsf(2*planted.rotation[1]*planted.rotation[3]-1.f)<.00001f);
    assert(pivot_step(7,0,24,1)==7 && pivot_step(7,16384,127,1)==7);
    assert(pivot_step(7,32768,127,0)==7 && pivot_step(7,0,127,9)==7);
    for(int rate=30;rate<=120;rate*=2){
        float a=0;
        for(int i=0;i<rate;i++)a=pivot_step(a,32768,127,60.f/rate);
        assert(fabsf(a-15)<.001f);
#ifdef GB_GUILD_TRIALS
        const NativeMap *saved=native_map;
        native_map=map_for(handling_image.size,handling_image.sha);
        assert(native_map==&handling_image);
        assert(map_for(force_image.size,force_image.sha)==&force_image);
        assert(map_for(precision_image.size,precision_image.sha)==&precision_image);
        assert(!map_for(force_image.size+1,force_image.sha));
        native_map=map_for(strafe90_image.size,strafe90_image.sha);
        assert(native_map==&strafe90_image);
        assert(!map_for(strafe90_image.size+1,strafe90_image.sha));
        assert(!map_for(strafe90_image.size,draw108_image.sha));
        assert(map_for(armor90_image.size,armor90_image.sha)==&armor90_image);
        assert(map_for(emergency90_image.size,emergency90_image.sha)==&emergency90_image);
        assert(map_for(final90_image.size,final90_image.sha)==&final90_image);
        assert(!map_for(armor90_image.size+1,armor90_image.sha));
        assert(!map_for(emergency90_image.size+1,emergency90_image.sha));
        assert(!map_for(final90_image.size+1,final90_image.sha));
        assert(!map_for(armor90_image.size,strafe90_image.sha));
        assert(!map_for(emergency90_image.size,armor90_image.sha));
        assert(!map_for(final90_image.size,emergency90_image.sha));
        assert(fabsf(pivot_step(0,32768,127,1)-.25f)<.001f);
        native_map=map_for(draw108_image.size,draw108_image.sha);
        assert(native_map==&draw108_image);
        assert(!map_for(draw108_image.size+1,draw108_image.sha));
        assert(!map_for(draw108_image.size,power_image.sha));
        assert(fabsf(pivot_step(0,32768,127,1)-.25f)<.001f);
        native_map=map_for(power_image.size,power_image.sha);
        assert(native_map==&power_image);
        assert(!map_for(power_image.size+1,power_image.sha));
        assert(!map_for(power_image.size,precision_image.sha));
        assert(fabsf(pivot_step(0,32768,127,1)-.25f)<.001f);
        native_map=map_for(steadfast_image.size,steadfast_image.sha);
        assert(native_map==&steadfast_image);
        assert(fabsf(pivot_step(0,32768,127,1)-.25f)<.001f);
        native_map=map_for(guard185_image.size,guard185_image.sha);
        assert(native_map==&guard185_image);
        assert(fabsf(pivot_step(0,32768,127,1)-.25f)<.001f);
        native_map=map_for(recovery25_image.size,recovery25_image.sha);
        assert(native_map==&recovery25_image);
        float slow=0;
        for(int i=0;i<rate;i++)slow=pivot_step(slow,32768,127,60.f/rate);
        assert(fabsf(slow-15)<.001f);
        native_map=map_for(pivot_image.size,pivot_image.sha);
        assert(native_map==&pivot_image);
        assert(!map_for(pivot_image.size,recovery25_image.sha));
        float fast=0;
        for(int i=0;i<rate;i++)fast=pivot_step(fast,32768,127,60.f/rate);
        assert(fabsf(fast-18)<.001f);
        for(int i=0;i<rate;i++)fast=pivot_step(fast,32768,127,60.f/rate);
        assert(fast==35);
        native_map=&handling_image;
        assert(fabsf(pivot_step(0,32768,127,1)-.30f)<.001f);
        native_map=&force_image;
        assert(fabsf(pivot_step(0,32768,127,1)-.30f)<.001f);
        native_map=saved;
#endif
        for(int i=0;i<rate*3;i++)a=pivot_step(a,32768,127,60.f/rate);
        assert(a==35);
        for(int i=0;i<rate*5;i++)a=pivot_step(a,0,127,60.f/rate);
        assert(a==-35);
    }
    Bow b={.contact={30,4,-50},.grip={30,104,50}};
    PlantedAim p={.base_yaw=65530,.rotation={0,0,0,1},.grip={30,104,50}};
    for(int i=0;i<300;i++){
        pivot_aim(&b,&p,i&1?35:-35);
        assert(fabsf(hypotf(b.grip[0]-30,b.grip[2]+50)-100)<.001f);
        assert(b.grip[1]==104 && b.contact[0]==30 && b.contact[1]==4 && b.contact[2]==-50);
        assert(fabsf(b.grip[0]-30-200*b.rotation[1]*b.rotation[3])<.001f);
    }
    assert(b.plant_yaw<6553);
    pivot_aim(&b,&p,0);
    assert(b.plant_yaw==65530 && !memcmp(p.grip,b.grip,sizeof p.grip));
}
static void test_height(void){
    FlightId a={.start={100,25,-60},.launch={0,5.22f,59.7725f}};
    float p[3]={100,25,-60}, y,vy;
    assert(height_at(&a,p,&y,&vy) && y==25.f && vy==a.launch[1]);
    // Independent, one-frame-at-a-time reference. A late frame can cross
    // any number of these ticks, including the start of gravity.
    double speed=a.launch[2],lift=.0017367*hypot(a.launch[1],speed);
    double forward=0,vertical=a.launch[1],expected=25;
    for(int t=1;t<=70;t++){
        vertical+=lift;
        expected+=vertical;
        if(t>4){expected-=.24;vertical-=.48;}
        speed*=1.-.0001523;lift*=1.-.0001523;
        forward+=speed;
        p[2]=(float)(a.start[2]+forward);
        assert(height_at(&a,p,&y,&vy));
        assert(fabs(y-expected)<.001 && fabs(vy-vertical)<.0001);
    }
    float final=y;
    p[2]=a.start[2]+320.f;
    assert(height_at(&a,p,&y,&vy));
    p[2]=(float)(a.start[2]+forward);
    assert(height_at(&a,p,&y,&vy) && y==final);
    p[0]+=20.f;assert(!height_at(&a,p,&y,&vy));
    p[0]=100;p[2]=NAN;assert(!height_at(&a,p,&y,&vy));
    p[2]=-100;assert(!height_at(&a,p,&y,&vy));
    a.launch[2]=0;assert(!height_at(&a,p,&y,&vy));
    puts("PASS: reference arc, gravity transition, skipped frames and invalid range");
}
static void test_speed(void){
    const float speeds[]={48.f,60.f,75.f,90.f,120.f};
    const unsigned gear[]={3,5,53,20,11};
    assert(nominal_speed(36,0)==120 && nominal_speed(45,0)==90 && nominal_speed(54,0)==75);
    assert(nominal_speed(11,74)==48 && nominal_speed(20,71)==0);
    float low[]={11.6721449f,4.17785788f,46.3713989f};
    assert(central_speed(low,5,0) && fabsf(low[1]-5.222322f)<.00001f);
    assert(fabsf(low[0]-14.59018f)<.00001f && fabsf(low[2]-57.96425f)<.00001f);
    for(unsigned k=0;k<5;k++){
        for(int j=-4;j<=4;j++){
            float size=speeds[k]*(1+j*.01f);
            float v[3]={-.6f*size,0,.8f*size};
            assert(central_speed(v,gear[k],k ? 0 : 74));
            assert(fabsf(v[0]+.6f*speeds[k])<.0001f && !v[1] && fabsf(v[2]-.8f*speeds[k])<.0001f);
        }
    }
    float high[3]={1.f,86.f,3.f},unknown[3]={34.f,0,0},invalid[3]={NAN,0,0};
    assert(!central_speed(high,5,0) && high[1]==86.f);
    assert(!central_speed(unknown,5,0) && unknown[0]==34.f);
    assert(!central_speed(invalid,5,0));
    puts("Greatarrow launch speed tiers and exceptional trajectories passed");
}
int main(void){
    assert(!map_for(135728,images[0].sha) && !map_for(135360,images[1].sha));
    assert(!map_for(135728,"unknown") && !map_for(135729,images[1].sha));
    native_map=map_for(135360,images[0].sha);
    assert(native_map && native_map->dirt==0x5264 && native_map->sound==0x5368);
    native_map=map_for(135728,images[1].sha);
    assert(native_map && native_map->dirt==0x53d4 && native_map->sound==0x54d8);
    assert(!map_for(135988,images[1].sha) && !map_for(135728,images[2].sha));
#ifdef GB_GUILD_TRIALS
    assert(sizeof images/sizeof images[0]==9);
    for(int i=4;i<9;i++){
        assert(map_for(images[i].size,images[i].sha)==&images[i]);
        assert(!map_for(images[i].size,images[2].sha));
        assert(images[i].dirt==0x5118 && images[i].sound==0x5460);
    }
#else
    assert(sizeof images/sizeof images[0]==4);
#endif
    native_map=map_for(135988,images[2].sha);
    assert(native_map && native_map->dirt==0x54ec && native_map->sound==0x55f0);
    test_height();
    test_speed();
    test_pivot();
    MhguHost stub={.setting=settings};
    host=&stub;prepare_audio();
    assert(audible && sizeof chime==44+SAMPLES*2);
    FILE *file=fopen("Perfect Brace.wav","wb");assert(file);
    assert(fwrite(&chime,1,sizeof chime,file)==sizeof chime);fclose(file);
    local.actor=0x8000000;
    assert(!sample());
    for(slot=0;slot<4;slot++){
        local.phase=PLANT;local.tick=0;local.brace=AVAILABLE;
        assert(sample() && pc.meter[0]==0 && pc.meter[2]==AVAILABLE);
        local.phase=DRAW;local.tick=48;local.queued=1;
        assert(sample() && pc.meter[0]==.5f && pc.letters[0]==font['Q'-'A']);
        local.brace=ARMED;local.remaining=120;
        assert(sample() && pc.meter[2]==ARMED);
        local.remaining=0;
        assert(sample() && pc.meter[2]==PRESSURE);
        local.phase=READY;
        for(local.tick=0;local.tick<=90;local.tick++)
            assert(sample() && pc.meter[1]==(local.tick<24?2:local.tick<60?3:4) && pc.meter[2]==USED);
        local.brace=FOLLOW;local.remaining=36;
        for(int i=0;i<60;i++)assert(sample() && pc.meter[2]==FOLLOW);
        assert(strikes==(int)slot+1);
        local.brace=USED;local.remaining=0;
        assert(sample() && pc.meter[2]==USED);
        local.phase=RECOVER;flash_end=0;assert(!sample());
    }
    slot=0;
#ifdef GB_GUILD_TRIALS
    native_map=map_for(polish95_image.size,polish95_image.sha);
    assert(native_map==&polish95_image && !map_for(polish95_image.size,final90_image.sha));
    const unsigned ids[]={1,9,34,51,26};
    for(unsigned i=0;i<5;i++){
        gear=26|(ids[i]<<16);
        local=(Draw){.actor=0x8000000,.landing=i==4};
        unsigned duration=i==4?64:i?66:90;
        unsigned marker=0;
        for(unsigned elapsed=0;elapsed<=duration;elapsed++){
            local.phase=elapsed<24?PLANT:elapsed<duration?DRAW:READY;
            local.tick=elapsed<24?elapsed:elapsed==duration?0:marker;
            assert(sample() && fabsf(pc.meter[0]-(float)elapsed/duration)<.00001f);
            assert(pc.timing[1]==(elapsed>=45 && elapsed<duration));
            assert(pc.timing[2]==(elapsed>=duration-30 && elapsed<duration));
            if(local.phase!=DRAW)continue;
            if(elapsed==45){
                assert(pc.letters[0]==font['E'-'A']);
                local.queued=1;assert(sample() && !pc.timing[0] && !pc.timing[1]);
                local.queued=0;energy=0;assert(sample() && !pc.timing[1]);energy=0x44160000;
            }
            if(elapsed==duration-1){
                hp=0;assert(sample() && !pc.timing[1] && !pc.timing[2]);hp=100;
            }
            marker+=i==4?3:marker%20<18?(i?3:2):(i?2:1);
        }
        assert(marker==120);
    }
    puts("PASS: standard, fast, evolved, Felyne and landing timing, queue, fatigue and KO");
#endif
    local.phase=DRAW;gear=17|(26<<16);assert(!sample());
    test_remote_spark();
    test_late_contact();
    test_health();
    test_transit();
    puts("PASS: 4 slots, charge thresholds, queued release, guard expiry, one chime per perfect, recovery and Bow suppression");
}
