/* Long-distance ground travel for the connected 10106 test pair.
 * The owning game still integrates motion and collision. Only the native
 * run's steering input and remaining run distance may be adjusted here.
 * Preserve the AI destination for other consumers, including multiplayer. */
#ifndef CF_TREK_H
#define CF_TREK_H
#include "trek_route.h"
enum { TREK_TURN=0x27a314,TREK_SET=0x276154,TREK_STOP=0x278b88,TREK_RANGE=0x278c34 };
typedef struct {
    TrekRoute path;
    uint32_t actor,info,serial,cmd,id;
    uint64_t start,progress,last;
    double timestamp,elapsed,prior_elapsed,unspent;
    TrekPace pace;
    float lastpos[3],anchor[3],requested[3],origin[3];
    bool active,away,retry,patrol,patrol_restart;
} Trek;
static Trek trek;
typedef struct {
    uint32_t epoch,tick,actor,info,owner_serial,local_serial,id;
    double time;
    uint64_t frame;
} TrekPeer;
typedef struct { TrekPeer match; float pos[3]; } TrekAnchor;
static TrekPeer trek_peer;
static TrekAnchor trek_anchor;
typedef struct {float start[3],aim[3];double when;uint32_t hp;bool armed;} TrekGate;
static TrekGate trek_gate;
/* Upper bank, eastbound pre-launch windup only. The three planes are
 * the shared packed ground and shell, not the height of a texture layer.
 * Being below an unrelated floor or a second layer is not a hit. */
typedef struct {
    uint32_t actor,info,id,action,serial;
    uint64_t frame;
    float pos[3];
} TrekBank;
static TrekBank trek_bank;
typedef struct {
    uint32_t actor,info,epoch,serial,id,hp,tick;
    uint64_t frame;
    float pos[3];
} TrekRise;
static TrekRise trek_rise;

typedef struct {
    uint32_t actor,info,epoch,owner,age;
    uint64_t frame;
    FieldSample sample;
    float pos[3],origin[3];
} TrekStart;
static TrekStart trek_pending,trek_seed;
typedef struct {TrekStart last;uint32_t action,serial;bool paired;} TrekLag;
static TrekLag trek_lag;
static bool trek_enabled;
typedef struct {
    uint32_t en,info,id,hp,max_hp,ground_bit,force;
    uint64_t frame;
} TrekObservation;
static TrekObservation observed;
/* A merged field reports logical room 1 even after crossing several
 * clearings. Remember a real outbound run from 5. At the next patrol
 * request following arrival, the home trail becomes available. A retreat
 * after a hunter intercepted that run can also use the home trail.
 * Never create an AI request, move a hunter or rewrite the map point. */
static bool trek_history(uint32_t en,uint32_t info){
    return !trek.active && frame && trek.actor==en && trek.info==info &&
           trek.id==(word(info+0x1b6)&65535) && *frame>=trek.last;
}
static unsigned trek_destination(uint32_t en,uint32_t info,unsigned from,
                                 unsigned native_goal,bool escape){
    if(native_goal!=1 || !trek_history(en,info) || !trek.away)return native_goal;
    /* A long frame can interrupt a run halfway down a connector. Retain
       its bearing only on an immediate re-request, never after combat. */
    if(trek.path.to==5 && trek.retry && *frame-trek.last<=90 &&
       (from==1 || from==2 || from==4))return 5;
    /* A hunter can engage on the way home and lead the same animal
       back into 1. Only a fresh migration can retry after combat. */
    if(from==1 && escape && trek.path.to==5 && !trek.path.arrived)return 5;
    if(from!=1 || trek.path.to!=1 || (!escape && !trek.path.arrived))return native_goal;
    return 5;
}
static void trek_reset(void){
    trek=(Trek){0};
    observed=(TrekObservation){0};
    trek_peer=(TrekPeer){0};
    trek_anchor=(TrekAnchor){0};
    trek_gate=(TrekGate){0};
    trek_bank=(TrekBank){0};
    trek_lag=(TrekLag){0};
    trek_seed=(TrekStart){0};
    trek_rise=(TrekRise){0};
    trek_pending=(TrekStart){0};
}
static bool trek_actor(uint32_t en,uint32_t info){
    uint8_t owner;
    if(!trek_enabled || !frame || !local_page || !field_link() || !local_quest() ||
       !en || !info || word(en+0x1428)!=info || word(en)!=0x019fe578 ||
       word(0x019fe578+125*4)!=0x0128ef2c || (word(en+0xb5f4)&255)!=85 ||
       (word(en+0x1054)&255)!=1 || !guest(en+0x7420,&owner,1) || owner!=(publisher?1:0) ||
       (word(info+0x1b6)&65535)>=10000 || !birch_single(en,info))return false;
    uint32_t hp=word(info+0x370);
    return hp>0 && hp<=99999;
}
/* Read-only owner diagnostics. Never use a threshold or state bit to
 * make a migration happen. Force a snapshot at the actual AI call. */
static void trek_observe(uint32_t en,uint32_t info,bool request){
    if(!trace || !publisher || !trek_enabled || !frame || !en || !info ||
       (word(en+0xb5f4)&255)!=85 || !trek_actor(en,info))return;
    TrekObservation next={en,info,word(info+0x1b6)&65535,word(info+0x370),
        word(info+0x374),(word(en+0x1068)>>13)&1,(word(en+0x1408)>>10)&1,*frame};
    if(!request && observed.en==en && observed.info==info && observed.id==next.id &&
       observed.hp==next.hp && observed.max_hp==next.max_hp && observed.ground_bit==next.ground_bit &&
       observed.force==next.force && next.frame>=observed.frame && next.frame-observed.frame<30)return;
    observed=next;
    /* Legacy trace spelling. Bit 13 is in the contact record. Its meaning
       is unknown. Never interpret it as physiological weakness. */
    host->log("[trek-state] f %llu en %08x id %u hp %u weak %u override %u act %04x max %u\n",
        (unsigned long long)next.frame,en,next.id,next.hp,next.ground_bit,next.force,
        word(en+0x73e0)&65535,next.max_hp);
}
static bool trek_same(uint32_t en,uint32_t info){
    return trek.active && trek.actor==en && trek.info==info && trek_actor(en,info) &&
           (word(en+0x73e8)&65535)==trek.serial && (word(en+0x73e0)&65535)==trek.cmd &&
           (word(info+0x1b6)&65535)==trek.id && *frame>=trek.start;
}
static void trek_log(const char *what,const char *why){
    if(!trace||!frame)return;
    const TrekRoute *r=&trek.path;
    host->log("[trek] %s %s f %llu en %08x id %u serial %u act %04x from %u to %u "
       "p %.2f %.2f %.2f goal %.2f %.2f %.2f aim %.2f %.2f %.2f road %u s %.1f "
       "left %.1f off %.1f gap %.1f hp %u\n",what,why,(unsigned long long)*frame,trek.actor,
       trek.id,trek.serial,trek.cmd,r->from,r->to,trek.lastpos[0],trek.lastpos[1],trek.lastpos[2],
       trek.requested[0],trek.requested[1],trek.requested[2],r->aim[0],r->aim[1],r->aim[2],
       r->joined,r->station,r->remaining,r->offset,r->gap,word(trek.info+0x370));
}
static void trek_release(const char *why){
    if(!trek.active)return;
    trek_log(trek.path.arrived?"end":"cancel",why);
    if(trek.path.to==5 && trek.path.arrived)trek.away=false;
    trek.active=false;
}
static void trek_budget(uint32_t info,float d){
    if(word(info+0x208)==info+0x1d0 && d>=0 && d<65000.f)
        memcpy((void*)(0x10000000000ull+info+0x1f0),&d,sizeof d);
}
/* GU's delayed displacement follows the measured interval from two
 * updates earlier. Keep the last two intervals inside this exact run.
 * A skipped frame, clock reset or long pause invalidates that history. */
