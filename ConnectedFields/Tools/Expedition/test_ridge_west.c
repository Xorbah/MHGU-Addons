/* Generated prelude supplies the current assembled policy and the original
   Pool regression harness. All publications come from the archived trace. */
#define main pool_main
#include "ridge_prelude.h"
#undef main

static void rise_controls(Step base){
    Step s=base;
    lift_controls(base);
    s.prior.armed=19;s.next.armed=20;negative("early_west",s);
    s=base;s.prior.ground.pos[2]+=30;negative("sideways_run",s);
    s=base;s.native[0]=s.prior.last.pos[0]+16;negative("not_at_launch",s);
    s=base;s.prior.ground.time=s.p.time-.51;negative("brief_run",s);
    s=base;s.prior.ground.pos[0]+=80;negative("long_run",s);
    s=base;s.prior.ground.pos[0]-=110;negative("short_run",s);
    s=base;s.prior.ground.pos[1]+=70;negative("steep_run",s);
    s=base;s.trail.path[(s.p.serial-2)%FLIGHT_SAMPLES].serial=0;negative("missing_run",s);
    float heights[]={376.29f,379.f,391.f,381.f,388.f,369.51f,349.17f};
    for(unsigned j=0;j<sizeof heights/sizeof *heights;j++){
        s=base;s.p.pos[1]=s.prior.last.pos[1]+heights[j];
        s.next.last=s.p;s.trail.path[s.p.serial%FLIGHT_SAMPLES]=s.p;
        assert(lift(&s)==(j>=3));
    }
}

static void tail_controls(Migration base,FieldSample q,double t){
    Migration m;FieldSample p;
    #define BAD(label,change) do{m=base;p=q;change; \
        assert(!migration(&m,p,t,GU_TRAVEL,p.pos,true,true) && !m.airborne); \
        printf("tail %s\n",label);}while(0)
    BAD("different_launch",m.ground.pos[1]+=150);
    BAD("insufficient_history",m.high=2);
    BAD("different_hp",p.health--);
    BAD("changed_monster",p.id++);
    BAD("lateral",p.pos[2]+=90);
    BAD("climbing",p.pos[1]=m.last.pos[1]+100.f);
    BAD("unexpected_altitude",p.pos[1]=7100.f);
    BAD("too_many_missed",p.serial+=4);
    BAD("early_drop",p.pos[1]=-85.f);
    #undef BAD
    m=base;assert(!migration(&m,q,t,GU_TRAVEL,q.pos,true,false) && !m.airborne);
    m=base;assert(!migration(&m,q,q.time+.091,GU_TRAVEL,q.pos,true,true) && !m.airborne);
    m=base;assert(!migration(&m,q,t,15362,q.pos,true,true) && !m.airborne);
}

int main(int argc,char **argv){
    (void)argv;
    if(argc>1)return pool_main();
    unsigned epoch;assert(scanf("%u",&epoch)==1);
    Migration m={0},old={0};
    FlightHistory trail={0};
    unsigned air=0,tail=0,lifts=0,land=0,holds=0;
    for(unsigned k=7274;k<=7381;k++){
        unsigned count;
        FieldSample p={.serial=k,.id=7};
        assert(scanf("%u %lf %f %f %f %u",&p.health,&p.time,p.pos,p.pos+1,p.pos+2,&count)==6);
        flight_note(&trail,epoch,11,12,p,GU_TRAVEL);
        for(unsigned i=0;i<count;i++){
            unsigned path,agree,repeat;
            double now,marker_at;
            float marker[3];
            Step s={.prior=m,.p=p,.trail=trail,.epoch=epoch,.action=GU_TRAVEL,.hp=p.health,.owner=true};
            assert(scanf("%lf %u %u %u %f %f %f %lf %f %f %f",&now,&path,&agree,&repeat,
                         s.native,s.native+1,s.native+2,&marker_at,marker,marker+1,marker+2)==11);
            if(k>7368){
                path=flight_seen(&trail,epoch,p,now,marker_at,marker);
                agree=path;
                assert(path);
            }
            s.now=now;s.seen=path;
            if(k==7369)tail_controls(m,p,now);
            if(k==7379){
                Migration shifted=m;FieldSample q=p;
                q.pos[0]-=260.f;
                assert(!migration(&shifted,q,now,GU_TRAVEL,q.pos,true,true) && !shifted.airborne);
            }
            if(repeat){
                assert(flight_repeat(&m,p,GU_TRAVEL,now,p.health,path,0));
                assert(!flight_repeat(&m,p,GU_TRAVEL,now,p.health,path,p.serial));
                ++holds;
            }
            int move=field_travel(&m,p,now,GU_TRAVEL,s.native,true,agree);
            int before=baseline(&old,p,now,GU_TRAVEL,s.native,true,agree);
            if(k<=7368)assert(move==before);
            if(k==7369)assert(!before && !old.airborne);
            s.next=m;
            assert(lift(&s)==(k==7304));
            if(k==7304){
                assert(!move && m.rising==1 && !m.airborne);
                rise_controls(s);lifts++;
            }
            if(k>=7305 && k<=7378 && !repeat){
                assert(move==TRAVEL_AIR && m.airborne);
                if(k<=7368)air++;else tail++;
            }
            if(k==7379 || k==7380)assert(!move && m.settling && m.stable==k-7378);
            if(k==7381){
                assert(move==TRAVEL_LAND && m.landed && !m.airborne);
                land=k;
                Migration early=s.prior;
                assert(!migration(&early,p,early.settling+.064,GU_TRAVEL,p.pos,true,true) && !early.landed);
                Migration repeated=s.prior;
                assert(!migration(&repeated,repeated.last,now,GU_TRAVEL,p.pos,true,true) && repeated.stable==2);
            }
        }
    }
    assert(air==62 && tail==10 && lifts==1 && holds==2 && land==7381);
    printf("pass %u %u %u %u %u\n",air,tail,lifts,holds,land);
    return 0;
}
