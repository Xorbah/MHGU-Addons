/* Render-only observation. Never changes an actor, a hit, a quest, the
   chart or meter history. Only suppress a stale remote gauge on a frame
   for which the chart has already independently removed this target. */
#ifndef MHGU_BIRCH_END_H
#define MHGU_BIRCH_END_H

typedef struct {
    uint32_t actor,info,id,epoch,seq,amount,tone;
    double at;
} BirchDelivered;
typedef struct {
    uint32_t actor,info,id,epoch,serial,marker,receipt;
    uint32_t local_hp,owner_hp,marker_hp,newest;
    double now,published,marked,received;
    uint64_t frame;
    bool chart,hidden,unique,matched,explicit_zero;
    BirchDelivered hit;
} BirchReading;
typedef struct {
    BirchReading prior;
    double first_zero;
    uint64_t last_frame;
} BirchEnd;
enum { BIRCH_WAIT=1, BIRCH_NATIVE=2, BIRCH_GAUGE=4, BIRCH_LOST=8, BIRCH_WATCH_HP=24 };

static bool birch_identity(BirchReading a,BirchReading b){
    return a.actor && a.info && a.epoch && a.id<10000 &&
           a.actor==b.actor && a.info==b.info && a.epoch==b.epoch && a.id==b.id;
}
static bool birch_ordered(uint32_t newer,uint32_t older){
    return newer && older && (int32_t)(newer-older)>0;
}
static bool birch_recent(BirchReading a){
    return a.unique && a.matched && a.serial && a.marker && a.frame &&
           a.published>0. && a.received>0. && a.marked>0. &&
           a.now>=a.published && a.now-a.published<=.100 &&
           a.now>=a.marked && a.now-a.marked<=.160 &&
           a.now>=a.received && a.now-a.received<=.350;
}
static bool birch_delivery(BirchReading v,BirchReading prior){
    BirchDelivered h=v.hit;
    return h.actor==v.actor && h.info==v.info && h.epoch==v.epoch &&
           h.id==v.id && h.seq && h.amount==1 && h.tone<3 &&
           h.at>=prior.now-.080 && h.at<=v.now && v.now-h.at<=.180 &&
           h.at<=v.marked && v.marked-h.at<=.150 &&
           ((prior.receipt==h.seq && prior.newest==1) || prior.receipt+1u==h.seq) &&
           ((v.receipt==h.seq && v.newest==1) ||
            (v.receipt+1u==h.seq && v.received<=h.at));
}
static unsigned birch_end_step(BirchEnd *s,BirchReading v){
    BirchReading a=s->prior;
    bool same=birch_identity(a,v);
    if(a.actor && (!same || !v.unique || v.frame<s->last_frame ||
        !(v.now>=a.now && v.now-a.now<=.350))){
        *s=(BirchEnd){0};return BIRCH_LOST;
    }
    if(a.actor && v.frame==s->last_frame)return 0;
    if(birch_identity(v,v) && birch_recent(v) && v.chart && !v.hidden &&
       v.local_hp && v.local_hp<=BIRCH_WATCH_HP && v.owner_hp==v.local_hp &&
       v.marker_hp==v.local_hp){
        unsigned event=s->first_zero?BIRCH_LOST:0;
        *s=(BirchEnd){.prior=v,.last_frame=v.frame};return event;
    }
    if(!a.actor)return 0;
    s->last_frame=v.frame;
    if(!v.local_hp){
        *s=(BirchEnd){0};return BIRCH_NATIVE;
    }
    if(v.local_hp>BIRCH_WATCH_HP || v.marker_hp || v.owner_hp){
        if(v.local_hp>BIRCH_WATCH_HP || s->first_zero){*s=(BirchEnd){0};return BIRCH_LOST;}
        return 0;
    }
    if(!s->first_zero)s->first_zero=v.now;
    /* A repeated zero cannot extend the death window. A pre-existing
       overdue packet or a final number by itself never hides a gauge. */
    if(a.local_hp!=1 || v.local_hp!=1 || !birch_recent(v) ||
       !v.chart || !v.hidden || !v.explicit_zero ||
       !birch_ordered(v.serial,a.serial) || !birch_ordered(v.marker,a.marker) ||
       !(v.published>a.published && v.marked>a.marked && v.now-a.now<=.200 &&
         v.now-s->first_zero<=.120 && v.receipt>=a.receipt) ||
       !birch_delivery(v,a))return BIRCH_WAIT;
    return BIRCH_WAIT|BIRCH_GAUGE;
}
#endif
