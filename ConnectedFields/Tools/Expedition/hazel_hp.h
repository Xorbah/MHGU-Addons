/* Positive-HP replay on the follower. The only write is a compare/exchange at
   the next game-thread monster update, never a render or network callback. */
#ifndef MHGU_HAZEL_HP_H
#define MHGU_HAZEL_HP_H

typedef struct {
    uint32_t en,info,quest,epoch,id,action,local_action,hp,serial,marker,seq,total;
    double at,published;
    float pos[3];
} HazelMark;

typedef struct {
    uint32_t en,info,quest,epoch,id,initial;
    HazelMark ready;
} HazelState;

static __thread HazelState hazel;
static __thread unsigned hazel_armed,hazel_checks,hazel_corrected;

static bool hazel_tail(const Receipt *r,uint32_t increase){
    if(!increase || increase>32)return false;
    unsigned total=0;
    for(unsigned i=0;i<TAIL && i<r->seq;i++){
        if(!r->amount[i])return false;
        total+=r->amount[i];
        if(total>=increase)return total==increase;
    }
    return false;
}

static bool hazel_same(const HazelState *s,HazelMark a){
    return a.en && a.info && a.quest && a.epoch && a.id<10000 &&
           a.en==s->en && a.info==s->info && a.quest==s->quest &&
           a.epoch==s->epoch && a.id==s->id;
}
static bool hazel_confirm(HazelMark a,HazelMark b,uint32_t initial,
                          const Receipt *r,uint32_t high){
    return a.serial && b.serial>=a.serial && b.serial-a.serial<=2 &&
           (a.serial==b.serial ? b.published==a.published : b.published>a.published) &&
           b.at>=a.at && b.at-a.at<=.090 && b.at-a.published<=.130 &&
           a.hp>1 && b.hp==a.hp && high>a.hp && high<=initial &&
           a.en==b.en && a.info==b.info && a.id==b.id && a.epoch==b.epoch &&
           a.quest==b.quest && a.action==b.action && a.local_action==b.local_action &&
           a.marker && b.marker>=a.marker && b.seq==a.seq && b.total==a.total &&
           a.seq && a.total==initial-a.hp && r->seq==b.seq && r->total==b.total &&
           r->id==a.id && r->epoch==a.epoch && separation(a.pos,b.pos)<=.05f &&
           hazel_tail(r,high-b.hp);
}

/* Snapshot only the current connected Area 5 guest. The caller supplies the
   native reading separately so that a higher value cannot seed the baseline. */
static bool hazel_read(uint32_t en,uint32_t info,HazelMark *out,Receipt *receipt,
                       uint32_t *native,LONG *locked){
    if(publisher || !pair_mode || !local_page || !clock_rate ||
       !local_quest() || !field_link() || !en || !info || (info&3u))return false;
    uint32_t ctx=word(0x1a8ca48),quest=word(0x1a8ad90);
    if(!ctx || word(ctx+0x30)!=1 || !quest)return false;
    LONG version=local_page->version;
    if(!version || (version&1))return false;
    MemoryBarrier();
    FieldSample p=local_page->sample,m=local_page->previous;
    uint32_t epoch=local_page->epoch,action=local_page->action,flags=local_page->owner_agrees;
    MemoryBarrier();
    if(version!=local_page->version || !epoch || !(flags&2u) || action==GU_TRAVEL ||
       p.health<=1 || p.health>99999 || !m.serial || p.serial!=m.serial+1u ||
       p.id>=10000 || p.id!=m.id || m.health!=p.health ||
       !(p.time>m.time && p.time-m.time<=.09 && separation(m.pos,p.pos)<=.05f) ||
       !birch_floor(p.pos) || !birch_floor(m.pos))return false;
    uint32_t local_action=word(en+0x73e0)&65535u;
    float root[3],status[3];
    if(local_action==GU_TRAVEL || !birch_native(en,info,p.id,native) ||
       !*native || !guest(en+0x40,root,sizeof root) ||
       !guest(info+0x40,status,sizeof status) || !birch_floor(root) ||
       !birch_floor(status) || !(separation(root,status)<=16.f &&
       separation(root,p.pos)<=16.f && separation(status,p.pos)<=16.f))return false;
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double received=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack t=latest_track;
    double marked=latest_at;
    ReleaseSRWLockShared(&track_lock);
    double now=seconds();
    if(!receipt_valid(&r) || r.id!=p.id || r.epoch!=epoch || !valid_track(&t) ||
       t.id!=p.id || t.health!=p.health || !(separation(t.pos,p.pos)<=32.f &&
       now>=received && now-received<=.35 && now>=marked && now-marked<=.165 &&
       now>=p.time && now-p.time<=.09) || version!=local_page->version)return false;
    *out=(HazelMark){en,info,quest,epoch,p.id,action,local_action,p.health,
        p.serial,t.seq,r.seq,r.total,now,p.time,{p.pos[0],p.pos[1],p.pos[2]}};
    *receipt=r;*locked=version;
    return true;
}
static void hazel_note(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,LONG version){
    HazelMark a;
    uint32_t hp;
    LONG v;
    Receipt r;
    if(!hazel_read(en,info,&a,&r,&hp,&v) || v!=version || a.epoch!=epoch ||
       a.serial!=p.serial || hp!=a.hp || hp!=p.health)return;
    if(!hazel_same(&hazel,a))hazel=(HazelState){en,info,a.quest,epoch,a.id,0,{0}};
    if(!r.seq && !r.total){
        hazel.initial=hp;
        return;
    }
    if(!hazel.initial || hp>=hazel.initial || hazel.initial-hp!=r.total)return;
    hazel.ready=a;
    ++hazel_armed;
}
/* An old HP paired with distant ground is evidence for thicket_replay.
   Preserve it even when the guest position has not yet snapped back. */
