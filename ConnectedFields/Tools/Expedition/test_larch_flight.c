/* The recording comes from both sides of a completed co-op hunt.
   Each trial keeps the original guest input, even after a grant. This
   measures what the policy permits, not future animation or packet timing. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include "replica.h"
enum {GU_TRAVEL=0x6402};
typedef struct { bool airborne; double settling; FieldSample last; } Migration;
typedef struct { uint32_t seq,health,id,area; float pos[3]; } FieldTrack;
#include "glide.h"
#include "larch_flight.h"
#ifdef LARCH_SECOND
#include "larch_second.h"
enum { START=18128, LIFT=18187, CONTACT=18261, MIN_AIR=65, END_MIN=18297, SECOND=1 };
#else
#include "larch_fixture.h"
enum { START=16330, LIFT=16382, CONTACT=16470, MIN_AIR=75, END_MIN=16515, SECOND=0 };
#endif
enum { FIRST=LIFT+1, MIDDLE=LIFT+2, FOLLOW=LIFT+3, REPLAY=LIFT+21 };

static FieldSample sample(unsigned serial){
    assert(serial>=START && serial-START<LARCH_HOST_COUNT);
    LarchHost a=larch_host[serial-START];
    assert(a.serial==serial);
    return (FieldSample){serial,a.hp,7,{a.pos[0],a.pos[1],a.pos[2]},a.time};
}

typedef struct { unsigned first,air,touch,exit,hold,rollback,restored,end; } Summary;
enum { BASELINE, NO_READY, NO_STATUS, BAD_EPOCH, BAD_ACTOR, BAD_INFO, BAD_ID,
       OTHER_OWNER, OTHER_INFO, MISSING_RISE, OTHER_GATE, STALE, OTHER_MARKER,
       BAD_ACTION, WRONG_ROOM, BAD_MARKER_HP, PATH_HOLE, CROSS_TRACK, SKIP_FIRST,
       ROLLBACK_HP, FOREIGN_HP, FOREIGN_POS, OLD_MARKER, BIG_GAP, LATE_RECEIPT,
       DEAD_GUEST, DEAD_HOST, BAD_TIME, BAD_ARC, NEW_HUNT, MAP_CHANGE, ALT_HEIGHT,
       NAN_POS, NO_PATH, FALSE_LANDING, REWIND, NO_OLD_HP, GAP_PROOF, GAP_MISMATCH, CHANGED_ROUTE, COUNT };

static Summary run(unsigned fault){
    LarchFlight s={0};FlightHistory path={0};
    unsigned uploaded=START-1;
    Summary r={0};
    for(unsigned i=0;i<LARCH_TICK_COUNT;i++){
        LarchTick g=larch_ticks[i];
        unsigned n=g.serial;
        while(uploaded<n){
            FieldSample a=sample(++uploaded);
            flight_note(&path,42,70,71,a,larch_host[uploaded-START].action);
        }
        if(!g.marker || (fault==SKIP_FIRST && n==LIFT))continue;
        if(fault==NO_OLD_HP && n<16361)continue;
        if(!SECOND && n==16358)larch_pause(&s,sample(n),sample(n).time+.211,true);
        FieldSample p=sample(n),m=sample(g.marker);
        LarchCheck c={.epoch=42,.actor=80,.info=81,.action=larch_host[n-START].action,
           .now=p.time+g.age,.marker_age=g.marker_age,.receipt_age=.12,
           .status=fault!=NO_STATUS,.matched=fault!=NO_READY && (SECOND || n<=16357 || n>=16366),
           .marker={g.seq,m.health,m.id,1,{m.pos[0],m.pos[1],m.pos[2]}}};
        if(fault==OTHER_GATE && n<=LIFT-1)p.pos[2]+=450.f;
        if(n>=FIRST && n<REPLAY){
            if(fault==BAD_EPOCH)c.epoch=0;
            if(fault==BAD_ACTOR)c.actor++;
            if(fault==BAD_INFO)c.info++;
            if(fault==BAD_ID)p.id++;
            if(fault==MISSING_RISE)path.path[LIFT%FLIGHT_SAMPLES].serial=0;
            if(fault==STALE)c.now=p.time+.25;
            if(fault==OTHER_MARKER)c.marker.pos[2]+=500;
            if(fault==BAD_ACTION)c.action=0;
            if(fault==WRONG_ROOM)c.marker.area=3;
            if(fault==BAD_MARKER_HP)c.marker.health++;
            if(fault==OLD_MARKER)c.marker_age=.3;
            if(fault==LATE_RECEIPT)c.receipt_age=.92;
            if(fault==DEAD_GUEST)g.hp=0;
            if(fault==DEAD_HOST)p.health=0;
            if(fault==BAD_TIME)c.now=p.time-.01;
            if(fault==NAN_POS)g.pos[0]=NAN;
            if(fault==ALT_HEIGHT)path.path[LIFT%FLIGHT_SAMPLES].pos[1]+=280.f;
        }
        if(n>=FOLLOW && n<REPLAY){
            if(fault==OTHER_OWNER)path.actor++;
            if(fault==OTHER_INFO)path.info++;
            if(fault==PATH_HOLE)path.path[MIDDLE%FLIGHT_SAMPLES].serial=0;
            if(fault==CROSS_TRACK)path.path[MIDDLE%FLIGHT_SAMPLES].pos[2]+=100.f;
            if(fault==BIG_GAP && n<LIFT+14)continue;
            if(fault==BAD_ARC)path.path[MIDDLE%FLIGHT_SAMPLES].pos[1]+=750.f;
            if(fault==NEW_HUNT)c.epoch=47;
            if(fault==MAP_CHANGE)path.epoch=60;
            if(fault==NO_PATH)path=(FlightHistory){0};
            if(fault==FALSE_LANDING)path.path[MIDDLE%FLIGHT_SAMPLES]=sample(CONTACT);
            if(fault==REWIND)c.marker.seq-=20;
        }
        if(fault==CHANGED_ROUTE && n>=FOLLOW && n<REPLAY){
            path.path[MIDDLE%FLIGHT_SAMPLES].pos[0]=SECOND?28254.92f:10467.33f;
        }
        if(SECOND && n==18205 && fault==GAP_PROOF)path.path[18204%FLIGHT_SAMPLES].serial=0;
        if(SECOND && n==18205 && fault==GAP_MISMATCH)path.path[18204%FLIGHT_SAMPLES].health++;
        if(n==REPLAY){
            if(fault==ROLLBACK_HP)g.hp=482;
            if(fault==FOREIGN_HP)g.hp=491;
            if(fault==FOREIGN_POS)g.pos[0]-=130.f;
        }
        c.seen=flight_seen(&path,c.epoch,p,c.now,c.now-c.marker_age,c.marker.pos);
        uint32_t ceiling=0;
        int grant=larch_step(&s,c,&path,p,g.pos,g.hp,&ceiling);
#ifdef TRACE
        if(!fault && (n>=LIFT-4 && n<END_MIN+3))
            printf("%u %u hits %u old %u gate %u last %u seen %u age %.3f marker %.3f hp %u ceil %u\n",
               n,grant,s.matches,s.old.health,s.gate.serial,s.last.serial,c.seen,g.age,g.marker_age,g.hp,ceiling);
#endif
        assert(ceiling<=g.hp);
        if(grant<LARCH_AIR){assert(ceiling==g.hp);r.hold+=grant==LARCH_HOLD;continue;}
        assert(ceiling==p.health && p.health && larch_equal(s.last,p));
        if(ceiling!=g.hp){if(!r.rollback)r.rollback=n;r.restored++;}
        if(!r.first)r.first=n;
        if(grant==LARCH_AIR)r.air++;
        if(grant==LARCH_TOUCH && !r.touch)r.touch=n;
        if(grant==LARCH_EXIT)r.exit++;
        r.end=n;
    }
    return r;
}
int main(void){
    Summary a=run(BASELINE);
    printf("First %u, air %u, contact %u, exit %u, last %u, held %u, rollback %u (%u stale inputs)\n",
           a.first,a.air,a.touch,a.exit,a.end,a.hold,a.rollback,a.restored);
    fflush(stdout);
    assert(a.first==FIRST && a.air>=MIN_AIR && a.touch==CONTACT && a.exit && a.end>=END_MIN);
    if(SECOND){assert(!a.rollback && !a.restored);}
    else {assert(a.rollback==REPLAY && a.restored);}
    unsigned rejected=0;
    for(unsigned k=1;k<COUNT;k++){
        if(SECOND && (k==NO_OLD_HP || k==ROLLBACK_HP || k==FOREIGN_POS || k==FOREIGN_HP))continue;
        if(!SECOND && (k==GAP_PROOF || k==GAP_MISMATCH))continue;
        Summary s=run(k);
        if(k==SKIP_FIRST){assert(s.first==a.first && s.touch==a.touch);continue;}
        ++rejected;
        assert(!s.restored && !s.touch && !s.exit);
        if(k==FOREIGN_HP || k==FOREIGN_POS || k==ROLLBACK_HP || k==NO_OLD_HP ||
           k==GAP_PROOF || k==GAP_MISMATCH)continue;
        assert(s.end<=FIRST);
    }
    printf("%u negative cases and a missed first rise passed\n",rejected);
    return 0;
}
