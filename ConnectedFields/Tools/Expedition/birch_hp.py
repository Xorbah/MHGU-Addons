"""Insert read-only guest diagnostics and a one-draw chart guard into Alder."""

def _one(s,a,b):
    if s.count(a)!=1:
        raise ValueError(f'expected one anchor, got {s.count(a)}: {a!r}')
    return s.replace(a,b)

def integrate(source):
    """Return generated code. Copy birch_chart.h alongside the other HUD headers."""
    if 'birch_chart.h' in source or '#include "alder_hook.h"' not in source:
        raise ValueError('expected an unmodified Alder guest observer')
    s=source
    a='static bool night_marker(uint32_t en,uint32_t info,float *marker){'
    s=_one(s,a,'#include "birch_chart.h"\n'+a)
    a='''        if(pose_current(c,en,info,epoch,packet.id,hp,now,native)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }'''
    s=_one(s,a,a+'''
    if(!publisher && hp && packet.health){
        if(trace)birch_watch("chart",en,info,hp);
        if(birch_display(c,packet,en,info,hp,now,native,use)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }''')
    for a,phase,args in (
        ('    native_apply(cpu);','apply','p.en,p.info'),
        ('    native_collision(cpu);','collision','0,0'),
    ):
        s=_one(s,a,f'    if(trace)birch_watch("{phase}-in",{args},0);\n'+a+
               f'\n    if(trace)birch_watch("{phase}-out",{args},0);')
    a='            else local_follow(actors);'
    s=_one(s,a,'''            else {
                if(trace)birch_watch("follow-in",0,0,0);
                local_follow(actors);
                if(trace)birch_watch("follow-out",0,0,0);
            }''')
    return s