static double trek_interval(Trek *t,uint64_t f,double now){
    double dt=now-t->timestamp,previous=t->prior_elapsed;
    t->timestamp=now;
    if(f!=t->last+1 || !(now>0 && dt>0 && dt<=.6)){
        t->elapsed=t->prior_elapsed=t->unspent=0;
        return 0;
    }
    t->prior_elapsed=t->elapsed;
    t->elapsed=dt;
    return previous;
}
static bool trek_update(uint32_t en,uint32_t info){
    if(trace)trek_observe(en,info,false);
    if(!trek.active||en!=trek.actor)return false;
    if(!trek_same(en,info)){trek_release("native-change");return false;}
    if(trek.last==*frame || trek.path.arrived)return true;
    float p[3];
    if(!guest(en+0x40,p,sizeof p)||!trek_xyz(p)){trek_release("invalid-pose");return false;}
    float stride=trek_dist(trek.lastpos,p);
    double delay=trek_interval(&trek,*frame,clock_rate?seconds():0);
    bool supported=stride>160.f && *frame==trek.last+1 &&
                   trek_long_stride(&trek.path,trek.lastpos,p,delay,trek.unspent);
    /* The additional eight-step case consumes the entire history. It
       neither banks time for another step nor changes native movement. */
    if(publisher && !supported && stride>288.f && *frame==trek.last+1 && !trek.unspent &&
       trek.elapsed>=.012 && trek.elapsed<=.12 && trek.prior_elapsed>=.012 &&
       trek.prior_elapsed<=.12 &&
       trek_pace_stride(&trek.path,trek.lastpos,p,delay,&trek.pace)){
        supported=true;
        if(trace)host->log("[trek-pace] checked f %llu length %.2f prior_ms %.1f\n",
            (unsigned long long)*frame,stride,delay*1000.);
    }
    if(!publisher || stride>160.f)trek.pace=(TrekPace){0};
    else trek_pace_note(&trek.pace,&trek.path,trek.lastpos,p,delay);
    /* A capped run can consume the rest of one long update on the
       following frame. Allow it once, on the same serial and bearing,
       only after a verified capped stride. Never bank ordinary gaps. */
    trek.unspent=0;
    if(supported && stride>=262.f && delay>=.365 && delay<=.5 &&
       trek_on_bearing(&trek.path,trek.lastpos,p))
        trek.unspent=1050.*delay-hypot(stride,p[1]-trek.lastpos[1]);
    if(supported && trace)
        host->log("[trek-stride] checked f %llu length %.2f station %.2f prior_ms %.1f\n",
            (unsigned long long)*frame,stride,trek.path.station,delay*1000.);
    bool gap=*frame-trek.last>6 || (stride>160.f && !supported) || fabsf(p[1]-trek.lastpos[1])>100;
    memcpy(trek.lastpos,p,sizeof p);trek.last=*frame;
    if(trek_dist(p,trek.anchor)>140.f){
        trek.progress=*frame;memcpy(trek.anchor,p,sizeof p);
    }
    const char *reason=gap?"discontinuity":*frame-trek.start>3300?"timeout":
        *frame-trek.progress>42?"stalled":!trek_advance(&trek.path,p)?"off-trail":NULL;
    if(reason){
        /* Ask the native run to brake. Replanning belongs to the AI. */
        trek.retry=gap;
        trek_budget(info,0);trek_release(reason);return false;
    }
    if(trace)trek_log("step",trek.path.arrived?"arrived":trek.path.joined?"road":"approach");
    return true;
}
/* At the start of the game's planted turn, aim at the first traversable
 * point instead of the distant clearing. Native animation supplies yaw. */
