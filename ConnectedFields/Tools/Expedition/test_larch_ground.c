/* Offline only. Candidate counterfactual, never linked into the HUD.
   Reduced Rowan trace. Compile with Expedition on the include path.
   Times are host publication QPC minus 1966480, plus recorded replica-check
   ages. Positions are host [glide] and guest nearest native draws in the
   pre-bridge window. Pre-pause intermediate guests are close proxies. The
   +.3255 pause, actor agreement, simultaneous epoch and 706 HP are required.
   Actor/info/id stand in for the same live binding. Ground status agreement is
   NOT logged and is explicitly simulated. No client, network or memory writes. */
#include <math.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#define assert(expr) do { if(!(expr)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#expr);exit(1);} } while(0)
#include "replica.h"
#include "migration.h"
#include "thicket_history.h"

typedef struct {
    uint32_t epoch,actor,info;
} RowanBind;
typedef struct {
    RowanBind b;
    FieldSample old[64],tip,last,first,anchor;
    unsigned n,close_match,used;
    double start,close,seen,first_at,approved;
    float end[3];
} RowanSeal;
static bool rowan_ground(const float *v){
    return thicket_ground(v) && v[2]<=-11500.f && v[1]<=900.f;
}
static bool rowan_same(RowanBind a,RowanBind b){
    return a.epoch && a.epoch==b.epoch && a.actor && a.actor==b.actor &&
           a.info && a.info==b.info;
}
/* Make the separate record only at an explicit local stall, from a ring
   of already corroborated, mutually bound poses. end is the last verified
   pre-pause guest pose, never a live read from inside the pause. */
static bool rowan_seal(RowanSeal *s,const ThicketHistory *h,RowanBind b,FieldSample p,double now,
                 const float end[3],bool live,bool agreed){
    *s=(RowanSeal){0};
    if(!rowan_same(b,b)||h->epoch!=b.epoch || !live || !agreed || h->count<3 ||
       !(now-p.time>.18 && now-p.time<=.75) || !rowan_ground(end) ||
       h->last.serial!=p.serial || h->last.id!=p.id || h->last.health!=p.health ||
       h->last.time!=p.time || !(separation(h->last.pos,p.pos)<.01f) ||
       h->nearby!=h->checked || h->confirmed!=h->checked ||
       !(separation(p.pos,end)<=12.f) || !rowan_ground(p.pos))return false;
    for(unsigned i=0;i<h->count && i<64;i++){
        FieldSample a=h->trail[(h->cursor+THICKET_COUNT-1-i)%THICKET_COUNT];
        if(a.id!=p.id || a.health!=p.health || !rowan_ground(a.pos) ||
           !(a.time<=p.time && p.time-a.time<=1.0))break;
        s->old[s->n++]=a;
    }
    if(s->n<3 || s->old[0].serial!=p.serial)return false;
    s->b=b;s->tip=p;
    for(int k=0;k<3;k++)s->end[k]=end[k];
    return true;
}
/* Call once for every distinct ordinary ground publication. A second pause,
   flight, disconnection or ownership change must clear the sealed copy. This
   checker returns permission for current p.pos only. It has no HP output. */
