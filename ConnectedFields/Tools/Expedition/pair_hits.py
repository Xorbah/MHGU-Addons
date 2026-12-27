"""Compile owner-confirmed numbers into the two-player night HUD only."""
from pathlib import Path


def integrate(source):
    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)

    # Keep the existing gauge and hit packets on the port's same auxiliary link.
    first = source.index('static bool (*connected)(void)')
    end = source.index('static SRWLOCK state_lock', first)
    link = source[first:end]
    change(link, '')
    marker = 'static void emit_hit('
    hits=Path(__file__).with_name('pair_hits.h').read_text()
    for header in ('receipt.h','pair_receipt.h'):
        hits=hits.replace(f'#include "{header}"',Path(__file__).with_name(header).read_text())
    local=Path(__file__).with_name('local_pair.h').read_text()
    local=local.replace('#include "quest_guard.h"',Path(__file__).with_name('quest_guard.h').read_text().rstrip())
    local=local.replace('#include "echo.h"',Path(__file__).with_name('echo.h').read_text())
    loss=Path(__file__).with_name('pair_loss.h').read_text()
    loss=loss.replace('#include "stall_credit.h"',Path(__file__).with_name('stall_credit.h').read_text())
    change(marker, link + hits + '\n' +
           Path(__file__).with_name('loss.h').read_text() + '\n' +
           loss + '\n' +
           Path(__file__).with_name('pair_track.h').read_text() + '\n' +
           Path(__file__).with_name('replica.h').read_text() + '\n' +
           Path(__file__).with_name('migration.h').read_text() + '\n' +
           Path(__file__).with_name('arrivals.h').read_text() + '\n' +
           Path(__file__).with_name('ground_hold.h').read_text() + '\n' +
           Path(__file__).with_name('rollback.h').read_text() + '\n' +
           Path(__file__).with_name('hop.h').read_text() + '\n' +
           Path(__file__).with_name('glide.h').read_text() + '\n' +
           Path(__file__).with_name('touchdown.h').read_text() + '\n' +
           Path(__file__).with_name('settle.h').read_text() + '\n' +
           Path(__file__).with_name('runout.h').read_text() + '\n' +
           Path(__file__).with_name('ledge.h').read_text() + '\n' +
           Path(__file__).with_name('ascent.h').read_text() + '\n' +
           local + '\n' + marker)
    change('    if(!show_damage||amount<=0||amount>99999)return;', '''    if(amount<=0||amount>99999)return;
    unsigned id=word(status+0x1b6)&65535;
    bool confirmed=id<10000 && (word(en+0x1054)&255)==1 && field_link();
    if(confirmed && !(word(en+0x7420)&255))return;
    if(!confirmed&&!show_damage)return;''')
    change('    AcquireSRWLockExclusive(&combat_lock);\n    unsigned used=0;', '''    if(confirmed){record_number(n,status,id);send_number(n,(uint16_t)id,kind,center);}
    if(show_damage)queue_number(n,kind);
}
static void queue_number(Number n,const char *kind){
    uint32_t en=n.target;
    int amount=n.amount,tone=n.tone;
    AcquireSRWLockExclusive(&combat_lock);
    unsigned used=0;''')
    change('    native_hits_init();', '''    pair_mode=getenv("MHGU_FIELD_PAIR")!=NULL;
    local_init();
    native_hits_init();''')
    change('    receive(buf,len);', '    receive(buf,len);\n    accept_number(buf,len);\n    receive_receipt(buf,len);\n    receive_track(buf,len);')
    change('    if(pending_report&&show_status)share_effects(p.en,p.info);',
           '    observe_loss(p.en,p.info,pending_report!=NULL);\n    if(pending_report){if(!local_page||!publisher)share_track(p.en,p.info);share_receipt(p.en,p.info);}\n    if(pending_report&&show_status)share_effects(p.en,p.info);')
    # Native collision can restore an older follower transform. Re-read the
    # actor list after it returns. Only one pass can spend the movement budget.
    change('    native_collision(cpu);', '''    native_collision(cpu);
    if(local_page){
        uint32_t se=word(0x1a51fe0),actors[10];
        if(connected_hunt() && se && guest(se+0x1c,actors,sizeof actors)){
            if(publisher)local_after_collision(actors);
            else local_follow(actors);
        }
        else {hops=(HopWindow){0};follower=(FollowState){0};echo_clear(&echoes);forget_trip(&trip);rollback_clear(&history);}
    }''')
    change('    Number list[MAX_HITS];', '    take_numbers();\n    Number list[MAX_HITS];')
    return source

def integrate_shader(source):
    """Reserve pearl grey for HP changes with no accepted hunter hit."""
    amber='    if(hud.pad.x==2.)face=mix(vec3(1.,.92,.53),vec3(1.,.33,.08),smoothstep(-8.,9.,p.y));'
    assert source.count(amber)==1 and 'hud.pad.x==3.' not in source
    marker='void main(){'
    assert source.count(marker)==1
    source=source.replace(marker,Path(__file__).with_name('recap.frag').read_text()+'\n'+marker+'\n    if(hud.pad.y>4.5){damageRecap();return;}')
    arrow='    vec2 v=p-location(hud.gauge.xy);'
    assert source.count(arrow)==1
    source=source.replace(arrow,Path(__file__).with_name('glide.frag').read_text()+arrow)
    return source.replace(amber,amber+'\n    if(hud.pad.x==3.)face=mix(vec3(1.),vec3(.66,.71,.79),smoothstep(-8.,9.,p.y));')


def integrate_chart(source):
    """Use an owner marker only on the paired night build."""
    marker = 'static void chart(VkCommandBuffer'
    position = 'if(guest(en+0x40,m,sizeof m))break;'
    assert source.count(marker) == source.count(position) == 1
    source = source.replace(marker, 'static bool night_marker(uint32_t en,uint32_t info,float *marker);\n' + marker)
    assert source.count('    stream_close();') == 1
    source = source.replace('    stream_close();', '    local_close();\n    stream_close();')
    marker='#include "combat.h"'
    call='    draw_numbers(cmd,w,h,scale);'
    assert source.count(marker)==source.count(call)==1
    source=source.replace(marker,marker+'\n'+Path(__file__).with_name('recap_draw.h').read_text())
    source=source.replace(call,call+'\n    if(field_items)draw_recap(cmd,w,h,scale,margin);')
    declaration='m[3]={-500000,0,0};'
    assert source.count(declaration)==source.count('.pad={angle,4}')==1
    source=source.replace(declaration,declaration+'\n    bool local_target=false;')
    source=source.replace('.pad={angle,4}', '.pad={angle,local_target?4.25f:4.f}')
    return source.replace(position, 'if(guest(en+0x40,m,sizeof m)){local_target=night_marker(en,info,m);break;}')