static void trek_turn(GuestCpu *cpu){
    uint32_t en=cpu->r[0],lr=cpu->r[14];
    if(!publisher || !trek_enabled || (lr!=0x1292064 && lr!=0x128fc7c) || cpu->r[1]!=0x18a9f8c || cpu->r[2]!=0 || cpu->r[3]!=1){
        call_next(cpu,TREK_TURN);return;
    }
    uint32_t info=word(en+0x1428);
    float p[3],saved[3],current[3];TrekRoute r;
    uint32_t cmd=lr==0x1292064?0x3c02:0x1402,kind=cmd==0x3c02?0x16ff05:0x13ff05;
    if(!trek_actor(en,info) || (word(en+0x73e0)&65535)!=cmd ||
       (word(info+0x230)&0xffffff)!=kind ||
       !guest(en+0x40,p,sizeof p) || !guest(info+0x1d0,saved,sizeof saved) ||
       !trek_xyz(p) || !trek_xyz(saved)){
        call_next(cpu,TREK_TURN);return;
    }
    unsigned from=region(p[0],p[1],p[2]),dest=region(saved[0],saved[1],saved[2]);
    if(!trek_plan(&r,from,trek_destination(en,info,from,dest,cmd==0x3c02),p)){
        call_next(cpu,TREK_TURN);return;
    }
    if(trace)host->log("[trek] turn f %llu %u to %u p %.1f %.1f %.1f aim %.1f %.1f %.1f\n",
        (unsigned long long)*frame,r.from,r.to,p[0],p[1],p[2],r.aim[0],r.aim[1],r.aim[2]);
    uint32_t serial=word(en+0x73e8)&65535;
    memcpy((void*)(0x10000000000ull+info+0x1d0),r.aim,sizeof r.aim);
    call_next(cpu,TREK_TURN);
    if(word(en+0x1428)==info && (word(en+0x73e8)&65535)==serial &&
       (word(en+0x73e0)&65535)==cmd && guest(info+0x1d0,current,sizeof current) &&
       !memcmp(current,r.aim,sizeof current))
        memcpy((void*)(0x10000000000ull+info+0x1d0),saved,sizeof saved);
}
static void trek_set(GuestCpu *cpu){
    uint32_t en=cpu->r[0],cat=cpu->r[1],n=cpu->r[2],mode=cpu->r[3],lr=cpu->r[14];
    if(trek.active && en==trek.actor)trek_release("native-action");
    if(!publisher || !trek_enabled || cat!=2 || mode!=0 || lr!=0x2755ac || (n!=100 && n!=61)){
        call_next(cpu,TREK_SET);return;
    }
    uint32_t info=word(en+0x1428);
    if(!trek_actor(en,info)){call_next(cpu,TREK_SET);return;}
    uint32_t flags=word(info+0x230);
    float p[3]={0},t[3]={0};
    bool valid=guest(en+0x40,p,sizeof p)&&guest(info+0x1d0,t,sizeof t)&&trek_xyz(p)&&trek_xyz(t);
    unsigned from=valid?region(p[0],p[1],p[2]):0,to=valid?region(t[0],t[1],t[2]):0;
    TrekRoute route={0};
    bool migration=n==100;
    unsigned logical=to;
    if(valid)to=trek_destination(en,info,from,to,migration);
    if(trace)trek_observe(en,info,true);
    if(trace)host->log("[trek-ai] f %llu request %u flags %08x from %u logical %u chosen %u hp %u p %.2f %.2f %.2f target %.2f %.2f %.2f\n",
        (unsigned long long)*frame,n,flags,from,logical,to,word(info+0x370),p[0],p[1],p[2],t[0],t[1],t[2]);
    bool plan=valid && (flags&0xffffff)==(migration?0x16ff05:0x13ff05) && trek_plan(&route,from,to,p);
    if(!migration && (!valid || (flags&0xffffff)!=0x13ff05 || from==to)){
        call_next(cpu,TREK_SET);return;
    }
    /* On heavily delayed frames a patrol can cancel and restart on
       consecutive updates. Allow the first retry immediately. If that
       retry also loses continuity within 12 updates, use the ordinary
       planted turn for up to 12 frames from the second cancellation.
       Repeated requests do not move the deadline. Never hold an escape. */
    bool restart=!migration && plan && trek_history(en,info) && trek.patrol &&
                 trek.retry && trek.path.to==to && *frame-trek.last<=12;
    if(restart && trek.patrol_restart && trek.last>=trek.start && trek.last-trek.start<=12){
        if(trace)host->log("[trek-retry] f %llu last %llu to %u hold patrol\n",
                 (unsigned long long)*frame,(unsigned long long)trek.last,to);
        plan=false;
    }
    /* Use a normal stationary turn if there is no supported departure.
       The next AI decision is free to react, fight or select another goal. */
    cpu->r[2]=plan?0:20;
    if(trace)host->log("[trek] request f %llu %u/%u flags %08x from %u to %u "
        "p %.2f %.2f %.2f target %.2f %.2f %.2f selected %u\n",
        (unsigned long long)*frame,cat,n,flags,from,to,p[0],p[1],p[2],t[0],t[1],t[2],cpu->r[2]);
    call_next(cpu,TREK_SET);
    if(!plan || !trek_actor(en,info) || (word(en+0x73e0)&65535)!=2 ||
       (word(info+0x1a1)&255))return;
    /* Do not lose the outbound origin when the same actor restarts
       at an intermediate station. A fresh trip from 2 or 4 has no home. */
    bool away=(from==5 && to==1) ||
        (trek_history(en,info) && trek.away &&
         ((to==1 && (from==2 || from==4)) || to==5));
    trek=(Trek){.away=away,.patrol=!migration,.patrol_restart=restart,.actor=en,.info=info,.id=word(info+0x1b6)&65535,.serial=word(en+0x73e8)&65535,
                .cmd=2,.active=true,.timestamp=clock_rate?seconds():0,.path=route,.start=*frame,.progress=*frame,.last=*frame};
    memcpy(trek.origin,p,sizeof p);
    memcpy(trek.requested,t,sizeof t);memcpy(trek.anchor,p,sizeof p);memcpy(trek.lastpos,p,sizeof p);
    trek_log("begin","native-run");
}
static TrekHint trek_hint(uint32_t en,uint32_t info,uint32_t sample){
    if(!publisher || !sample || !trek_same(en,info) || trek.last!=*frame)return (TrekHint){0};
    TrekHint out={.tick=sample,.serial=trek.serial,.remaining=trek.path.remaining,
                  .yaw=(uint16_t)word(info+0x54)};
    out.frames=(uint32_t)(*frame-trek.start);
    memcpy(out.origin,trek.origin,sizeof out.origin);
    memcpy(out.aim,trek.path.aim,sizeof out.aim);
    return out;
}
/* The game can move the guest before the post-collision blend. Limit the
 * combined 3D stride, rather than allocating a second stride to the blend.
 * Only shorten an already accepted correction along its original segment.
 * The old position is a measurement, never a destination. */
static float trek_span(const float a[3],const float b[3]){
    return hypotf(trek_dist(a,b),a[1]-b[1]);
}
/* During a delayed transition from the planted turn to a replicated run,
 * the guest can replay the old spawn pose after it has already followed the
 * owner along the approach. Accept only the same, fresh owner sample already
 * approved by ordinary ground reconciliation. Never extend an action. */
static void trek_run_start(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,
                           TrekHint h,double now,const float native[3],float pos[3]){
    TrekStart prior=trek_pending;
    trek_pending=(TrekStart){0};
    if(publisher || !frame || !epoch || !trek_actor(en,info) ||
       p.id!=(word(info+0x1b6)&65535) || p.health!=word(info+0x370) ||
       !p.serial || h.tick!=p.serial || h.serial>65535 || h.frames>36 ||
       !(h.remaining>1100.f && h.remaining<65000.f) ||
       !(now>=p.time && now-p.time<=.09) || !trek_xyz(h.origin) ||
       !trek_xyz(p.pos) || !trek_xyz(h.aim) || trek_dist(h.aim,p.pos)>510.f ||
       !trek_xyz(native) || !trek_xyz(pos))return;
    uint32_t act=word(en+0x73e0)&65535;
    if(act==0x1402 && trek_span(pos,p.pos)<=24.f){
        trek_pending=(TrekStart){.actor=en,.info=info,.epoch=epoch,.owner=h.serial,
            .frame=*frame,.sample=p,.age=h.frames};
        memcpy(trek_pending.pos,pos,sizeof trek_pending.pos);
        memcpy(trek_pending.origin,h.origin,sizeof trek_pending.origin);
        return;
    }
    if(act!=2 || (word(en+0x73e8)&65535)!=h.serial ||
       prior.actor!=en || prior.info!=info || prior.epoch!=epoch ||
       prior.owner!=h.serial || *frame<=prior.frame || *frame-prior.frame!=1 ||
       prior.sample.id!=p.id || prior.sample.health!=p.health ||
       h.frames<=prior.age || h.frames-prior.age>3 ||
       p.serial<=prior.sample.serial || p.serial-prior.sample.serial>3 ||
       !(p.time>prior.sample.time && p.time-prior.sample.time<=.12) ||
       memcmp(h.origin,prior.origin,sizeof prior.origin) ||
       trek_span(prior.sample.pos,p.pos)>156.f || trek_span(prior.pos,p.pos)>156.f ||
       fabsf(prior.pos[1]-p.pos[1])>40.f || trek_span(native,h.origin)>4.f ||
       trek_span(prior.pos,pos)<=160.f)return;
    float gap=trek_span(h.origin,p.pos),check[3];
    if(gap<320.f || gap>1100.f || gap<trek_span(h.origin,prior.sample.pos) ||
       !guest(en+0x40,check,sizeof check) || memcmp(check,native,sizeof check))return;
    if(trace)host->log("[trek-start] f %llu tick %u serial %u reset %.2f proposed %.2f accepted %.2f\n",
        (unsigned long long)*frame,p.serial,h.serial,trek_span(native,h.origin),
        trek_span(prior.pos,pos),trek_span(prior.pos,p.pos));
    memcpy(pos,p.pos,sizeof p.pos);
}
static bool trek_bank_support(float x,float z,float *height){
    static const float faces[3][3][3]={
        {{10424.40625f,40.12029266357422f,3293.51611328125f},{10515.0f,57.0f,3075.0f},{10502.0498046875f,41.0f,2848.08935546875f}},
        {{10502.0498046875f,41.0f,2848.08935546875f},{10515.0f,57.0f,3075.0f},{10650.0f,72.0f,3085.0f}},
        {{10790.6474609375f,65.01968383789062f,2959.446044921875f},{10650.0f,72.0f,3085.0f},{10712.0f,81.0f,3102.0f}},
    };
    if(!(x>=10450.f && x<=10712.f && z>=3040.f && z<=3102.f))return false;
    for(int i=0;i<3;i++){
        const float *a=faces[i][0],*b=faces[i][1],*c=faces[i][2];
        float dx=b[0]-a[0],dz=b[2]-a[2],ex=c[0]-a[0],ez=c[2]-a[2];
        float det=dx*ez-dz*ex;
        float u=((x-a[0])*ez-(z-a[2])*ex)/det;
        float v=(dx*(z-a[2])-dz*(x-a[0]))/det;
        if(u>=0.f && v>=0.f && u+v<=1.f){
            *height=a[1]+u*(b[1]-a[1])+v*(c[1]-a[1]);return true;
        }
    }
    return false;
}
/* The native collision pass has already seated the guest. A long-range
 * follow step can then cut below the rising west bank before draw.
 * Restrict this pass to the eastbound grounded 5b07 attack. */
