/* Pure policy shared by single-target map conversions. Units are GU world
   units and seconds. Only a live, already-matched follower may use it. */
typedef struct {
    uint32_t serial, health, id;
    float pos[3];
    double time;
} FieldSample;
typedef struct {
    FieldSample previous;
    double last;
    unsigned good;
    bool recovering;
    double matched_at,bridge_start;
    unsigned bridge;
    bool paused;
} FollowState;

enum { FOLLOW_NEAR=1400, FOLLOW_FAR=3600, FOLLOW_REST=12 };

/* Losing a frame is different from losing the actor. Retain only the
   verified identity and serial floor. Never move on an old reading. */
static void pause_follow(FollowState *s,double now){
    if(!s->matched_at || !(now>=s->matched_at && now-s->matched_at<=4.)){
        *s=(FollowState){0};
        return;
    }
    s->paused=true;
    s->bridge=s->good=0;
    s->recovering=false;
    s->last=s->bridge_start=0;
}

static float separation(const float a[3],const float b[3]){
    float x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
    return sqrtf(x*x+y*y+z*z);
}

static bool follow_sample(FollowState *s,FieldSample p,double now,uint32_t id,
                          float pos[3],uint32_t *health,bool corroborated){
    double age=now-p.time;
    float error=separation(pos,p.pos);
    if(!p.serial||p.id!=id||!p.health||!*health||p.health>99999||*health>99999||
       !(age>=0.) || !(error< FOLLOW_FAR) || fabsf(pos[1]-p.pos[1])>900.f){
        *s=(FollowState){0};
        return false;
    }
    if(age>.18){pause_follow(s,now);return false;}
    FieldSample last=s->previous;
    if(last.serial && (int32_t)(p.serial-last.serial)<=0)return false;
    if(last.serial && last.id!=id){*s=(FollowState){0};return false;}
    double delta=p.time-last.time;
    bool steady=last.id==id && delta>0 && delta<.25 &&
        separation(p.pos,last.pos)<300.f+6600.f*delta;
    s->previous=p;
    bool continuous=s->good && steady;
    /* A fast leap used to strand an already identified follower outside
       the initial acquisition radius. Require a fresh local history AND
       agreement with the independent party marker before closing the gap.
       The marker never supplies a position or an HP value to the actor. */
    if(error>=FOLLOW_NEAR){
        double previous=s->last;
        s->good=0;
        s->recovering=false;
        s->last=now;
        if(!corroborated || !s->matched_at || now<s->matched_at || now-s->matched_at>4. ||
           *health<p.health || *health-p.health>240){
            s->bridge=0;
            return false;
        }
        s->paused=true;
        if(!s->bridge || !steady){
            s->bridge=1;s->bridge_start=now;
            return false;
        }
        ++s->bridge;
        double step=now-previous;
        if(s->bridge<5 || now-s->bridge_start<.14 || !(step>0. && step<.25))return false;
        float cap=fminf(160.f,(float)(step*4800.));
        for(int k=0;k<3;k++)pos[k]+=(p.pos[k]-pos[k])*cap/error;
        /* No HP correction until ordinary close-range acquisition succeeds. */
        return true;
    }
    s->bridge=0;
    if(!continuous){
        /* Acquire close to the same living actor. A stream after a
           disconnect or a different quest must qualify again. */
        s->recovering=s->paused || *health!=p.health;
        bool can_resume=corroborated && *health>=p.health && *health-p.health<=240;
        s->good=(!s->recovering || can_resume) ? 1 : 0;
        s->last=now;
        return false;
    }
    /* The guest can return from a cart after more owner damage. Reacquire
       only while the independent party marker corroborates the local feed.
       Never use a packet as the source of a position or a health value. */
    if(s->recovering && (!corroborated || *health<p.health ||
                         *health-p.health>240)){
        pause_follow(s,now);
        return false;
    }
    if(s->good<3)++s->good;
    double elapsed=now-s->last;
    s->last=now;
    if(s->good<3 || !(elapsed>0. && elapsed<.25))return false;
    s->recovering=false;
    s->paused=false;
    s->matched_at=now;
    /* Two consecutive owner readings must agree the HP was lost.
       Healing, last-hit resolution and rewards stay entirely native. */
    uint32_t bound=p.health>last.health?p.health:last.health;
    if(*health>bound && *health-bound<=240)*health=bound;
    if(error>FOLLOW_REST){
        float cap=fminf(160.f,(float)(elapsed*4800.));
        float fraction=fminf(.9f,cap/error);
        for(int k=0;k<3;k++)pos[k]+=(p.pos[k]-pos[k])*fraction;
    }
    return true;
}
