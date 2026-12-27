/* pool.h is an offline copy of the existing Pool harness with the same
   assembled policy used by combat.h. Its main and all controls are retained. */
#define main pool_main
#include "pool.h"
#undef main

static void replace_sample(Step *s){
    s->next.last=s->p;
    s->trail.path[s->p.serial%FLIGHT_SAMPLES]=s->p;
}

static void controls(Step base){
    Step s=base;
    unsigned i=(s.p.serial-2)%FLIGHT_SAMPLES,j=(s.p.serial-3)%FLIGHT_SAMPLES;
    /* Translate the whole approach so only the launch site changes. */
    s.prior.ground.pos[0]-=6200.f;s.prior.last.pos[0]-=6200.f;
    s.p.pos[0]-=6200.f;s.native[0]-=6200.f;
    for(unsigned k=0;k<FLIGHT_SAMPLES;k++)s.trail.path[k].pos[0]-=6200.f;
    replace_sample(&s);
    negative("unrelated_launch",s);
    s=base;s.prior.ground.pos[0]+=330.f;negative("ground_discontinuity",s);
    s=base;s.prior.ground.time=s.p.time-.25;negative("brief_approach",s);
    s=base;s.prior.ground.time=s.p.time-2.6;negative("old_ground",s);
    s=base;s.prior.ground.health--;negative("old_hp",s);
    s=base;s.prior.ground.id++;negative("old_actor",s);
    s=base;s.prior.armed=11;s.next.armed=12;negative("short_arming",s);
    s=base;s.trail.path[i]=(FieldSample){0};negative("missing_ground",s);
    s=base;s.trail.path[j].id++;negative("changed_history_id",s);
    s=base;s.trail.path[j].health--;negative("changed_history_hp",s);
    s=base;s.trail.path[j].time=s.trail.path[i].time-.081;negative("old_history",s);
    s=base;s.trail.path[i].pos[1]+=20.f;negative("steep_ground",s);
    s=base;s.trail.path[j].pos[2]+=12.f;negative("sideways",s);
    s=base;s.trail.path[j].pos[0]-=15.f;negative("backward",s);
    s=base;s.native[0]=s.prior.last.pos[0]+25.f;negative("guest_not_at_launch",s);
    s=base;s.p.pos[0]+=.5f;replace_sample(&s);negative("diagonal_rise",s);
    s=base;s.next.last.pos[1]+=1.f;negative("different_transition",s);
    s=base;s.p.pos[1]=s.prior.last.pos[1]+376.29f;replace_sample(&s);negative("over_ceiling",s);
    s=base;s.p.pos[1]=s.prior.last.pos[1]+367.5f;replace_sample(&s);negative("under_band",s);
    /* Values inside the band work independently of the recorded Y. */
    for(int k=0;k<2;k++){
        s=base;s.p.pos[1]=s.prior.last.pos[1]+(k?374.5f:368.5f);
        replace_sample(&s);
        assert(lift(&s));
    }
}

int main(int argc,char **argv){
    (void)argv;
    if(argc>1)return pool_main();
    unsigned epoch,edge,n,prior_success,total=0;
    while(scanf("%u %u %u %u",&epoch,&edge,&n,&prior_success)==4){
        FlightHistory trail={0};
        Migration trip={0};
        unsigned applied=0;
        for(unsigned i=0;i<n;i++){
            unsigned count;
            FieldSample p={.id=7};
            assert(scanf("%u %u %lf %f %f %f %u",&p.serial,&p.health,&p.time,
                         p.pos,p.pos+1,p.pos+2,&count)==7);
            flight_note(&trail,epoch,11,12,p,GU_TRAVEL);
            for(unsigned j=0;j<count;j++){
                Step s={.prior=trip,.p=p,.hp=p.health,.action=GU_TRAVEL,.epoch=epoch,.trail=trail};
                unsigned seen,match,logged,owner;
                assert(scanf("%lf %u %u %u %u %f %f %f",&s.now,&seen,&match,&logged,&owner,
                             s.native,s.native+1,s.native+2)==8);
                s.seen=seen!=0;s.owner=owner!=0;
                int move=field_travel(&trip,p,s.now,GU_TRAVEL,s.native,true,match);
                assert(move==(int)logged);
                s.next=trip;
                bool original=previous_step(&s.prior,&trip,&trail,epoch,p,s.now,GU_TRAVEL,
                                            s.native,p.health,s.seen,s.owner);
                assert(original==(p.serial==edge && prior_success));
                assert(lift(&s)==(p.serial==edge));
                if(p.serial==edge){
                    assert(move==TRAVEL_NONE && !trip.airborne && trip.rising==1);
                    lift_controls(s);
                    if(!original)controls(s);
                    ++applied;
                    printf("lift %u %u %u\n",p.serial,s.prior.armed,trip.armed);
                }
                if(p.serial==edge+1)assert(move==TRAVEL_AIR && trip.airborne);
            }
        }
        assert(applied==1 && trip.airborne);
        ++total;
    }
    assert(total==3 && !ferror(stdin));
    return 0;
}
