/* The only output is the existing local chart position for a single draw.
   The gameplay actor, HP, receipts and displayed numbers are read-only. */
#ifndef BIRCH_CHART_H
#define BIRCH_CHART_H
typedef struct {
    uint32_t en,info,id,epoch,hp,seq,total,serial,marker;
    double now;
} BirchPoint;
typedef struct {
    BirchPoint history[4],last;
    unsigned cursor;
    uint32_t used;
    uint64_t shown;
} BirchChart;
static SRWLOCK birch_chart_lock=SRWLOCK_INIT;
static BirchChart birch_chart;

static bool birch_same(BirchPoint a,BirchPoint b){
    return a.en==b.en && a.info==b.info && a.id==b.id && a.epoch==b.epoch;
}
static bool birch_floor(const float *v){
    return v[0]>=30000.f && v[0]<=36000.f && v[1]>=590.f && v[1]<=875.f &&
           v[2]>=-18800.f && v[2]<=-11500.f;
}
static bool birch_gain(const float *native,const float *local,const float *packet){
    float a=separation(native,local),b=separation(native,packet);
    return a<=12.f && b>=a+8.f;
}
/* A direct match establishes a recent upper observation, not inferred damage.
   Record distinct receipt checkpoints, including if a receipt leads its pose. */
static bool birch_consume(BirchChart *s,BirchPoint p,uint32_t goal,uint32_t amount,
                          uint64_t draw,bool regular){
    if(s->last.epoch && (!birch_same(s->last,p) || p.now<s->last.now ||
       p.now-s->last.now>.35 || p.serial<s->last.serial || p.seq<s->last.seq ||
       p.total<s->last.total || p.marker<s->last.marker)){
        *s=(BirchChart){0};
        if(!regular)return false;
    }
    s->last=p;
    if(regular){
        BirchPoint *q=&s->history[(s->cursor+3u)%4u];
        if(q->epoch && q->hp==p.hp && q->seq==p.seq && q->total==p.total)*q=p;
        else s->history[s->cursor++%4u]=p;
        return false;
    }
    if(!goal || p.hp<=goal || p.hp-goal>32u || amount!=p.hp-goal ||
       p.seq==s->used || !draw || draw==s->shown)return false;
    for(unsigned i=0;i<4;i++){
        BirchPoint a=s->history[i];
        if(a.epoch && birch_same(a,p) && a.hp==p.hp && a.seq+1u==p.seq &&
           p.total>a.total && p.total-a.total==amount && a.marker<p.marker &&
           a.serial<p.serial && p.serial-a.serial<=9 &&
           p.now>a.now && p.now-a.now<=.30){
            s->used=p.seq;s->shown=draw;
            return true;
        }
    }
    return false;
}
static bool birch_display(ChartPose c,FieldTrack packet,uint32_t en,uint32_t info,
                          uint32_t raw,double now,const float *native,bool regular){
    if(!pair_mode || !local_page || publisher || !clock_rate ||
       !raw || raw>99999 || !valid_track(&packet) || !packet.health ||
       (!regular && (raw<=packet.health || raw-packet.health>32u)) ||
       c.action==GU_TRAVEL || !birch_floor(native) || !birch_floor(c.sample.pos) ||
       !pose_current(c,en,info,c.epoch,packet.id,packet.health,now,native) ||
       (word(en+0x7420)&255) || (word(en+0x1054)&255)!=1 ||
       word(en+0x1428)!=info || (word(info+0x1b6)&65535u)!=packet.id ||
       (word(en+0x73e0)&65535u)==GU_TRAVEL)return false;
    LONG v=local_page->version;
    if(!v || (v&1))return false;
    MemoryBarrier();
    FieldSample p=local_page->sample,m=local_page->previous;
    uint32_t flags=local_page->owner_agrees,epoch=local_page->epoch,action=local_page->action;
    MemoryBarrier();
    if(v!=local_page->version || epoch!=c.epoch || !epoch || !(flags&2u) ||
       action!=c.action || action==GU_TRAVEL || p.serial!=c.sample.serial ||
       p.id!=packet.id || p.health!=packet.health || p.time!=c.sample.time ||
       !(now>=p.time && now-p.time<=.060 && separation(c.sample.pos,p.pos)<.01f))return false;
    float status[3];
    if(!guest(info+0x40,status,sizeof status) || !birch_floor(status) ||
       !(separation(native,status)<12.f && separation(status,p.pos)<=12.f &&
         separation(native,p.pos)<=12.f))return false;
    if(!regular && (!m.serial || m.serial+1u!=p.serial || m.id!=p.id || m.health!=p.health ||
       !birch_floor(m.pos) || !(p.time>m.time && p.time-m.time<=.080 &&
       separation(packet.pos,m.pos)<=1.f && separation(p.pos,m.pos)<=80.f) ||
       !birch_gain(native,p.pos,packet.pos) || !birch_gain(status,p.pos,packet.pos)))return false;
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double received=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack t=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    if(!receipt_valid(&r) || r.id!=p.id || r.epoch!=epoch ||
       !valid_track(&t) || t.id!=p.id || t.health!=p.health || t.seq!=packet.seq ||
       !(now>=received && now-received<=.30 && now>=at && now-at<=.165 &&
         separation(packet.pos,t.pos)<.01f))return false;
    BirchPoint point={en,info,p.id,epoch,raw,r.seq,r.total,p.serial,packet.seq,now};
    AcquireSRWLockExclusive(&birch_chart_lock);
    bool grant=birch_consume(&birch_chart,point,p.health,r.amount[0],*frame,regular);
    ReleaseSRWLockExclusive(&birch_chart_lock);
    if(!grant || word(info+0x370)!=raw || word(en+0x1428)!=info ||
       (word(en+0x7420)&255) || (word(en+0x1054)&255)!=1 ||
       (word(info+0x1b6)&65535u)!=p.id || seconds()-p.time>.060 ||
       !field_link() || !local_quest())return false;
    MemoryBarrier();
    if(v!=local_page->version)return false;
    if(trace)host->log("[birch-chart] frame %llu sample %u packet %u receipt %u native_hp %u owner_hp %u old_gap %.2f new_gap %.2f\n",
        (unsigned long long)*frame,p.serial,t.seq,r.seq,raw,p.health,
        separation(native,packet.pos),separation(native,p.pos));
    return true;
}

