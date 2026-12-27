/* A short native leap can move an actor about 300 units vertically in a
   single game update. Only follow a measured change on a matched local pair.
   Do not infer height from an action, a network marker or the floor. */
typedef struct {
    double edge;
    float rise;
    uint32_t id;
    unsigned repeats,action;
    float origin[3];
} HopWindow;

enum { HOP_NONE, HOP_EDGE, HOP_ECHO, HOP_REPLAY, HOP_CLIMB };

static int hop_height(HopWindow *w,FieldSample last,FieldSample p,double now,
                      const float native[3],uint32_t hp,bool ready,bool confirmed,
                      unsigned action,float *height){
    double dt=p.time-last.time,age=now-p.time;
    if(!ready||!confirmed||action==GU_TRAVEL||!last.serial||!p.serial||
       (uint32_t)(p.serial-last.serial)>2||p.serial==last.serial||
       p.id!=last.id||p.id>=10000||!hp||hp!=p.health||hp>99999||
       !last.health||p.health>last.health||last.health-p.health>240||
       !(dt>=.012 && dt<=.084 && age>=0. && age<=.05)){
        *w=(HopWindow){0};
        return HOP_NONE;
    }
    for(int k=0;k<3;k++)
        if(!(fabsf(p.pos[k])<150000.f && fabsf(native[k])<150000.f &&
             fabsf(last.pos[k])<150000.f)){
            *w=(HopWindow){0};
            return HOP_NONE;
        }
    float rise=p.pos[1]-last.pos[1],gap=p.pos[1]-native[1];
    /* Action 0x1e02 rises 206, then about 77, 69 and 57 units.
       Sometimes the guest animation keeps restoring the takeoff height
       on those rising ticks. Only follow a measured ascent with the
       same origin. Do not extrapolate the arc or infer an altitude. */
    bool climbing=action==0x1e02 && w->action==action && w->id==p.id &&
        w->edge && p.time>w->edge && p.time-w->edge<=.135 && w->repeats<3 &&
        p.serial==last.serial+1 && p.health==last.health &&
        fabsf(w->rise-206.f)<=6.f && rise>=45.f && rise<=85.f &&
        gap>0.f && gap<=445.f && fabsf(native[1]-w->origin[1])<=32.f &&
        p.pos[1]-w->origin[1]>w->rise && p.pos[1]-w->origin[1]<=425.f &&
        hypotf(p.pos[0]-w->origin[0],p.pos[2]-w->origin[2])<=240.f;
    if(hypotf(p.pos[0]-last.pos[0],p.pos[2]-last.pos[2])>235.f ||
       hypotf(p.pos[0]-native[0],p.pos[2]-native[2])>210.f ||
       (!climbing && fabsf(gap)>355.f) || fabsf(rise)>355.f){
        *w=(HopWindow){0};
        return HOP_NONE;
    }
    int kind=HOP_NONE;
    if(climbing){
        ++w->repeats;
        kind=HOP_CLIMB;
    }else if(fabsf(rise)>=110.f){
        *w=(HopWindow){.edge=p.time,.rise=rise,.id=p.id,.action=action,
                       .origin={last.pos[0],last.pos[1],last.pos[2]}};
        if(fabsf(gap)>=90.f && gap*rise>0.f && fabsf(gap-rise)<=85.f)kind=HOP_EDGE;
    }else if(w->edge && w->id==p.id && p.time>w->edge && p.time-w->edge<=.18 &&
             fabsf(rise)<45.f && fabsf(gap)>=95.f && gap*w->rise<0.f &&
             fabsf(gap+w->rise)<=72.f){
        /* The guest can perform the same jump a few ticks late. Only undo
           a second copy of the observed displacement, once per edge. */
        *w=(HopWindow){0};
        kind=HOP_ECHO;
    }
    if(!kind && w->edge && w->id==p.id && p.time>w->edge && p.time-w->edge<=.14 &&
       w->repeats<3 && fabsf(rise)<45.f && fabsf(gap)>=95.f &&
       gap*w->rise>0.f && fabsf(gap-w->rise)<=60.f){
        /* On landing, the guest animation may restore the pre-landing
           height on several successive updates. Require the same jump,
           a stable owner and a new confirmed sample on every update. */
        ++w->repeats;
        kind=HOP_REPLAY;
    }
    if(kind)*height=p.pos[1];
    return kind;
}
