"""Build the optional ground travel trial from the unchanged Elm paired code."""
from hashlib import sha256
from pathlib import Path
import argparse

BASE = '3652bd388f49d63987e1396317c257e2be2b19c2c52b73c26b12b1fff7f7717f'
HEADERS = ('trek_hint.h', 'trek.h', 'trek_route.h', 'travel_floor_v2.h', 'travel_join.h')

def render(body):
    body=body.replace('\r\n','\n')
    if sha256(body.encode()).hexdigest()!=BASE:
        raise ValueError('This trial requires the reviewed Elm multiplayer combat header.')
    for before,after in (
        ('static void local_follow(uint32_t actors[10]){',
         'static void trek_lag_note(uint32_t,uint32_t,uint32_t,FieldSample,TrekHint,double,const float [3]);\nstatic bool trek_lag_matches(uint32_t,uint16_t);\nstatic bool trek_lag_begin(uint32_t,uint32_t,uint32_t,FieldSample,TrekHint,double,const float [3],float [3],uint16_t *);\nstatic bool trek_lag_end(const float [3],const float [3],float [3]);\n'
         'static void trek_run_start(uint32_t,uint32_t,uint32_t,FieldSample,TrekHint,double,const float [3],float [3]);\n'
         'static void trek_rise_follow(uint32_t,uint32_t,uint32_t,FieldSample,double,const float [3],float [3]);\n'
         'static void trek_limit_guest(uint32_t,uint32_t,uint32_t,FieldSample,unsigned,TrekHint,double,const float [3],float [3]);\n'
         'static void local_follow(uint32_t actors[10]){'),
        ('    unsigned action=local_page->action;',
         '    unsigned action=local_page->action;\n    TrekHint run_hint=local_page->trek;'),
        ('    bool accepted=!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated,permission);',
         '''    bool lag_eligible=plain && distinct && !permission && !relock.actor && !departure.pause &&
        !larch.epoch &&
        action==2 && before==p.health && corroborated && marker_age<=.20 && receipt_age<=.55 &&
        (local_page->owner_agrees&0x20000u) && version==local_page->version;
    bool replayed=false;
    uint16_t lag_serial=0;
    if(trace && distinct && action==2 && run_hint.serial && run_hint.frames<=36 &&
       initial>320.f && separation(native,run_hint.origin)<4.f)
        host->log("[trek-lag-check] f %llu tick %u owner %u age %u eligible %d act %04x local %u gap %.2f ready %u bridge %u paused %d recovering %d\\n",
            (unsigned long long)*frame,p.serial,run_hint.serial,run_hint.frames,lag_eligible,
            word(en+0x73e0)&65535,word(en+0x73e8)&65535,initial,
            (unsigned)follower.good,(unsigned)follower.bridge,(int)follower.paused,(int)follower.recovering);
    float base[3];
    if(lag_eligible && !follower.bridge && !follower.paused && !follower.recovering && follower.good>=3 &&
       trek_lag_begin(en,info,epoch,p,run_hint,now,native,base,&lag_serial)){
        float proposed[3];memcpy(proposed,base,sizeof proposed);
        FollowState trial=follower;
        uint32_t checked=before;
        if(follow_sample(&trial,p,now,id,proposed,&checked,corroborated,false) &&
           checked==before && !trial.paused && !trial.recovering && !trial.bridge &&
           trek_lag_end(base,p.pos,proposed) && version==local_page->version &&
           word(en+0x1428)==info && trek_lag_matches(en,lag_serial) && word(info+0x370)==before){
            memcpy(pos,proposed,sizeof proposed);
            follower=trial;replayed=true;
        }
    }
    bool accepted=replayed || (!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated,permission));'''),
        ('        memcpy((void*)(0x10000000000ull+en+0x40),pos,sizeof pos);\n    }\n    if(elm_commit){',
         '''        memcpy((void*)(0x10000000000ull+en+0x40),pos,sizeof pos);
        if(replayed && trace)
            host->log("[trek-lag] f %llu tick %u serial %u rollback %.2f advanced %.2f residual %.2f\\n",
                (unsigned long long)*frame,p.serial,run_hint.serial,separation(base,native),
                separation(base,pos),separation(pos,p.pos));
        if(lag_eligible && !replayed && !hop && !lift && !elm_commit && !follower.bridge &&
           !follower.paused && !follower.recovering && version==local_page->version && hp==before)
            trek_lag_note(en,info,epoch,p,run_hint,now,pos);
    }
    if(elm_commit){'''),
        ('    if(initial>FOLLOW_REST){',
         '    if(initial>FOLLOW_REST){\n'
         '        if(!replayed && strong && !permission && !elm_commit && !hop && !lift && !follower.bridge &&\n'
         '           !follower.paused && !follower.recovering && before==hp && p.health==hp &&\n'
         '           action==2 && version==local_page->version)\n'
         '            trek_run_start(en,info,epoch,p,run_hint,now,native,pos);\n'
         '        if(!replayed && !elm_commit && !hop && !lift && !follower.bridge && action==2 && version==local_page->version)\n'
         '            trek_limit_guest(en,info,epoch,p,action,run_hint,now,native,pos);\n'
         '        if(follower.bridge && distinct && corroborated && !replayed && !elm_commit && !hop && !lift &&\n'
         '           action!=GU_TRAVEL && !trip.airborne && !permission && hp==before && hp==p.health &&\n'
         '           version==local_page->version)\n'
         '            trek_rise_follow(en,info,epoch,p,now,native,pos);'),
        ('            if(publisher)local_after_collision(actors);',
         '            if(publisher){trek_combat_floor(actors);local_after_collision(actors);}'),
        ('                local_follow(actors);',
         '                trek_guard_stride();\n                local_follow(actors);\n                trek_combat_floor(actors);\n                trek_remember_guest();\n                trek_note_origin(actors);'),
        ('static void protect_camp(GuestCpu *cpu){',
         '#include "trek.h"\nstatic void protect_camp(GuestCpu *cpu){'),
        ('if(info){camp_limit(en,info);guide_turn(en,info);}',
         'if(info){camp_limit(en,info);if(!trek_update(en,info))guide_turn(en,info);}'),
        ('    native_hits_init();','    trek_init();\n    native_hits_init();')):
        if body.count(before)!=1:
            raise ValueError('Unexpected insertion site '+before)
        body=body.replace(before,after)
    if body.count('}else memset(steps,0,sizeof steps);')!=1:
        raise ValueError('Unexpected quest reset site')
    body=body.replace('}else memset(steps,0,sizeof steps);','}else{trek_reset();memset(steps,0,sizeof steps);}')
    page='typedef struct {volatile LONG version; uint32_t epoch,action; FieldSample sample,previous; FlightHistory trail; uint32_t owner_agrees;} FieldPage;'
    publish='    flight_note(&local_page->trail,epoch,en,info,p,local_page->action);'
    if body.count(page)!=1 or body.count(publish)!=1 or body.count('.10106.v6"')!=2:
        raise ValueError('Unexpected local page')
    body=body.replace(page,'#include "trek_hint.h"\n'+page.replace('owner_agrees;', 'owner_agrees; TrekHint trek;'))
    body=body.replace(publish,'    local_page->trek=trek_hint(en,info,p.serial);\n'+publish)
    tag='    local_page->trek=trek_hint(en,info,p.serial);'
    if body.count(tag)!=1:
        raise ValueError('Missing owner steering publication')
    body=body.replace(tag,tag+'''
    if(local_page->trek.tick==p.serial && p.serial && local_page->action==2 &&
       guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<16.f)
        local_page->owner_agrees|=0x20000u;''')
    return body.replace('.10106.v6"', '.10106.v8"')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('output',type=Path)
    opt=cli.parse_args()
    if opt.source.resolve()==opt.output.resolve():
        cli.error('Use a separate build folder.')
    opt.output.write_bytes(render(opt.source.read_text(encoding='utf8')).encode())