static bool rowan_check(RowanSeal *s,RowanBind b,FieldSample p,double now,unsigned act,
                  const float *g,unsigned hp,bool close_match,bool party,bool status){
    FieldSample last=s->last;
    if(!rowan_same(s->b,b) || s->used>=2 || !p.health || p.health!=hp ||
       p.id!=s->tip.id || hp!=s->tip.health || act==GU_TRAVEL ||
       !rowan_ground(g) || !rowan_ground(p.pos) || !(p.time>s->tip.time && p.time-s->tip.time<=6.) ||
       !(now>=p.time && now-p.time<=.18) || !p.serial ||
       (last.serial && (p.serial<=last.serial || !(now>s->seen && now-s->seen<=.25 &&
        p.time>last.time && p.time-last.time<=.25 &&
        separation(p.pos,last.pos)<300.f+6600.f*(p.time-last.time))))){
        *s=(RowanSeal){0};return false;
    }
    if(!last.serial && (!(p.serial>s->tip.serial && p.time-s->tip.time<=1. &&
       separation(s->tip.pos,p.pos)<200.f))){*s=(RowanSeal){0};return false;}
    s->last=p;s->seen=now;
    if(!party || !status || now-p.time>.060){
        s->close_match=0;s->first_at=0.;s->approved=0.;return false;
    }
    if(s->anchor.serial && !(separation(s->anchor.pos,p.pos)<=8.f)){
        if(s->used){*s=(RowanSeal){0};return false;}
        s->close_match=0;s->first_at=0.;
    }
    float gap=separation(g,p.pos);
    if(close_match && gap<=12.f){
        if(!s->close_match){s->anchor=p;s->start=now;}
        ++s->close_match;s->close=now;s->first_at=0.;return false;
    }
    if(!(s->close_match>=4 && s->close-s->start>=.20 && gap>=1400.f && gap<=2500.f &&
         fabsf(g[1]-p.pos[1])<=70.f))return false;
    if(s->used){
        /* A single follow-up requires both the exact guest endpoint and
           its independently confirmed owner endpoint from the rowan_same tick. */
        if(!(s->approved && now-s->approved>0. && now-s->approved<=.40 &&
             separation(g,s->end)<=8.f && separation(g,s->tip.pos)<=12.f))return false;
        s->used++;return true;
    }
    if(!(now-s->close>=0. && now-s->close<=.25))return false;
    for(unsigned i=0;i<s->n;i++){
        FieldSample a=s->old[i];
        if(!(p.time-a.time>=.5 && p.time-a.time<=7. && separation(a.pos,g)<=8.f))continue;
        if(!s->first_at){s->first=a;s->first_at=now;return false;}
        double dt=a.time-s->first.time,elapsed=now-s->first_at;
        if(a.serial>s->first.serial && dt>0. && dt<=.20 &&
           elapsed>=.02 && elapsed<=.15 && fabs(dt-elapsed)<=.065 &&
           separation(a.pos,s->first.pos)>=20.f){
            s->approved=now;s->used++;return true;
        }
    }
    return false;
}

