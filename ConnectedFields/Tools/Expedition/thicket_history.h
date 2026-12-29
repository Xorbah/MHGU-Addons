/* Area 5 and the surveyed 4-5 approach. The local caller binds one live owner and one non-owner and
   clears this history on every actor, quest or transport change. Entries
   prove old playback only. The caller writes the current owner position. */
enum { THICKET_COUNT=6144 };
typedef struct {
    FieldSample trail[THICKET_COUNT],last,proof;
    uint32_t epoch,cursor,count,action,approved,repeated;
    double checked,confirmed,nearby;
    float replayed[3];
} ThicketHistory;

static void thicket_clear(ThicketHistory *s){
    /* Invalidate the ring without zeroing 96+ seconds of poses per tick. */
    s->epoch=s->cursor=s->count=s->action=s->approved=s->repeated=0;
    s->checked=s->confirmed=s->nearby=0.;
    s->last=s->proof=(FieldSample){0};
}

/* Follow the surveyed 4-5 trail inside its 490-unit half width. Keep
   history through ordinary short hops, but never use a high sample as
   the source or destination of a ground repair on this narrow deck. */
static bool thicket_approach(const float v[3],float above){
    static const float knots[][3]={
        {31754.24f,679.21f,-11708.68f},{31741.76f,672.65f,-11442.43f},
        {31828.05f,658.04f,-10704.61f},{33307.17f,582.22f,-5553.98f},
        {33403.70f,490.89f,-3857.78f}
    };
    if(!(v[2]>-11500.f && v[2]<=-4700.f))return false;
    for(unsigned i=1;i<sizeof knots/sizeof knots[0];i++){
        const float *a=knots[i-1],*b=knots[i];
        if(v[2]>b[2])continue;
        float t=(v[2]-a[2])/(b[2]-a[2]);
        float x=a[0]+t*(b[0]-a[0]),y=a[1]+t*(b[1]-a[1]);
        return fabsf(v[0]-x)<=420.f && v[1]>=y-20.f && v[1]<=y+above;
    }
    return false;
}
static bool thicket_ground(const float v[3]){
    return (v[0]>=30000.f && v[0]<=36000.f && v[1]>=550.f && v[1]<=1500.f &&
            v[2]>=-18800.f && v[2]<=-11500.f) || thicket_approach(v,820.f);
}
static bool thicket_deck(const float v[3]){
    return v[2]<=-11500.f || thicket_approach(v,24.f);
}

static bool thicket_replay(ThicketHistory *s,uint32_t epoch,FieldSample p,
                            double now,unsigned action,const float native[3],
                            uint32_t hp,bool matched,bool corroborated,bool owner_agrees){
    double age=now-p.time;
    if(!epoch || !p.serial || !p.health || p.health>99999 || !hp || hp>99999 ||
       p.id>=10000 || action==GU_TRAVEL || !thicket_ground(p.pos) ||
       !thicket_ground(native) || !(p.time>0. && age>=0. && age<=.18)){
        thicket_clear(s);return false;
    }
    FieldSample prev=s->last;
    if(prev.serial && (epoch!=s->epoch || prev.id!=p.id ||
       !(now>=s->checked && now-s->checked<=.25))){
        thicket_clear(s);return false;
    }
    bool supported=corroborated && owner_agrees && age<=.060;
    float gap=separation(native,p.pos);
    if(prev.serial==p.serial){
        if(p.time!=prev.time || p.health!=prev.health || action!=s->action ||
           !(separation(p.pos,prev.pos)<.01f)){
            thicket_clear(s);return false;
        }
        /* One extra guest tick can play the identical stale transform.
           It cannot insert history, grant a match or move the deadline. */
        if(!supported || !thicket_deck(native) || !thicket_deck(p.pos) || s->approved!=p.serial || s->repeated==p.serial ||
           !(now>s->checked) || hp!=s->proof.health ||
           !(separation(native,s->replayed)<.05f))return false;
        s->repeated=p.serial;
        return true;
    }
    double dt=p.time-prev.time;
    if(prev.serial && ((int32_t)(p.serial-prev.serial)<=0 || p.health>prev.health ||
       !(now>s->checked && dt>0. && dt<=.25 &&
         hypotf(p.pos[0]-prev.pos[0],p.pos[2]-prev.pos[2])<300.f+6600.f*dt &&
         fabsf(p.pos[1]-prev.pos[1])<=820.f))){
        thicket_clear(s);return false;
    }
    s->epoch=epoch;s->last=p;s->action=action;s->checked=now;
    s->approved=s->repeated=0;
    if(s->confirmed && now-s->confirmed>.25){
        s->count=s->cursor=0;s->nearby=s->confirmed=0.;
    }
    if(!supported)return false;
    if(matched && gap<200.f && hp==p.health)s->nearby=now;
    if(!s->nearby)return false;
    s->confirmed=now;
    /* Save corroborated owner poses through mild guest divergence. The
       approved serial is never a search candidate for its own replay. */
    s->trail[s->cursor]=p;
    s->cursor=(s->cursor+1)%THICKET_COUNT;
    if(s->count<THICKET_COUNT)++s->count;
    if(!prev.serial || !thicket_deck(native) || !thicket_deck(p.pos) || now-s->nearby>4. || hp<p.health || hp-p.health>240 ||
       !(gap>320.f && gap<=7500.f))return false;
    /* Equal HP is weaker evidence. Require an almost exact old position
       and a large discontinuity rather than a delayed ordinary stride. */
    bool same=hp==p.health;
    if(same && (gap<1400.f || now-s->nearby>.25))return false;
    for(unsigned i=1;i<s->count;i++){
        FieldSample h=s->trail[(s->cursor+THICKET_COUNT-1-i)%THICKET_COUNT];
        double elapsed=p.time-h.time;
        if(elapsed>90.)break;
        if(elapsed<.5 || h.id!=p.id || h.health!=hp || !thicket_deck(h.pos) ||
           !(separation(native,h.pos)<=(same?8.f:48.f)))continue;
        s->proof=h;s->approved=p.serial;s->nearby=now;
        for(unsigned k=0;k<3;k++)s->replayed[k]=native[k];
        return true;
    }
    return false;
}
