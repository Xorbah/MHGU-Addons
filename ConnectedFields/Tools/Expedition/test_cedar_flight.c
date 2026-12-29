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
#include "cedar_handoff.h"
#include "cedar_fixture.h"
#ifdef NDEBUG
#error Use assertions
#endif
enum Fault {GOOD,NO_GATE,TOO_FEW,NO_MARKER,WRONG_MARKER,BAD_SEQ,OLD_MARKER,OLD_RECEIPT,
    NO_STATUS,NO_MATCH,BAD_AREA,BAD_ID,OLD_OWNER,DEAD,HP_MISMATCH,PAUSE,CHANGED_ACTOR,CHANGED_INFO,
    CHANGED_HOST,CHANGED_OWNER_INFO,CHANGED_EPOCH,BAD_ACTION,BAD_RISE,BAD_NATIVE,BAD_PATH,
    BAD_PRIOR,MISSING_STEP,BAD_AGE,FUTURE,BRIDGE,PAUSED,NOT_QUALIFIED,BAD_PUBLICATION,
    BAD_MARKER_HP,OTHER_LANE,NONFINITE,NONFINITE_POS,NONFINITE_PRIOR,OUTSIDE_Z,BAD_PHASE,
    DUPLICATE,RESTING,MAX_CASE};
static unsigned trial(const CedarRow rows[20],unsigned lane,unsigned fault){
    LarchFlight s={0};FlightHistory h={0};FollowState f={0};unsigned count=0;
    for(unsigned i=0;i<20;i++){
        CedarRow x=rows[i];uint32_t hp=x.hp,ceiling=0;
        FieldSample p={x.serial,hp,0,{x.owner[0],x.owner[1],x.owner[2]},x.time};
        double now=p.time+.006;
        if(i<8 && (fault==NO_GATE || (i<6 && fault==TOO_FEW)))p.pos[1]-=30;
        if(i==9 && fault==BAD_PHASE)p.pos[1]+=19.f;
        if(i==9 && fault==OUTSIDE_Z)p.pos[2]+=15.f;
        if(i==8){
            if(fault==BAD_RISE)p.pos[1]-=65.f;
            if(fault==NONFINITE)p.pos[1]=NAN;
            if(fault==OLD_OWNER)p.time-=.25;
            if(fault==BAD_NATIVE)x.native[0]+=140.f;
            if(fault==NONFINITE_POS)x.native[2]=NAN;
            if(fault==DEAD)hp=0;
            if(fault==HP_MISMATCH)++hp;
            if(fault==PAUSE)larch_pause(&s,p,now,true);
            if(fault==BAD_PUBLICATION)p.serial+=2;
            if(fault==OTHER_LANE)p.pos[0]+=250.f;
            if(fault==RESTING)for(unsigned k=0;k<3;k++)x.native[k]=p.pos[k];
        }
        flight_note(&h,11,21,22,p,GU_TRAVEL);
        if(i<4)continue;
        unsigned src=x.source-rows[0].serial;
        assert(src<=i);
        LarchCheck c={.epoch=11,.actor=31,.info=32,.action=GU_TRAVEL,.now=now,
            .marker_age=now-rows[src].time-.001,.receipt_age=.115,.matched=true,.status=true,.seen=true,
            .marker={x.marker,x.hp,0,1,{x.packet[0],x.packet[1],x.packet[2]}}};
        if(i==8){
            if(fault==NO_MARKER)c.seen=false;
            if(fault==WRONG_MARKER)c.marker.pos[2]+=1350;
            if(fault==BAD_SEQ)c.marker.seq-=4;
            if(fault==OLD_MARKER)c.marker_age=.166;
            if(fault==OLD_RECEIPT)c.receipt_age=.55;
            if(fault==NO_STATUS)c.status=false;
            if(fault==NO_MATCH)c.matched=false;
            if(fault==BAD_AREA)c.marker.area=2;
            if(fault==BAD_ID)c.marker.id=5;
            if(fault==BAD_ACTION)c.action=0x1402;
            if(fault==CHANGED_ACTOR)c.actor+=1;
            if(fault==CHANGED_INFO)c.info+=1;
            if(fault==CHANGED_HOST)h.actor+=1;
            if(fault==CHANGED_OWNER_INFO)h.info+=1;
            if(fault==CHANGED_EPOCH)c.epoch+=1;
            if(fault==BAD_PATH)h.path[p.serial%FLIGHT_SAMPLES].serial=0;
            if(fault==BAD_PRIOR)h.path[(p.serial-1)%FLIGHT_SAMPLES].health=0;
            if(fault==NONFINITE_PRIOR)h.path[(p.serial-1)%FLIGHT_SAMPLES].time=NAN;
            if(fault==MISSING_STEP)continue;
            if(fault==BAD_AGE)c.now+=.12;
            if(fault==FUTURE)c.now-=.1;
            if(fault==BAD_MARKER_HP)c.marker.health+=1;
            if(fault==BRIDGE)f.bridge=1;
            if(fault==PAUSED)f.paused=true;
            if(fault==NOT_QUALIFIED)f.good=1;
        }
        int result=larch_step(&s,c,&h,p,x.native,hp,&ceiling);
        assert(ceiling==hp);
        if(i<8){assert(result==LARCH_IDLE);f=(FollowState){.good=3,.previous=p,.matched_at=now,.last=now};continue;}
        if(result==LARCH_AIR){
            assert(s.cedar==lane);
            FollowState trial={0};
            bool ok=cedar_handoff(&trial,&f,p,c.now,p.id,x.native,hp,separation(c.marker.pos,p.pos)<320);
            if(!ok){larch_clear(&s);continue;}
            assert(trial.good>=3 && !trial.paused && trial.previous.serial==p.serial);
            assert(i<18);f=trial;++count;
            if(i==8 && fault==DUPLICATE){
                assert(larch_step(&s,c,&h,p,x.native,hp,&ceiling)==LARCH_IDLE);
                assert(!s.cedar && ceiling==hp);
            }
        }else assert(result==LARCH_IDLE);
    }
    return count;
}
int main(void){
    for(unsigned i=1;i<=2;i++){
        const CedarRow *rows=i==1?cedar_1:cedar_2;
        unsigned total=trial(rows,i,GOOD);
        printf("lane %u accepted %u\n",i,total);fflush(stdout);
        assert(total==(i==1?6u:9u));
        for(unsigned f=1;f<MAX_CASE;f++){
            unsigned n=trial(rows,i,f);
            unsigned expected=(f==OUTSIDE_Z || f==BAD_PHASE || f==DUPLICATE)?1u:0u;
            if(n!=expected){printf("case %u got %u expected %u\n",f,n,expected);fflush(stdout);}
            assert(n==expected);
        }
    }
    printf("%u negatives on both lanes. No HP change.\n",MAX_CASE-1);
}
