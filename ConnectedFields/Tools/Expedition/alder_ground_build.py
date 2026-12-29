"""Pure Larch paired HUD transform. Ship alder_ground.h beside the output.

integrate(combat) only collects evidence. With active=True the position-only
commit is included. No files, runtime profiles, or environment are accessed.
"""

def _once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one paired HUD anchor, got {source.count(old)} for {old!r}")
    return source.replace(old, new)


_HELPERS = r'''
static bool alder_readback(uint32_t en,uint32_t info,FieldSample p,const float target[3]){
    float a[3],b[3];
    return word(en+0x1428)==info && !(word(en+0x7420)&255) &&
           (word(en+0x1054)&255)==1 && (word(info+0x1b6)&65535u)==p.id &&
           word(info+0x370)==p.health && guest(en+0x40,a,sizeof a) &&
           guest(info+0x40,b,sizeof b) && separation(a,target)<.05f &&
           separation(b,target)<.05f;
}
/* The transport may change concurrently. Recheck both live channels and
   the publication version independently, even in observation-only builds. */
static bool alder_recheck(AlderProof v,FieldSample p,LONG version,const float native[3]){
    if(!local_page || publisher || !field_link() || !local_quest() ||
       !alder_readback(v.actor,v.info,p,native))return false;
    AcquireSRWLockShared(&receipt_lock);
    bool bound=latest_receipt.epoch==v.epoch && latest_receipt.id==p.id;
    double receipt=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack marker=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    if(!bound || !valid_track(&marker) || marker.id!=p.id || marker.health!=p.health ||
       (int32_t)(marker.seq-v.marker)<0 || !(separation(marker.pos,p.pos)<320.f))return false;
    double now=seconds();
    if(!(now>=v.now && now>=p.time && now-p.time<=.060 &&
         now>=receipt && now-receipt<=.55 && now>=at && now-at<.25))return false;
    MemoryBarrier();
    return !(version&1) && version==local_page->version;
}
'''

_PAUSE = r'''        if(alder.tip.serial){
            AlderProof av={epoch,en,info,departure_marker.seq,action,now,marker_age,
                           receipt_age,corroborated,ground_agrees};
            bool eligible=!trip.armed && !trip.airborne && !trip.landed && !trip.settling &&
                !ledge.epoch && !departure.pause && !larch.epoch &&
                word(info+0x370)==p.health && word(en+0x1428)==info &&
                !(word(en+0x7420)&255) && version==local_page->version;
            bool kept=eligible && alder_pause(&alder,&thicket,av,p,live,
                follower.good>=3 && !follower.paused && !follower.bridge &&
                !follower.recovering && follower.matched_at==alder.bind.now);
            if(!eligible)alder_clear(&alder);
            if(trace && kept)
                host->log("[alder] sealed %u count %u epoch %u actor %u info %u id %u hp %u marker %u age %.6f endpoint %.2f %.2f %.2f\n",
                    p.serial,alder.count,epoch,en,info,p.id,p.health,av.marker,now-p.time,
                    alder.endpoint[0],alder.endpoint[1],alder.endpoint[2]);
        }
'''

_BEFORE = r'''    AlderProof av={epoch,en,info,departure_marker.seq,action,now,marker_age,
                   receipt_age,corroborated,ground_agrees};
    bool alder_plain=plain && !departure.pause && !larch.epoch && !relock.actor &&
        before==p.health && relock_patch(native) && relock_patch(p.pos);
    if(!alder_plain)alder_clear(&alder);
    else if(alder.sealed){
        unsigned prior=alder.first.serial,tip=alder.tip.serial;
        bool decision=alder_step(&alder,av,p,native,before,&follower);
        if(trace && prior!=alder.first.serial && alder.first.serial)
            host->log("[alder] witness %u tip %u old %u oldtime %.6f gap %.2f near %u age %.6f\n",
                      p.serial,tip,alder.first.serial,alder.first.time,initial,alder.near_count,now-p.time);
        if(trace && !alder.sealed)
            host->log("[alder] expired %u tip %u hp %u status %d party %d gap %.2f age %.6f\n",
                      p.serial,tip,before,ground_agrees,corroborated,initial,now-p.time);
        if(decision){
            unsigned first=alder.first.serial,second=alder.second.serial,n=alder.near_count;
            double close=alder.close;
            alder_clear(&alder); /* consume before any live attempt, including a veto */
            bool checked=alder_recheck(av,p,version,native);
            if(!checked){
                if(trace)host->log("[alder] veto %u tip %u old %u %u age %.6f\n",
                                   p.serial,tip,first,second,seconds()-p.time);
            }else{
@COMMIT@
            }
        }
    }
'''

