/* Exercise the optional first contact without advancing landing authority. */
#ifdef NDEBUG
#error This replay requires assertions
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
#include "touchdown.h"

typedef struct {
    Migration before,after;
    FlightHistory path;
    FieldSample p;
    uint32_t epoch,hp,action;
    double now;
    float pos[3];
    bool on_path,owner_agrees;
} Case;

static bool allowed(const Case *c){
    return first_contact(&c->before,&c->after,&c->path,c->epoch,c->p,c->now,
                         c->action,c->pos,c->hp,c->on_path,c->owner_agrees);
}

static void rejected(const char *name,Case c){
    if(allowed(&c)){
        fprintf(stderr,"Unexpected provisional contact: %s\n",name);
        assert(false);
    }
    printf("reject %s\n",name);
}

static void controls(Case original){
    Case c=original;
    c.owner_agrees=false; rejected("no_owner_support",c);
    c=original;c.on_path=false; rejected("no_path_support",c);
    c=original;c.epoch++; rejected("wrong_epoch",c);
    c=original;c.hp--; rejected("different_guest_hp",c);
    c=original;c.action=0x0202; rejected("wrong_action",c);
    /* Keep the callback clock equal to the settling clock, isolating the
       provisional 50 ms age limit from the ordinary 180 ms expiry. */
    c=original;c.after.settling=c.now=c.p.time+.051; rejected("stale",c);
    c=original;c.after.settling=c.now=c.p.time-.001; rejected("future",c);
    c=original;c.p.id++; rejected("new_actor",c);
    c=original;c.before.airborne=false; rejected("not_airborne",c);
    c=original;c.after.settling=0; rejected("no_ground_transition",c);
    c=original;c.after.stable=2; rejected("later_ground_sample",c);
    c=original;c.path.path[(c.p.serial-2)%FLIGHT_SAMPLES]=(FieldSample){0};
    rejected("missing_high_history",c);
    c=original;c.pos[0]+=5500.f; rejected("guest_off_route",c);
    c=original;c.pos[1]=c.p.pos[1]; rejected("already_grounded",c);
    c=original;c.p.pos[1]+=300.f;c.after.last=c.p;
    c.path.path[c.p.serial%FLIGHT_SAMPLES]=c.p;
    rejected("wrong_landing",c);
    c=original;
    const float valley_start[3]={13030.f,-46.f,-3142.f};
    /* Change only the origin. The unmodified terminal evidence must not
       authorize an abrupt drop for an approach from the valley launch. */
    for(int j=0;j<3;j++)
        c.before.ground.pos[j]=c.after.ground.pos[j]=valley_start[j];
    rejected("valley_route",c);

    /* A second pass through the real handler sees a duplicate serial. */
    c=original;c.before=c.after;c.now+=.004;
    assert(field_travel(&c.after,c.p,c.now,c.action,c.pos,true,true)==TRAVEL_NONE);
    assert(c.after.stable==1 && c.after.settling==original.after.settling);
    rejected("same_serial_second_pass",c);
}

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_repeat;
    Migration plain={0},trip={0};
    FlightHistory history={0};
    unsigned epoch,health,serial,checks,contacts=0,landings=0;
    double published,age,marker_age,first=0.;
    float point[3],x,y,z;
    assert(scanf("%lf %f %f %f",&marker_age,point,point+1,point+2)==4);
    int n;
    while((n=scanf("%u %u %u %lf %f %f %f %u",&serial,&health,&epoch,&published,
                   &x,&y,&z,&checks))!=EOF){
        assert(n==8 && health && epoch);
        FieldSample p={.serial=serial,.health=health,.id=7,.time=published,.pos={x,y,z}};
        flight_note(&history,epoch,11,12,p,GU_TRAVEL);
        for(unsigned i=0;i<checks;i++){
            unsigned seen,match,repeat,logged;
            float guest[3];
            assert(scanf("%lf %u %u %u %u %f %f %f",&age,&seen,&match,&repeat,&logged,
                         guest,guest+1,guest+2)==8);
            double now=published+age;
            Migration before=trip;
            int expected=field_travel(&plain,p,now,GU_TRAVEL,guest,true,match!=0);
            int move=field_travel(&trip,p,now,GU_TRAVEL,guest,true,match!=0);
            assert(move==expected && move==(repeat ? TRAVEL_NONE : (int)logged));
            Case c={.before=before,.after=trip,.path=history,.p=p,.epoch=epoch,
                    .hp=health,.action=GU_TRAVEL,.now=now,.pos={guest[0],guest[1],guest[2]},
                    .on_path=seen!=0,.owner_agrees=true};
            bool contact=allowed(&c);
            assert(contact==(serial==8781));
            if(contact){
                assert(!contacts && before.airborne && !before.settling && before.high>=3);
                assert(before.last.serial==8780 && before.last.pos[1]>9700.f);
                assert(trip.settling==now && trip.stable==1 && !trip.landed);
                assert(flight_seen(&history,epoch,p,now,now-marker_age,point));
                first=now;
                contacts++;
                controls(c);
            }
            assert(trip.stable==plain.stable && trip.settling==plain.settling &&
                   trip.landed==plain.landed && trip.last.serial==plain.last.serial);
            if(serial==8782)assert(trip.stable==2 && !trip.landed && move==TRAVEL_NONE);
            if(move==TRAVEL_LAND){
                assert(serial==8783 && before.stable==2 && contacts==1 && now-first>=.065);
                landings++;
            }
            if(serial>=8779)printf("step %u %u %d %u %u %.6f\n",
                                  serial,i,move,(unsigned)contact,trip.stable,now);
        }
    }
    assert(contacts==1 && landings==1 && !ferror(stdin));
    return 0;
}
