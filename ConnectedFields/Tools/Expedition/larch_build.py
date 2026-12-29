"""Apply both measured Area 1 arrival guards to a verified Thicket source tree."""

def once(s,old,new):
    if s.count(old)!=1:
        raise ValueError('Unexpected observer at '+old[:64])
    return s.replace(old,new)


def integrate(s):
    if 'larch_flight.h' in s:
        raise ValueError('Larch already installed')
    anchor='static ThicketRelock relock;'
    s=once(s,anchor,anchor+'''
#include "larch_flight.h"
static LarchFlight larch;''')
    for anchor in ('if(bound_actor!=en||bound_info!=info){','if(epoch!=bound_epoch){',
                   'reset:\n    ledge=(LedgeHold){0};','else {hops=(HopWindow){0};follower=(FollowState){0};'):
        s=once(s,anchor,anchor+'larch_clear(&larch);')
    # The independent status mirror is also needed just before takeoff
    # and for the last few steps after the travel action has finished.
    anchor='    flight_note(&local_page->trail,epoch,en,info,p,local_page->action);'
    s=once(s,anchor,'''    if((larch_gate(p.pos) || larch_end(p.pos)) &&
       guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f)
        local_page->owner_agrees|=4u;
'''+anchor)
    anchor='    bool ground_agrees=(local_page->owner_agrees&2u)!=0;'
    s=once(s,anchor,anchor+'''
    bool larch_status=owner_agrees || (local_page->owner_agrees&4u)!=0;''')
    anchor='        bool had_departure=departure.pause>0.;'
    s=once(s,anchor,'''        larch_pause(&larch,p,now,live && receipt_age<=.9);
'''+anchor)
    anchor='!(separation(pos,status)<32.f)){relock_clear(&relock);return;}'
    s=once(s,anchor,anchor.replace('relock_clear','larch_clear(&larch);relock_clear'))
    anchor='    if(trace && (runout || (approach.landed && !approach.departed &&'
    s=once(s,anchor,r'''    int larch_move=LARCH_IDLE;
    uint32_t larch_hp=before;
    bool larch_active=larch.last.serial!=0;
    if(move!=TRAVEL_NONE || contact || align || runout || deck!=LEDGE_IDLE || resumed ||
       trip.armed || trip.airborne || trip.landed || trip.settling || departure.pause)
        larch_clear(&larch);
    else if(larch.epoch || larch_gate(p.pos)){
        LarchCheck proof={
            .epoch=epoch,.actor=en,.info=info,.action=action,.now=now,
            .marker_age=marker_age,.receipt_age=receipt_age,.marker=departure_marker,
            .status=larch_status,.matched=follower.good>=3 && !follower.paused &&
                !follower.recovering && !follower.bridge && now>=follower.matched_at &&
                now-follower.matched_at<=.18,
            .seen=action==GU_TRAVEL && flight_seen(&trail,epoch,p,now,
                      now-marker_age,departure_marker.pos)
        };
        larch_move=larch_step(&larch,proof,&trail,p,pos,before,&larch_hp);
        if(trace && larch_active && !larch.last.serial)
            host->log("[larch] release %u action %u age %.4f marker %.4f hp %u owner %u\n",
                       p.serial,action,now-p.time,marker_age,before,p.health);
        if(larch_move==LARCH_HOLD)return;
        if(larch_move>=LARCH_AIR){
            move=larch_move==LARCH_AIR?TRAVEL_AIR:TRAVEL_LAND;
            forget_trip(&trip);
        }
    }
'''+anchor)
    anchor='        commit_pose(en,info,epoch,p,action);\n        if(trace && recovered_departure)'
    s=once(s,anchor,r'''        commit_pose(en,info,epoch,p,action);
        if(larch_move>=LARCH_AIR){
            /* Only a proved rewind to a previously observed higher HP
               can lower the guest ceiling. Use the current publication. */
            if(larch_hp<before && larch_hp==p.health && larch_hp &&
               word(en+0x1428)==info && !(word(en+0x7420)&255) && word(info+0x370)==before)
                memcpy((void*)(0x10000000000ull+info+0x370),&larch_hp,sizeof larch_hp);
            if(trace)host->log("[larch] flight %u phase %d gap %.2f marker %u age %.4f hp %u to %u owner %u\n",
                p.serial,larch_move,initial,departure_marker.seq,now-p.time,before,word(info+0x370),p.health);
        }
        if(trace && recovered_departure)''')
    anchor='        /* Only the current host position. Historical coordinates and HP'
    s=once(s,anchor,'''        if(larch_move>=LARCH_AIR &&
           (version!=local_page->version || (word(info+0x1b6)&65535u)!=p.id ||
            (word(en+0x1054)&255)!=1 || seconds()-p.time>.090)){
            larch_clear(&larch);return;
        }
'''+anchor)
    # Capture the evidence needed to evaluate recovery across a pause.
    # All fields come from this callback. No game reads or state changes.
    anchor='        larch_pause(&larch,p,now,live && receipt_age<=.9);'
    s=once(s,anchor,r'''        if(trace && thicket.count && thicket_ground(p.pos))
            host->log("[larch-ground] pause %u epoch %u last %u samples %u age %.6f live %d marker %.6f receipt %.6f status %d confirmed %d near %d\n",
                p.serial,epoch,thicket.last.serial,thicket.count,now-p.time,live,marker_age,
                receipt_age,ground_agrees,thicket.confirmed==thicket.checked,thicket.nearby==thicket.checked);
'''+anchor)
    anchor='    if(replay)restore=true;'
    s=once(s,anchor,r'''    if(trace && action!=GU_TRAVEL && thicket_ground(p.pos) && p.pos[2]<=-11500.f &&
       (thicket.checked==now || initial>=1400.f))
        host->log("[larch-ground] sample %u epoch %u actor %u info %u id %u action %u time %.6f age %.6f marker %.6f receipt %.6f party %d status %d history %u confirmed %d near %d bridge %u replay %d old %.2f %.2f %.2f hp %u current %.2f %.2f %.2f owner %u\n",
            p.serial,epoch,en,info,p.id,action,p.time,now-p.time,marker_age,receipt_age,
            corroborated,ground_agrees,thicket.count,thicket.confirmed==now,thicket.nearby==now,
            follower.bridge,replay,pos[0],pos[1],pos[2],before,p.pos[0],p.pos[1],p.pos[2],p.health);
'''+anchor)
    anchor='    if(!follower.bridge)commit_pose(en,info,epoch,p,action);'
    s=once(s,anchor,r'''    if(trace && plain && thicket.checked==now && thicket_ground(p.pos) && p.pos[2]<=-11500.f)
        host->log("[larch-ground] accepted %u strong %d bridge %u wrote %d gap %.3f end %.2f %.2f %.2f hp %u\n",
            p.serial,strong,follower.bridge,initial>FOLLOW_REST,initial,
            initial>FOLLOW_REST?pos[0]:native[0],initial>FOLLOW_REST?pos[1]:native[1],
            initial>FOLLOW_REST?pos[2]:native[2],hp);
'''+anchor)
    anchor='    if(trace)host->log("[thicket] collision receipts and ground history active\\n");'
    return once(s,anchor,anchor+'\n    if(trace)host->log("[larch] routes 4 to 1 and 2 to 1 armed for observation\\n");')