static bool trek_rise_floor(float x,float z,float *y){
    static const float faces[][3][3]={
        {{10509.0380859375f,40.661598205566406f,2808.0f},{10600.068359375f,36.46367645263672f,2835.953857421875f},{10604.955078125f,36.227046966552734f,2808.0f}}, /* 22761 */
        {{10807.3427734375f,28.0f,2810.29150390625f},{10604.955078125f,36.227046966552734f,2808.0f},{10600.068359375f,36.46367645263672f,2835.953857421875f}}, /* 22766 */
        {{10825.8515625f,36.07646179199219f,2848.08935546875f},{10807.3427734375f,28.0f,2810.29150390625f},{10600.068359375f,36.46367645263672f,2835.953857421875f}}, /* 22777 */
        {{10825.8515625f,36.07646179199219f,2848.08935546875f},{10600.068359375f,36.46367645263672f,2835.953857421875f},{10502.0498046875f,41.0f,2848.08935546875f}}, /* 22779 */
        {{10502.0498046875f,41.0f,2848.08935546875f},{10650.0f,72.0f,3085.0f},{10825.8515625f,36.07646179199219f,2848.08935546875f}}, /* 22782 */
        {{10825.8515625f,36.07646179199219f,2848.08935546875f},{10650.0f,72.0f,3085.0f},{10790.6474609375f,65.01968383789062f,2959.446044921875f}}, /* 22775 */
        {{10825.8515625f,36.07646179199219f,2848.08935546875f},{10790.6474609375f,65.01968383789062f,2959.446044921875f},{11005.654296875f,135.07608032226562f,3098.295166015625f}}, /* 22774 */
    };
    for(size_t i=0;i<sizeof faces/sizeof faces[0];++i){
        const float *a=faces[i][0],*b=faces[i][1],*c=faces[i][2];
        float dx=b[0]-a[0],dz=b[2]-a[2],ex=c[0]-a[0],ez=c[2]-a[2];
        float det=dx*ez-dz*ex;
        float u=((x-a[0])*ez-(z-a[2])*ex)/det;
        float v=(dx*(z-a[2])-dz*(x-a[0]))/det;
        if(u>=0.f && v>=0.f && u+v<=1.f){
            *y=a[1]+u*(b[1]-a[1])+v*(c[1]-a[1]);return true;
        }
    }
    return false;
}
static bool trek_rise_step(const float from[3],const float last[3],float to[3]){
    float floor;
    if(!trek_xyz(from) || !trek_xyz(last) || !trek_xyz(to) ||
       !(from[0]>=10542.f && from[0]<=10742.f && from[2]>=2790.f && from[2]<=2880.f &&
         to[0]>=10700.f && to[0]<=10885.f && to[2]>=2844.f && to[2]<=2935.f) ||
       trek_span(last,from)>6.f ||
       !trek_rise_floor(from[0],from[2],&floor) || fabsf(from[1]-floor)>.35f)return false;
    float dx=to[0]-from[0],dz=to[2]-from[2],budget=trek_span(from,to);
    if(dx<132.f || dz<.31f*dx || dz>.40f*dx || budget>160.02f || budget<145.f ||
       !trek_rise_floor(to[0],to[2],&floor) || floor-to[1]<=1.f ||
       floor-to[1]>28.f || floor<from[1] || floor-from[1]>25.f)return false;
    /* Find the longest supported prefix under both the ordinary correction
     * budget and the last visible pose. No extra step, HP or state write. */
    float bound=fminf(159.90f,budget-.02f),lo=.96f,hi=1.f,best[3]={0};
    for(int i=0;i<13;i++){
        float t=i?(lo+hi)*.5f:lo;
        float q[3]={from[0]+dx*t,0,from[2]+dz*t};
        if(!trek_rise_floor(q[0],q[2],&q[1]))return false;
        if(trek_span(q,from)<=bound && trek_span(q,last)<=159.90f){
            memcpy(best,q,sizeof best);lo=t;
        }else if(i==0)return false;
        else hi=t;
    }
    float prev=from[1];
    for(int i=1;i<=32;i++){
        float t=lo*i/32.f,y;
        if(!trek_rise_floor(from[0]+dx*t,from[2]+dz*t,&y) ||
           fabsf(y-prev)>3.f || y>from[1]+t*(best[1]-from[1])/lo+.5f || y>from[1]+26.f || y<from[1]-3.f)return false;
        prev=y;
    }
    memcpy(to,best,sizeof best);return true;
}

static void trek_rise_follow(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,double now,
                             const float native[3],float pos[3]){
    TrekRise old=trek_rise;
    trek_rise=(TrekRise){0};
    uint16_t act,serial,id;
    float actual[3],proposed[3],status[3];
    if(publisher || !epoch || !frame || !*frame || !p.serial || !(now>=p.time && now-p.time<=.09) ||
       !trek_xyz(native) || !trek_xyz(pos) || !trek_xyz(p.pos) ||
       !(pos[0]>=10542.f && pos[0]<=10885.f && pos[2]>=2790.f && pos[2]<=2935.f) ||
       !trek_actor(en,info) || !guest(en+0x73e0,&act,2) || act!=0x5b07 ||
       !guest(en+0x73e8,&serial,2) || !guest(info+0x1b6,&id,2) || p.id!=id ||
       p.health!=word(info+0x370) || !guest(en+0x40,actual,12) || memcmp(actual,native,12))return;
    memcpy(proposed,pos,12);
    if(old.actor==en && old.info==info && old.epoch==epoch && old.serial==serial &&
       old.id==id && old.hp==p.health && old.frame+1==*frame &&
       p.serial>old.tick && p.serial-old.tick<=3 &&
       guest(info+0x40,status,12) && trek_xyz(status) && trek_span(status,native)<=1.f &&
       trek_span(native,p.pos)>1850.f && trek_span(pos,p.pos)<trek_span(native,p.pos) &&
       trek_rise_step(native,old.pos,proposed) &&
       word(en+0x1428)==info && guest(en+0x73e0,&act,2) && act==0x5b07 &&
       guest(en+0x73e8,&serial,2) && serial==old.serial && word(info+0x370)==p.health){
        if(trace)host->log("[trek-rise] f %llu tick %u serial %u under %.3f native %.3f previous %.3f at %.2f %.2f %.2f\n",
            (unsigned long long)*frame,p.serial,(unsigned)serial,proposed[1]-pos[1],
            trek_span(native,proposed),trek_span(old.pos,proposed),proposed[0],proposed[1],proposed[2]);
        memcpy(pos,proposed,12);
    }
    trek_rise=(TrekRise){.actor=en,.info=info,.epoch=epoch,.serial=serial,.id=id,.hp=p.health,
                         .tick=p.serial,.frame=*frame};
    memcpy(trek_rise.pos,pos,12);
}

