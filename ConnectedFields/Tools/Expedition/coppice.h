/* One interrupted Area 5 recovery. No movement, bridge or attack authority.
   Include after the normal FieldSample, separation and follower definitions. */
#ifndef COPPICE_H
#define COPPICE_H
typedef struct {
    FieldSample p,prior;
    uint32_t actor,info,epoch,seq,total,amount,marker,before,after,good,bridge;
    double now,marker_age,receipt_age;
    bool verified,paused,recovering;
    float pos[3];
} CoppiceCheck;
typedef struct {
    CoppiceCheck high,cut;
    FieldSample last,anchor;
    double pause,seen;
    uint32_t phase,marker,first_high;
} Coppice;
static void coppice_clear(Coppice *s){*s=(Coppice){0};}
static bool coppice_no(Coppice *s){coppice_clear(s);return false;}
static bool coppice_floor(const float v[3]){
    return v[0]>=30000.f && v[0]<=36000.f && v[1]>=590.f && v[1]<=875.f &&
           v[2]>=-18800.f && v[2]<=-11500.f;
}
static bool coppice_valid(CoppiceCheck c){
    return c.verified && c.actor && c.info && c.epoch && c.marker && c.seq && c.total>=c.seq &&
        c.p.serial>1 && c.p.health && c.p.health<=99999 && c.p.id<10000 && c.p.time>0 &&
        c.before && c.before<=99999 && c.after && c.after<=99999 &&
        c.prior.serial==c.p.serial-1 && c.prior.health==c.p.health && c.prior.id==c.p.id &&
        c.prior.time>0 && c.p.time>c.prior.time && c.p.time-c.prior.time<=.15 &&
        c.now>=c.p.time && c.now-c.p.time<=.060 &&
        c.marker_age>=0 && c.marker_age<.20 && c.receipt_age>=0 && c.receipt_age<=.35 &&
        coppice_floor(c.pos) && coppice_floor(c.p.pos) && coppice_floor(c.prior.pos) &&
        separation(c.prior.pos,c.p.pos)<=80.f;
}
static bool coppice_bound(CoppiceCheck a,CoppiceCheck b){
    return a.actor==b.actor && a.info==b.info && a.epoch==b.epoch && a.p.id==b.p.id;
}
/* Called only following an ordinary accepted commit with a readback. */
static void coppice_record(Coppice *s,CoppiceCheck c){
    if(s->cut.p.serial){
        if(c.p.health==s->cut.p.health && c.after==c.p.health && c.before==c.after &&
           c.now>=s->cut.now && c.now-s->cut.now<2.50 && !s->phase)return;
        coppice_clear(s);
    }
    if(!coppice_valid(c) || c.bridge || c.paused || c.recovering || c.good<3 ||
       c.after!=c.p.health || !(separation(c.pos,c.p.pos)<=12.f))return;
    if(c.before==c.after){s->high=c;return;}
    CoppiceCheck a=s->high;
    if(!a.p.serial || !coppice_bound(c,a) || c.before!=a.p.health ||
       c.before<=c.after || c.before-c.after>32 || c.amount!=c.before-c.after ||
       c.seq!=a.seq+1 || c.total<=a.total || c.total-a.total!=c.amount ||
       !(c.p.serial>a.p.serial && c.p.serial-a.p.serial<=4 && c.marker>a.marker &&
         c.now>a.now && c.now-a.now<=.25 && c.p.time>a.p.time &&
         separation(a.p.pos,c.p.pos)<48.f)){coppice_clear(s);return;}
    s->cut=c;
}
/* A stale owner observation can only keep a previously established cut.
   The caller checks the existing guest binding and both live channels. */
static bool coppice_pause(Coppice *s,CoppiceCheck c){
    if(!s->cut.p.serial || !c.verified || s->phase || !coppice_bound(c,s->cut) ||
       c.seq!=s->cut.seq || c.total!=s->cut.total || c.amount!=s->cut.amount ||
       c.p.health!=s->cut.p.health || c.before!=c.p.health || c.after!=c.before ||
       !coppice_floor(c.p.pos) || !coppice_floor(c.pos) || c.marker<s->cut.marker ||
       !(c.now>s->cut.now && c.now-s->cut.now<2. && c.p.serial>s->cut.p.serial &&
         c.now-c.p.time>.18 && c.now-c.p.time<=.40 && c.marker_age>=0 &&
         c.marker_age<=.35 && c.receipt_age>=0 && c.receipt_age<=.50))return coppice_no(s);
    if(separation(c.p.pos,c.pos)<800.f)return false; /* no distant interruption */
    if(!(separation(c.p.pos,c.pos)<1400.f))return coppice_no(s);
    s->pause=c.now;s->last=c.p;s->seen=c.now;s->marker=c.marker;
    return true;
}
/* Called only after the normal follower refused a distinct sample. */
static bool coppice_step(Coppice *s,CoppiceCheck c){
    if(!s->pause)return false;
    if(!coppice_valid(c) || !coppice_bound(c,s->cut) || c.seq!=s->cut.seq ||
       c.total!=s->cut.total || c.amount!=s->cut.amount || c.before!=c.after ||
       c.p.health!=s->cut.p.health || c.marker<s->marker ||
       !(c.p.serial>s->last.serial && c.p.time>s->last.time && c.now>s->seen &&
         c.now-s->seen<=(s->phase?.15:.80) && c.now-s->pause<=1.05 &&
         c.now-s->cut.now<=2.50 && c.p.serial-s->last.serial<=(s->phase?3u:5u)) ||
       !c.paused || !(fabsf(c.pos[1]-c.p.pos[1])<=45.f))return coppice_no(s);
    float gap=separation(c.pos,c.p.pos);
    if(!s->phase)s->anchor=c.p;
    if(!(separation(s->anchor.pos,c.p.pos)<=12.f))return coppice_no(s);
    if(s->phase<2){
        if(c.before!=c.p.health || c.good!=s->phase+1 || !c.recovering || c.bridge ||
           !(gap>=1100.f && gap<=1350.f) || c.marker<=s->marker)return coppice_no(s);
    }else{
        if(c.before!=s->high.p.health || !(separation(c.pos,s->high.p.pos)<=80.f))
            return coppice_no(s);
        if(s->phase<4){
            if(c.good || c.recovering || c.bridge!=s->phase-1 ||
               !(gap>=1400.f && gap<=1500.f))return coppice_no(s);
            if(s->phase==2)s->first_high=c.marker;
        }else{
            bool grant=s->phase==4 && c.good==1 && c.recovering && !c.bridge &&
                c.marker>s->first_high && gap>=1300.f && gap<1400.f &&
                separation(c.pos,s->high.p.pos)<=32.f;
            coppice_clear(s);
            return grant;
        }
    }
    s->last=c.p;s->marker=c.marker;s->seen=c.now;++s->phase;
    return false;
}
#endif
