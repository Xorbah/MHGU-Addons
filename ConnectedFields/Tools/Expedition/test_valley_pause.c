/* Offline only. Both the baseline timing and follow-up run on identical data. */
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "gates.h"
#include "glide.h"
#include "valley_pause.h"

typedef struct {
    Migration m;FlightHistory trail;FieldSample p;
    uint32_t epoch,action,hp;double now;
    bool direct,on_path,owner;
} Case;

static bool resume(const Case *s){
    return valley_resume(&s->m,&s->trail,s->epoch,s->p,s->now,s->action,s->hp,
                         s->direct,s->on_path,s->owner);
}

static void controls(Case base){
    Case s;
    unsigned mid=(base.p.serial-1)%FLIGHT_SAMPLES;
    #define REJECT(label,change) do{s=base;change;assert(!resume(&s));printf("reject %s\n",label);}while(0)
    REJECT("no_direct",s.direct=false);
    REJECT("no_marker",s.on_path=false);
    REJECT("no_owner",s.owner=false);
    REJECT("wrong_epoch",s.epoch++);
    REJECT("wrong_action",s.action=15362);
    REJECT("new_health",s.hp--);
    REJECT("new_identity",s.p.id++);
    REJECT("ordinary_valley",s.m.ground.pos[0]=13030);
    REJECT("settling",s.m.settling=s.now);
    REJECT("lost_flight",s.m.airborne=false);
    REJECT("insufficient_height",s.m.high=2);
    REJECT("missing_history",s.trail.path[mid].serial=0);
    REJECT("changed_history",s.trail.path[mid].health--);
    REJECT("off_track",s.trail.path[mid].pos[2]+=90.f);
    REJECT("bad_peak",s.trail.path[mid].pos[1]+=600.f);
    REJECT("too_fast",s.trail.path[mid].time-=.16);
    REJECT("changed_page",s.p.pos[0]+=5.f);
    REJECT("stale",s.now=s.p.time+.051);
    REJECT("future",s.now=s.p.time-.001);
    REJECT("expired_contact",s.m.contact=s.now-.651);
    #undef REJECT
}

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_repeat;
    unsigned epoch,mode=0;
    double late1,late2,marker_at;
    float marker[3];
    while(scanf("%u %lf %lf %lf %f %f %f",&epoch,&late1,&late2,&marker_at,
                marker,marker+1,marker+2)==7){
        Migration m={0},old={0};
        FlightHistory trail={0};
        unsigned count=0,held=0,first_air=0,landed=0,resumed=0,stop=0;
        for(unsigned k=6634;k<=6726;k++){
            FieldSample p={.serial=k,.id=7};
            double age;
            assert(scanf("%u %lf %f %f %f %lf",&p.health,&p.time,p.pos,p.pos+1,p.pos+2,&age)==6);
            flight_note(&trail,epoch,11,12,p,GU_TRAVEL);
            if(age<0)continue;
            double now=p.time+age;
            Case s={.m=m,.trail=trail,.p=p,.epoch=epoch,.action=GU_TRAVEL,.hp=p.health,
                    .now=now,.direct=true,.on_path=true,.owner=true};
            if(mode && k==6693){
                assert(m.last.serial==6688);
                s.direct=separation(marker,p.pos)<320.f;
                s.on_path=flight_seen(&trail,epoch,p,now,marker_at,marker);
                assert(s.direct && s.on_path && resume(&s));
                controls(s);
            }
            bool ok=resume(&s);
            if(ok)resumed=k;
            assert(ok==(k==(mode?6693:6692)));
            int move=valley_travel(&m,p,now,GU_TRAVEL,p.pos,true,true,ok);
            int baseline=field_travel(&old,p,now,GU_TRAVEL,p.pos,true,true);
            if(ok){
                assert(!baseline && !old.airborne && move==TRAVEL_AIR);
                stop=k;
            }
            if(mode && k==6691){
                assert(move==TRAVEL_NONE && m.last.serial==6688);
                for(unsigned i=0;i<2;i++){
                    double t=i?late2:late1;
                    assert(t-p.time>.18 && valley_high(&m,&trail,epoch,p,t,GU_TRAVEL,true));
                    assert(!valley_high(&m,&trail,epoch,p,t,GU_TRAVEL,false));
                    assert(!valley_high(&m,&trail,epoch,p,p.time+.321,GU_TRAVEL,true));
                    ++held;
                }
            }
            if(move==TRAVEL_AIR){if(!first_air)first_air=k;++count;}
            if(move==TRAVEL_LAND)landed=k;
            if(k==6724 || k==6725)assert(move==TRAVEL_NONE && m.settling);
        }
        assert(first_air==6653 && landed==6726 && resumed==stop && held==2*mode);
        printf("pass %u %u %u %u %u %u\n",mode,first_air,count,held,resumed,landed);
        ++mode;
    }
    assert(mode==2 && !ferror(stdin));
    return 0;
}
