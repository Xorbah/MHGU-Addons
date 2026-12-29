/* A native ownership transfer can precede a disconnect. The fixed local
   follower must never open a second addon ledger or send old positions.
   Leave ordinary multiplayer and the game's own transport alone. */
static bool thicket_publication_allowed(void){
    return !local_page || publisher || !local_quest();
}

/* Evidence for one same-PC follower. A cart can leave the hunt room while
   quest and connection remain live. Never freeze a disconnected session. */
typedef struct {
    uint32_t gc,quest,data,epoch,id;
    double seen,faint,held,returned,checked;
} ThicketCart;
static ThicketCart cart;

/* Clear immediately after a rejection. A missing room stays silent until a
   new active binding observes another faint. No per-tick diagnostic spam. */
static bool thicket_reject(const char *reason,bool leaving){
    if(trace && (cart.held || (leaving && cart.gc && cart.faint)))
        host->log("[thicket] cart abandon %s epoch %u\n",reason,cart.epoch);
    return false;
}

static void thicket_discard(void){
    if(cart.gc)recap=(Recap){0};
    cart=(ThicketCart){0};
    unseen=(ThicketLabels){0};
    resumed_recap=(Recap){0};
    resumed_epoch=0;
    thicket_visible=false;
}

static bool thicket_context(bool active,double now){
    uint32_t gc=word(0x1a8ca48),quest=word(0x1a8ad90);
    uint32_t data=quest?word(quest+0xa4):0;
    if(!link_enabled || !connected() || crossplay())return thicket_reject("connection",!active);
    if(!gc || !data || word(data+8)!=10106 || publisher || !local_page || word(gc+0x30)!=1 ||
       (cart.gc && (cart.gc!=gc || cart.quest!=quest || cart.data!=data)))
        return thicket_reject("context",!active);
    if(!(now>0.) || (cart.gc && (now<cart.checked || now-cart.checked>1.)))
        return thicket_reject("clock",!active);
    if(cart.epoch && (cart.epoch!=cursor.paid.epoch || cart.id!=cursor.paid.id))
        return thicket_reject("identity",!active);
    if(active){
        cart.gc=gc;cart.quest=quest;cart.data=data;
        uint32_t sp=word(0x1a85b58),player=sp?word(sp+0x20):0,hp;
        if(player && guest(player+0x13d4,&hp,sizeof hp))cart.faint=!(hp>>16)?now:0.;
        if(cart.held && !cart.returned)cart.returned=now;
    }else{
        /* Only the two area bytes may transition between zero and one.
           Missing a pre-cart zero or a recent validated cursor fails closed. */
        if(!cart.gc || !cart.epoch || cart.returned || (word(gc+0x48)&0xfefeu))
            return thicket_reject("room",true);
        if(unseen.epoch && unseen.epoch!=cart.epoch)return thicket_reject("labels",true);
        if(!cart.held){
            if(!cart.faint || now-cart.faint>1.)return thicket_reject("faint",true);
            if(!cart.seen || now-cart.seen>.55)return thicket_reject("stale",true);
            cart.held=now;
            if(trace)host->log("[thicket] cart hold epoch %u through %u pending %u\n",
                               cart.epoch,cursor.paid.seq,unseen.old.count+unseen.count);
        }
    }
    cart.checked=now;
    return !cart.held || now-cart.held<=12. || thicket_reject("timeout",!active);
}

/* update_recap validated a unique live non-owner and a receipt <=550 ms
   old on this tick. Require a new matching receipt after the room returns.
   This check never consumes, rewinds or changes the network cursor. */
static bool thicket_rejoin(double now){
    AcquireSRWLockExclusive(&receipt_lock);
    Receipt r=latest_receipt;
    double at=receipt_at;
    ReleaseSRWLockExclusive(&receipt_lock);
    if(!(now>=at && now-at<=.55 && at>=cart.returned && cursor.last==now &&
       receipt_valid(&r) && r.epoch==cart.epoch && r.id==cart.id &&
       cursor.paid.epoch==cart.epoch && cursor.paid.id==cart.id &&
       r.seq>=cursor.paid.seq && r.total>=cursor.paid.total))return false;
    if(trace)host->log("[thicket] cart rejoin epoch %u through %u held %.3f\n",
                       cart.epoch,cursor.paid.seq,now-cart.held);
    cart.held=cart.returned=cart.faint=0.;
    return true;
}

/* Only game and HUD callbacks resolve actors. The auxiliary callback just
   appends packets under inbox_lock. Keep the cursor and recap under one lock
   even if present and the collision tick run on different threads. */
static void thicket_pump(bool drawing){
    if(!pair_mode || !show_damage || !clock_rate)return;
    AcquireSRWLockExclusive(&thicket_lock);
    bool active=field_link() && local_quest();
    double tick=seconds();
    bool keep=thicket_context(active,tick);
    if(!keep && (!active || cart.gc))thicket_discard();
    if(!active){
        if(drawing)take_numbers(); /* preserve the original non-10106 path */
        ReleaseSRWLockExclusive(&thicket_lock);
        return;
    }
    take_numbers();
    double now=seconds();
    thicket_visible=update_recap(now);
    if(keep && cart.held && !thicket_rejoin(now)){
        if(now-cart.returned>.9 || cursor.paid.epoch!=cart.epoch || cursor.paid.id!=cart.id){
            thicket_reject(now-cart.returned>.9?"unconfirmed":"identity",false);
            thicket_discard();
        }
        ReleaseSRWLockExclusive(&thicket_lock);
        return;
    }
    if(keep && cursor.last==now && cursor.paid.epoch){
        if(cart.epoch && (cart.epoch!=cursor.paid.epoch || cart.id!=cursor.paid.id)){
            thicket_discard();
            ReleaseSRWLockExclusive(&thicket_lock);
            return;
        }
        cart.epoch=cursor.paid.epoch;cart.id=cursor.paid.id;cart.seen=now;
        /* Consume this newly settled gap once. Large or malformed summaries
           fall back to the standard, independently validated field recap. */
        if(thicket_visible && thicket_fold(&unseen,cart.epoch,now,&recap)){
            recap=(Recap){0};
            thicket_visible=false;
        }
    }
    if(drawing){
        uint32_t epoch=cursor.paid.epoch;
        if(resumed_epoch!=epoch)resumed_recap=(Recap){0};
        resumed_epoch=epoch;
        if(thicket_presented(&unseen,epoch,now,&resumed_recap) && trace)
            host->log("[thicket] resumed recap %u total %u epoch %u\n",
                      resumed_recap.count,resumed_recap.total,epoch);
    }
    ReleaseSRWLockExclusive(&thicket_lock);
}
static bool thicket_snapshot(double now,Recap *snapshot){
    bool ready=false;
    AcquireSRWLockExclusive(&thicket_lock);
    if(local_quest() && !cart.held){
        if(thicket_visible){*snapshot=recap;ready=true;}
        else if(resumed_recap.count && resumed_epoch==cursor.paid.epoch){
            *snapshot=resumed_recap;ready=true;
        }
    }else if(!local_quest() && update_recap(now)){
        *snapshot=recap;ready=true;
    }
    ReleaseSRWLockExclusive(&thicket_lock);
    return ready && now>=snapshot->start && now-snapshot->start<5.;
}
