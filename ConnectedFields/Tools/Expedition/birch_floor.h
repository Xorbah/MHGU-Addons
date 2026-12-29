/* Quest 10106 only. The part counter can advance repeatedly at 1 HP.
   Wait for actual owner HP before crediting a one-HP hit. The field actor,
   native damage, status buildup and the game's own packets are untouched. */
#ifndef BIRCH_FLOOR_H
#define BIRCH_FLOOR_H
typedef struct {
    Number hit;
    uint32_t info,epoch,id,quest;
    const char *kind;
    float center[3];
    bool ambiguous;
} BirchHit;
typedef struct {uint32_t epoch,quest,id;} BirchTicket;
static SRWLOCK birch_lock=SRWLOCK_INIT;
static BirchHit birch_pending;

static BirchTicket birch_ticket(uint32_t en,uint32_t info,uint32_t *hp){
    BirchTicket empty={0};
    if(!clock_rate || !local_page || !publisher || !field_link() || !local_quest() ||
       !en || !info || word(en+0x1428)!=info || (word(en+0x1054)&255)!=1 ||
       !(word(en+0x7420)&255) || !guest(info+0x370,hp,sizeof *hp) || *hp>1)return empty;
    unsigned id=word(info+0x1b6)&65535;
    if(id>=10000)return empty;
    uint32_t quest=word(0x1a8ad90);
    if(!quest)return empty;
    double now=seconds();
    AcquireSRWLockShared(&receipt_lock);
    uint32_t epoch=(owner_actor==en && owner_info==info && sending.id==id &&
        now>=owner_at && now-owner_at<=.55)?sending.epoch:0;
    ReleaseSRWLockShared(&receipt_lock);
    return (BirchTicket){epoch,quest,id};
}
static BirchTicket birch_before(uint32_t en,uint32_t info){
    uint32_t hp=0;
    BirchTicket ticket=birch_ticket(en,info,&hp);
    return hp==1?ticket:(BirchTicket){0};
}
static void birch_reset(void){
    AcquireSRWLockExclusive(&birch_lock);
    birch_pending=(BirchHit){0};
    ReleaseSRWLockExclusive(&birch_lock);
}
static void birch_note(const char *event,BirchHit h,double now){
    if(trace)host->log("[birch-floor] %s epoch %u actor %08x amount %d kind %s age %.6f ambiguous %u\n",
        event,h.epoch,h.hit.target,h.hit.amount,h.kind,now-h.hit.start,(unsigned)h.ambiguous);
}
static void birch_credit(BirchHit h,double now){
    Number n=h.hit;
    n.start=now;
    const char *kind=h.kind;
    if(h.ambiguous){
        /* Multiple unresolved hits. Only one HP actually disappeared. */
        n.amount=1;n.tone=3;kind="unassigned";
        memcpy(n.pos,h.center,sizeof n.pos);n.pos[1]+=110.f;
    }
    birch_note(h.ambiguous?"neutral":"credited",h,now);
    record_number(n,h.info,h.id);
    uint64_t key=send_number(n,(uint16_t)h.id,kind,h.center);
    if(show_damage)queue_number(n,kind,key,false);
}
static bool birch_same_hit(BirchHit h,uint32_t en,uint32_t info,BirchTicket t){
    return h.epoch && h.epoch==t.epoch && h.quest==t.quest &&
           h.hit.target==en && h.info==info && (word(info+0x1b6)&65535)==h.id;
}
/* A stale contender must never inherit a later kill. A positive owner read
   after 90 ms closes it. Missing context, healing or a long gap discard it.
   Do not take receipt_lock, log, or transmit while holding birch_lock. */
static void birch_resolve(uint32_t en,uint32_t info){
    AcquireSRWLockShared(&birch_lock);
    BirchHit h=birch_pending;
    ReleaseSRWLockShared(&birch_lock);
    if(!h.epoch || h.hit.target!=en)return;
    uint32_t hp=2;
    BirchTicket t=birch_ticket(en,info,&hp);
    double now=seconds(),age=now-h.hit.start;
    bool valid=birch_same_hit(h,en,info,t) && age>=0. && age<=.18;
    if(valid && hp==1 && age<.09)return;
    AcquireSRWLockExclusive(&birch_lock);
    bool take=birch_pending.epoch==h.epoch && birch_pending.hit.start==h.hit.start &&
              birch_pending.hit.target==en && birch_pending.info==h.info;
    if(take)birch_pending=(BirchHit){0};
    ReleaseSRWLockExclusive(&birch_lock);
    if(!take)return;
    if(valid && hp==0)birch_credit(h,now);
    else birch_note(valid?"unchanged":"discarded",h,now);
}
static bool birch_stage(BirchTicket before,Number n,uint32_t info,unsigned id,
                        const char *kind,const float center[3]){
    if(!before.quest)return false; /* ordinary damage follows the existing path */
    uint32_t hp=2;
    BirchTicket t=birch_ticket(n.target,info,&hp);
    BirchHit h={.hit=n,.epoch=before.epoch,.quest=before.quest,.info=info,.id=id,.kind=kind};
    memcpy(h.center,center,sizeof h.center);
    if(before.id!=id || t.id!=before.id){
        birch_note("rebound",h,n.start);birch_reset();return true;
    }
    if(!before.epoch){
        /* No receipt can bind a delayed decision. A direct 1 -> 0 callback
           is self-contained if the same authority and quest still hold. */
        birch_reset();
        if(t.quest==before.quest && !hp && id==(word(info+0x1b6)&65535))return false;
        birch_note("unbound",h,n.start);
        return true;
    }
    if(!birch_same_hit(h,n.target,info,t)){
        birch_note("discarded",h,n.start);
        birch_reset();return true;
    }
    AcquireSRWLockExclusive(&birch_lock);
    BirchHit prev=birch_pending;
    bool overlaps=prev.epoch==h.epoch && prev.quest==h.quest && prev.id==id &&
        prev.hit.target==n.target && prev.info==info && n.start>=prev.hit.start &&
        n.start-prev.hit.start<.09;
    /* An immediate native transition has an identified cause. */
    h.ambiguous=overlaps && hp==1;
    birch_pending=hp==1?h:(BirchHit){0};
    ReleaseSRWLockExclusive(&birch_lock);
    if(prev.epoch)birch_note("replaced",prev,n.start);
    if(!hp)birch_credit(h,n.start);
    else birch_note("waiting",h,n.start);
    return true;
}
#endif
