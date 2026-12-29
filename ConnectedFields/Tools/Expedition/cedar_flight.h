/* Measured Great Maccao departures towards Area 1 (quest
   10106). A path test only admits samples. It never generates a pose.
   No process, rendering or game state dependencies in this policy. */
#ifndef LARCH_FLIGHT_H
#define LARCH_FLIGHT_H

typedef struct {
    uint32_t epoch,actor,info,owner,owner_info,marker;
    FieldSample old,gate,last;
    unsigned matches,high,landings;
    double first,confirmed,landed;
    bool restored,closed,interrupted;
    unsigned cedar;
} LarchFlight;

typedef struct {
    uint32_t epoch,actor,info;
    unsigned action;
    double now,marker_age,receipt_age;
    bool matched,status,seen;
    FieldTrack marker;
} LarchCheck;

enum { LARCH_IDLE, LARCH_HOLD, LARCH_AIR, LARCH_TOUCH, LARCH_EXIT };

static int larch_clear(LarchFlight *s){
    *s=(LarchFlight){0};
    return LARCH_IDLE;
}

/* The launch corridors are disjoint. Bind to a measured launch point,
   never pick the closest segment again while travelling. */
typedef struct {
    float x,y,z,end_x,end_y,end_z,curve,deck_x,deck_z;
} LarchRoute;
static const LarchRoute larch_from_four={
    28539.f,938.f,2221.f, -846.f,-328.f,2243.5f,38250.f, -850.f,2243.f
};
/* Second measured approach from Area 4. It shares the original
   landing deck but uses a separate launch and a different arc. */
static const LarchRoute hazel_four={
    28335.f,945.f,2407.36f, -694.f,-326.f,2237.58f,38250.f, -730.f,2238.f
};
static const LarchRoute larch_from_two={
    10570.f,443.f,-2074.f, 71.f,-277.f,2636.f,37400.f, 10.f,2665.f
};
static const LarchRoute *larch_source(const float v[3]){
    if(v[0]>28300.f && v[0]<28535.f && fabsf(v[1]-613.f)<20.f &&
       fabsf(v[2]-2407.36f-.00585f*(v[0]-28335.f))<16.f)return &hazel_four;
    if(fabsf(v[2]-2221.f)<55.f && fabsf(v[1]-613.f)<40.f &&
       v[0]>28400.f && v[0]<28780.f)return &larch_from_four;
    if(fabsf(v[2]+2074.f+.4487f*(v[0]-10570.f))<65.f &&
       fabsf(v[1]-125.f)<45.f && v[0]>10460.f && v[0]<10780.f)return &larch_from_two;
    return NULL;
}
/* Two observed takeoffs, both starting on the same deck. The gate
   alone never authorizes a move. No landing or HP exception here. */
