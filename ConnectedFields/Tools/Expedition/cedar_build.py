"""Render the paired update from Hazel without rewriting its archived source."""

def touch(source):
    def one(before, after):
        nonlocal source
        if source.count(before)!=1:
            raise ValueError('Unexpected landing code: '+before)
        source=source.replace(before,after)
    if 'cedar_chart.h' in source:
        raise ValueError('Duplicate Cedar update')
    one('#include "hazel_flight.h"','#include "cedar_flight.h"\n#include "cedar_chart.h"')
    a='    bool restore=false;\n    if(move!=TRAVEL_NONE || trip.airborne || trip.landed || action==GU_TRAVEL)'
    one(a,'''    if(move==TRAVEL_NONE && !contact && !align && !runout && !repeat &&
       deck==LEDGE_IDLE && !resumed && trip.settling &&
       cedar_touch(&trip,&trail,epoch,p,departure_marker,now,marker_age,receipt_age,
                   action,pos,status,before,on_path,owner_agrees) &&
       word(en+0x1428)==info && !(word(en+0x7420)&255) &&
       (word(en+0x1054)&255)==1 && word(info+0x370)==before &&
       (word(info+0x1b6)&65535u)==p.id && seconds()-p.time<=.050 &&
       version==local_page->version){
        commit_pose(en,info,epoch,p,action);
        if(trace)host->log("[cedar] touchdown map %u stable %u marker %u hp %u gap %.2f\\n",
            p.serial,trip.stable,departure_marker.seq,before,separation(pos,p.pos));
    }
'''+a)
    a='    if(trace)host->log("[hazel] stationary HP and third departure active\\n");'
    one(a,a+'\n    if(trace)host->log("[cedar] flight and touchdown tracking active\\n");')
    return source
