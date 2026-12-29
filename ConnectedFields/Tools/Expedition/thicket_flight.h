/* Jurassic Frontier 10106, matched western 5 -> 2 departure only.
   Called on the guest game tick after the existing identity/receipt guards.
   Never commit an old sample, a packet coordinate, action or health here. */
typedef struct {
    uint32_t epoch,actor,info,id,hp,serial,marker;
    unsigned lifts,air,land,land_marks;
    double first,last,pause,land_at;
    float launch[3],last_land[3],progress,peak;
} ThicketFlight;

static bool tf_clear(ThicketFlight *s){
    *s=(ThicketFlight){0};
    return false;
}
static bool tf_origin(const float v[3]){
    return hypotf(v[0]-31100.f,v[2]+17280.f)<=190.f && fabsf(v[1]-751.f)<=50.f;
}
static bool tf_end(const float v[3]){
    return hypotf(v[0]-11349.f,v[2]+4805.f)<=125.f && fabsf(v[1]+39.f)<=35.f;
}
static bool tf_path(const float v[3]){
    /* Observed travel follows this straight XZ line through the high arc.
       Endpoints alone never qualify. This is not a generic distance gate. */
    float t=(31017.f-v[0])/19668.f;
    return t>=-.012f && t<=1.012f && fabsf(v[2]+17228.f-12423.f*t)<=190.f &&
           v[1]>=-80.f && v[1]<=10400.f;
}
static bool tf_same(const ThicketFlight *s,uint32_t epoch,uint32_t actor,uint32_t info,FieldSample p){
    return epoch && actor && info && epoch==s->epoch && actor==s->actor && info==s->info &&
           p.id==s->id && p.health==s->hp && p.serial && p.serial>=s->serial;
}

/* Only a stale outgoing publication immediately after a closely matched,
   already armed takeoff can create a recovery opportunity. No move here. */
static bool tf_interrupt(ThicketFlight *s,uint32_t epoch,uint32_t actor,uint32_t info,
                         FieldSample p,unsigned action,double now,bool marker_live,bool owner_agrees){
    if(!tf_same(s,epoch,actor,info,p) || !marker_live || !owner_agrees || action!=GU_TRAVEL ||
       !tf_origin(p.pos) || s->lifts<3 || !(s->last-s->first>=.14 && now>=s->last &&
       now-s->last<=.50 && now-p.time>.18 && now-p.time<=.45) || p.serial-s->serial>3)
        return tf_clear(s);
    if(!s->pause)s->pause=now;
    return true;
}

static bool tf_step(ThicketFlight *s,uint32_t epoch,uint32_t actor,uint32_t info,
                    FieldSample p,unsigned action,double now,const float pos[3],uint32_t hp,
                    FieldTrack marker,double marker_age,bool owner_agrees,bool matched){
    if(action!=GU_TRAVEL || !epoch || !actor || !info || !p.serial || p.id>=10000 ||
       !hp || hp>99999 || hp!=p.health || !tf_origin(pos) || !tf_path(p.pos) ||
       !(now>0. && p.time>0. && now>=p.time && now-p.time<=.18) ||
       (s->epoch && (!tf_same(s,epoch,actor,info,p) || now<s->last)))return tf_clear(s);
    bool direct=owner_agrees && now-p.time<=.060 && marker_age>=0. && marker_age<=.165 &&
                marker.seq && marker.area==1 && marker.id==p.id && marker.health==hp &&
                separation(p.pos,marker.pos)<320.f;
    if(!s->pause){
        if(!tf_origin(p.pos) || separation(pos,p.pos)>120.f)return tf_clear(s);
        if(!matched || !direct || !tf_origin(marker.pos) || p.serial==s->serial)return false;
        if(!s->lifts || now-s->last>.32 || now-s->first>1.75)
            *s=(ThicketFlight){.epoch=epoch,.actor=actor,.info=info,.id=p.id,.hp=hp,.first=now};
        s->lifts++;s->last=now;s->serial=p.serial;s->marker=marker.seq;
        for(unsigned k=0;k<3;k++)s->launch[k]=pos[k];
        return false;
    }
    if(!(now>=s->pause && now-s->pause<=4.0 && separation(pos,s->launch)<160.f))
        return tf_clear(s);
    if(p.serial==s->serial || !direct)return false;
    if(marker.seq<s->marker)return tf_clear(s);
    if(tf_end(p.pos)){
        if(s->air<3 || s->peak<7800.f || !tf_end(marker.pos) ||
           !(now-s->pause>=1.2 && now-s->last<1.85))return tf_clear(s);
        if(s->land && (!(now>s->last && now-s->last<.25) || separation(p.pos,s->last_land)>80.f))
            return tf_clear(s);
        if(!s->land)s->land_at=now;
        if(marker.seq!=s->marker)++s->land_marks;
        ++s->land;
        s->last=now;s->serial=p.serial;s->marker=marker.seq;
        for(unsigned k=0;k<3;k++)s->last_land[k]=p.pos[k];
        if(s->land>=3 && s->land_marks>=2 && now-s->land_at>=.12){
            tf_clear(s);
            return true; /* caller revalidates and commits only current p.pos */
        }
        return false;
    }
    if(s->land)return tf_clear(s);
    if(p.pos[1]<5000.f)return false;
    if(marker.seq==s->marker)return false;
    float progress=(31017.f-p.pos[0])/19668.f;
    if(!tf_path(marker.pos) || marker.pos[1]<4900.f || !(progress>.15f && progress<.98f) ||
       (s->air && (progress<=s->progress || p.pos[1]<s->peak-300.f)) ||
       (!s->air && (progress>.38f || now-s->pause>1.05)))return tf_clear(s);
    ++s->air;s->progress=progress;s->peak=fmaxf(p.pos[1],s->peak);
    s->last=now;s->serial=p.serial;s->marker=marker.seq;
    return false;
}