static unsigned cedar_origin(const float v[3]){
    if(!(fabsf(v[1]-613.01f)<=3.f))return 0;
    if(v[2]>=-695.f && v[2]<=-618.f &&
       fabsf(v[0]-27223.69f+.07435f*(v[2]+625.87f))<=5.f)return 1;
    if(v[0]>=26955.f && v[0]<=27032.f &&
       fabsf(v[2]-374.17f+.06972f*(v[0]-26963.26f))<=5.f)return 2;
    return 0;
}
static bool larch_gate(const float v[3]){return larch_source(v)!=NULL || cedar_origin(v)!=0;}
static bool larch_end_on(const LarchRoute *r,const float v[3]){
    /* Strict subset of the original Area 4 arrival gate. */
    if(r==&hazel_four)return hypotf(v[0]-r->deck_x,v[2]-r->deck_z)<100.f &&
        fabsf(v[2]-r->deck_z)<25.f && fabsf(v[1]-r->end_y)<30.f;
    return hypotf(v[0]-r->deck_x,v[2]-r->deck_z)<240.f && fabsf(v[1]-r->end_y)<45.f;
}
static bool larch_end(const float v[3]){
    return larch_end_on(&larch_from_four,v) || larch_end_on(&larch_from_two,v);
}
static bool larch_arc(const LarchRoute *r,const float v[3]){
    /* The measured horizontal projection and the envelope around the
       arc are checks only. Never drive the guest from this curve. */
    float t=(r->x-v[0])/(r->x-r->end_x);
    if(r==&hazel_four &&
       !(fabsf(v[2]-(r->z+(r->end_z-r->z)*t))<16.f &&
         fabsf(v[1]-(r->y+(r->end_y-r->y)*t+r->curve*t*(1.f-t)))<180.f))return false;
    return t>=-.003f && t<=1.002f && fabsf(v[2]-(r->z+(r->end_z-r->z)*t))<60.f &&
           fabsf(v[1]-(r->y+(r->end_y-r->y)*t+r->curve*t*(1.f-t)))<250.f;
}
static bool larch_native(const LarchRoute *r,const float v[3]){
    /* During the second recorded takeoff the guest backed towards a
       ledge. This small ground patch cannot qualify an owner departure. */
    if(r==&larch_from_two && v[0]>10610.f && v[0]<10715.f &&
       v[1]>105.f && v[1]<130.f && v[2]>-2000.f && v[2]<-1900.f)return true;
    return larch_source(v)==r || larch_arc(r,v) || larch_end_on(r,v) ||
           (fabsf(v[0]-r->x)<110.f && fabsf(v[2]-r->z)<65.f &&
            v[1]>=r->y-345.f && v[1]<=r->y+65.f);
}
static bool larch_fresh(FieldSample a,FieldSample b){
    return a.serial && b.serial==a.serial+1u && a.id==b.id && a.health==b.health &&
           b.time>a.time && b.time-a.time<=.135;
}
static bool larch_equal(FieldSample a,FieldSample b){
    return a.serial==b.serial && a.id==b.id && a.health==b.health &&
           a.time==b.time && separation(a.pos,b.pos)<.01f;
}
static bool larch_forward(const LarchRoute *r,FieldSample a,FieldSample b){
    double dt=b.time-a.time;
    float dx=a.pos[0]-b.pos[0],dy=b.pos[1]-a.pos[1];
    if(r==&larch_from_two){
        bool fresh=larch_fresh(a,b);
        /* The recorded host stalled twice on the ascent. The exception
           requires a contiguous publication on the high, forward leg. */
        if(!fresh && a.serial && b.serial==a.serial+1u && a.id==b.id &&
           a.health==b.health && dt>.135 && dt<=.205 && a.pos[1]>5000.f &&
           dy>0.f && dx>=2400.f*dt && dx<=3900.f*dt)fresh=true;
        return fresh && larch_arc(r,b.pos) && dx>45.f &&
               dx<185.f+4800.f*dt && fabsf(dy)<375.f+13000.f*dt &&
               fabsf(b.pos[2]-a.pos[2]-dx*.4487f)<12.f;
    }
    if(r==&hazel_four &&
       !(fabsf(a.pos[2]-b.pos[2]-dx*.00585f)<2.f))return false;
    return larch_fresh(a,b) && larch_arc(r,b.pos) && dx>70.f &&
        dx<310.f+10000.f*dt && fabsf(dy)<340.f+13000.f*dt &&
        fabsf(a.pos[2]-b.pos[2])<12.f;
}
static bool larch_contact(LarchFlight *s,const LarchRoute *r,FieldSample a,FieldSample b){
    if(s->landings){
        if(!larch_fresh(a,b) || !larch_end_on(r,b.pos) || separation(a.pos,b.pos)>95.f)return false;
        ++s->landings;
    }else{
        if(!larch_forward(r,a,b))return false;
        if(b.pos[1]>7800.f)++s->high;
        if(larch_end_on(r,b.pos)){
            if(s->high<3 || a.pos[1]<=b.pos[1] || b.time-s->first<2.3)return false;
            s->landings=1;s->landed=b.time;
        }
    }
    return true;
}

/* Ground evidence survives only a brief pause in this particular gate.
   It cannot arm anything until the normal follower has matched again. */
static void larch_pause(LarchFlight *s,FieldSample p,double now,bool linked){
    if(s->cedar || !linked || s->last.serial || !s->gate.serial || !larch_gate(p.pos) ||
       p.id!=s->gate.id || !(now>=s->gate.time && now-s->gate.time<=.45)){
        larch_clear(s);return;
    }
    /* Old coordinates alone do not count as a fresh match. */
    s->interrupted=true;
}

/* Require the local observation to occupy one of the two most recent
   segments of the real flight, including the initial vertical launch.
   Re-check both endpoints against the coherent owner history. */