static void trek_combat_floor(uint32_t actors[10]){
    TrekBank prev=trek_bank;
    trek_bank=(TrekBank){0};
    if(!frame || !trek_enabled || !local_page || !actors)return;
    uint32_t en=0,info=0;
    for(int k=0;k<10;k++){
        uint32_t a=actors[k],b=a?word(a+0x1428):0;
        if(!b||(word(b+0x1b6)&65535)>=10000)continue;
        if(en)return;
        en=a;info=b;
    }
    if(!en)return;
    uint32_t act=word(en+0x73e0)&65535;
    if(act!=0x5b07 && act!=0x5607)return;
    float p[3],state[3],floor=0;
    if(!guest(en+0x40,p,sizeof p) || !(p[0]>=10250.f && p[0]<=10712.f &&
       p[2]>=3020.f && p[2]<=3102.f && p[1]>=32.f && p[1]<=84.f) ||
       !trek_actor(en,info) || !guest(info+0x40,state,sizeof state) ||
       !(trek_span(state,p)<1.f))return;
    uint32_t serial=word(en+0x73e8)&65535,id=word(info+0x1b6)&65535;
    trek_bank=(TrekBank){en,info,id,act,serial,*frame,{p[0],p[1],p[2]}};
    if(prev.actor!=en || prev.info!=info || prev.id!=id || prev.serial!=serial ||
       prev.action!=act || *frame<=prev.frame || *frame-prev.frame!=1)return;
    float dx=p[0]-prev.pos[0],dz=p[2]-prev.pos[2];
    if(dx<65.f || dx>145.f || dz<.08f*dx || dz>.235f*dx ||
       fabsf(p[1]-prev.pos[1])>24.f || !trek_bank_support(p[0],p[2],&floor))return;
    float under=floor-p[1];
    if(!(under>.25f && under<=28.f && floor>=prev.pos[1] &&
         floor-prev.pos[1]<=25.f) || word(en+0x1428)!=info ||
       (word(en+0x73e0)&65535)!=act || (word(en+0x73e8)&65535)!=serial)return;
    /* Only the two height fields. Never alter landing, launch velocity,
       horizontal coordinates, attack timing, damage or action selection. */
    memcpy((void*)(0x10000000000ull+info+0x44),&floor,sizeof floor);
    memcpy((void*)(0x10000000000ull+en+0x44),&floor,sizeof floor);
    trek_bank.pos[1]=floor;
    if(trace)host->log("[trek-bank] f %llu act %04x x %.2f z %.2f before %.3f ground %.3f\n",
        (unsigned long long)*frame,act,p[0],p[2],p[1],floor);
}
/* Delayed action replication can replay the old run origin after the
 * guest has advanced on two consecutive accepted positions. Re-evaluate
 * one ordinary follow step from the last committed position in that case.
 * Never commit the old position or copy the destination to the guest. */
static bool trek_lag_read(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,TrekHint h,double now){
    return !publisher && frame && *frame && epoch && trek_actor(en,info) &&
        p.serial && p.id==(word(info+0x1b6)&65535) && p.health==word(info+0x370) &&
        h.tick==p.serial && h.frames<=36 && h.remaining>2000.f && h.remaining<65000.f &&
        now>=p.time && now-p.time<=.09 && trek_xyz(p.pos) && trek_xyz(h.origin) &&
        trek_xyz(h.aim) && trek_dist(h.aim,p.pos)<=510.f;
}
static bool trek_lag_same(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,TrekHint h){
    const TrekStart *a=&trek_lag.last;
    return a->actor==en && a->info==info && a->epoch==epoch && a->owner==h.serial &&
        *frame>a->frame && *frame-a->frame==1 && h.frames>a->age && h.frames-a->age<=3 &&
        a->sample.id==p.id && a->sample.health==p.health &&
        p.serial>a->sample.serial && p.serial-a->sample.serial<=3 &&
        p.time>a->sample.time && p.time-a->sample.time<=.12 &&
        !memcmp(h.origin,a->origin,sizeof a->origin) && trek_span(a->sample.pos,p.pos)<=156.f;
}
static void trek_lag_note(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,TrekHint h,
                          double now,const float pos[3]){
    if(!trek_lag_read(en,info,epoch,p,h,now) || !trek_xyz(pos) || trek_span(pos,p.pos)>250.f)return;
    uint16_t act,serial;
    if(!guest(en+0x73e0,&act,sizeof act) || !guest(en+0x73e8,&serial,sizeof serial) ||
       (act!=0 && act!=0x1402 && act!=2))return;
    float actual[3],status[3];
    if(!guest(en+0x40,actual,12) || !guest(info+0x40,status,12) ||
       memcmp(actual,pos,12) || memcmp(status,pos,12))return;
    bool paired=trek_lag_same(en,info,epoch,p,h) && trek_lag.action==act &&
        trek_lag.serial==serial && trek_span(pos,trek_lag.last.pos)<=161.f &&
        trek_span(h.origin,pos)>trek_span(h.origin,trek_lag.last.pos) &&
        trek_span(trek_lag.last.sample.pos,trek_lag.last.pos)>=trek_span(p.pos,pos);
    if(trace && paired && !trek_lag.paired)
        host->log("[trek-lag-arm] f %llu tick %u owner %u act %04x local %u gap %.2f\n",
            (unsigned long long)*frame,p.serial,h.serial,(unsigned)act,(unsigned)serial,trek_span(pos,p.pos));
    trek_lag=(TrekLag){.action=act,.serial=serial,.paired=paired,
        .last={.actor=en,.info=info,.epoch=epoch,.owner=h.serial,.frame=*frame,.sample=p,.age=h.frames}};
    memcpy(trek_lag.last.pos,pos,12);memcpy(trek_lag.last.origin,h.origin,12);
}
static bool trek_lag_matches(uint32_t en,uint16_t serial){
    uint16_t current,act;
    return guest(en+0x73e0,&act,sizeof act) && act==2 &&
        guest(en+0x73e8,&current,sizeof current) && current==serial;
}
static bool trek_lag_begin(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,TrekHint h,
                           double now,const float native[3],float base[3],uint16_t *serial){
    if(!guest(en+0x73e8,serial,sizeof *serial) || !trek_lag_matches(en,*serial))return false;
    if(!trek_lag.paired || !trek_lag_read(en,info,epoch,p,h,now) ||
       !trek_lag_same(en,info,epoch,p,h) ||
       (trek_lag.action==2 && *serial==trek_lag.serial) ||
       !trek_xyz(native) || trek_span(native,h.origin)>4.f)return false;
    const float *a=trek_lag.last.pos;
    float moved=trek_span(a,native),length=trek_span(a,p.pos),check[3];
    if(moved<320.f || moved>1500.f || length>250.f || length<40.f ||
       trek_span(h.origin,p.pos)<trek_span(h.origin,trek_lag.last.sample.pos) ||
       !guest(en+0x40,check,12) || memcmp(check,native,12))return false;
    TrekRoute r={0},end={0};
    if(!trek_project(&r,a,true)||!trek_project(&end,p.pos,true)||
       r.station<850.f || end.station>=TRAVEL_4_S || end.station<=r.station ||
       fabsf(end.station-r.station-length)>8.f || end.offset>6.f)return false;
    for(int i=0;i<=24;i++){
        float t=i/24.f,walk[3],q[3];
        trek_sample(r.station+t*(end.station-r.station),q);
        for(int k=0;k<3;k++)walk[k]=a[k]+t*(p.pos[k]-a[k]);
        if(trek_dist(walk,q)>22.f || fabsf(walk[1]-q[1])>3.f)return false;
    }
    memcpy(base,a,12);return true;
}
static bool trek_lag_end(const float base[3],const float owner[3],float proposed[3]){
    if(!trek_xyz(base)||!trek_xyz(owner)||!trek_xyz(proposed))return false;
    float length=trek_span(base,proposed),total=trek_span(base,owner);
    if(!(length>0.f && total>0.f && length<=total))return false;
    float step=fminf(156.f,length),v[3];
    for(int k=0;k<3;k++){
        v[k]=base[k]+step/total*(owner[k]-base[k]);
        if(fabsf(base[k]+length/total*(owner[k]-base[k])-proposed[k])>.02f)return false;
    }
    if(trek_span(v,owner)>100.f)return false;
    memcpy(proposed,v,12);return true;
}
static bool trek_bound_step(const float last[3],const float native[3],float target[3]){
    if(!trek_xyz(last)||!trek_xyz(native)||!trek_xyz(target))return false;
    /* Leave a small margin under the 160 unit continuity check. When the
       game itself overshoots, allow corrections that bring it closer. */
    float cap=fmaxf(156.f,trek_span(last,native));
    if(trek_span(last,target)<=cap)return false;
    float low=0.f,high=1.f,q[3];
    for(int i=0;i<16;i++){
        float f=(low+high)*.5f;
        for(int k=0;k<3;k++)q[k]=native[k]+f*(target[k]-native[k]);
        if(trek_span(last,q)<=cap)low=f;
        else high=f;
    }
    for(int k=0;k<3;k++)target[k]=native[k]+low*(target[k]-native[k]);
    return true;
}
/* Native motion is integrated before ordinary replication. If a long
 * update has already covered more than a full stride, admit only the
 * supported prefix of that step. No position from the page is used as
 * a target, including when the draw repeats an earlier publication. */
