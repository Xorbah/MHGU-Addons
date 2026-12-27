/* Replay an unmodified marker stream through the policy. Guest positions
   are the original observations, not a simulation of the corrected game. */
#ifdef NDEBUG
#error The migration replay requires assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "replica.h"
#include "migration.h"

/* Match the recorded pointer layout with a substitute word reader. A
   null lookup must short-circuit before another read is attempted. */
static uint32_t quest_ptr, data_ptr, quest_id;
static uint32_t word(uint32_t address){
    if(address==0x1a8ad90)return quest_ptr;
    if(quest_ptr && address==quest_ptr+0xa4)return data_ptr;
    assert(data_ptr && address==data_ptr+8);
    return quest_id;
}
#include "quest_guard.h"

static void quest_cases(void){
    quest_id=10106;
    assert(!local_quest());
    quest_ptr=0x19ab4b30;
    assert(!local_quest());
    data_ptr=0x173cf398;
    assert(local_quest());
    data_ptr=0x17acfed8;
    assert(local_quest());
    const uint32_t others[]={0,303,723,10101,10105,10107,0x10000+10106};
    for(unsigned i=0;i<sizeof others/sizeof *others;i++){
        quest_id=others[i];
        assert(!local_quest());
    }
}

static void rejected(Migration before,FieldSample p,double now,unsigned action,
                     const float guest[3],bool matched,bool agree){
    assert(migration(&before,p,now,action,guest,matched,agree)==TRAVEL_NONE);
    assert(!before.armed && !before.airborne && !before.landed);
}

/* Mutate one input at a time, leaving the real trace intact. */
static void negatives(Migration before,FieldSample p,double now,unsigned action,
                      const float guest[3],int move){
    FieldSample bad=p;
    rejected(before,p,p.time+.181,action,guest,true,true);
    rejected(before,p,p.time-.01,action,guest,true,true);
    bad.health=0;
    rejected(before,bad,now,action,guest,true,true);
    bad=p;bad.pos[0]=NAN;
    rejected(before,bad,now,action,guest,true,true);
    if(!before.last.serial){
        rejected(before,p,now,action,guest,false,true);
        rejected(before,p,now,action,guest,true,false);
        rejected(before,p,now,0x0202,guest,true,true);
        bad=p;bad.pos[0]-=9000.f;
        rejected(before,bad,now,action,bad.pos,true,true);
        return;
    }
    bad=p;bad.id++;
    rejected(before,bad,now,action,guest,true,true);
    Migration copy=before;
    bad=p;bad.serial=before.last.serial;
    assert(migration(&copy,bad,now,action,guest,true,true)==TRAVEL_NONE);
    assert(copy.last.time==before.last.time && copy.landed==before.landed);
    if(move==TRAVEL_AIR){
        rejected(before,p,now,0x0202,guest,true,true);
        copy=before;copy.contact=now-.241;
        rejected(copy,p,now,action,guest,true,false);
        /* The corridor check must also reject a short, plausible sideways
           step off the measured course, without relying on the speed cap. */
        bad=p;bad.pos[2]+=1900.f;
        copy=before;copy.last.pos[2]+=1900.f;
        rejected(copy,bad,now,action,guest,true,true);
    }else if(move==TRAVEL_LAND){
        bad=p;bad.pos[1]+=300.f;
        rejected(before,bad,now,action,guest,true,true);
        bad=p;bad.pos[0]-=1100.f;
        rejected(before,bad,now,action,guest,true,true);
        copy=before;
        assert(migration(&copy,p,now,action,guest,false,false)==TRAVEL_NONE);
    }else if(move==TRAVEL_REWIND){
        copy=before;
        assert(migration(&copy,p,now,action,p.pos,false,true)==TRAVEL_NONE);
        copy=before;
        assert(migration(&copy,p,now,action,guest,false,false)==TRAVEL_NONE);
        copy=before;copy.landed=now-105.01;
        rejected(copy,p,now,action,guest,false,true);
        bad=p;bad.pos[0]+=10000.f;
        rejected(before,bad,now,action,guest,false,true);
    }
}

int main(void){
    quest_cases();
    (void)follow_sample;
    Migration trip={0};
    unsigned seq,tx,rx,hp,action,n=0;
    float pos[3],guest[3];
    while(scanf("%u %u %u %u %f %f %f %f %f %f %u",
                &seq,&tx,&rx,&hp,&pos[0],&pos[1],&pos[2],
                &guest[0],&guest[1],&guest[2],&action)==11){
        FieldSample p={.serial=seq,.health=hp,.id=7,.time=tx/1000.};
        memcpy(p.pos,pos,sizeof pos);
        double now=rx/1000.;
        Migration before=trip;
        /* The owner and guest markers were joined and checked in Python.
           Only the first ground record is given a prior local lock. */
        int move=migration(&trip,p,now,action,guest,n==0,true);
        negatives(before,p,now,action,guest,move);
        assert(!memcmp(pos,p.pos,sizeof pos) && p.health==hp);
        printf("%u %d %u %u\n",seq,move,trip.high,trip.stable);
        n++;
    }
    assert(feof(stdin) && n);
    return 0;
}
