/* Use Larch's original measured fixture and leave its reference checks intact.
   Unlogged per-publication root/status, party ages, reads, serial continuity
   and the intermediate walk are modeled. No game, hooks or memory writes. */
#define main rowan_reference
#include "test_larch_ground.c"
#undef main
#include "thicket_relock.h"
#include "alder_ground.h"

static AlderProof proof(FieldSample p,double age){
    return (AlderProof){b.epoch,b.actor,b.info,4000+p.serial/3,25863,p.time+age,
                        .09,.14,true,true};
}
static void refusals(AlderGuard seed,AlderProof input,FieldSample pub,
                     const float *pose,FollowState before){
    unsigned rejected=0;
#define DENY(change) do { AlderGuard s=seed;AlderProof v=input;FieldSample p=pub; \
    FollowState f=before;unsigned hp=p.health;float g[3]={pose[0],pose[1],pose[2]}; \
    change;assert(!alder_step(&s,v,p,g,hp,&f));rejected++; }while(0)
    DENY(v.epoch++);DENY(v.info++);DENY(v.actor++);DENY(p.id++);DENY(p.serial--);
    DENY(p.health--);DENY(hp++);DENY(hp--);DENY(hp=0);DENY(v.action=GU_TRAVEL);
    DENY(v.marker=0);DENY(v.marker_age=.25);DENY(v.marker_age=-.01);
    DENY(v.receipt_age=.56);DENY(v.receipt_age=-.001);DENY(v.status=false);
    DENY(v.party=false);DENY(v.now=p.time-.001);DENY(v.now=p.time+.06001);
    DENY(p.pos[0]+=9.f);DENY(p.pos[2]=-12000.f);DENY(g[1]=930.f);
    DENY(g[2]=-12000.f);DENY(g[0]+=12.f);DENY(g[0]=p.pos[0]);DENY(g[1]+=100.f);
    DENY(s.close=v.now-.251);DENY(s.start=s.close-.19);DENY(s.near_count=3);
    DENY(s.first_marker=s.last_marker);DENY(s.first.serial=0);DENY(s.count=0);
    DENY(s.first_at=v.now-.151);DENY(s.first_at=v.now-.01);DENY(s.first.time-=.12);
    DENY(s.first.pos[0]=g[0];s.first.pos[1]=g[1];s.first.pos[2]=g[2]);
    DENY(s.last.time-=.30);DENY(s.seen-=.30);DENY(s.tip.time-=4.);
    DENY(f.bridge=0);DENY(f.bridge=4);DENY(f.good=3);DENY(f.paused=false);
    DENY(f.matched_at-=.02);DENY(s.sealed=0.);DENY(s.second=p);
#undef DENY
    printf("Alder rejected %u altered decision inputs\n",rejected);
}
int main(void){
    (void)relock_record;(void)relock_pause;(void)relock_step;
    assert(rowan_reference()==0);
    thicket_clear(&h);
    AlderGuard s={0},q;FieldSample p={0};AlderProof v={0};
    FollowState f={0};
    /* Strong accepted history, plus the end that did not need a write. */
    for(unsigned i=0;i<7;i++){
        Row r=old[i];p=sample(r.n,r.t,r.pos);v=proof(p,r.age);
        const float *g=i==6?endpoint:r.pos;
        if(i!=6)v.action=1026;
        assert(!thicket_replay(&h,b.epoch,p,v.now,v.action,g,706,true,true,true));
    }
    assert(!alder_record(&s,&h,v,p,endpoint,endpoint,706,false));
    assert(!alder_record(&s,&h,v,p,endpoint,current,706,true));
    assert(!alder_record(&s,&h,v,p,endpoint,endpoint,707,true));
    assert(alder_record(&s,&h,v,p,endpoint,endpoint,706,true));
    f=(FollowState){.good=3,.matched_at=v.now,.previous=p,.last=v.now};
    v.now=p.time+.3255;v.marker_age=.3254;v.receipt_age=.3954;v.party=false;
#define BADPAUSE(change) do{q=s;AlderProof w=v;FieldSample t=p;bool live=true,match=true; \
    change;assert(!alder_pause(&q,&h,w,t,live,match));assert(!q.sealed);}while(0)
    BADPAUSE(live=false);BADPAUSE(match=false);BADPAUSE(w.status=false);
    BADPAUSE(w.actor++);BADPAUSE(w.info++);BADPAUSE(w.epoch++);BADPAUSE(t.serial++);
    BADPAUSE(t.pos[0]+=1.f);BADPAUSE(w.action=GU_TRAVEL);BADPAUSE(w.now=t.time+.179);
    BADPAUSE(w.now=t.time+.751);BADPAUSE(w.receipt_age=.56);BADPAUSE(w.marker_age=.46);
    BADPAUSE(q.bind.now-=.01);BADPAUSE(q.endpoint[0]+=55.f);
