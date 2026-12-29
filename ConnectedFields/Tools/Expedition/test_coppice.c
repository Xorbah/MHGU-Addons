#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "replica.h"
#include "coppice.h"

/* Real owner publications and guest [replica-check] ages. Native actor
   positions are adjacent [glide] observations, not direct callback reads. */
typedef struct {FieldSample prior,p;double age;unsigned marker;double marker_age;float pos[3];} Window;
static const Window window[]={
{{13586,717,7,{32291.16f,776.09f,-13955.77f},3.730510},{13587,717,7,{32283.98f,775.95f,-13950.43f},3.766217},.0155,4291,.016,{32282.45f,775.92f,-13949.30f}},
{{13589,706,7,{32273.20f,775.74f,-13942.43f},3.864427},{13590,706,7,{32263.70f,775.51f,-13935.37f},3.897818},.0542,4292,.152,{32270.24f,775.64f,-13940.23f}},
{{13592,706,7,{32215.30f,773.04f,-13899.41f},4.082454},{13593,706,7,{32194.58f,771.98f,-13884.01f},4.115751},.2258,4293,.2979,{32200.39f,772.28f,-13888.32f}},
{{13599,706,7,{31343.95f,753.98f,-13252.00f},4.901165},{13600,706,7,{31327.30f,754.12f,-13239.63f},4.941179},.3155,4298,.3066,{32178.86f,771.18f,-13872.33f}},
{{13603,706,7,{31176.64f,755.48f,-13202.37f},5.889056},{13604,706,7,{31132.19f,755.90f,-13230.70f},5.901447},.0357,4301,.048,{32178.86f,771.18f,-13872.33f}},
{{13604,706,7,{31132.19f,755.90f,-13230.70f},5.901447},{13605,706,7,{31129.59f,755.93f,-13232.41f},6.012132},.0258,4302,.025,{32178.86f,771.18f,-13872.33f}},
{{13605,706,7,{31129.59f,755.93f,-13232.41f},6.012132},{13606,706,7,{31129.59f,755.93f,-13232.41f},6.067736},.0234,4302,.078,{32335.69f,776.95f,-13988.85f}},
{{13606,706,7,{31129.59f,755.93f,-13232.41f},6.067736},{13607,706,7,{31129.59f,755.93f,-13232.41f},6.125250},.0051,4302,.118,{32328.25f,776.81f,-13983.32f}},
{{13609,706,7,{31128.80f,755.94f,-13232.93f},6.199601},{13610,706,7,{31127.25f,755.97f,-13233.99f},6.223938},.0138,4303,.109,{32307.26f,776.40f,-13967.73f}},
};
enum {BASE,RENUMBER,NO_OLD,NO_CUT,NO_PAUSE,MISSING_LOW,MISSING_HIGH,NO_PROGRESS,
      CHANGE_ACTOR,CHANGE_INFO,CHANGE_HUNT,CHANGE_ID,LOST_STATUS,LOST_RECHECK,NO_RECEIPT,
      WRONG_SUM,WRONG_AMOUNT,EXTRA_RECEIPT,NO_SINGLE,DEAD,GUEST_DEAD,HEAL,OLD_HEALTH,
      NEW_DAMAGE,STALE_MARKER,STALE_RECEIPT,STALE_OWNER,BAD_PRIOR,TELEPORT,FOREIGN_POS,
      TIMED_OUT,BAD_RECOVERY,EARLY_BRIDGE,STILL_BRIDGING,NO_PAUSED,REWIND,DUPLICATE,
      OUTSIDE,TOO_LARGE,NAN_POSE,NO_LOW_FIRST,COUNT};

