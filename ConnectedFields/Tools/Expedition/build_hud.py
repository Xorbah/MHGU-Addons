"""Compile a private variant of the workspace HUD. Leave regular play untouched."""
if __name__ != '__main__':
    raise ImportError('Run build_hud.py as a script to generate a local HUD.')
import json,shutil,subprocess
from pathlib import Path
from field import ROOMS, HERE,LAB,origins,links,NIGHT
from navigation import region_segments,chart_lines
base=HERE.parents[2]/'CircularHUD'
if not (base/'hud.c').is_file():
    raise FileNotFoundError('Keep CircularHUD and ConnectedFields side by side in the same checkout.')
build=LAB/'hud_src'
dst=LAB/'engine_modules/CircularHUD'
build.mkdir(exist_ok=True)
dst.mkdir(parents=True,exist_ok=True)
for file in ('textures.h','engine_module_api.h','build.sh'):
    shutil.copy2(base/file,build/file)
shutil.copytree(base/'minhook',build/'minhook',dirs_exist_ok=True)
def replace(s,key,val):
    assert s.count(key)==1,key
    return s.replace(key,val)
if len(ROOMS)!=12 or len(links(ROOMS))!=18:
    raise ValueError('Adapt the chart shader and stream masks to this map before building its HUD')
centres=origins[:,[0,2]].copy()
centres[0]=[-2900,9100]
centres[11]=[73700,16400]
coordinates=','.join('{%d,%d}'%tuple(v) for v in centres)
field=replace((HERE/'field.h').read_text(),'FIELD_CENTRES',coordinates)
paths=json.loads((LAB/'routes.json').read_text())['paths']
assert [tuple(r['areas']) for r in paths]==list(links(list(ROOMS)))
field=replace(field,'FIELD_SEGMENTS',region_segments(paths))+'\n'+(HERE/'pursuit.h').read_text()
source=(base/'hud.c').read_text()
source=replace(source,'if(show_damage||show_status){','{ /* Camp protection runs even with hidden combat meters. */')
source=replace(source,'#include "combat.h"',field+'\n#include "combat.h"')
source=replace(source,'draw_numbers(cmd,w,h,scale);','chart(cmd,w,h,scale,margin,slot);\n    draw_numbers(cmd,w,h,scale);')
source=replace(source,'if(y<95 && x<101 && clock_seen)', 'if(x>827 && x<1160 && y>64 && y<303 && connected_hunt()){suppress=1;}\n    else if(y<95 && x<101 && clock_seen)')
# The map replaces the stock map only while the regular item controls are shown.
source=replace(source,'static bool active,clock_seen,bars,open_bar;','static bool active,clock_seen,bars,open_bar,field_items;')
source=replace(source,'active=clock_seen=bars=open_bar=false;', 'active=clock_seen=bars=open_bar=field_items=false;')
source=replace(source,'dx=dy=0;suppress=0;', '''dx=dy=0;suppress=0;
    if(x>=930&&y>=580&&y<=695)field_items=true;''')
source=replace(source,'chart(cmd,w,h,scale,margin,slot);','if(field_items)chart(cmd,w,h,scale,margin,slot);')
source=replace(source,'x>827 && x<1160 && y>64 && y<303','x>827 && x<1280 && y>64 && y<375')
source=replace(source,'hd_read();','''hd_read();
    SYM(terrain_span,"vk_transient");
    terrain_copy=(PFN_vkCmdCopyBufferToImage)GetProcAddress(lib,"vkCmdCopyBufferToImage");
    if(terrain_copy)stream_open();''')
source=replace(source,'    hd_frame();','    stream_frame(field_nearby());\n    hd_frame();')
source=replace(source,'    hd_destroy();','    stream_close();\n    hd_destroy();')
textures=(base/'textures.h').read_text()
textures=replace(textures,'uint64_t hash;','uint64_t hash,sample;')
textures=replace(textures,'static VkImageView texture_view(', (HERE/'stream.h').read_text()+'\nstatic VkImageView texture_view(')
textures=replace(textures,'    if(!hd_on||!src||type!=', '''    if(src&&type==VK_IMAGE_VIEW_TYPE_2D&&!first&&!layer&&layers==1&&levels==b->levels&&aspect_mask==VK_IMAGE_ASPECT_COLOR_BIT){
        VkImageView full=stream_view(b,fmt,sw);
        if(full)return full;
    }
    if(!hd_on||!src||type!=''')
(build/'textures.h').write_text(textures)
combat=(base/'combat.h').read_text()
collision="""
static GuestHandler native_collision;
static void protect_camp(GuestCpu *cpu){
    if(connected_hunt()){
        record_hunters();
        uint32_t se=word(0x1a51fe0),actors[10];
        if(se && guest(se+0x1c,actors,sizeof actors))
            for(unsigned i=0;i<10;i++){
                uint32_t en=actors[i],info=en?word(en+0x1428):0;
                if(info){camp_limit(en,info);guide_turn(en,info);}
            }
    }else memset(steps,0,sizeof steps);
    native_collision(cpu);
}
"""
# The port installs partsync after hitsync. Wrap the final callback so
# partsync keeps its place in the chain and cannot replace the camp check.
key='static uint32_t wrap_register(const char *name,GuestHandler handler){'
combat=replace(combat,key,collision+key+'''
    if(!strcmp(name,"partsync:collision")){
        native_collision=handler;
        handler=protect_camp;
        host->log("[field] camp boundary attached\\n");
    }''')
if NIGHT:
    from pair_hits import integrate,integrate_chart
    combat=integrate(combat)
    source=integrate_chart(source)
(build/'hud.c').write_text(source)
(build/'combat.h').write_text(combat)
frag=(base/'PartyModules/CircularHUD/circular.frag').read_text()
chart=(HERE/'chart.frag').read_text()
nodes=(centres-[35500,3500])*[.00303,.00286]
nodes[0]=[-125,42];nodes[1]=[-106,-5]
chart=replace(chart,'MAP_NODES',','.join('vec2(%.1f,%.1f)'%tuple(v) for v in nodes))
chart=replace(chart,'MAP_LINKS',','.join('ivec2(%d,%d)'%l for l in links(list(ROOMS))))
count,segments,owners=chart_lines(nodes,paths)
chart=replace(chart,'MAP_SEGMENTS',segments)
chart=replace(chart,'MAP_OWNERS',owners)
chart=chart.replace('SEGMENT_COUNT',str(count))
frag=replace(frag,'void main(){',chart+'\nvoid main(){\n    if(hud.pad.y>3.5){mapPanel();return;}')
if NIGHT:
    from pair_hits import integrate_shader
    frag=integrate_shader(frag)
assert len(frag)<24000
# Use the same pinned compiler and include directory as the original party HUD.
subprocess.run(['wsl.exe','--cd',str(build),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
shutil.copy2(build/'CircularHUD.dll',dst/'CircularHUD.dll')
(dst/'circular.frag').write_text(frag)
print('Built',dst)