/* Sample existing, ordered callback boundaries only. A rise first observed
   between two callbacks cannot prove which native operation caused it. */
typedef struct {
    uint32_t en,info,id,epoch,hp,serial,thread;
    const char *stage;
    double at;
    unsigned observations,rises;
} BirchWatch;
static SRWLOCK birch_probe_lock=SRWLOCK_INIT;
static BirchWatch birch_previous;
static void birch_watch(const char *stage,uint32_t en,uint32_t info,uint32_t observed){
    if(!trace || publisher || !pair_mode || !local_page || !clock_rate ||
       !field_link() || !local_quest())return;
    AcquireSRWLockShared(&pose_lock);
    ChartPose pose=chart_pose;
    ReleaseSRWLockShared(&pose_lock);
    if(!en && !info){en=pose.en;info=pose.info;}
    if(!en || !info || !pose.epoch || en!=pose.en || info!=pose.info ||
       word(en+0x1428)!=info || (word(en+0x1054)&255)!=1 || (word(en+0x7420)&255) ||
       (word(info+0x1b6)&65535u)!=pose.sample.id)return;
    uint32_t value=observed?observed:word(info+0x370);
    if(!value || value>99999)return;
    BirchWatch b={en,info,pose.sample.id,pose.epoch,value,pose.sample.serial,
        (uint32_t)GetCurrentThreadId(),stage,seconds(),1,0};
    AcquireSRWLockExclusive(&birch_probe_lock);
    BirchWatch a=birch_previous;
    bool same=a.epoch==b.epoch && a.en==b.en && a.info==b.info && a.id==b.id &&
              b.at>=a.at && b.at-a.at<=.5;
    if(same){b.observations+=a.observations;b.rises=a.rises+(b.hp>a.hp);}
    birch_previous=b;
    ReleaseSRWLockExclusive(&birch_probe_lock);
    if(same && b.hp>a.hp)
        host->log("[birch-hp] rise %u from %s to %s raw %u %u serial %u %u time %.6f %.6f same_thread %d\n",
            b.rises,a.stage,stage,a.hp,b.hp,a.serial,b.serial,a.at,b.at,a.thread==b.thread);
    if(b.observations==1 || !(b.observations%3000))
        host->log("[birch-hp] samples %u rises %u stage %s serial %u\n",b.observations,b.rises,stage,b.serial);
}
#endif
