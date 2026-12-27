/* Unit checks for the same follower code compiled into the night module. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include "replica.h"

static float xyz[3];
static uint32_t health;
static FollowState state;

static void start(uint32_t hp){
    state=(FollowState){0};
    xyz[0]=xyz[1]=xyz[2]=0;
    health=hp;
}
static bool sample(uint32_t serial,float x,uint32_t hp,bool agree){
    FieldSample p={serial,hp,7,{x,0,0},serial*.04};
    return follow_sample(&state,p,p.time+.01,7,xyz,&health,agree);
}
static void acquire(void){
    start(1000);
    assert(!sample(1,0,1000,false));
    assert(!sample(2,0,1000,false));
    assert(sample(3,0,1000,false));
}
static void stalled_leap(void){
    acquire();
    FieldSample old=state.previous;
    assert(!follow_sample(&state,old,.84,7,xyz,&health,true));
    assert(state.paused && !state.good && state.matched_at>0);
    assert(!sample(23,2292,989,false)); /* no party confirmation */
    for(unsigned n=24;n<28;n++)assert(!sample(n,2292,989,true));
    assert(!sample(27,2292,989,true)); /* no credit for a replay */
    assert(sample(28,2292,989,true) && state.bridge==5);
    assert(health==1000 && fabsf(xyz[0]-160.f)<.01f);
    for(unsigned n=29;n<=44;n++){
        float before=xyz[0];
        bool distant=2292-before>=FOLLOW_NEAR;
        sample(n,2292,989,true);
        assert(xyz[0]>=before && xyz[0]-before<=160.01f);
        if(distant || state.good<3)assert(health==1000);
    }
    assert(health==989 && xyz[0]>=2280.f && !state.paused);
    acquire();
    pause_follow(&state,.85);
    for(unsigned n=22;n<26;n++)assert(!sample(n,2180,990,true));
    pause_follow(&state,1.05);
    for(unsigned n=27;n<31;n++)assert(!sample(n,2180,990,true));
    assert(sample(31,2180,990,true));
    acquire();
    pause_follow(&state,4.14);
    for(unsigned n=105;n<=120;n++)assert(!sample(n,2000,1000,true));
    assert(!state.matched_at && xyz[0]==0);
    acquire();
    xyz[0]=2300; /* native transform rewound, owner has not moved */
    for(unsigned n=4;n<8;n++)assert(!sample(n,0,970,true));
    assert(sample(8,0,970,true) && xyz[0]==2140 && health==1000);
    acquire();
    xyz[0]=3600;
    assert(!sample(4,0,970,true) && !state.matched_at);
    acquire();
    xyz[1]=901;
    assert(!sample(4,0,970,true) && !state.matched_at);
    acquire();
    pause_follow(&state,.42);
    assert(!sample(12,50,1000,false) && !state.good);
    assert(!sample(13,50,1000,true) && !sample(14,50,1000,true));
    assert(sample(15,50,1000,true) && xyz[0]>40);
    puts("Stalls, stale markers, identity expiry, native rewinds and position-only recovery passed");
}

int main(void){
    stalled_leap();
    acquire();
    assert(!sample(3,55,900,true) && !sample(2,55,900,true));
    assert(sample(4,330,900,true));
    assert(health==1000 && fabsf(xyz[0]-160)<.01f);
    assert(sample(5,340,880,true) && health==900);
    assert(sample(6,340,920,true) && health==900);
    assert(sample(7,340,920,true) && health==900);
    assert(sample(8,340,100,true) && sample(9,340,100,true) && health==900);
    assert(!sample(10,340,0,true) && !state.good && health==900);
    assert(!sample(11,300,800,false) && !state.good);
    assert(!sample(12,300,800,true) && !sample(13,300,800,false) && !state.good);
    assert(!sample(14,300,800,true) && !sample(15,300,800,true));
    assert(health==900 && sample(16,300,800,true) && health==800);
    assert(!state.recovering);
    start(1000);
    assert(!sample(1,42,759,true) && !state.good);
    assert(!sample(2,42,1001,true) && !state.good);
    assert(!sample(3,1400,900,true) && !state.good);
    assert(!sample(4,0,999999,true) && !state.good);
    assert(!sample(5,NAN,1000,true) && !state.good);
    assert(!sample(6,INFINITY,1000,true) && !state.good);
    assert(!sample(7,0,900,true) && !sample(8,0,900,true));
    assert(!sample(9,0,900,false) && health==1000);
    acquire();
    assert(!sample(4,1800,950,true) && !state.good);
    acquire();
    assert(!sample(4,4300,990,true) && !state.good);
    acquire();
    assert(!sample(20,0,950,false) && !state.good);
    FieldSample r={4,990,7,{200,0,0},.16};
    acquire();
    assert(!follow_sample(&state,r,.36,7,xyz,&health,true) && !state.good);
    acquire();
    assert(!follow_sample(&state,r,.15,7,xyz,&health,true) && !state.good);
    acquire();
    assert(!follow_sample(&state,r,.16,8,xyz,&health,true) && !state.good);
    start(0);
    assert(!sample(1,0,900,true) && !state.good && !health);
    /* The old acquisition test stopped correcting after a leap of
       1,400+ units. A distant initial spawn still cannot establish trust. */
    start(1000);
    for(unsigned n=1;n<10;n++)assert(!sample(n,2200,990,true));
    acquire();
    for(unsigned n=4;n<8;n++)assert(!sample(n,2200,990,true));
    assert(sample(8,2200,990,true) && health==1000 && xyz[0]==160.f);
    assert(!sample(9,2200,990,false) && health==1000);
    assert(!state.bridge);
    acquire();
    for(unsigned n=4;n<20;n++)assert(!sample(n,3600,970,true));
    acquire();
    for(unsigned n=4;n<25;n++){
        float before=xyz[0];
        sample(n,2200,980,true);
        assert(xyz[0]>=before && xyz[0]-before<=160.01f);
        if(n<16)assert(health==1000);
    }
    assert(health==980 && xyz[0]>2100 && !state.bridge);
    acquire();
    for(unsigned n=4;n<=7;n++)assert(!sample(n,2000,995,true));
    assert(!sample(7,2000,995,true));
    assert(!sample(8,2000,995,false));
    assert(!sample(9,2000,995,true) && xyz[0]==0);
    assert(!sample(10,2000,755,true) && !state.bridge);
    puts("Replica bounds, accounting, cart recovery and stale data checks passed");
}