static bool trek_prefix(const float a[3],const float b[3],const float aim[3],float out[3]){
    if(!trek_xyz(a)||!trek_xyz(b)||!trek_xyz(aim))return false;
    float length=trek_span(a,b),walk=trek_dist(a,b),bearing=trek_dist(a,aim);
    if(!(length>156.f && length<=210.f && walk>=145.f && bearing>=60.f) ||
       fabsf(a[1]-b[1])>45.f ||
       (b[0]-a[0])*(aim[0]-a[0])+(b[2]-a[2])*(aim[2]-a[2])<.96f*walk*bearing)return false;
    TrekRoute start={0},end;
    if(!trek_project(&start,a,true) || start.offset>9.f || fabsf(start.gap)>4.f)return false;
    end=start;
    if(!trek_project(&end,b,true) || end.offset>9.f || fabsf(end.gap)>4.f)return false;
    float delta=end.station-start.station;
    if(fabsf(fabsf(delta)-walk)>10.f)return false;
    for(int i=0;i<=16;i++){
        float t=i==16?156.f/length:i/15.f,q[3],foot[3];
        trek_sample(start.station+delta*t,q);
        for(int k=0;k<3;k++)foot[k]=a[k]+t*(b[k]-a[k]);
        if(trek_dist(foot,q)>9.f || fabsf(foot[1]-q[1])>4.f)return false;
        if(i==16)memcpy(out,foot,sizeof foot);
    }
    return true;
}

static void trek_guard_stride(void){
    const TrekPeer a=trek_anchor.match,b=trek_peer;
    if(publisher || !frame || !a.actor || !a.epoch || !trek_gate.armed ||
       b.frame!=*frame || b.frame<=a.frame || b.frame-a.frame!=1 ||
       b.actor!=a.actor || b.info!=a.info || b.id!=a.id || b.epoch!=a.epoch ||
       b.owner_serial!=a.owner_serial || b.local_serial!=a.local_serial ||
       b.tick<a.tick || b.tick-a.tick>6 || !(b.time>=a.time && b.time-a.time<=.25))return;
    trek_gate.armed=false;
    uint32_t en=b.actor,info=b.info;
    float native[3],state[3],prefix[3];
    if(!guest(en+0x40,native,sizeof native) || !(trek_span(trek_anchor.pos,native)>156.f) ||
       !trek_actor(en,info) || (word(en+0x73e0)&65535)!=2 ||
       (word(en+0x73e8)&65535)!=b.local_serial || word(info+0x208)!=info+0x1d0 ||
       (word(info+0x1b6)&65535)!=b.id || word(info+0x370)!=trek_gate.hp ||
       !guest(info+0x40,state,sizeof state) || !(trek_span(native,state)<1.f) ||
       !(trek_span(trek_gate.start,trek_anchor.pos)<2.f) ||
       !trek_prefix(trek_anchor.pos,native,trek_gate.aim,prefix))return;
    /* Recheck the current owner identity. The frame's steering decision
       has its own short lifetime. A new action, hit or pause invalidates it. */
    LONG v=local_page->version;
    if(!v || (v&1))return;
    MemoryBarrier();
    FieldSample p=local_page->sample;
    TrekHint h=local_page->trek;
    unsigned epoch=local_page->epoch,action=local_page->action;
    double now=seconds();
    if(epoch!=b.epoch || action!=2 || h.serial!=b.owner_serial ||
       p.serial!=h.tick || p.serial<b.tick || p.serial-b.tick>6 ||
       p.health!=trek_gate.hp || p.id!=b.id || !(h.remaining>500.f) ||
       !(p.time>=b.time && now>=p.time && now-p.time<=.15) ||
       !(now>=trek_gate.when && now-trek_gate.when<=.15))return;
    MemoryBarrier();
    if(local_page->version!=v || word(en+0x1428)!=info ||
       (word(en+0x73e8)&65535)!=b.local_serial || (word(en+0x73e0)&65535)!=2 ||
       word(info+0x370)!=p.health)return;
    memcpy((void*)(0x10000000000ull+info+0x40),prefix,sizeof prefix);
    memcpy((void*)(0x10000000000ull+en+0x40),prefix,sizeof prefix);
    if(trace)host->log("[trek-sweep] f %llu tick %u serial %u native %.3f prefix %.3f\n",
         (unsigned long long)*frame,b.tick,b.owner_serial,trek_span(trek_anchor.pos,native),
         trek_span(trek_anchor.pos,prefix));
}
static void trek_remember_guest(void){
    TrekPeer match=trek_peer;
    if(!frame || publisher || !match.actor || match.frame!=*frame ||
       !trek_actor(match.actor,match.info) || (word(match.actor+0x73e0)&65535)!=2 ||
       (word(match.actor+0x73e8)&65535)!=match.local_serial)return;
    float pos[3];
    if(!guest(match.actor+0x40,pos,sizeof pos) || !trek_xyz(pos))return;
    trek_anchor=(TrekAnchor){match,{pos[0],pos[1],pos[2]}};
}
/* The first accepted steering hint has no previous steering anchor.
 * Save the actual post-follow draw at the run origin for one frame.
 * Never use the owner position as the guest's previous position. */
