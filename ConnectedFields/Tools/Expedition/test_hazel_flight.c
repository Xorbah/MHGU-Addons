/* Only the new arrival lane. The original routes have independent fixtures. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include "replica.h"
enum {GU_TRAVEL=0x6402};
typedef struct {bool airborne;double settling;FieldSample last;} Migration;
typedef struct {uint32_t seq,health,id,area;float pos[3];} FieldTrack;
#include "glide.h"
#include "larch_flight.h"
#include "hazel_fixture.h"
#ifdef NDEBUG
#error Assertions must be enabled for the flight replay
#endif

enum { START=39037, RISE=39050, FIRST=39051, TOUCH=39153, END=39204 };
enum { CLEAN, MISSED_RISE, HELD_UNKNOWN, NO_GATE, OTHER_LANE, TOO_FEW,
       OTHER_ACTOR, OTHER_INFO, BAD_EPOCH, NO_STATUS, NO_MATCH, STALE,
       FUTURE, OLD_MARKER, OLD_RECEIPT, DEAD, OTHER_ID, OTHER_AREA,
       NOT_TRAVEL, BAD_MARKER, MISSING_RISE, WRONG_RISE, EARLY_TILT,
       OTHER_GATE_Z, OUTSIDE_ARC, FLAT, NATIVE_OUTSIDE, HP_DRIFT,
       LOST_SAMPLE, OTHER_OWNER, OTHER_OWNER_INFO, CROSS_ROUTE,
       INVALID_DECK, NO_PEAK, EARLY_LANDING, OLD_MARKER_SEQ, CASES };
typedef struct {unsigned first,contact,air,ground,exit,last,held,missing;} Result;

static FieldSample sample(unsigned n){
    assert(n>=START && n<=END);
    HazelObservation r=willow_observations[n-START];assert(r.serial==n);
    return (FieldSample){n,r.hp,0,{r.pos[0],r.pos[1],r.pos[2]},r.time};
}
static Result run(int fault){
    LarchFlight s={0};FlightHistory path={0};Result out={0};
    for(unsigned n=START;n<=END;n++){
        HazelObservation r=willow_observations[n-START];
        FieldSample p=sample(n);
        unsigned action=n<=39194?GU_TRAVEL:0x1402;
        if(n<=RISE-1 && fault==NO_GATE)p.pos[2]+=85.f;
        if(n<=RISE-1 && fault==OTHER_LANE){p.pos[0]=28540.f;p.pos[2]=2221.f;}
        if(n==RISE && fault==WRONG_RISE)p.pos[1]+=40.f;
        if(n==RISE && fault==EARLY_TILT)p.pos[0]-=15.f;
        if(n==RISE && fault==OTHER_GATE_Z)p.pos[2]=2221.f;
        if(n==FIRST && fault==OUTSIDE_ARC)p.pos[2]+=4.f;
        if(n==FIRST && fault==FLAT)p.pos[0]=sample(RISE).pos[0];
        if(n==TOUCH && fault==INVALID_DECK)p.pos[2]+=80.f;
        if(n==39098 && fault==EARLY_LANDING)p=sample(TOUCH),p.serial=n;
        if(n==39122 && fault==CROSS_ROUTE)p.pos[2]+=30.f;
        flight_note(&path,42,70,71,p,action);
        if(fault==MISSED_RISE && n==RISE)continue;
        if(fault==TOO_FEW && n<RISE-2)continue;
        if(!r.marker){
            assert(n==39065);++out.missing;
            if(fault!=HELD_UNKNOWN)continue;
            r.marker=willow_observations[n-START-1].marker;
            r.seq=willow_observations[n-START-1].seq;
        }
        FieldSample m=sample(r.marker);
        LarchCheck c={.epoch=42,.actor=80,.info=81,.action=action,
            .now=p.time+r.age,.marker_age=p.time+r.age-m.time,.receipt_age=.12,
            .status=!(fault==HELD_UNKNOWN && n==39065),.matched=true,
            .marker={r.seq,m.health,m.id,1,{m.pos[0],m.pos[1],m.pos[2]}}};
        if(n==FIRST){
            if(fault==OTHER_ACTOR)c.actor++;
            if(fault==OTHER_INFO)c.info++;
            if(fault==BAD_EPOCH)c.epoch++;
            if(fault==NO_STATUS)c.status=false;
            if(fault==NO_MATCH)c.matched=false;
            if(fault==STALE)c.now=p.time+.181;
            if(fault==FUTURE)c.now=p.time-.001;
            if(fault==OLD_MARKER)c.marker_age=.5;
            if(fault==OLD_RECEIPT)c.receipt_age=1.;
            if(fault==DEAD)r.guest_hp=0;
            if(fault==OTHER_ID)p.id++;
            if(fault==OTHER_AREA)c.marker.area=2;
            if(fault==NOT_TRAVEL)c.action=0x1402;
            if(fault==BAD_MARKER)c.marker.pos[2]+=1000.f;
            if(fault==MISSING_RISE)path.path[RISE%FLIGHT_SAMPLES].serial=0;
            if(fault==NATIVE_OUTSIDE)r.guest[0]-=1000.f;
        }
        if(n==39075){
            if(fault==LOST_SAMPLE)path.path[(n-1)%FLIGHT_SAMPLES].serial=0;
            if(fault==OTHER_OWNER)path.actor++;
            if(fault==OTHER_OWNER_INFO)path.info++;
            if(fault==OLD_MARKER_SEQ)c.marker.seq-=12;
            if(fault==HP_DRIFT){
                /* Even a forged matching old tuple cannot authorize HP here. */
                r.guest_hp=2;s.old=s.gate;s.old.time-=.1;s.old.health=2;
                for(int j=0;j<3;j++)r.guest[j]=s.old.pos[j];
            }
        }
        if(n==TOUCH && fault==NO_PEAK)s.high=0;
        c.seen=flight_seen(&path,c.epoch,p,c.now,c.now-c.marker_age,c.marker.pos);
        uint32_t ceiling=0;
        int grant=larch_step(&s,c,&path,p,r.guest,r.guest_hp,&ceiling);
        assert(ceiling==r.guest_hp && !s.restored);
        if(n==FIRST && (fault==NO_STATUS || fault==BAD_MARKER))assert(grant<LARCH_AIR);
        if(grant==LARCH_HOLD)out.held++;
        if(grant<LARCH_AIR)continue;
        assert(larch_equal(s.last,p) && p.health==r.guest_hp);
        if(!out.first)out.first=n;
        if(grant==LARCH_AIR)out.air++;
        if(grant==LARCH_TOUCH){out.ground++;if(!out.contact)out.contact=n;}
        if(grant==LARCH_EXIT)out.exit++;
        out.last=n;
    }
    return out;
}
int main(void){
    for(int k=CLEAN;k<CASES;k++){
        Result r=run(k);
        if(k<=HELD_UNKNOWN){
            printf("case %d first %u air %u contact %u ground %u exit %u last %u withheld %u held %u\n",
                   k,r.first,r.air,r.contact,r.ground,r.exit,r.last,r.missing,r.held);fflush(stdout);
#ifdef BASELINE_ONLY
            assert(!r.first && !r.contact);return 0;
#else
            assert(r.first==FIRST && r.air==101 && r.contact==TOUCH && r.ground==42 &&
                   r.exit==10 && r.last==END && r.missing==1 && r.held==(k==HELD_UNKNOWN));
#endif
        }else if(k==NO_STATUS || k==BAD_MARKER){
            /* No grant on a failed current tick. A later, newly proven tick
               may recover independently under the original missed-rise policy. */
            assert(!r.first || r.first>FIRST);
        }else if(k<HP_DRIFT){assert(!r.first);}
        else {assert(r.first==FIRST && !r.contact);}
    }
    printf("Hazel: 104 rise-through-contact poses, %d negative cases, zero HP changes\n",CASES-3);
    return 0;
}
