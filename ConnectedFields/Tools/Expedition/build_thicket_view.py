"""Compile the local paired HUD from its verified Verdant input tree."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from canopy_trails import HERE, BASE, file_hash
from build_verdant_view import module as prior, DLL, MODULE
from sylvan_ground import require

HEADERS=('thicket_events.h','thicket_pump.h','thicket_history.h','thicket_relock.h','thicket_flight.h')
SOURCES={'hud.c':'50d3f8675fe64c644b2c8bc50ae751cd2cb2b725f8e8760806352f60be127b30',
         'combat.h':'54f538e772ee22b232eb1f3ea004413b74c20af04cb69536300b158749ef9dec',
         'build.sh':'bdd0364e20324daaaed4da2137e80daf018c588aaa13b649badfe98398cd1c53'}

def once(s,old,new):
    require(s.count(old)==1,'Unexpected HUD input at '+old[:60])
    return s.replace(old,new)

def combat(s):
    s=once(s,'static Recap recap;', '''static Recap recap;
#include "thicket_events.h"
static SRWLOCK thicket_lock=SRWLOCK_INIT;
static ThicketLabels unseen;
static Recap resumed_recap;
static uint32_t resumed_epoch;
static bool thicket_visible;\nstatic bool thicket_publication_allowed(void);''')
    s=s.replace('Called on the drawing thread only, after the normal label queue.',
                'Called under thicket_lock after the normal label queue.')
    s=s.replace('Resolve the local actor and validate the position on the drawing thread.',
                'Resolve the local actor on a game tick or on the next draw.')
    s=once(s,'mark_shown(&cursor,v->epoch,v->seq,v->amount);',
           '''mark_shown(&cursor,v->epoch,v->seq,v->amount);
            thicket_note(&unseen,v->epoch,v->amount,batch[i].at);''')
    s=once(s,'static void local_close(void){','''#include "thicket_history.h"
static ThicketHistory thicket;
static void local_close(void){''')
    s=once(s,'guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f;',
           '''guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f;
    if(local_page->action!=GU_TRAVEL && thicket_ground(p.pos) &&
       guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f)
        local_page->owner_agrees|=2u;''')
    s=once(s,'bool owner_agrees=local_page->owner_agrees!=0;',
           '''bool owner_agrees=(local_page->owner_agrees&1u)!=0;
    bool ground_agrees=(local_page->owner_agrees&2u)!=0;''')
    for anchor in ('bound_actor=en;bound_info=info;', 'if(epoch!=bound_epoch){',
                   'if(!live || receipt_age>.9 || now-p.time>.18){',
                   'reset:\n    ledge=(LedgeHold){0};',
                   'else {hops=(HopWindow){0};follower=(FollowState){0};'):
        s=once(s,anchor,anchor+'thicket_clear(&thicket);')
    s=once(s,'    if(move==TRAVEL_LAND)runout_repeat=0;', '''    /* Native playback can overwrite both HP and position with an old
       ground snapshot. Only the fresh, independently corroborated local
       sample is ever committed. The old tuple is evidence, not a target. */
    bool replay=false;
    if(move!=TRAVEL_NONE || contact || align || runout || action==GU_TRAVEL ||
       trip.armed || trip.airborne || trip.landed || trip.settling || resumed)
        thicket_clear(&thicket);
    else replay=thicket_replay(&thicket,epoch,p,now,action,pos,before,
        follower.good>=3 && !follower.bridge && !follower.paused &&
        now>=follower.matched_at && now-follower.matched_at<.20,corroborated,ground_agrees);
    if(replay)restore=true;
    if(move==TRAVEL_LAND)runout_repeat=0;''')
    s=once(s,'        if(deck==LEDGE_RECOVER){','''        if(replay){
            /* Require two successive live owner observations, including
               the previous slot in this same versioned publication. */
            uint32_t safe=before;
            if(middle.serial && middle.serial+1u==p.serial && middle.id==p.id &&
               middle.health>=p.health && middle.health<=before &&
               before-p.health<=240 && p.time>middle.time && p.time-middle.time<.15 &&
               separation(middle.pos,p.pos)<300.f+6600.f*(p.time-middle.time))
                safe=middle.health;
            if(safe<before && word(info+0x370)==before && word(en+0x1428)==info &&
               !(word(en+0x7420)&255))
                memcpy((void*)(0x10000000000ull+info+0x370),&safe,sizeof safe);
            if(trace && (pos[2]>-11500.f || p.pos[2]>-11500.f))
                host->log("[thicket] approach %u old %.1f %.1f %.1f current %.1f %.1f %.1f\\n",
                          p.serial,pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2]);
            if(trace)host->log("[thicket] replay %u gap %.1f hp %u limit %u owner %u age %.4f\\n",
                               p.serial,initial,before,safe,p.health,now-p.time);
        }
        if(deck==LEDGE_RECOVER){''')
    # A call from the game's own newly elected monster owner still needs
    # the publisher role in this two-client addon. Native packets are untouched.
    for signature in (
        "static void share_track(uint32_t en,uint32_t info){",
        "static void share_receipt(uint32_t en,uint32_t info){",
        "static void send_number(Number n,uint16_t id,const char *kind,const float center[3]){",
        "static void share_effects(uint32_t en,uint32_t info){"
    ):
        s=once(s,signature,signature+"\n    if(!thicket_publication_allowed())return;")
    s=once(s,"if(confirmed && !(word(en+0x7420)&255))return;",
        "if(confirmed && (!thicket_publication_allowed() || !(word(en+0x7420)&255)))return;")
    s=once(s,'static GuestHandler native_collision;', '''#include "thicket_pump.h"
static GuestHandler native_collision;''')
    s=once(s,'    native_collision(cpu);','''    native_collision(cpu);
    thicket_pump(false);''')
    s=once(s,'    take_numbers();\n    Number list', '''    thicket_pump(true);
    Number list''')
    s=once(s,'    local_init();','''    local_init();
    if(trace)host->log("[thicket] collision receipts and ground history active\\n");''')
    from thicket_relock_build import integrate as relock
    from thicket_flight_build import integrate as recover_departure
    return recover_departure(relock(s))

def draw(s):
    return once(s,'    if(!update_recap(now))return;',
                '    Recap recap={0};\n    if(!thicket_snapshot(now,&recap))return;')

def module(key='sync',write=False):
    from field import ROOT
    baseline=prior(key)
    previous=json.loads((BASE/'Meadow/Installed.json').read_text(encoding='utf-8-sig'))
    require(baseline==previous['builds'][key]['module'],'Different base module')
    if key!='sync':
        require(not write,'Only the sync module is rebuilt')
        return baseline
    original=ROOT/baseline['folder']
    source=original/'hud_src'
    target=ROOT/'thicket-view-sync'
    for name,pin in SOURCES.items():
        require(file_hash(source/name)==pin,'Different input '+name)
    generated={name:fn((source/name).read_text()) for name,fn in [('combat.h',combat),('hud.c',draw)]}
    def inventory(root):
        return {p.relative_to(root).as_posix():file_hash(p)
                for sub in ['hud_src','engine_modules'] for p in (root/sub).rglob('*')
                if p.is_file() and p.name not in (*generated,*HEADERS,'CircularHUD.dll')}
    def verify(path):
        for name,data in generated.items():
            require((path/'hud_src'/name).read_text()==data,'Unexpected generated '+name)
        for header in HEADERS:
            require(file_hash(HERE/header)==file_hash(path/'hud_src'/header),'Changed '+header)
        require(inventory(original)==inventory(path),'Unrelated module file changed')
        require(file_hash(path/DLL)==file_hash(path/'hud_src/CircularHUD.dll')!=baseline['dll'],
                'Module output mismatch')
        blob=(path/DLL).read_bytes()
        for tag in (b'[thicket] collision',b'[thicket] replay',b'[thicket] approach',b'[thicket] interrupted-land',b'[thicket] relock',b'[thicket] cart hold',b'[thicket] resumed',b'[flight-retry]',b'[verdant]'):
            require(tag in blob,'Incomplete paired module')
    if write:
        if target.exists():raise FileExistsError(target)
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-thicket-') as d:
            trial=Path(d)/'stage'
            for sub in ['hud_src','engine_modules']:
                shutil.copytree(original/sub,trial/sub,ignore=shutil.ignore_patterns('*.dll'))
            work=trial/'hud_src'
            for name,body in generated.items():(work/name).write_text(body)
            for name in HEADERS:shutil.copyfile(HERE/name,work/name)
            subprocess.run(['wsl.exe','--cd',str(work),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
            shutil.copyfile(work/'CircularHUD.dll',trial/DLL)
            verify(trial)
            shutil.copytree(trial,target)
    verify(target)
    return dict(folder=target.name,source=SOURCES,headers={name:file_hash(HERE/name) for name in HEADERS},
                dll=file_hash(target/DLL),original=baseline['dll'],stream=file_hash(target/MODULE/'frontier.bin'),
                extension=baseline['extension'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',action='store_true')
    print(json.dumps(module(write=parser.parse_args().build),indent=2))
