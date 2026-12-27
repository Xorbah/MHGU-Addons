/* Feed the deployed policy the recorded owner and uncorrected native guest.
   Negative cases fork the same history immediately before the observed jump. */
#ifdef NDEBUG
#error The rollback test requires assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "replica.h"
#include "rollback.h"

typedef struct {
    FieldSample owner;
    double now;
    float guest[3];
    unsigned hp;
} Observation;

static bool check(Rollback *s,Observation r,bool agree){
    const float gap=separation(r.owner.pos,r.guest);
    float recorded[3];
    memcpy(recorded,r.guest,sizeof recorded);
    bool ok=rollback(s,r.owner,r.now,r.guest,r.hp,gap<200.f,agree);
    assert(memcmp(recorded,r.guest,sizeof recorded)==0);
    return ok;
}

static void negatives(Rollback history,const Observation event[5]){
    assert(history.count && history.near_time && !history.confirm);
    /* Use the same five updates in every branch. One invalid confirmation
       must prevent a release even if the other four were valid. */
    for(unsigned mode=0;mode<16;mode++){
        Rollback state=history;
        if(mode==0)state=(Rollback){0};
        if(mode==1)state.count=0;   /* Recent close lock but no historical evidence. */
        if(mode==2)state.near_time=event[0].now-.3;
        if(mode==3){
            for(unsigned j=0;j<state.count;j++)state.recent[j].time-=13.;
        }
        for(unsigned i=0;i<5;i++){
            Observation r=event[i];
            bool agree=true;
            switch(mode){
                case 4:agree=false;break;
                case 5:r.hp+=17;break;           /* Plausible, never observed. */
                case 6:r.guest[0]+=900.f;break;  /* Same HP, unrelated location. */
                case 7:r.hp=r.owner.health;break;
                case 8:if(i==3)r.owner.time=r.now-.181;break;
                case 9:if(i==2)r.owner.time=r.now+.010;break;
                case 10:if(i==3)r.owner.id++;break;
                case 11:if(i==2)r.owner.serial=event[1].owner.serial;break;
                case 12:if(i==3)r.guest[2]=NAN;break;
                case 13:if(i==3)r.owner.health=0;break;
                case 14:if(i==2)agree=false;break;
                case 15:if(i==3)r.owner.pos[0]-=1800.f;break;
            }
            assert(!check(&state,r,agree));
        }
    }
    /* More distinct readings alone are insufficient within 140 ms. */
    Rollback fast=history;
    for(unsigned i=0;i<5;i++){
        Observation r=event[i];
        r.now=event[0].now+i*.020;
        r.owner.time=r.now-.005;
        assert(!check(&fast,r,true));
    }
    assert(fast.confirm==5);
    Observation sixth=event[4];
    sixth.owner.serial++;
    sixth.now=event[0].now+.160;
    sixth.owner.time=sixth.now-.005;
    assert(check(&fast,sixth,true));
}

int main(void){
    (void)follow_sample;
    Rollback state={0},history={0};
    Observation row={0},event[5];
    unsigned tx,rx,count=0,restores=0;
    row.owner.id=7;
    while(scanf("%u %u %u %u %f %f %f %u %f %f %f",
                &row.owner.serial,&tx,&rx,&row.owner.health,
                &row.owner.pos[0],&row.owner.pos[1],&row.owner.pos[2],
                &row.hp,&row.guest[0],&row.guest[1],&row.guest[2])==11){
        row.owner.time=tx/1000.;
        row.now=rx/1000.;
        unsigned seq=row.owner.serial;
        if(seq==2627)history=state;
        if(seq>=2627 && seq<=2631)event[seq-2627]=row;
        bool release=check(&state,row,true);
        if(seq>=2627 && seq<2631)assert(state.confirm==seq-2626 && !release);
        if(release){
            assert(seq==2631 && !state.confirm && !state.near_time);
            assert(state.anchor.health==row.hp);
            assert(separation(state.anchor.pos,row.guest)<200.f);
            printf("%u %u %u %u\n",seq,state.anchor.serial,tx,rx);
            restores++;
        }
        count++;
    }
    assert(feof(stdin) && count>5 && restores==1);
    negatives(history,event);
    printf("passed %u\n",count);
    return 0;
}
