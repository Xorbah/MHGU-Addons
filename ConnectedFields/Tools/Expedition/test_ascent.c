/* Offline Pool callback replay. All inputs and any hypothetical retry stay local. */
#ifdef NDEBUG
#error Assertions required for ascent replay
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"
#include "glide.h"
#include "ascent.h"

typedef struct {
    Migration prior,next;
    FlightHistory trail;
    FieldSample p;
    uint32_t epoch,action,hp;
    double now;
    float native[3];
    bool seen,owner;
} Step;

static bool lift(const Step *s){
    return takeoff_step(&s->prior,&s->next,&s->trail,s->epoch,s->p,s->now,
                        s->action,s->native,s->hp,s->seen,s->owner);
}

static void negative(const char *name,Step s){
    assert(!lift(&s));
    printf("reject %u %s\n",s.p.serial,name);
}

static void lift_controls(Step original){
    Step s=original;
    s.seen=false;negative("no_path",s);
    s=original;s.owner=false;negative("no_owner",s);
    s=original;s.action=2050;negative("wrong_action",s);
    s=original;s.epoch++;negative("different_epoch",s);
    s=original;s.hp--;negative("different_hp",s);
    s=original;s.p.id++;negative("changed_actor",s);
    s=original;s.now=s.p.time+.051;negative("stale",s);
    s=original;s.now=s.p.time-.001;negative("future",s);
    s=original;s.prior.armed=2;s.next.armed=3;negative("too_early",s);
    s=original;s.prior.rising=1;negative("already_rising",s);
    s=original;s.next.airborne=true;negative("already_air",s);
    s=original;s.next.rising=0;negative("no_rise",s);
    s=original;s.trail.path[s.p.serial%FLIGHT_SAMPLES]=(FieldSample){0};
    negative("missing_current",s);
    s=original;s.trail.path[s.prior.last.serial%FLIGHT_SAMPLES]=(FieldSample){0};
    negative("missing_previous",s);
    s=original;s.native[0]+=100.f;negative("guest_far",s);
    s=original;s.prior.last.serial-=1;
    s.trail.path[s.prior.last.serial%FLIGHT_SAMPLES]=s.prior.last;negative("missed_step",s);
    s=original;s.prior.last.time=s.p.time-.081;
    s.trail.path[s.prior.last.serial%FLIGHT_SAMPLES]=s.prior.last;negative("long_step",s);
    s=original;s.prior.last.time=s.p.time-.014;
    s.trail.path[s.prior.last.serial%FLIGHT_SAMPLES]=s.prior.last;negative("short_step",s);
    for(unsigned i=0;i<3;i++){
        s=original;
        if(i==0)s.p.pos[0]+=5.f;
        else s.p.pos[1]=s.prior.last.pos[1]+(i==1?334.f:366.f);
        s.next.last=s.p;s.trail.path[s.p.serial%FLIGHT_SAMPLES]=s.p;
        negative(i==0?"horizontal":i==1?"small_step":"large_step",s);
    }
}

static void retry_controls(Migration m,FieldSample p,uint32_t epoch,double now){
    #define NO_RETRY(name,condition) do{assert(!(condition));printf("retry_reject %s\n",name);}while(0)
    NO_RETRY("already_retried",retry_flight(&m,p,GU_TRAVEL,epoch,epoch,now,p.serial));
    NO_RETRY("different_epoch",retry_flight(&m,p,GU_TRAVEL,epoch,epoch+1,now,0));
    NO_RETRY("changed_action",retry_flight(&m,p,2050,epoch,epoch,now,0));
    NO_RETRY("too_early",retry_flight(&m,p,GU_TRAVEL,epoch,epoch,p.time+.028,0));
    NO_RETRY("too_late",retry_flight(&m,p,GU_TRAVEL,epoch,epoch,p.time+.042,0));
    Migration other=m;
    other.settling=now;NO_RETRY("settling",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    other=m;other.landed=now;NO_RETRY("landed",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    other=m;other.airborne=false;NO_RETRY("not_airborne",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    other=m;other.last.health--;NO_RETRY("changed_hp",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    other=m;other.last.id++;NO_RETRY("changed_id",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    other=m;other.last.pos[0]+=1.f;NO_RETRY("changed_xyz",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    other=m;other.last.time-=.001;NO_RETRY("changed_clock",retry_flight(&other,p,GU_TRAVEL,epoch,epoch,now,0));
    #undef NO_RETRY
}

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_seen;
    unsigned epoch,first,n,attempts=0,lifts=0;
    while(scanf("%u %u %u",&epoch,&first,&n)==3){
        Migration trip={0},plain={0},hypothetical={0};
        FlightHistory trail={0};
        double deadline=0.;
        for(unsigned i=0;i<n;i++){
            unsigned count;
            FieldSample p={.id=7};
            assert(scanf("%u %u %lf %f %f %f %u",&p.serial,&p.health,&p.time,
                         p.pos,p.pos+1,p.pos+2,&count)==7);
            flight_note(&trail,epoch,11,12,p,GU_TRAVEL);
            if(deadline){
                /* Only a conditional test of what happens if the new page is
                   visible in time. The log doesn't timestamp that commit. */
                assert(p.serial==6601 && count==0 && p.time<deadline);
                assert(!retry_flight(&hypothetical,p,GU_TRAVEL,epoch,epoch,deadline,6600));
                assert(field_travel(&hypothetical,p,deadline,GU_TRAVEL,p.pos,true,true)==TRAVEL_AIR);
                deadline=0.;
            }
            for(unsigned j=0;j<count;j++){
                Step s={.prior=trip,.p=p,.hp=p.health,.action=GU_TRAVEL,.epoch=epoch,.trail=trail,.owner=true};
                unsigned seen,match,repeat,logged;
                assert(scanf("%lf %u %u %u %u %f %f %f",&s.now,&seen,&match,&repeat,&logged,
                             s.native,s.native+1,s.native+2)==8);
                s.seen=seen!=0;
                if(retry_flight(&trip,p,GU_TRAVEL,epoch,epoch,s.now,0)){
                    assert(p.serial==6600 && repeat && seen);
                    retry_controls(trip,p,epoch,s.now);
                    attempts++;
                    deadline=s.now+.0015;hypothetical=trip;
                    assert(flight_repeat(&trip,p,GU_TRAVEL,deadline,p.health,true,0));
                    assert(!flight_repeat(&trip,p,GU_TRAVEL,deadline,p.health,true,p.serial));
                }
                int m=field_travel(&trip,p,s.now,GU_TRAVEL,s.native,true,match);
                assert(m==field_travel(&plain,p,s.now,GU_TRAVEL,s.native,true,match));
                assert(m==(repeat?TRAVEL_NONE:(int)logged));
                s.next=trip;
                bool use=lift(&s);
                assert(use==(p.serial==first));
                if(use){
                    assert(m==TRAVEL_NONE && !trip.airborne && trip.rising==1);
                    lift_controls(s);lifts++;
                    printf("lift %u %u %u\n",p.serial,s.prior.armed,trip.armed);
                }
                if(p.serial==first+1)assert(m==TRAVEL_AIR && trip.airborne);
                assert(trip.last.serial==plain.last.serial && trip.airborne==plain.airborne &&
                       trip.rising==plain.rising && trip.armed==plain.armed);
            }
        }
        assert(trip.airborne && !deadline);
    }
    assert(lifts==2 && attempts==1 && !ferror(stdin));
    return 0;
}