static unsigned replay(unsigned fault){
    Coppice s={0};
    FollowState f={0};
    unsigned changed=fault==RENUMBER,lo=changed?947:706,hi=lo+(changed?5:fault==TOO_LARGE?33:11);
    for(unsigned k=0;k<9;k++){
        Window w=window[k];
        if((k==0 && fault==NO_OLD) || (k==1 && fault==NO_CUT) || (k==3 && fault==NO_PAUSE) ||
           (k==5 && fault==MISSING_LOW) || (k==6 && fault==MISSING_HIGH))continue;
        w.p.serial+=changed*4000;w.prior.serial+=changed*4000;
        w.prior.health=w.p.health=k?lo:hi;
        uint32_t hp=(k<=1 || k>=6)?hi:lo;
        CoppiceCheck c={.p=w.p,.prior=w.prior,.epoch=45+changed,.actor=70+changed,.info=71+changed,
            .seq=(k?233u:232u)+changed*80,.total=503+(k?hi-lo:0)+changed*20,.amount=k?hi-lo:1,
            .marker=w.marker,.before=hp,.after=k==1?lo:hp,.good=3,.now=w.p.time+w.age,
            .marker_age=w.marker_age,.receipt_age=k==2?.3023:k==3?.4218:.12,.verified=true};
        memcpy(c.pos,w.pos,sizeof c.pos);
        if(k==1){
            if(fault==WRONG_SUM)c.total++;
            if(fault==WRONG_AMOUNT)c.amount++;
            if(fault==NO_SINGLE)c.seq++;
            if(fault==LOST_RECHECK)c.verified=false;
        }
        if(k<2){coppice_record(&s,c);continue;}
        if(k<4){
            if(k==3 && fault==LOST_STATUS)c.verified=false;
            coppice_pause(&s,c);
            f=(FollowState){.previous=c.p,.matched_at=4.86,.paused=true};
            continue;
        }
        float pos[3];memcpy(pos,c.pos,sizeof pos);
        bool ok=follow_sample(&f,c.p,c.now,7,pos,&hp,true);
        if(ok)return 0;
        assert(hp==c.before && !memcmp(pos,c.pos,sizeof pos));
        c.good=f.good;c.paused=f.paused;c.recovering=f.recovering;c.bridge=f.bridge;
        if(k==4 && fault==NO_LOW_FIRST)c.before=c.after=hi;
        if(k==6 && fault==EARLY_BRIDGE)c.bridge=2;
        if(k==7 && fault==DUPLICATE)c.p.serial--;
        if(k==8){
            switch(fault){
            case NO_PROGRESS:c.marker=4302;break;
            case CHANGE_ACTOR:c.actor++;break;
            case CHANGE_INFO:c.info++;break;
            case CHANGE_HUNT:c.epoch++;break;
            case CHANGE_ID:c.p.id++;break;
            case NO_RECEIPT:c.verified=false;break;
            case EXTRA_RECEIPT:c.seq++;break;
            case DEAD:c.p.health=0;break;
            case GUEST_DEAD:c.before=0;break;
            case HEAL:c.before=c.after=lo-1;break;
            case OLD_HEALTH:c.before=c.after=hi+1;break;
            case NEW_DAMAGE:--c.p.health;break;
            case STALE_MARKER:c.marker_age=.28;break;
            case STALE_RECEIPT:c.receipt_age=.4;break;
            case STALE_OWNER:c.now+=.1;break;
            case BAD_PRIOR:c.prior.health++;break;
            case TELEPORT:c.p.pos[1]+=99;break;
            case FOREIGN_POS:c.pos[0]+=6;break;
            case TIMED_OUT:s.cut.now-=2;break;
            case BAD_RECOVERY:c.good=2;break;
            case STILL_BRIDGING:c.bridge=3;break;
            case NO_PAUSED:c.paused=false;break;
            case REWIND:c.marker-=5;break;
            case OUTSIDE:c.pos[2]=0;break;
            case NAN_POSE:c.pos[0]=NAN;break;
            }
        }
        bool allow=coppice_step(&s,c);
        if(allow){
            assert(k==8 && !f.bridge && f.good==1 && !coppice_step(&s,c));
            return c.p.serial;
        }
    }
    return 0;
}
int main(void){
    assert(replay(BASE)==13610 && replay(RENUMBER)==17610);
    for(unsigned j=NO_OLD;j<COUNT;j++){
        if(replay(j)){printf("fault admitted %u\n",j);fflush(stdout);return 1;}
    }
    printf("Conditional candidate #13610. Different identities, HP, delta, serials passed. %u refusals passed.\n",COUNT-NO_OLD);
}
