/* Quest 10106, Area 1. A guest can replay several seconds of an older
   action at unchanged HP. History is evidence only. The caller may commit
   the current owner position once, after two distinct observations. */
enum { ECHO_COUNT=128 };
typedef struct {
    FieldSample old[ECHO_COUNT],last,nearby,anchor;
    unsigned count,cursor,action;
    uint32_t epoch;
    double now,close,started;
} EchoHistory;

static void echo_clear(EchoHistory *s){
    s->count=s->cursor=s->action=s->epoch=0;
    s->now=s->close=s->started=0.;
    s->last=s->nearby=s->anchor=(FieldSample){0};
}

static bool echo_ground(const float p[3]){
    return p[0]>=-2200.f && p[0]<=2300.f && p[1]>=-425.f && p[1]<=-235.f &&
           p[2]>=-1000.f && p[2]<=1700.f;
}

/* Two independently matched positions on the same old patch of ground.
   Never extrapolate along the path between them. */
static bool echo_anchor(EchoHistory *s,FieldSample p,const float pos[3]){
    FieldSample newer={0};
    for(unsigned i=0;i<s->count;i++){
        FieldSample h=s->old[(s->cursor+ECHO_COUNT-1-i)%ECHO_COUNT];
        double age=p.time-h.time;
        if(age>6.)break;
        if(age<1.25 || h.id!=p.id || h.health!=p.health ||
           !(separation(pos,h.pos)<=32.f))continue;
        if(newer.serial && newer.serial!=h.serial &&
           newer.time-h.time>=.055 && newer.time-h.time<=.40 &&
           separation(h.pos,newer.pos)<=24.f){
            s->anchor=newer;
            return true;
        }
        newer=h;
    }
    return false;
}

static bool echo_step(EchoHistory *s,uint32_t epoch,FieldSample p,double now,
                      unsigned action,const float pos[3],uint32_t hp,
                      bool matched,bool corroborated,bool owner_agrees){
    if(!epoch || !p.serial || p.id>=10000 || !p.health || p.health>99999 ||
       action==GU_TRAVEL || !(now>=p.time && now-p.time<=.18)){
        echo_clear(s);return false;
    }
    if(epoch!=s->epoch || p.id!=s->last.id || p.health!=s->last.health)echo_clear(s);
    FieldSample prev=s->last;
    if(prev.serial && p.serial==prev.serial){
        if(p.time!=prev.time || !(separation(p.pos,prev.pos)<.01f))echo_clear(s);
        return false;
    }
    if(prev.serial && ((int32_t)(p.serial-prev.serial)<=0 ||
       !(p.time>prev.time && now>s->now && now-s->now<=.25 &&
         p.time-prev.time<=.25 && separation(p.pos,prev.pos)<300.f+6600.f*(p.time-prev.time)))){
        echo_clear(s);return false;
    }
    s->epoch=epoch;s->last=p;s->now=now;
    if(!corroborated || !owner_agrees || hp!=p.health || now-p.time>.05 ||
       !echo_ground(p.pos) || !echo_ground(pos)){
        s->close=s->started=0.;return false;
    }
    float gap=separation(pos,p.pos);
    if(matched && gap<200.f){
        s->nearby=p;s->close=now;s->started=0.;
        unsigned last=(s->cursor+ECHO_COUNT-1)%ECHO_COUNT;
        if(gap<60.f && (!s->count || p.time-s->old[last].time>=.060)){
            s->old[s->cursor]=p;
            s->cursor=(s->cursor+1)%ECHO_COUNT;
            if(s->count<ECHO_COUNT)++s->count;
        }
        return false;
    }
    bool waiting=s->started!=0.;
    double begin=s->started,close=s->close;
    s->started=s->close=0.;
    if((action!=22023 && action!=7687 && action!=23303) ||
       !(gap>=1400.f && gap<=2900.f && fabsf(pos[1]-p.pos[1])<=110.f) ||
       !prev.serial || separation(p.pos,prev.pos)>12.f)return false;
    if(waiting){
        return action==s->action && p.serial-prev.serial==1 &&
            now-begin>=.015 && now-begin<=.080 && p.time-prev.time<=.080 &&
            separation(p.pos,s->nearby.pos)<=16.f && separation(pos,s->anchor.pos)<=48.f;
    }
    if(!matched || !close || !(now>close && now-close<=.12) ||
       prev.serial!=s->nearby.serial || p.serial-prev.serial>3 ||
       p.time-prev.time>.12 || !echo_anchor(s,p,pos))return false;
    s->started=now;s->action=action;
    return false;
}