#undef BADPAUSE
    assert(alder_pause(&s,&h,v,p,true,true));assert(s.count==7);
    pause_follow(&f,v.now);thicket_clear(&h);
    double stamp=s.sealed;
    v.now=p.time+.61;v.marker_age=.61;v.receipt_age=.68;
    assert(!alder_pause(&s,&h,v,p,false,false));assert(s.sealed==stamp && s.count==7);
    q=s;v.now=p.time+.751;assert(!alder_pause(&q,&h,v,p,false,false));assert(!q.sealed);
    /* Measured #13725 was too old for a movement proof. It was the first
       acquisition sample, not a successful reacquisition. #13726 age is a
       proxy; #13727 time is derived from the logged acquisition. */
    const Row resume[]={
      {13725,6.326994,.0644,{30951.39f,754.52f,-13670.78f}},
      {13726,6.410123,.0200,{30970.67f,751.21f,-13666.18f}},
      {13727,6.508682,.0064,{31066.16f,749.49f,-13643.38f}}};
    for(unsigned i=0;i<3;i++){
        Row r=resume[i];p=sample(r.n,r.t,r.pos);v=proof(p,r.age);
        if(!i){
            q=s;AlderProof x=v;x.party=false;assert(!alder_step(&q,x,p,endpoint,706,&f));assert(!q.sealed);
            q=s;x=v;x.status=false;assert(!alder_step(&q,x,p,endpoint,706,&f));assert(!q.sealed);
            q=s;x=v;x.now+=.50;FieldSample late=p;late.time+=.50;
            assert(!alder_step(&q,x,late,endpoint,706,&f));assert(!q.sealed);
        }
        assert(!alder_step(&s,v,p,endpoint,706,&f));assert(s.sealed && !s.near_count);
        float pos[3]={endpoint[0],endpoint[1],endpoint[2]};unsigned hp=706;
        assert(follow_sample(&f,p,v.now,p.id,pos,&hp,true)==(i==2));assert(hp==706);
    }
    /* Original Larch walk proxy between measured endpoints. */
    const float a[]={31106.26f,749.22f,-13633.8f},z[]={32650.12f,755.55f,-13554.46f};
    for(int i=0;i<=16;i++){
        double t=6.544520+(8.566533-6.544520)*i/16.;
        float x[3];for(int k=0;k<3;k++)x[k]=a[k]+(z[k]-a[k])*i/16.f;
        p=sample(13728+i*3,t,x);v=proof(p,i==0?.0272:i==16?.0192:.020);
        assert(!thicket_replay(&h,b.epoch,p,v.now,v.action,x,706,true,true,true));
        assert(!alder_step(&s,v,p,x,706,&f));assert(s.sealed);
        unsigned hp=706;assert(follow_sample(&f,p,v.now,p.id,x,&hp,true));assert(hp==706);
        assert(alder_record(&s,&h,v,p,x,x,hp,true));
    }
    unsigned approved=0;
    for(unsigned i=0;i<sizeof test/sizeof test[0];i++){
        Row r=test[i];p=sample(r.n,r.t,current);v=proof(p,r.age);
        bool ready=f.good>=3 && !f.paused && !f.bridge && v.now-f.matched_at<.20;
        assert(!thicket_replay(&h,b.epoch,p,v.now,v.action,r.pos,706,ready,true,true));
        if(i==5){
            assert(s.near_count>=4);q=s;FollowState no=f;no.good=0;
            assert(!alder_step(&q,v,p,r.pos,706,&no));assert(!q.sealed);
        }
        if(i==8)refusals(s,v,p,r.pos,f);
        bool ok=alder_step(&s,v,p,r.pos,706,&f);assert(ok==(i==8));
        if(ok){
            assert(s.first.serial==13707 && s.second.serial==13710);
            printf("Alder position-only decision %u proofs %u %u gap %.1f last near %.3f ms age %.1f ms hp %u\n",
                r.n,s.first.serial,s.second.serial,separation(r.pos,p.pos),
                (v.now-s.close)*1000,r.age*1000,p.health);
            ++approved;q=s;assert(!alder_step(&q,v,p,r.pos,706,&f));alder_clear(&s);
        }
        unsigned hp=706;float x[3]={r.pos[0],r.pos[1],r.pos[2]};
        bool accepted=follow_sample(&f,p,v.now,p.id,x,&hp,true);assert(hp==706);
        if(i<5){
            /* The reduced walk omits #13777..81. Its first remaining near
               pose is >.20 s after the previous one and cannot count. */
            assert(accepted && !f.bridge);
            assert(alder_record(&s,&h,v,p,r.pos,x,hp,true)==(i!=0));
            unsigned n=s.near_count;double t=s.close;
            assert(!alder_step(&s,v,p,r.pos,706,&f));assert(s.near_count==n && s.close==t);
        }
        if(i>=5 && i<=8)assert(!accepted && f.bridge==i-4);
    }
    assert(approved==1);
    puts("Alder PASS: one initial approval, no endpoint-only retry, no HP change");
    return 0;
}
