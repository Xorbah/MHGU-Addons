"""Bind a stationary HP checkpoint to the next native monster update."""

def render(source):
    def one(before, after):
        nonlocal source
        if source.count(before)!=1:
            raise ValueError('Unexpected combat callback: '+before)
        source=source.replace(before,after)
    if 'hazel_hp.h' in source:
        raise ValueError("Hazel already installed")
    one('#include "larch_flight.h"', '#include "hazel_flight.h"')
    one('#include "birch_chart.h"', '#include "birch_chart.h"\n#include "hazel_hp.h"')
    a='static void local_follow(uint32_t actors[10]){'
    one(a,a+'\n    hazel.ready=(HazelMark){0};')
    a='    if(!follower.bridge)commit_pose(en,info,epoch,p,action);'
    one(a,a+'''
    if(ready && strong && distinct && !permission && !hop && !lift && !follower.bridge &&
       before==hp && hp==p.health && !departure.pause && !larch.epoch && !relock.actor &&
       initial<=100.f && !follower.paused && !follower.recovering)
        hazel_note(en,info,epoch,p,version);''')
    a='    AlderEntry alder_hp_start=trace ? alder_hp_enter(p.en,p.info) : (AlderEntry){0};'
    one(a,'''    if(trace)birch_watch("update-in",p.en,p.info,0);
    hazel_update(p.en,p.info);
'''+a)
    a='    if(trace)host->log("[birch] paired damage settlement active\\n");'
    one(a,a+'\n    if(trace)host->log("[hazel] stationary HP and third departure active\\n");')
    a='static void camera_matrix(GuestCpu *cpu,uint32_t fn){'
    one(a,'static void birch_watch(const char *,uint32_t,uint32_t,uint32_t);\n'+a)
    a='    call_next(cpu,fn);'
    one(a,'''    static __thread uint64_t observed_view,observed_projection;
    uint64_t *last=fn==VIEW?&observed_view:&observed_projection;
    bool probe=trace && frame && *last!=*frame;
    if(probe){
        *last=*frame;
        birch_watch(fn==VIEW?"view-in":"projection-in",0,0,0);
    }
    call_next(cpu,fn);
    if(probe)birch_watch(fn==VIEW?"view-out":"projection-out",0,0,0);''')
    return source