static void trek_note_origin(uint32_t actors[10]){
    trek_seed=(TrekStart){0};
    if(publisher || !frame || !*frame || !local_page || !actors || !trek_enabled || !clock_rate)return;
    LONG version=local_page->version;
    if(!version || (version&1))return;
    MemoryBarrier();
    TrekHint h=local_page->trek;
    FieldSample p=local_page->sample;
    uint32_t epoch=local_page->epoch,action=local_page->action;
    MemoryBarrier();
    if(version!=local_page->version || !epoch || action!=2 || !p.serial || h.tick!=p.serial ||
       !h.serial || h.frames>18 || !(h.remaining>2000.f && h.remaining<65000.f) ||
       !trek_xyz(h.origin) || !trek_xyz(p.pos) || trek_span(h.origin,p.pos)>300.f)return;
    double age=seconds()-p.time;
    if(!(age>=0 && age<=.12))return;
    for(int k=0;k<10;k++){
        uint32_t en=actors[k],info=en?word(en+0x1428):0;
        uint16_t id,act;
        float pos[3],state[3];
        if(!info || !guest(info+0x1b6,&id,2) || id!=p.id || !trek_actor(en,info) ||
           !guest(en+0x73e0,&act,2) || (act!=2 && act!=0 && act!=0x1402) ||
           word(info+0x370)!=p.health || !guest(en+0x40,pos,12) || !trek_xyz(pos) ||
           trek_span(pos,h.origin)>1.f || !guest(info+0x40,state,12) ||
           !(trek_span(state,pos)<1.f) || version!=local_page->version)continue;
        trek_seed=(TrekStart){.actor=en,.info=info,.epoch=epoch,.owner=h.serial,
            .frame=*frame,.age=h.frames,.sample=p};
        memcpy(trek_seed.pos,pos,12);memcpy(trek_seed.origin,h.origin,12);
        return;
    }
}
static bool trek_first_step(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,TrekHint h,
                            double now,const float native[3],float pos[3]){
    const TrekStart *a=&trek_seed;
    const TrekPeer *b=&trek_peer;
    uint16_t serial,act,id;
    if(!frame || publisher || !trek_gate.armed || a->actor!=en || a->info!=info ||
       !epoch || a->epoch!=epoch || a->frame+1!=*frame || b->frame!=*frame ||
       b->actor!=en || b->info!=info || b->epoch!=epoch || b->id!=p.id ||
       b->owner_serial!=h.serial || h.serial!=a->owner || h.tick!=p.serial ||
       h.frames<a->age || h.frames>21 || h.frames-a->age>4 ||
       memcmp(h.origin,a->origin,12) || a->sample.id!=p.id ||
       !p.health || p.health!=a->sample.health || p.health!=trek_gate.hp ||
       b->tick<a->sample.serial || b->tick-a->sample.serial>3 ||
       p.serial<b->tick || p.serial-b->tick>3 || p.serial<=a->sample.serial ||
       !(p.time>=b->time && b->time>=a->sample.time && p.time-a->sample.time<=.15 &&
         now>=p.time && now-p.time<=.09 && now>=trek_gate.when && now-trek_gate.when<=.12) ||
       !trek_actor(en,info) || !guest(en+0x73e0,&act,2) || act!=2 ||
       !guest(en+0x73e8,&serial,2) || serial!=b->local_serial ||
       !guest(info+0x1b6,&id,2) || id!=p.id || p.health!=word(info+0x370) ||
       !trek_xyz(native) || !trek_xyz(pos) || !trek_xyz(p.pos) || !trek_xyz(trek_gate.aim) ||
       !(trek_span(trek_gate.start,a->pos)<2.f))return false;
    float game=trek_span(a->pos,native),step=trek_span(a->pos,pos),q[3],actual[3];
    if(!(game>1.f && game<156.f && step>156.f && step<=220.f) ||
       trek_span(p.pos,a->pos)>285.f || trek_span(pos,p.pos)>100.f ||
       trek_span(native,p.pos)>=trek_span(a->pos,p.pos) ||
       trek_span(native,trek_gate.aim)>=trek_span(a->pos,trek_gate.aim) ||
       !guest(en+0x40,actual,12) || memcmp(actual,native,12))return false;
    memcpy(q,pos,12);
    if(!trek_bound_step(a->pos,native,q) || trek_span(q,p.pos)>100.f ||
       trek_span(q,p.pos)>=trek_span(native,p.pos))return false;
    memcpy(pos,q,12);
    if(trace)host->log("[trek-first] f %llu tick %u serial %u game %.2f proposed %.2f committed %.2f\n",
        (unsigned long long)*frame,p.serial,h.serial,game,step,trek_span(a->pos,pos));
    return true;
}
static void trek_limit_guest(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,
                             unsigned action,TrekHint h,double now,const float native[3],float pos[3]){
    const TrekPeer a=trek_anchor.match;
    if(action==2 && (!a.actor || !frame || a.frame+1!=*frame || a.owner_serial!=h.serial ||
       a.epoch!=epoch || a.local_serial!=trek_peer.local_serial) &&
       trek_first_step(en,info,epoch,p,h,now,native,pos))return;
    if(publisher || !frame || !a.actor || !a.epoch || !epoch || epoch!=a.epoch ||
       en!=a.actor || info!=a.info || *frame<=a.frame || *frame-a.frame!=1 ||
       !trek_actor(en,info) || (word(en+0x73e0)&65535)!=2 || action!=2 ||
       (word(en+0x73e8)&65535)!=a.local_serial || h.serial!=a.owner_serial ||
       h.tick!=p.serial || p.serial<a.tick || p.serial-a.tick>6 ||
       p.id!=a.id || !p.health || p.health!=word(info+0x370) ||
       !(p.time>=a.time && p.time-a.time<=.25 && now>=p.time && now-p.time<=.15) ||
       !trek_xyz(p.pos)||!trek_xyz(h.aim))return;
    float proposed=trek_span(trek_anchor.pos,pos);
    if(trek_bound_step(trek_anchor.pos,native,pos) && trace)
        host->log("[trek-limit] f %llu tick %u serial %u game %.2f proposed %.2f committed %.2f\n",
            (unsigned long long)*frame,p.serial,h.serial,trek_span(trek_anchor.pos,native),
            proposed,trek_span(trek_anchor.pos,pos));
}
/* A real remote run starts and ends through GU's replication. A follower
 * cannot start, resurrect or prolong an interrupted action. Only lend a
 * direction and a short rolling stride allowance to a matching live run. */