static ThicketHistory h;
static const RowanBind b={1965976471,17,23};
typedef struct {unsigned n;double t,age;float pos[3];} Row;
static const Row old[]={
 {13704,4.903936,.0129,{30653.04f,780.62f,-13483.98f}},
 {13707,5.036399,.0087,{30672.67f,781.58f,-13497.17f}},
 {13710,5.149252,.0299,{30724.39f,782.99f,-13526.61f}},
 {13713,5.320992,.0124,{30814.77f,781.56f,-13568.29f}},
 {13716,5.417324,.0171,{30907.98f,775.33f,-13601.47f}},
 {13719,5.536145,.0203,{31007.04f,751.75f,-13627.12f}},
 {13722,5.628252,.0581,{31075.00f,749.43f,-13641.27f}}
};
static const float endpoint[]={31067.77f,749.68f,-13639.75f};
static const float current[]={32732.97f,756.72f,-13566.46f};
static const Row test[]={
 {13782,8.798158,.0354,{32726.87f,756.63f,-13565.58f}},
 {13785,8.953431,.0141,{32726.87f,756.63f,-13565.58f}},
 {13788,9.065386,.0168,{32726.87f,756.63f,-13565.58f}},
 {13791,9.205064,.0217,{32726.87f,756.63f,-13565.58f}},
 {13794,9.306821,.0067,{32726.87f,756.63f,-13565.58f}},
 {13796,9.373315,.0079,{30660.60f,781.00f,-13489.20f}},
 {13798,9.472714,.0200,{30669.40f,781.41f,-13494.66f}},
 {13799,9.504672,.0137,{30692.60f,782.43f,-13507.82f}},
 {13800,9.538767,.0204,{30727.48f,782.92f,-13526.49f}},
 /* Baseline guest positions here are after ordinary bridge movement and
    treated as control-only input. They do not establish a new lock. */
 {13801,9.571609,.0222,{30910.06f,781.05f,-13540.13f}},
 {13804,9.675527,.0253,{31461.84f,747.08f,-13576.84f}},
 {13807,9.793428,.0062,{31692.38f,750.f,-13639.f}},
 {13809,9.869480,.0272,{31065.45f,749.76f,-13639.28f}}
};
static FieldSample sample(unsigned n,double time,const float *p){
    return (FieldSample){n,706,73,{p[0],p[1],p[2]},time};
}
int main(void){
    (void)follow_sample;(void)migration;
    RowanSeal s={0},q;
    FieldSample p={0};
    for(unsigned i=0;i<7;i++){
        Row r=old[i];p=sample(r.n,r.t,r.pos);
        const float *g=i==6?endpoint:r.pos;
        assert(!thicket_replay(&h,b.epoch,p,p.time+r.age,i==6?25863:1026,g,706,true,true,true));
    }
    assert(h.count==7);
    assert(!rowan_seal(&q,&h,b,p,p.time+.3255,endpoint,false,true));
    assert(!rowan_seal(&q,&h,b,p,p.time+.3255,endpoint,true,false));
    assert(!rowan_seal(&q,&h,b,p,p.time+.751,endpoint,true,true));
    assert(!rowan_seal(&q,&h,b,p,p.time+.3255,current,true,true));
    assert(rowan_seal(&s,&h,b,p,p.time+.3255,endpoint,true,true));
    /* Model the installed call that discards history on pause. */
    thicket_clear(&h);assert(!h.count);
    /* Early accepted #13728 and final moving #13776 are measured. These
       intermediate non-decision bridge poses use a smooth walk proxy. */
    const float a[]={31106.26f,749.22f,-13633.8f};
    const float z[]={32650.12f,755.55f,-13554.46f};
    for(int i=0;i<=16;i++){
        double t=6.544520+(8.566533-6.544520)*i/16.;
        float x[3];for(int k=0;k<3;k++)x[k]=a[k]+(z[k]-a[k])*i/16.f;
        p=sample(13728+i*3,t,x);double now=t+(i==0?.0272:i==16?.0192:.020);
        assert(!thicket_replay(&h,b.epoch,p,now,25863,x,706,true,true,true));
        assert(!rowan_check(&s,b,p,now,25863,x,706,true,true,true));
    }
    unsigned applied=0;
    for(unsigned i=0;i<sizeof test/sizeof test[0];i++){
        Row r=test[i];p=sample(r.n,r.t,current);double now=r.t+r.age;
        bool close_match=i<5;
        assert(!thicket_replay(&h,b.epoch,p,now,25863,r.pos,706,close_match,true,true));
        if(i==8 || i==12){
#define NO(condition) do {q=s; condition; assert(!rowan_check(&q,bb,pp,nn,act,gg,hp,close_match,party,status));} while(0)
            RowanBind bb=b;FieldSample pp=p;double nn=now;unsigned act=25863,hp=706;
            const float *gg=r.pos;bool party=true,status=true;
            NO(bb.epoch++);bb=b;NO(bb.actor++);bb=b;NO(bb.info++);bb=b;
            NO(pp.id++);pp=p;NO(pp.health--);pp=p;NO(pp.serial=q.last.serial);pp=p;
            NO(nn=p.time-.001);NO(nn=p.time+.061);nn=now;
            NO(act=GU_TRAVEL);act=25863;NO(hp=707);hp=706;
            const float offdeck[]={31450.f,850.f,-11300.f};
            NO(gg=current);NO(gg=offdeck);gg=r.pos;
            NO(pp.pos[2]=-11300.f);pp=p;
            NO(party=false);party=true;NO(status=false);status=true;
            NO(q.close_match=0);NO(pp.pos[0]+=12.f);pp=p;
            if(i==8){NO(q.first_at=0.);NO(q.close=nn-.251);NO(q.n=0);}
            else{NO(q.approved=nn-.401);NO(q.used=2);NO(q.end[0]+=20.f);}
#undef NO
        }
        bool ok=rowan_check(&s,b,p,now,25863,r.pos,706,close_match,true,true);
        assert(ok==(i==8 || i==12));
        if(ok){
            printf("candidate %u age %.1f ms error %.1f elapsed %.1f ms since near, hp %u\n",
                   r.n,r.age*1000,separation(r.pos,current),(now-s.close)*1000,p.health);
            ++applied;
        }
    }
    assert(applied==2 && s.used==2);
    puts("PASS: baseline 0; modeled approvals 2; safety controls passed");
    return 0;
}
