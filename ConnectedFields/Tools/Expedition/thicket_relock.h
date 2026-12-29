/* One short witness for a completed, verified ordinary restoration. No
   guest writes. Only the normal bounded bridge can use the permission. */
typedef struct {
    uint32_t actor,info,epoch,id,old_hp,hp;
    float old[3],restored[3],dest[3],output[3];
    FieldSample last;
    double start,sealed,paused,first,seen,first_pub,lease;
    unsigned run;
} ThicketRelock;

static void relock_clear(ThicketRelock *s){*s=(ThicketRelock){0};}
static bool relock_patch(const float v[3]){
    /* Core of the shared Area 5 floor, away from the narrow 4-5 deck. */
    return v[0]>=30300.f && v[0]<=33750.f && v[1]>=650.f && v[1]<=900.f &&
           v[2]>=-15050.f && v[2]<=-12500.f;
}
static bool relock_same(const ThicketRelock *s,uint32_t en,uint32_t info,
                        uint32_t epoch,FieldSample p,unsigned action){
    return en && info && epoch && p.serial && p.health && p.id<10000 &&
        en==s->actor && info==s->info && epoch==s->epoch && p.id==s->id &&
        p.health==s->hp && action!=GU_TRAVEL && relock_patch(p.pos);
}

/* Called only after a successful ordinary close-follow write and readback.
   A partially corrected pose does not arm. A later distinct publication
   must arrive with the corrected HP and an already close native position. */
static void relock_record(ThicketRelock *s,uint32_t en,uint32_t info,
        uint32_t epoch,FieldSample p,double now,unsigned action,
        const float native[3],uint32_t before,const float confirmed[3],
        uint32_t hp,bool proof){
    if(!proof || !en || !info || !epoch || !p.serial || p.id>=10000 ||
       !hp || hp>99999 || hp!=p.health || action==GU_TRAVEL ||
       !(p.time>0. && now>=p.time && now-p.time<=.060) ||
       !relock_patch(native) || !relock_patch(confirmed) || !relock_patch(p.pos)){
        relock_clear(s);return;
    }
    float gap=separation(native,p.pos),after=separation(confirmed,p.pos);
    if(before!=hp){
        relock_clear(s);
        if(before>99999 || before<hp || before-hp>240 ||
           !(gap>=320.f && gap<1000.f && after<gap && after<=300.f))return;
        s->actor=en;s->info=info;s->epoch=epoch;s->id=p.id;
        s->old_hp=before;s->hp=hp;s->start=now;s->last=p;
        for(unsigned i=0;i<3;i++)s->old[i]=native[i];
        return;
    }
    if(!s->actor)return;
    if(!relock_same(s,en,info,epoch,p,action) || s->paused ||
       !(now>s->start && now-s->start<=.35 && p.time>s->last.time &&
         (int32_t)(p.serial-s->last.serial)>0 &&
         separation(p.pos,s->last.pos)<=120.f)){
        relock_clear(s);return;
    }
    s->last=p;
    if(gap<=96.f && after<=32.f && separation(confirmed,s->old)>=300.f){
        s->sealed=now;
        for(unsigned i=0;i<3;i++)s->restored[i]=confirmed[i];
    }else s->sealed=0.;
}

/* A stale frame can park the previously sealed identity but can never
   move an actor or contribute a fresh observation. */
static void relock_pause(ThicketRelock *s,uint32_t en,uint32_t info,
        uint32_t epoch,FieldSample p,double now,unsigned action,bool live){
    if(!s->sealed || s->lease || !relock_same(s,en,info,epoch,p,action) ||
       !(now>=s->sealed && now-s->sealed<=6.5)){
        relock_clear(s);return;
    }
    if(!s->paused){
        if(!live || !(now-s->sealed<=.35 && now-p.time>.18 && now-p.time<=.30) ||
           p.serial!=s->last.serial || p.time!=s->last.time ||
           !(separation(p.pos,s->last.pos)<.01f)){
            relock_clear(s);return;
        }
        s->paused=now;
    }
    s->run=0;
}

/* Only extend the expiry of the matched-at test in follow_sample's
   existing 1400..3600 bridge. Neither overwrite a timestamp nor authorize
   an HP change. All five observations must be real consecutive publishes. */
static bool relock_step(ThicketRelock *s,FollowState *f,uint32_t en,uint32_t info,
        uint32_t epoch,FieldSample p,double now,unsigned action,
        const float native[3],uint32_t hp,bool proof){
    if(!s->actor)return false;
    if(!relock_same(s,en,info,epoch,p,action) || !relock_patch(native) ||
       !(now>=s->start && now>=p.time && p.time>0.)){
        relock_clear(s);return false;
    }
    if(!s->paused)return false;
    float gap=separation(native,p.pos);
    if(!(now>=s->paused && now-s->sealed<=6.5 && now>=s->seen &&
        gap<FOLLOW_FAR && separation(p.pos,s->restored)<2600.f) ||
       (hp!=s->hp && hp!=s->old_hp)){
        relock_clear(s);return false;
    }
    FieldSample prev=s->last;
    if(p.serial==prev.serial){
        if(p.time!=prev.time || !(separation(p.pos,prev.pos)<.01f))relock_clear(s);
        return false;
    }
    if((int32_t)(p.serial-prev.serial)<=0 || p.time<=prev.time){
        relock_clear(s);return false;
    }
    if(!proof || now-p.time>.060 || hp!=s->old_hp || gap<FOLLOW_NEAR){
        if(s->lease)relock_clear(s);
        else s->run=0;
        return false;
    }
    if(s->lease){
        /* Subsequent ordinary capped steps may leave the stale spot. */
        if(!(now>s->seen && now-s->seen<=.16 && now-s->lease<=.65 &&
             p.time-prev.time<=.16 && p.serial-prev.serial<=4 &&
             separation(p.pos,s->dest)<=120.f && f->bridge>=5 &&
             separation(native,s->output)<=96.f &&
             f->previous.serial==prev.serial && f->previous.time==prev.time)){
            relock_clear(s);return false;
        }
        s->last=p;s->seen=now;
        return true;
    }
    if(!(separation(native,s->old)<=16.f && gap<=2800.f)){
        s->run=0;return false;
    }
    if(!s->run || !(now>s->seen && now-s->seen<=.12 &&
        p.time-prev.time<=.12 && p.serial==prev.serial+1 &&
        separation(p.pos,s->dest)<=48.f)){
        s->run=0;s->first=now;s->first_pub=p.time;
        for(unsigned i=0;i<3;i++)s->dest[i]=p.pos[i];
    }
    double previous=s->seen;
    s->last=p;s->seen=now;
    if(++s->run<5 || now-s->first<.140 || p.time-s->first_pub<.140)return false;
    if(f->previous.serial!=prev.serial || f->previous.time!=prev.time ||
       f->last!=previous || f->bridge || f->good || f->recovering ||
       (f->matched_at && now-f->matched_at<=4.))return false;
    /* Credit only witnessed steps already checked by ordinary follow. */
    f->bridge=s->run-1;f->bridge_start=s->first;s->lease=now;
    return true;
}