static bool trek_follow(uint32_t en,uint32_t info,float aim[3],float *distance){
    trek_gate.armed=false;
    if(publisher || !clock_rate || !frame || !trek_actor(en,info) ||
       (word(en+0x73e0)&65535)!=2 || word(info+0x208)!=info+0x1d0)return false;
    /* A publisher can swap samples while the guest is steering. Re-read
       once on contention. Never combine an old hint and a new pose. */
    LONG v=0;uint32_t epoch=0,action=0;
    FieldSample p={0};TrekHint h={0};
    for(unsigned pass=0;pass<2;pass++){
        v=local_page->version;
        if(!v || (v&1))continue;
        MemoryBarrier();
        epoch=local_page->epoch;action=local_page->action;
        p=local_page->sample;h=local_page->trek;
        MemoryBarrier();
        if(v==local_page->version)break;
        v=0;
    }
    if(!v || (v&1))return false;
    float pos[3];double age=seconds()-p.time;
    uint32_t serial=word(en+0x73e8)&65535;
    if(v!=local_page->version || action!=2 || !epoch || !p.serial || h.tick!=p.serial ||
       p.id!=(word(info+0x1b6)&65535) || !p.health || p.health>99999 || !(age>=0. && age<=.15) ||
       !(h.remaining>=0 && h.remaining<65000) || !trek_xyz(h.aim) || !trek_xyz(p.pos) ||
       !guest(en+0x40,pos,sizeof pos) || !trek_xyz(pos) || fabsf(p.pos[1]-pos[1])>100 ||
       trek_dist(pos,p.pos)>280 || trek_dist(h.aim,p.pos)>510)return false;
    if(trek_peer.actor==en && trek_peer.info==info && trek_peer.epoch==epoch &&
       trek_peer.local_serial==serial &&
       (trek_peer.owner_serial!=h.serial || p.serial<trek_peer.tick || p.time<trek_peer.time))return false;
    if(v!=local_page->version || word(en+0x1428)!=info || (word(en+0x73e8)&65535)!=serial)return false;
    trek_peer=(TrekPeer){epoch,p.serial,en,info,h.serial,serial,p.id,p.time,*frame};
    trek_gate.hp=p.health;trek_gate.when=seconds();
    memcpy(trek_gate.start,pos,sizeof pos);
    memcpy(trek_gate.aim,h.aim,sizeof h.aim);
    memcpy(aim,h.aim,sizeof h.aim);
    /* If the source goes silent the guest must not run the whole map on
       a stale heading. Hand its native stop routine the last few strides. */
    *distance=fminf(620.f,h.remaining);
    if(trace && frame)host->log("[trek-peer] f %llu tick %u act %04x serial %u yaw %u owner %u left %.1f owner_serial %u epoch %u\n",
        (unsigned long long)*frame,p.serial,action,serial,word(info+0x54)&65535,h.yaw,h.remaining,h.serial,epoch);
    return true;
}
/* Borrow the target only during the native steering call. */
static void trek_steer(GuestCpu *cpu,uint32_t fn){
    uint32_t en=cpu->r[0],info=en?word(en+0x1428):0;
    float saved[3],current[3],aim[3],pos[3],remaining=0.f;
    if(!trek_enabled || cpu->r[1]!=0 ||
       (fn==TREK_RANGE && (cpu->r[14]!=0x1291cfc || cpu->r[2]!=0x80))){
        call_next(cpu,fn);return;
    }
    if(publisher){
        if(!trek_update(en,info)){call_next(cpu,fn);return;}
        if(fn==TREK_RANGE && word(info+0x208)!=info+0x1d0){
            trek_release("new-target");call_next(cpu,fn);return;
        }
        memcpy(aim,trek.path.aim,sizeof aim);remaining=trek.path.remaining;
    }else if(fn!=TREK_RANGE || !trek_follow(en,info,aim,&remaining)){
        call_next(cpu,fn);return;
    }
    if(!guest(info+0x1d0,saved,sizeof saved)||!trek_xyz(saved) ||
       !guest(en+0x40,pos,sizeof pos)||!trek_xyz(pos)){
        if(publisher)trek_release("invalid-target");
        call_next(cpu,fn);return;
    }
    /* The native run locks its heading if a nearby target slips behind.
       Keep the same bearing and a longer sight line until the final stop. */
    float d=trek_dist(aim,pos);
    if(remaining>320.f && d>.25f && d<320.f){
        for(unsigned k=0;k<3;k+=2)aim[k]=pos[k]+(aim[k]-pos[k])*(320.f/d);
    }
    uint32_t serial=word(en+0x73e8)&65535;
    if(fn==TREK_RANGE){trek_budget(info,remaining);cpu->r[2]=0x580;}
    memcpy((void*)(0x10000000000ull+info+0x1d0),aim,sizeof aim);
    call_next(cpu,fn);
    if(word(en+0x1428)==info && (word(en+0x73e8)&65535)==serial &&
       (word(en+0x73e0)&65535)==2 && word(info+0x208)==info+0x1d0 &&
       guest(info+0x1d0,current,sizeof current) && !memcmp(current,aim,sizeof aim)){
        memcpy((void*)(0x10000000000ull+info+0x1d0),saved,sizeof saved);
        if(!publisher && fn==TREK_RANGE && remaining>500.f)trek_gate.armed=true;
    }
    if(!publisher || !trek_same(en,info)||serial!=trek.serial)return;
    if(fn==TREK_STOP)trek_budget(info,trek.path.remaining);
    if(trace && (fn==TREK_STOP || cpu->r[0]))
        host->log("[trek] native f %llu fn %x result %x step %u slot %x\n",(unsigned long long)*frame,
             fn,cpu->r[0],word(info+0x1a1)&255,word(info+0x208)-info);
}
static void trek_stop(GuestCpu *cpu){trek_steer(cpu,TREK_STOP);}
static void trek_range(GuestCpu *cpu){trek_steer(cpu,TREK_RANGE);}
static void trek_init(void){
    if(!pair_mode||!local_page)return;
    if(!publisher){
        trek_enabled=install_outer(TREK_RANGE,register_callback("field:trek_guest",trek_range));
        if(!trek_enabled){host->log("[trek] guest steering unavailable\n");return;}
    }else{
        bool s=install_outer(TREK_SET,register_callback("field:trek_set",trek_set));
        bool d=install_outer(TREK_STOP,register_callback("field:trek_stop",trek_stop));
        bool r=install_outer(TREK_RANGE,register_callback("field:trek_range",trek_range));
        bool t=install_outer(TREK_TURN,register_callback("field:trek_turn",trek_turn));
        trek_enabled=s&&d&&r&&t;
        if(!trek_enabled){host->log("[trek] controller disabled, incomplete hooks\n");return;}
    }
    if(trace)host->log("[trek] route controller ready %s\n",publisher?"owner":"observer");
}
#endif