_SHADOW = r'''                if(trace)host->log("[alder] would-correct %u tip %u old %u %u near %u since %.6f gap %.2f hp %u age %.6f\n",
                    p.serial,tip,first,second,n,now-close,initial,before,seconds()-p.time);'''

_ACTIVE = r'''                /* One distinct proved rewind. No historical target, HP or action writes. */
                memcpy((void*)(0x10000000000ull+info+0x40),p.pos,sizeof p.pos);
                memcpy((void*)(0x10000000000ull+en+0x40),p.pos,sizeof p.pos);
                bool applied=alder_readback(en,info,p,p.pos);
                if(trace)host->log("[alder] position %u tip %u old %u %u near %u since %.6f gap %.2f hp %u age %.6f verified %d at %.2f %.2f %.2f\n",
                    p.serial,tip,first,second,n,now-close,initial,before,seconds()-p.time,
                    applied,p.pos[0],p.pos[1],p.pos[2]);
                if(!applied)goto reset;
                relock_clear(&relock);rollback_clear(&history);echo_clear(&echoes);
                thicket_clear(&thicket);hops=(HopWindow){0};
                follower=(FollowState){.previous=p,.paused=true};
                commit_pose(en,info,epoch,p,action);
                return;'''

_AFTER = r'''    if(alder_plain && !follower.bridge && !permission && distinct){
        bool still=initial<=FOLLOW_REST && strong && before==hp && hp==p.health &&
             !hop && !lift && follower.good>=3 && !follower.paused && !follower.recovering &&
             follower.matched_at==now && alder_readback(en,info,p,native) &&
             version==local_page->version && seconds()-p.time<=.060;
        bool recorded=alder_record(&alder,&thicket,av,p,native,native,hp,still);
        if(trace && recorded)
            host->log("[alder] verified %u marker %u age %.6f hp %u sealed %u near %u at %.2f %.2f %.2f\n",
                      p.serial,av.marker,now-p.time,hp,alder.tip.serial,alder.near_count,
                      native[0],native[1],native[2]);
    }
'''


def integrate(combat: str, *, active: bool = False) -> str:
    """Return assembled HUD source, rejecting unknown or double application."""
    if type(active) is not bool:
        raise TypeError("active must be a bool")
    if 'alder_ground.h' in combat or '[larch-ground] accepted ' not in combat:
        raise ValueError('Expected unmodified Larch paired ground observer')
    code = _once(combat, 'static ThicketRelock relock;',
                 'static ThicketRelock relock;\n#include "alder_ground.h"\nstatic AlderGuard alder;')
    start = 'static void local_follow(uint32_t actors[10]){'
    code = _once(code, start, _HELPERS + start)
    for anchor in ('static void local_close(void){', 'if(bound_actor!=en||bound_info!=info){',
                   'if(epoch!=bound_epoch){', 'if(deck==LEDGE_WAIT){',
                   'if(permission && (!accepted || !follower.bridge || hp!=before)){',
                   'if(move!=TRAVEL_NONE || restore || contact || align || runout || echo){',
                   '!(separation(pos,status)<32.f)){larch_clear(&larch);',
                   'if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before){relock_clear(&relock);',
                   'else {hops=(HopWindow){0};follower=(FollowState){0};larch_clear(&larch);',
                   'reset:\n    ledge=(LedgeHold){0};larch_clear(&larch);'):
        code = _once(code, anchor, anchor+'alder_clear(&alder);')
    code = _once(code, 'if(larch_move==LARCH_HOLD)return;',
                 'if(larch_move==LARCH_HOLD){alder_clear(&alder);return;}')
    for anchor, block in [
        ('        larch_pause(&larch,p,now,live && receipt_age<=.9);', _PAUSE),
        ('    bool permission=plain && relock_step', _BEFORE.replace('@COMMIT@', _ACTIVE if active else _SHADOW)),
        ('    if(trace && plain && thicket.checked==now && thicket_ground(p.pos)', _AFTER),
    ]:
        code = _once(code, anchor, block + anchor)
    return code
