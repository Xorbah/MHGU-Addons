/* Source under test is extracted from the assembled candidate. */
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "gates.h"
#include "glide.h"
#include "policy.h"

typedef struct {
    Migration m;
    FlightHistory h;
    uint32_t epoch,action,hp;
    FieldSample p;
    double now;
    float pos[3];
    bool matched,path,owner;
} State;

static bool skip(State *s){
    FieldSample b=s->h.path[(s->p.serial-1)%FLIGHT_SAMPLES];
    return crest_departure(&s->m,&s->h,s->epoch,b,s->p,s->now,s->action,
                            s->pos,s->hp,s->matched,s->path,s->owner);
}

static void reject(State s,const char *name){
    Migration before=s.m;
    assert(!skip(&s) && s.m.last.serial==before.last.serial &&
           s.m.armed==before.armed && s.m.airborne==before.airborne);
    printf("reject %s\n",name);
}

static void controls(State base){
    State s=base;
    unsigned a=(s.p.serial-2)%FLIGHT_SAMPLES,b=(s.p.serial-1)%FLIGHT_SAMPLES;
    s.owner=false;reject(s,"owner");
    s=base;s.path=false;reject(s,"path");
    s=base;s.matched=false;reject(s,"matched");
    s=base;s.epoch++;reject(s,"epoch");
    s=base;s.hp--;reject(s,"hp");
    s=base;s.action=15362;reject(s,"action");
    s=base;s.m.last.id++;reject(s,"monster");
    s=base;s.h.actor=0;reject(s,"actor");
    s=base;s.m.armed=9;reject(s,"unarmed");
    s=base;s.m.ground.pos[0]=0;reject(s,"different_gate");
    s=base;s.h.path[b]=(FieldSample){0};reject(s,"no_middle");
    s=base;s.h.path[a].pos[2]+=1;reject(s,"wrong_history");
    s=base;s.h.path[b].time=s.p.time+.001;reject(s,"future_middle");
    s=base;s.h.path[b].pos[1]+=45;reject(s,"wrong_rise");
    s=base;s.h.path[b].pos[0]+=8;reject(s,"diagonal");
    s=base;s.h.path[b].health--;reject(s,"middle_hp");
    s=base;s.h.path[b].id++;reject(s,"middle_id");
    s=base;s.pos[0]+=100;reject(s,"guest_far");
    s=base;s.now=s.p.time+.051;reject(s,"stale");
    s=base;s.now=s.p.time-.001;reject(s,"future");
    s=base;s.m.contact=s.now-.121;reject(s,"no_recent_contact");
    s=base;s.p.pos[0]+=600;s.h.path[s.p.serial%FLIGHT_SAMPLES]=s.p;reject(s,"backtrack");
    s=base;s.p.pos[1]-=180;s.h.path[s.p.serial%FLIGHT_SAMPLES]=s.p;reject(s,"slow_second");
    s=base;s.p.pos[2]+=90;s.h.path[s.p.serial%FLIGHT_SAMPLES]=s.p;reject(s,"sideways");
}

int main(void){
    (void)pose_current;(void)hop_origin;(void)flight_repeat;(void)retry_flight;
    unsigned code,epoch,n;
    while(scanf("%u %u %u",&code,&epoch,&n)==3){
        FlightHistory trail={0};
        Migration m={0},baseline={0};
        FollowState follow={0};
        unsigned approved=0,flight=0,land=0;
        for(unsigned i=0;i<n;i++){
            FieldSample p={.id=7};
            unsigned checks;
            assert(scanf("%u %u %lf %f %f %f %u",&p.serial,&p.health,&p.time,p.pos,
                         p.pos+1,p.pos+2,&checks)==7);
            flight_note(&trail,epoch,11,12,p,GU_TRAVEL);
            if(code!=1 && i==0){
                float off[3]={p.pos[0]+160,p.pos[1],p.pos[2]};
                float above[3]={p.pos[0],p.pos[1]+75,p.pos[2]};
                assert(area_two_launch(p.pos)==ROUTE_VALLEY);
                assert(!area_two_launch(off) && !area_two_launch(above));
                Migration bad={0};float far[3]={p.pos[0]+325,p.pos[1],p.pos[2]};
                assert(!field_travel(&bad,p,p.time+.01,GU_TRAVEL,p.pos,false,true) && !bad.armed);
                assert(!field_travel(&bad,p,p.time+.01,GU_TRAVEL,p.pos,true,false) && !bad.armed);
                assert(!field_travel(&bad,p,p.time+.01,GU_TRAVEL,far,true,true) && !bad.armed);
                if(code==3){
                    m.last=p;m.last.serial--;m.last.time-=.06;
                    m.ground=m.last;m.ground.pos[0]=12940;
                    m.landed=p.time-14.;m.departed=true;m.contact=p.time-.06;
                }
            }
            for(unsigned j=0;j<checks;j++){
                unsigned seen,agree;
                State s={.m=m,.h=trail,.epoch=epoch,.action=GU_TRAVEL,.hp=p.health,
                         .p=p,.owner=true};
                assert(scanf("%lf %u %u %f %f %f",&s.now,&seen,&agree,s.pos,s.pos+1,s.pos+2)==6);
                s.path=seen;s.matched=follow.good>=3 && s.now>=follow.matched_at &&
                                       s.now-follow.matched_at<.12 && !follow.bridge;
                if(code==1 && p.serial==6298 && j==0){
                    assert(s.matched && s.path && m.last.serial==6296);
                    assert(flight_seen(&trail,epoch,p,s.now,s.now-.098,
                                       trail.path[6295%FLIGHT_SAMPLES].pos));
                    controls(s);
                }
                bool promote=skip(&s);
                assert(promote==(code==1 && p.serial==6298 && !j));
                int move=TRAVEL_AIR;
                if(promote){
                    m=s.m;approved++;
                    assert(m.airborne && m.last.serial==p.serial && !skip(&s));
                }else move=field_travel(&m,p,s.now,GU_TRAVEL,s.pos,true,agree);
                if(code==1){
                    int old=field_travel(&baseline,p,s.now,GU_TRAVEL,s.pos,true,agree);
                    assert(old==(p.serial==6300?TRAVEL_AIR:TRAVEL_NONE));
                    if(p.serial<6298){
                        uint32_t hp=p.health;
                        follow_sample(&follow,p,s.now,p.id,s.pos,&hp,agree);
                    }
                }else{
                    bool lift=takeoff_step(&s.m,&m,&trail,epoch,p,s.now,GU_TRAVEL,s.pos,
                                           p.health,s.path,true);
                    assert(lift==(p.serial==6652));
                    if(lift)approved++;
                    if(p.serial==6652){
                        Migration other=m;
                        FieldSample wrong=p;wrong.serial++;wrong.time+=.04;
                        wrong.pos[0]+=750.f;wrong.pos[1]+=450.f;
                        assert(!field_travel(&other,wrong,wrong.time+.01,GU_TRAVEL,s.pos,true,true)
                               && !other.airborne);
                    }
                    if(p.serial>=6653 && p.serial<6692)assert(move==TRAVEL_AIR);
                    /* The measured 261.74 ms gap legitimately resets the
                       original policy. Never imply a completed flight. */
                    if(p.serial>=6692)assert(!move && !m.armed && !m.airborne);
                }
                if(move==TRAVEL_AIR)flight++;
                if(move==TRAVEL_LAND)land=p.serial;
            }
        }
        assert(approved==1 && !land && (code==1?m.airborne:!m.airborne));
        printf("pass %u %u %u\n",code,flight,land);
    }
    return 0;
}
