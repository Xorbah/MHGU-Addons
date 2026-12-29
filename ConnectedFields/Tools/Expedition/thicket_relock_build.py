"""Pure text transform of build_thicket_view.combat output. Does not deploy."""


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError('Unexpected source at ' + a[:64])
    return s.replace(a, b)


def bridge(s):
    s = once(s, 'float pos[3],uint32_t *health,bool corroborated){',
             'float pos[3],uint32_t *health,bool corroborated,bool relocked){')
    return once(s, '!corroborated || !s->matched_at || now<s->matched_at || now-s->matched_at>4. ||',
                '''!corroborated || now<s->matched_at ||
           ((!s->matched_at || now-s->matched_at>4.) && !relocked) ||''')


def integrate(s):
    s = bridge(s)
    s = once(s, 'static ThicketHistory thicket;', '''static ThicketHistory thicket;
#include "thicket_relock.h"
static ThicketRelock relock;''')
    for anchor in ('bound_actor=en;bound_info=info;', 'if(epoch!=bound_epoch){',
                   'if(deck==LEDGE_WAIT){', 'reset:\n    ledge=(LedgeHold){0};',
                   'else {hops=(HopWindow){0};follower=(FollowState){0};',
                   'if(move!=TRAVEL_NONE || restore || contact || align || runout || echo){'):
        s = once(s, anchor, anchor+'relock_clear(&relock);')
    s = once(s, 'if(!live || receipt_age>.9 || now-p.time>.18){thicket_clear(&thicket);',
             '''if(!live || receipt_age>.9 || now-p.time>.18){thicket_clear(&thicket);
        if(trip.armed || trip.airborne || trip.landed || trip.settling || ledge.epoch)
            relock_clear(&relock);
        else relock_pause(&relock,en,info,epoch,p,now,action,live && receipt_age<=.9);''')
    s = once(s, '!(separation(pos,status)<32.f))return;',
             '!(separation(pos,status)<32.f)){relock_clear(&relock);return;}')
    s = once(s, '    bool accepted=!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated);',
             '''    bool plain=!holding && deck==LEDGE_IDLE && !resumed && !trip.armed &&
        !trip.airborne && !trip.landed && !trip.settling && action!=GU_TRAVEL;
    if(!plain)relock_clear(&relock);
    bool strong=plain && ground_agrees && corroborated && marker_age<.25 && receipt_age<=.55;
    bool permission=plain && relock_step(&relock,&follower,en,info,epoch,p,now,action,native,before,strong);
    bool accepted=!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated,permission);
    if(permission && (!accepted || !follower.bridge || hp!=before)){
        relock_clear(&relock);return;
    }''')
    s = once(s, 'if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before)return;',
             'if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before){relock_clear(&relock);return;}')
    s = once(s, '    if(!follower.bridge)commit_pose(en,info,epoch,p,action);',
             r'''    if(permission || (!follower.bridge && plain && (relock.actor || before>hp))){
        float checked[3],other[3];
        bool ok=strong && word(en+0x1428)==info && !(word(en+0x7420)&255) &&
                word(info+0x370)==hp && guest(en+0x40,checked,sizeof checked) &&
                guest(info+0x40,other,sizeof other) && separation(checked,other)<32.f &&
                separation(checked,pos)<.05f;
        if(!ok)relock_clear(&relock);
        else if(permission){
            for(unsigned k=0;k<3;k++)relock.output[k]=checked[k];
            if(trace)host->log("[thicket] relock %u gap %.1f to %.1f hp %u owner %u proofs %u age %.4f\n",
                    p.serial,initial,separation(checked,p.pos),before,p.health,relock.run,now-p.time);
        }else relock_record(&relock,en,info,epoch,p,now,action,native,before,checked,hp,true);
    }
    if(!follower.bridge)commit_pose(en,info,epoch,p,action);''')
    return s