static bool cedar_segment(const float q[3],const float a[3],const float b[3]){
    float dot=0.f,norm=0.f,closest[3];
    for(unsigned j=0;j<3;j++){
        float d=b[j]-a[j];dot+=(q[j]-a[j])*d;norm+=d*d;
    }
    if(!(norm>0.f))return false;
    float t=fmaxf(0.f,fminf(1.f,dot/norm));
    for(unsigned j=0;j<3;j++)closest[j]=a[j]+(b[j]-a[j])*t;
    return separation(q,closest)<=44.f;
}
static bool cedar_edge(unsigned lane,FieldSample base,FieldSample p,unsigned index){
    if(p.health!=base.health || p.id!=base.id || p.serial!=base.serial+index+1u ||
       index>=10u || !(p.time>base.time && p.time-base.time<=.400))return false;
    /* Deliberately limited to the measured first ten ticks. These
       envelopes reject data. They are never committed as positions. */
    float dx=lane==1?-.66f:-268.085f,dz=lane==1?8.878f:18.690f;
    float dy=386.46f+index*(360.f-3.6f*index);
    return fabsf(p.pos[1]-base.pos[1]-dy)<8.f &&
        fabsf(p.pos[0]-base.pos[0]-dx*index)<(index?7.f:1.f) &&
        fabsf(p.pos[2]-base.pos[2]-dz*index)<(index?5.f:1.f);
}
static int cedar_step(LarchFlight *s,LarchCheck c,const FlightHistory *path,
                      FieldSample p,const float pos[3],uint32_t hp){
    if(!path || !c.epoch || !c.actor || !c.info || !p.serial || p.id>=10000 ||
       !hp || hp>99999 || p.health!=hp || c.action!=GU_TRAVEL || !c.status ||
       !c.matched || !c.seen || !c.marker.seq || c.marker.area!=1 ||
       c.marker.id!=p.id || c.marker.health!=hp ||
       !(p.time>0. && c.now>=p.time && c.now-p.time<=.060 &&
         c.receipt_age>=0. && c.receipt_age<.50 &&
         c.marker_age>=0. && c.marker_age<.165) ||
       path->epoch!=c.epoch || !path->actor || !path->info ||
       !larch_equal(path->path[p.serial%FLIGHT_SAMPLES],p) ||
       !flight_seen(path,c.epoch,p,c.now,c.now-c.marker_age,c.marker.pos))
        return larch_clear(s);
    unsigned lane=cedar_origin(p.pos);
    FieldSample a=s->last.serial?s->last:s->gate;
    if(s->cedar){
        if(s->epoch!=c.epoch || s->actor!=c.actor || s->info!=c.info ||
           s->owner!=path->actor || s->owner_info!=path->info ||
           c.marker.seq<s->marker || s->interrupted ||
           !larch_fresh(a,p) || p.time-a.time<.012 || p.time-a.time>.075 ||
           !(c.now>s->confirmed && c.now-s->confirmed<=.100) ||
           !larch_equal(a,path->path[a.serial%FLIGHT_SAMPLES]))return larch_clear(s);
    }
    if(lane){
        if(s->last.serial || (s->cedar && lane!=s->cedar) ||
           !(separation(pos,p.pos)<=48.f && separation(c.marker.pos,p.pos)<105.f))
            return larch_clear(s);
        if(s->cedar){
            float forward=lane==1?p.pos[2]-a.pos[2]:a.pos[0]-p.pos[0];
            if(!(forward>.3f && forward<27.f))return larch_clear(s);
        }else{
            *s=(LarchFlight){.cedar=lane,.epoch=c.epoch,.actor=c.actor,.info=c.info,
                             .owner=path->actor,.owner_info=path->info,.first=p.time};
        }
        s->gate=p;s->confirmed=c.now;s->marker=c.marker.seq;++s->matches;
        return LARCH_IDLE;
    }
    if(!s->cedar || s->matches<4 || s->gate.time-s->first<.072 ||
       !(fabsf(s->gate.pos[s->cedar==1?2:0]-(s->cedar==1?-625.87f:26963.26f))<9.f))
        return larch_clear(s);
    unsigned index=p.serial-s->gate.serial-1u;
    if(!cedar_edge(s->cedar,s->gate,p,index) ||
       !(p.pos[1]>a.pos[1] && separation(pos,p.pos)<=900.f))return larch_clear(s);
    bool close=cedar_segment(pos,a.pos,p.pos);
    if(!close && index){
        FieldSample prior=path->path[(a.serial-1u)%FLIGHT_SAMPLES];
        bool valid=index==1?larch_equal(prior,s->gate):
             cedar_edge(s->cedar,s->gate,prior,index-2u);
        close=valid && larch_fresh(prior,a) && cedar_segment(pos,prior.pos,a.pos);
    }
    if(!close || separation(pos,p.pos)<=20.f)return larch_clear(s);
    s->last=p;s->confirmed=c.now;s->marker=c.marker.seq;
    return LARCH_AIR;
}

