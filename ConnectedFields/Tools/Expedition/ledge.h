/* Quest 10106. The two decks at the Area 2 lip can alternate at
   effectively the same XZ. Do not copy either transient height. Keep
   the confirmed arrival only while this very short excursion lasts. */
enum { LEDGE_IDLE, LEDGE_WAIT, LEDGE_RECOVER, LEDGE_REJECT };
typedef struct {
    FieldSample last;
    uint32_t epoch;
    unsigned stable,changes;
    double begin,upper,seen;
} LedgeHold;

static int ledge_step(LedgeHold *s,const Migration *m,uint32_t epoch,FieldSample p,
                      double now,unsigned action,const float pos[3],uint32_t hp,
                      bool corroborated,bool owner_agrees){
    FieldSample prev=s->epoch?s->last:m->last;
    bool top=near_gate(p.pos,13353,565,-2756,225,50);
    bool low=near_gate(p.pos,13353,-121,-2756,105,40);
    if(!s->epoch && !(m->landed && m->departed && top && action==2050 &&
        near_gate(prev.pos,13304,15,-2807,120,75) &&
        near_gate(m->ground.pos,12750,-45,-3350,850,200)))return LEDGE_IDLE;
    if(!epoch || !m->landed || !m->departed || m->airborne || m->armed ||
       !(now>=m->landed && now-m->landed<=10.) ||
       !p.serial || !prev.serial || !hp || hp>99999 || p.id>=10000 ||
       p.id!=prev.id || p.id!=m->ground.id || p.health!=hp || prev.health!=hp ||
       m->ground.health!=hp || !(now>=p.time && now-p.time<=.090) ||
       (!top && !low) || (action!=2050 && action!=15362 && action!=GU_TRAVEL) ||
       (s->epoch && (epoch!=s->epoch || !(now>=s->begin && now-s->begin<=2.6 &&
                                         now>=s->seen && now-s->seen<=.25))))
        goto reject;
    bool departure=near_gate(pos,32291,703,-12355,520,180);
    bool here=near_gate(pos,13353,290,-2756,500,600);
    if(!here && !departure)goto reject;
    if(!s->epoch){
        if(!here || !(now>=m->contact && now-m->contact<=.12))goto reject;
        *s=(LedgeHold){.epoch=epoch,.begin=now,.seen=m->contact};
    }else if(p.serial==prev.serial){
        if(p.time==prev.time && separation(p.pos,prev.pos)<.01f)return LEDGE_WAIT;
        goto reject;
    }
    if(!(p.serial-prev.serial<=3 && p.time>prev.time && p.time-prev.time<=.140 &&
         hypotf(p.pos[0]-prev.pos[0],p.pos[2]-prev.pos[2])<100.f))goto reject;
    if(corroborated)s->seen=now;
    if(fabsf(p.pos[1]-prev.pos[1])>500.f)++s->changes;
    s->last=p;
    if(!top || !owner_agrees || !corroborated || action!=GU_TRAVEL){
        s->stable=0;
        return LEDGE_WAIT;
    }
    if(!s->stable || separation(prev.pos,p.pos)>85.f){
        s->upper=p.time;
        s->stable=0;
    }
    if(++s->stable<3 || p.time-s->upper<.065)return LEDGE_WAIT;
    if(here && separation(p.pos,pos)<300.f){
        *s=(LedgeHold){0};
        return LEDGE_IDLE;
    }
    if(!departure || s->changes<3 || area_two_launch(p.pos)!=ROUTE_VALLEY)goto reject;
    *s=(LedgeHold){0};
    return LEDGE_RECOVER;
reject:
    *s=(LedgeHold){0};
    return LEDGE_REJECT;
}
