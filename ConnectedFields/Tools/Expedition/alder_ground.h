/* One short, position-only recovery on the surveyed Area 5 floor.
   Include after thicket_history.h and thicket_relock.h. The caller owns
   lifecycle invalidation, stable reads and any final game-state write.
   Historical poses can only identify a rewind. None are destinations. */
#ifndef MHGU_ALDER_GROUND_H
#define MHGU_ALDER_GROUND_H

typedef struct {
    uint32_t epoch, actor, info, marker;
    unsigned action;
    double now, marker_age, receipt_age;
    bool party, status;
} AlderProof;
typedef struct {
    AlderProof bind;
    FieldSample tip, last, anchor, first, second, old[64];
    float endpoint[3];
    double sealed, seen, start, close, jump, first_at;
    uint32_t first_marker, last_marker, last_action;
    unsigned count, near_count;
} AlderGuard;

static void alder_clear(AlderGuard *s){
    /* A zero count invalidates the whole copy, including stale slots. */
    s->bind=(AlderProof){0};s->count=s->near_count=0;
    s->tip=s->last=s->anchor=s->first=s->second=(FieldSample){0};
    s->sealed=s->seen=s->start=s->close=s->jump=s->first_at=0.;
    s->first_marker=s->last_marker=s->last_action=0;
}
static bool alder_fail(AlderGuard *s){alder_clear(s);return false;}
static bool alder_equal(FieldSample a,FieldSample b){
    return a.serial && a.serial==b.serial && a.id==b.id && a.health==b.health &&
           a.time==b.time && separation(a.pos,b.pos)<.01f;
}
static bool alder_identity(AlderProof v,FieldSample p){
    return v.epoch && v.actor && v.info && v.action!=GU_TRAVEL && p.serial &&
           p.id<10000 && p.health && p.health<=99999 && p.time>0. && relock_patch(p.pos);
}
static bool alder_same(const AlderGuard *s,AlderProof v,FieldSample p){
    return alder_identity(v,p) && s->bind.epoch==v.epoch && s->bind.actor==v.actor &&
           s->bind.info==v.info && s->tip.id==p.id && s->tip.health==p.health;
}
static bool alder_supported(AlderProof v,FieldSample p){
    return v.party && v.status && v.marker && v.marker_age>=0. && v.marker_age<.25 &&
           v.receipt_age>=0. && v.receipt_age<=.55 && v.now>=p.time && v.now-p.time<=.060;
}
/* Called after an accepted ordinary follow, including an unchanged pose
   already inside FOLLOW_REST. Caller verifies both guest transforms, HP
   and the binding by readback. An approach or partial bridge cannot arm. */
static bool alder_record(AlderGuard *s,const ThicketHistory *h,AlderProof v,
                          FieldSample p,const float native[3],const float end[3],
                          uint32_t hp,bool readback){
    bool ok=readback && alder_identity(v,p) && alder_supported(v,p) &&
        hp==p.health && h->epoch==v.epoch && h->count && h->action==v.action &&
        h->checked==v.now && h->nearby==v.now && h->confirmed==v.now &&
        alder_equal(h->last,p) && relock_patch(native) && relock_patch(end) &&
        separation(native,p.pos)<=12.f && separation(end,p.pos)<=12.f &&
        separation(native,end)<.05f;
    if(!s->sealed){
        if(!ok)return alder_fail(s);
        s->bind=v;s->tip=p;
        for(unsigned i=0;i<3;i++)s->endpoint[i]=end[i];
        return true;
    }
    if(!alder_same(s,v,p) || !alder_equal(s->last,p) || v.now!=s->seen || s->jump)
        return alder_fail(s);
    if(!ok){s->near_count=0;return false;}
    if(!s->near_count || !(separation(s->anchor.pos,p.pos)<=8.f) ||
       !(v.now>s->close && v.now-s->close<=.20)){
        s->anchor=p;s->start=v.now;s->first_marker=v.marker;s->near_count=0;
    }
    ++s->near_count;s->close=v.now;s->last_marker=v.marker;
    return true;
}
/* Freeze a single pre-stall record. The initial pause must still be a
   live same-hunt receipt and the very same already-verified publication.
   Same-stall repeats cannot renew the seal, arm, or move. */
