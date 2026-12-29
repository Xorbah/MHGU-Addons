/* Included immediately before observe_apply(). All diagnostic reads run on the guest update callback, never in the HUD or receive
   callback. Keep a separate short history per update thread. */
typedef struct {
    uint32_t en,info,hp,id,epoch,action;
    LONG version;
    float pos[3];
    bool observed;
} AlderEntry;
static __thread AlderHP alder_hp_history;
static __thread unsigned alder_hp_calls,alder_hp_proofs,alder_hp_rises,alder_hp_grants;

static bool alder_hp_single(uint32_t en,uint32_t info){
    uint32_t list[10],se=word(0x1a51fe0),found=0,ctx=word(0x1a8ca48);
    if(!ctx || word(ctx+0x30)!=1 || !se || !guest(se+0x1c,list,sizeof list))return false;
    for(unsigned i=0;i<10;i++){
        uint32_t a=list[i],b=a?word(a+0x1428):0;
        if(!b || (word(b+0x1b6)&65535)>=10000)continue;
        if(a!=en || b!=info || found++)return false;
    }
    return found==1;
}
static AlderEntry alder_hp_enter(uint32_t en,uint32_t info){
    AlderEntry a={0};
    if(!pair_mode || publisher || !local_page || !clock_rate || !en || !info ||
       (word(info+0x1b6)&65535)>=10000)return a;
    if(!field_link() || !local_quest() || (word(en+0x7420)&255) ||
       (word(en+0x1054)&255)!=1 || word(en+0x1428)!=info ||
       !guest(en+0x40,a.pos,sizeof a.pos)){
        alder_hp_clear(&alder_hp_history);return a;
    }
    a.en=en;a.info=info;a.hp=word(info+0x370);a.id=word(info+0x1b6)&65535;
    a.action=word(en+0x73e0)&65535;
    a.version=local_page->version;
    MemoryBarrier();
    a.epoch=local_page->epoch;
    a.observed=true;
    return a;
}
static void alder_hp_leave(AlderEntry a){
    if(!a.observed)return;
    uint32_t en=a.en,info=a.info;
    if(!local_page || publisher || !field_link() || !local_quest() ||
       word(en+0x1428)!=info || (word(en+0x7420)&255) ||
       (word(info+0x1b6)&65535)!=a.id || (word(en+0x1054)&255)!=1){
        alder_hp_clear(&alder_hp_history);return;
    }
    uint32_t after=word(info+0x370);
    ++alder_hp_calls;
    bool rise=a.hp>0 && after>a.hp;
    if(rise)++alder_hp_rises;
    LONG v=local_page->version;
    MemoryBarrier();
    FieldSample p=local_page->sample,m=local_page->previous;
    uint32_t epoch=local_page->epoch,flags=local_page->owner_agrees,action=local_page->action;
    MemoryBarrier();
    bool snapshot=v && !(v&1) && v==local_page->version;
    if(!snapshot || !epoch || epoch!=a.epoch || p.id!=a.id || !p.health ||
       !a.hp || !after || action==GU_TRAVEL || a.action==GU_TRAVEL ||
       (word(en+0x73e0)&65535)!=a.action || !alder_hp_patch(p.pos)){
        if(!snapshot || !epoch || epoch!=a.epoch || p.id!=a.id || !p.health ||
           !a.hp || !after || action==GU_TRAVEL || !alder_hp_patch(p.pos))alder_hp_clear(&alder_hp_history);
        if(trace && (rise || alder_hp_calls==1 || alder_hp_calls%500==0))
            host->log("[alder-hp] guest %u proofs %u rises %u grants %u pre %u post %u outside 1\n",
                alder_hp_calls,alder_hp_proofs,alder_hp_rises,alder_hp_grants,a.hp,after);
        return;
    }
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double at=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack t=latest_track;
    double stamp=latest_at;
    ReleaseSRWLockShared(&track_lock);
    AcquireSRWLockShared(&pose_lock);
    ChartPose pose=chart_pose;
    ReleaseSRWLockShared(&pose_lock);
    double now=seconds();
    AlderCheck c={
        .owner={en,info,p.id,epoch,p.serial,p.health,r.seq,r.total,p.time,{p.pos[0],p.pos[1],p.pos[2]}},
        .before=a.hp,.after=after,.previous_hp=m.health,.previous_serial=m.serial,
        .marker_hp=t.health,.now=now,.previous_time=m.time,.marker_age=now-stamp,.receipt_age=now-at,
        .prior={m.pos[0],m.pos[1],m.pos[2]},.marker={t.pos[0],t.pos[1],t.pos[2]},
        .start={a.pos[0],a.pos[1],a.pos[2]},
        .guest=true,.room=true,.quest=true,.stable=v==a.version && action!=GU_TRAVEL,
        .alive=after && a.hp,.ground=(flags&2u)!=0 && m.id==p.id,
        .bound=alder_hp_single(en,info),.receipt=receipt_valid(&r) && r.epoch==epoch && r.id==p.id,
        .party=valid_track(&t) && t.id==p.id
    };
    c.matched=guest(en+0x40,c.native,sizeof c.native) && guest(info+0x40,c.status,sizeof c.status) &&
        pose_current(pose,en,info,epoch,p.id,a.hp,now,c.native) &&
        pose.action!=GU_TRAVEL && pose.sample.serial<=p.serial && p.serial-pose.sample.serial<=2 &&
        alder_hp_close(pose.sample.pos,p.pos,32) && local_page->version==v;
    if(alder_hp_ok(&c))++alder_hp_proofs;
    uint32_t ceiling=alder_hp_step(&alder_hp_history,&c);
    if(ceiling)++alder_hp_grants;
    bool wrote=false;
    /* Observation only. Keep the native result. */
    if(trace && (rise || ceiling || alder_hp_calls==1 || alder_hp_calls%500==0))
        host->log("[alder-hp] guest %u proofs %u rises %u grants %u pre %u post %u n %u owner %u check %d grant %u write %d\n",
            alder_hp_calls,alder_hp_proofs,alder_hp_rises,alder_hp_grants,a.hp,after,p.serial,p.health,alder_hp_ok(&c),ceiling,wrote);
}