static bool hazel_stationary(const ThicketHistory *history,HazelMark a,uint32_t high){
    if(a.epoch!=history->epoch || !history->count || history->count>THICKET_COUNT)return false;
    bool found=false;
    for(unsigned i=0;i<history->count;i++){
        FieldSample h=history->trail[(history->cursor+THICKET_COUNT-1-i)%THICKET_COUNT];
        if(a.published-h.time>90.)break;
        if(h.id!=a.id || h.health!=high)continue;
        float d=separation(h.pos,a.pos);
        if(!(d<=200.f))return false;
        if(h.time<a.published && a.published-h.time<=4. && d<=64.f)found=true;
    }
    return found;
}
static void hazel_update(uint32_t en,uint32_t info){
    HazelMark a=hazel.ready;
    if(!a.serial || en!=a.en)return;
    hazel.ready=(HazelMark){0}; /* consume even if any later check fails */
    if(info!=a.info || !hazel_same(&hazel,a) || publisher || !local_page)return;
    ++hazel_checks;
    uint32_t high=word(info+0x370);
    if(trace && (hazel_checks==1 || !(hazel_checks%1500)))
        host->log("[hazel] checks %u armed %u restored %u\n",hazel_checks,hazel_armed,hazel_corrected);
    if(high<=a.hp || high>hazel.initial || high-a.hp>32)return;
    HazelMark b;
    Receipt r;
    LONG v;
    uint32_t read;
    if(!hazel_read(en,info,&b,&r,&read,&v) || high!=read ||
       !hazel_confirm(a,b,hazel.initial,&r,high) ||
       !hazel_stationary(&thicket,a,high) || !birch_single(en,info) || !birch_native(en,info,a.id,&read) || read!=high ||
       (word(en+0x73e0)&65535u)!=a.local_action || !field_link() || !local_quest() ||
       word(0x1a8ad90)!=a.quest || publisher || !local_page ||
       !(seconds()-b.published<=.090))return;
    /* Refuse an intervening packet even if the target is unchanged. */
    AcquireSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    bool stable=latest_receipt.epoch==a.epoch && latest_receipt.id==a.id &&
        latest_receipt.seq==a.seq && latest_receipt.total==a.total &&
        latest_track.seq==b.marker && latest_track.health==a.hp &&
        latest_track.id==a.id;
    MemoryBarrier();
    bool changed=stable && v==local_page->version &&
        InterlockedCompareExchange((volatile LONG*)(0x10000000000ull+info+0x370),
                                   (LONG)a.hp,(LONG)high)==(LONG)high;
    ReleaseSRWLockShared(&track_lock);
    ReleaseSRWLockShared(&receipt_lock);
    if(!changed)return;
    ++hazel_corrected;
    if(trace)host->log("[hazel] restored epoch %u actor %u serial %u to %u marker %u receipt %u hp %u to %u age %.6f\n",
        a.epoch,en,a.serial,b.serial,b.marker,a.seq,high,a.hp,b.at-a.at);
}
#endif