static bool alder_pause(AlderGuard *s,const ThicketHistory *h,AlderProof v,
                        FieldSample p,bool live,bool matched){
    double age=v.now-p.time;
    if(!alder_same(s,v,p) || !alder_equal(s->tip,p) || !v.status ||
       v.action!=s->bind.action || !v.marker || !s->bind.marker ||
       !(age>.18 && age<=.75 && v.receipt_age>=0. && v.receipt_age<=.9 &&
         v.marker_age>=0. && v.marker_age<=.75))return alder_fail(s);
    if(s->sealed){
        if(s->last.serial || !(v.now>=s->sealed))return alder_fail(s);
        return false;
    }
    if(!live || !matched || !(v.marker_age<.45 && v.receipt_age<=.55) ||
       h->epoch!=v.epoch || !alder_equal(h->last,p) || h->checked!=s->bind.now ||
       h->confirmed!=h->checked || h->nearby!=h->checked || h->action!=v.action ||
       !(separation(s->endpoint,p.pos)<=12.f))return alder_fail(s);
    for(unsigned i=0;i<h->count && i<64;i++){
        FieldSample a=h->trail[(h->cursor+THICKET_COUNT-1-i)%THICKET_COUNT];
        if(!a.serial || a.id!=p.id || a.health!=p.health || !relock_patch(a.pos) ||
           !(p.time>=a.time && p.time-a.time<=1.))break;
        if(i && !(a.serial<s->old[i-1].serial && a.time<s->old[i-1].time &&
                  s->old[i-1].time-a.time<=.25))break;
        s->old[s->count++]=a;
    }
    if(s->count<3 || !alder_equal(s->old[0],p))return alder_fail(s);
    s->sealed=v.now;return true;
}
/* Evaluate before the normal follow decision. Ordinary control retains
   priority. A fresh near lock is required at the jump, not while the
   subsequent native rewind is already counting uncorrected bridge ticks. */
static bool alder_step(AlderGuard *s,AlderProof v,FieldSample p,const float native[3],
                       uint32_t hp,const FollowState *f){
    if(!s->sealed)return false;
    if(!alder_same(s,v,p) || s->second.serial || hp!=p.health || !relock_patch(native) ||
       !(v.now>s->sealed && v.now>=p.time && v.now-p.time<=.18 &&
         p.time>s->tip.time && p.time-s->tip.time<=6.))return alder_fail(s);
    FieldSample last=s->last;
    if(last.serial==p.serial){
        if(!alder_equal(last,p) || v.action!=s->last_action || v.now<s->seen)
            return alder_fail(s);
        return false; /* never manufacture another tick or extend a deadline */
    }
    if(!last.serial){
        if(!(p.serial>s->tip.serial && p.time-s->tip.time<=1. &&
             separation(p.pos,s->tip.pos)<200.f && separation(native,p.pos)<200.f &&
             v.party && v.status && v.marker && v.marker_age>=0. && v.marker_age<.25 &&
             v.receipt_age>=0. && v.receipt_age<=.55))return alder_fail(s);
    }else if(!(p.serial>last.serial && v.now>s->seen && v.now-s->seen<=.25 &&
         p.time>last.time && p.time-last.time<=.25 &&
         separation(p.pos,last.pos)<300.f+6600.f*(p.time-last.time)))return alder_fail(s);
    s->last=p;s->seen=v.now;s->last_action=v.action;
    float gap=separation(native,p.pos);
    if(!alder_supported(v,p) || (s->near_count && !(separation(p.pos,s->anchor.pos)<=8.f)) ||
       (gap>12.f && gap<1400.f)){
        if(s->jump)return alder_fail(s);
        s->near_count=0;return false;
    }
    if(gap<=12.f)return s->jump?alder_fail(s):false;
    if(!(s->near_count>=4 && s->close-s->start>=.20 &&
         (int32_t)(s->last_marker-s->first_marker)>0 &&
         v.now>s->close && v.now-s->close<=.25 && gap>=1400.f && gap<=2500.f &&
         fabsf(native[1]-p.pos[1])<=70.f))return alder_fail(s);
    if(!s->jump){
        if(!(f->good>=3 && !f->bridge && !f->paused && !f->recovering &&
             f->matched_at==s->close && v.now-s->close<=.12))return alder_fail(s);
        s->jump=v.now;
    }else if(!f->paused || !f->bridge || f->bridge>=4 || f->good ||
             f->matched_at!=s->close)return alder_fail(s);
    for(unsigned i=0;i<s->count;i++){
        FieldSample a=s->old[i];
        if(!(p.time-a.time>=.5 && p.time-a.time<=7. && separation(native,a.pos)<=8.f))continue;
        if(!s->first.serial){s->first=a;s->first_at=v.now;return false;}
        double dt=a.time-s->first.time,elapsed=v.now-s->first_at;
        if(a.serial>s->first.serial && dt>0. && dt<=.20 && elapsed>=.02 && elapsed<=.15 &&
           fabs(dt-elapsed)<=.065 && separation(a.pos,s->first.pos)>=20.f){
            s->second=a;return true;
        }
    }
    return false;
}
#endif