static int larch_step(LarchFlight *s, LarchCheck c, const FlightHistory *path,
                      FieldSample p,const float pos[3],uint32_t hp,uint32_t *ceiling){
    *ceiling=hp;
    if(s->cedar || (!s->epoch && cedar_origin(p.pos)))
        return cedar_step(s,c,path,p,pos,hp);
    double age=c.now-p.time;
    if(!c.epoch || !c.actor || !c.info || !hp || hp>99999 || !p.health ||
       p.health>99999 || p.id>=10000 || !p.serial || !(p.time>0.) ||
       !(age>=0. && age<=.18 && c.marker_age>=0. && c.marker_age<.45 &&
         c.receipt_age>=0. && c.receipt_age<=.9) || c.marker.id!=p.id ||
       !c.marker.seq || c.marker.area!=1 || !c.marker.health ||
       (s->epoch && (s->epoch!=c.epoch || s->actor!=c.actor || s->info!=c.info ||
                     s->gate.id!=p.id || (int32_t)(c.marker.seq-s->marker)<0)))
        return larch_clear(s);
    bool direct=c.marker_age<.165 && c.marker.health==p.health &&
                separation(c.marker.pos,p.pos)<320.f;
    bool trusted=c.status && age<=.090 && c.receipt_age<.65;
    if(!s->last.serial && larch_gate(p.pos)){
        if(s->gate.serial && larch_source(p.pos)!=larch_source(s->gate.pos))larch_clear(s);
        if(!trusted || !direct || !c.matched || hp!=p.health ||
           !(separation(pos,p.pos)<95.f))return LARCH_IDLE;
        if(s->gate.serial){
            if(p.serial==s->gate.serial)return LARCH_IDLE;
            /* A small loss during an interrupted approach may be
               independently re-confirmed after the normal match resets.
               Keep only the old tuple. Matches restart at one. */
            bool prior=p.health+1u==s->gate.health && s->matches>=3 &&
                p.serial>s->gate.serial && p.serial-s->gate.serial<=16 &&
                separation(p.pos,s->gate.pos)<105.f && p.time>s->gate.time &&
                p.time-s->gate.time<=.75;
            if(p.serial<s->gate.serial || (!prior &&
               !(p.time>s->gate.time && p.time-s->gate.time<.55)))
                larch_clear(s);
            else if(p.health!=s->gate.health){
                if(s->gate.health>p.health && s->gate.health-p.health<=240)s->old=s->gate;
                else s->old=(FieldSample){0};
                s->matches=0;
            }else if(p.time-s->gate.time>.195)s->matches=0;
        }
        s->epoch=c.epoch;s->actor=c.actor;s->info=c.info;
        if(s->interrupted)s->matches=0;
        s->interrupted=false;
        s->gate=p;s->marker=c.marker.seq;++s->matches;
        return LARCH_IDLE;
    }
    const LarchRoute *r=larch_source(s->gate.pos);
    if(!s->gate.serial || !r || (!larch_native(r,pos) &&
       !(s->last.serial && separation(pos,s->last.pos)<1100.f)) || !(p.time>=s->gate.time &&
       p.time-s->gate.time<8.) || p.health!=s->gate.health || hp<p.health)
        return larch_clear(s);

    /* No stale-HP recovery on this lane. Its measured flight had
       constant health and proves position only. */
    if(r==&hazel_four && hp!=p.health)return larch_clear(s);

    /* A changed action can only end an already confirmed landing. The
       delayed guest must still be on this recorded route or at its end. */
    bool exit=s->landings>=3 && c.action==0x1402;
    if(exit || s->closed){
        if(!exit || !larch_end_on(r,p.pos) || !(c.now-s->landed<2.75) ||
           !(p.time>=s->last.time && p.time-s->last.time<.23) ||
           p.serial<s->last.serial || p.serial-s->last.serial>6 ||
           separation(s->last.pos,p.pos)>300.f)return larch_clear(s);
        if(!trusted || !direct)return LARCH_HOLD;
        s->closed=true;
    }else{
        if(c.action!=GU_TRAVEL || !path || path->epoch!=c.epoch || !path->actor ||
           !path->info || (s->owner && (path->actor!=s->owner || path->info!=s->owner_info)) ||
           !larch_equal(path->path[p.serial%FLIGHT_SAMPLES],p))return larch_clear(s);
        if(!s->last.serial){
            if(s->interrupted || s->matches<3 || !c.matched || hp!=p.health ||
               !(c.now-s->gate.time<=.21 && separation(pos,s->gate.pos)<240.f) ||
               p.serial<=s->gate.serial || p.serial-s->gate.serial>=FLIGHT_SAMPLES)
                return larch_clear(s);
            if(!trusted || !c.seen || c.marker_age>.165 || c.marker.health!=p.health)return LARCH_IDLE;
            /* Reconstruct a missed first rise from consecutive publications.
               Older points can prove a route but never become a commit. */
            FieldSample a=s->gate;
            if(!larch_equal(path->path[a.serial%FLIGHT_SAMPLES],a))return larch_clear(s);
            for(uint32_t i=1;i<=p.serial-s->gate.serial;i++){
                uint32_t n=s->gate.serial+i;
                FieldSample b=path->path[n%FLIGHT_SAMPLES];
                if(!larch_fresh(a,b) || b.serial!=n)return larch_clear(s);
                if(larch_source(b.pos)==r){a=b;continue;}
                if(!(b.pos[1]-a.pos[1]>290.f && b.pos[1]-a.pos[1]<365.f &&
                     hypotf(b.pos[0]-a.pos[0],b.pos[2]-a.pos[2])<10.f &&
                     larch_arc(r,b.pos)))return larch_clear(s);
                if(n==p.serial)return LARCH_IDLE;
                s->last=b;s->first=b.time;s->owner=path->actor;s->owner_info=path->info;
                break;
            }
            if(!s->last.serial)return larch_clear(s);
        }
        /* Two consecutive, slow publications on the measured upper
           ascent. A fresh direct marker must support the final one.
           Never use the held middle packet for a pose or HP update. */
        bool slow=r==&larch_from_two && p.serial-s->last.serial==2u &&
            direct && trusted && c.seen && hp==p.health &&
            s->last.pos[1]>5000.f && p.pos[1]>s->last.pos[1] &&
            c.now>=s->confirmed && c.now-s->confirmed<=.380 &&
            p.time-s->last.time<=.360;
        if(p.serial<s->last.serial || p.serial-s->last.serial>=FLIGHT_SAMPLES ||
           !(p.time>=s->last.time && (p.time-s->last.time<.255 || slow)) ||
           !larch_equal(path->path[s->last.serial%FLIGHT_SAMPLES],s->last))
            return larch_clear(s);
        if(!trusted || !c.seen || c.marker.health!=p.health ||
           !(c.marker_age<=.165)){
            if(!s->confirmed || (c.now-s->confirmed>.255 &&
               !(r==&larch_from_two && p.serial==s->last.serial+1u &&
                 s->last.pos[1]>5000.f && p.pos[1]>s->last.pos[1] &&
                 c.now-s->confirmed<=.360 && c.marker.health==p.health &&
                 separation(c.marker.pos,p.pos)<1.f)))return larch_clear(s);
            return LARCH_HOLD;
        }
        FieldSample a=s->last;
        for(uint32_t n=1;n<=p.serial-s->last.serial;n++){
            FieldSample b=path->path[(s->last.serial+n)%FLIGHT_SAMPLES];
            if(!larch_contact(s,r,a,b))return larch_clear(s);
            a=b;
        }
        if(!larch_equal(a,p) || (s->landed && c.now-s->landed>2.75) ||
           (!s->landed && p.time-s->first>5.25))return larch_clear(s);
    }
    if(hp!=p.health){
        /* A higher native reading can only be retired after a proven
           replay of this same hunter session's old position AND old HP.
           Never synthesize damage or kill, heal, or change an action. */
        if(!s->old.serial || hp!=s->old.health || s->old.id!=p.id ||
           !(s->gate.time>s->old.time && s->gate.time-s->old.time<=2.0) ||
           (!s->restored && !(separation(pos,s->old.pos)<40.f)) ||
           c.marker.health!=p.health || !s->confirmed ||
           !(c.now>=s->confirmed && c.now-s->confirmed<=.25))return larch_clear(s);
        s->restored=true;
        *ceiling=p.health;
    }
    s->last=p;s->confirmed=c.now;s->marker=c.marker.seq;
    return s->closed?LARCH_EXIT:s->landings?LARCH_TOUCH:LARCH_AIR;
}
#endif
