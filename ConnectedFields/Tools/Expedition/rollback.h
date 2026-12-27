/* Detect a native replay of an earlier ground state. Never grant a
   distant initial match. The ring is evidence only, never a destination. */
enum { ROLLBACK_COUNT=192 };
typedef struct {
    FieldSample recent[ROLLBACK_COUNT],last,anchor;
    double near_time,started;
    unsigned cursor,count,confirm;
} Rollback;

static void rollback_clear(Rollback *s){
    s->cursor=s->count=s->confirm=0;
    s->last=(FieldSample){0};s->near_time=0.;
}

static bool rollback(Rollback *s,FieldSample p,double now,const float guest[3],
                     unsigned hp,bool matched,bool agree){
    double age=now-p.time;
    if(!(age>=0. && age<=.18) || !p.serial || !hp || !p.health ||
       p.health>99999 || hp>99999 || p.id>=10000){
        rollback_clear(s);return false;
    }
    for(int j=0;j<3;j++)if(!(fabsf(p.pos[j])<150000.f && fabsf(guest[j])<150000.f)){
        rollback_clear(s);return false;
    }
    FieldSample prev=s->last;
    if(prev.serial && prev.id!=p.id){rollback_clear(s);return false;}
    if(prev.serial && (int32_t)(p.serial-prev.serial)<=0)return false;
    double dt=p.time-prev.time;
    bool continuous=prev.serial && dt>0. && dt<.25 &&
        separation(prev.pos,p.pos)<300.f+6600.f*dt && p.health<=prev.health;
    s->last=p;
    if(!continuous){s->confirm=0;s->near_time=0.;}
    float gap=separation(p.pos,guest);
    if(agree && matched && gap<200.f && hp==p.health){
        s->near_time=now;s->confirm=0;
        unsigned last=(s->cursor+ROLLBACK_COUNT-1)%ROLLBACK_COUNT;
        if(!s->count || p.time-s->recent[last].time>=.07 || s->recent[last].health!=p.health){
            s->recent[s->cursor]=p;
            s->cursor=(s->cursor+1)%ROLLBACK_COUNT;
            if(s->count<ROLLBACK_COUNT)++s->count;
        }
        return false;
    }
    /* Only accept a simultaneous return to an older HP AND transform.
       The owner must have stayed on a continuous, corroborated path. */
    if(!continuous || !agree || hp<=p.health || hp-p.health>240 ||
       gap<FOLLOW_NEAR || gap>8000.f || fabsf(guest[1]-p.pos[1])>650.f){
        s->confirm=0;return false;
    }
    if(!s->confirm){
        if(!s->near_time || !(now>=s->near_time && now-s->near_time<.25))return false;
        for(unsigned i=0;i<s->count;i++){
            FieldSample h=s->recent[i];
            double ago=p.time-h.time;
            if(h.id==p.id && hp==h.health && ago>=.5 && ago<=12. &&
               separation(guest,h.pos)<200.f){
                s->anchor=h;s->confirm=1;s->started=now;break;
            }
        }
        return false;
    }
    if(!(now>=s->started && now-s->started<=.8) ||
       hp!=s->anchor.health || separation(guest,s->anchor.pos)>350.f){
        s->confirm=0;return false;
    }
    if(++s->confirm<5 || now-s->started<.14)return false;
    s->near_time=0.;s->confirm=0;
    return true;
}
