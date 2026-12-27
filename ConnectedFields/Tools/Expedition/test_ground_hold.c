/* Replay the same measured gaps against the original and guarded follower.
   Each check gets an independent input pose. No native motion is simulated. */
#ifdef NDEBUG
#error This replay requires assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "replica.h"
#include "migration.h"
#include "ground_hold.h"

enum { GROUND_ACTION=0x0607, SPECIES=7 };

static void boundaries(void){
    const FieldSample next={101,1386,SPECIES,{33900,790,-13000},10.04};
    const FollowState matched={.previous={100,1386,SPECIES,{33900,790,-13000},10.},
                               .last=10.01,.matched_at=10.01,.good=3};
    const float location[]={30200,790,-13000};
    FollowState s=matched;
    assert(ground_hold(&s,next,10.05,GROUND_ACTION,location,1386,true));
    assert(s.paused && !s.good && !s.bridge && !s.last && !s.bridge_start);
    assert(s.matched_at==matched.matched_at && s.previous.serial==next.serial);
    assert(ground_hold(&s,next,10.08,GROUND_ACTION,location,1386,true));
    assert(!s.bridge && !s.good && s.matched_at==matched.matched_at);
    FieldSample wrong=next;
    wrong.time+=.001;
    assert(!ground_hold(&s,wrong,10.08,GROUND_ACTION,location,1386,true));
    wrong=next;wrong.pos[0]+=1;
    assert(!ground_hold(&s,wrong,10.08,GROUND_ACTION,location,1386,true));
    assert(!ground_hold(&s,next,10.14,GROUND_ACTION,location,1386,true));
    assert(!ground_hold(&s,matched.previous,10.08,GROUND_ACTION,location,1386,true));

    /* Test both ends of the no-write interval along one exact axis. */
    for(int n=3599;n<=4000;n++){
        float guest[]={33900.f-n,790,-13000};
        s=matched;
        assert(ground_hold(&s,next,10.05,GROUND_ACTION,guest,1386,true)==
               (n>=FOLLOW_FAR && n<4000));
    }
    /* A hold never renews matched_at. Even consecutive fresh, agreeing
       updates cannot extend that first match indefinitely. */
    s=matched;
    for(unsigned k=1;k<=6;k++){
        FieldSample q=next;
        q.serial=100+k;q.time=10.+.1*k;
        double now=q.time+.01;
        bool held=ground_hold(&s,q,now,GROUND_ACTION,location,1386,true);
        assert(held==(k<=5) && s.matched_at==matched.matched_at);
        if(!held){
            float guest[]={30200,790,-13000};
            uint32_t hp=1386;
            assert(!follow_sample(&s,q,now,q.id,guest,&hp,true));
            assert(!s.matched_at && !s.previous.serial && hp==1386 && guest[0]==30200);
        }
    }

    /* Each individual rejection starts with a valid, recently matched
       actor. Distinguish identity, chronology, geometry and authority. */
#define REJECT(change) do { \
        FollowState state=matched;FieldSample p=next;double now=10.05; \
        float pos[]={30200,790,-13000};uint32_t hp=1386; \
        unsigned action=GROUND_ACTION;bool agree=true; \
        change; \
        assert(!ground_hold(&state,p,now,action,pos,hp,agree)); \
    } while(0)
    REJECT(agree=false);
    REJECT(action=GU_TRAVEL);
    REJECT(hp=0);
    REJECT(hp--);
    REJECT(p.health--);
    REJECT(state.previous.health--);
    REJECT(hp=p.health=state.previous.health=100000);
    REJECT(state.matched_at=0);
    REJECT(state.matched_at=now+.01);
    REJECT(state.matched_at=now-.551);
    REJECT(state.good=2);
    REJECT(state.good=0;state.paused=true;state.bridge=1);
    REJECT(p.id++);
    REJECT(p.id=state.previous.id=10000);
    REJECT(p.serial=0);
    REJECT(state.previous.serial=0);
    REJECT(p.serial=99);
    REJECT(p=state.previous);
    REJECT(p.time=state.previous.time);
    REJECT(p.time=now+.001);
    REJECT(now=p.time+.091);
    REJECT(state.previous.time=p.time-.126);
    REJECT(state.previous.pos[0]-=100.f);
    REJECT(p.pos[0]=NAN);
    REJECT(pos[0]=INFINITY);
    REJECT(p.time=NAN);
    REJECT(now=NAN);
    REJECT(pos[1]+=300.f);
    REJECT(p.pos[1]=state.previous.pos[1]=pos[1]=1400.f);
    REJECT(p.pos[0]=state.previous.pos[0]=36600.f;pos[0]=32900.f);
    REJECT(pos[0]=27600.f;p.pos[0]=state.previous.pos[0]=31300.f);
#undef REJECT
}

int main(void){
    boundaries();
    FollowState old={0},current={0};
    Migration route={0};
    unsigned action,serial,hp,held_checks=0,accepted=0;
    double published,age,last=0,matched=0;
    float gap,x,y,z,guest[3];
    while(scanf("%u %lf %lf %u %u %f %f %f %f %f %f %f",
                &serial,&published,&age,&hp,&action,&gap,&x,&y,&z,
                guest,guest+1,guest+2)==12){
        FieldSample p={serial,hp,SPECIES,{x,y,z},published};
        double now=published+age;
        assert(now>last && action==GROUND_ACTION && hp>0);
        assert(fabsf(separation(p.pos,guest)-gap)<.01f);
        float before[3],trial[3];
        memcpy(before,guest,sizeof before);
        memcpy(trial,guest,sizeof trial);
        uint32_t prior_hp=hp,new_hp=hp;
        bool prior=follow_sample(&old,p,now,p.id,before,&prior_hp,true);
        assert(migration(&route,p,now,action,trial,current.good>=3 &&
                         now-current.matched_at<.25,true)==TRAVEL_NONE);
        bool held=ground_hold(&current,p,now,action,trial,new_hp,true);
        bool moved=!held && follow_sample(&current,p,now,p.id,trial,&new_hp,true);
        float step=separation(guest,trial);
        double elapsed=current.bridge ? now-current.bridge_start : 0.;
        assert(new_hp==hp && prior_hp==hp);
        if(serial<=9742){
            assert(prior==moved && moved==(serial==9742) && !held);
            if(moved)matched=now;
        }else{
            assert(matched && current.matched_at==matched);
            assert(!prior && !old.matched_at && !memcmp(guest,before,sizeof before));
            if(gap>=FOLLOW_FAR){
                assert(held && !moved && current.paused && !current.good &&
                       !current.bridge && current.previous.serial==serial);
                held_checks++;
            }else{
                assert(!held && gap>=FOLLOW_NEAR);
                assert(current.bridge==serial-9751);
            }
            if(moved){
                assert(current.bridge>=5 && elapsed>=.14);
                assert(step>0.f && step<=160.01f && step<=(now-last)*4800.+.01);
                assert(separation(p.pos,trial)<gap);
                if(!accepted)assert(serial==9757);
                accepted++;
            }else assert(!memcmp(guest,trial,sizeof trial));
        }
        printf("%u %d %d %u %d %.4f %.3f\n",serial,prior,held,current.bridge,
               moved,step,elapsed*1000.);
        last=now;
    }
    assert(feof(stdin) && held_checks==10 && accepted==9);
    return 0;
}
