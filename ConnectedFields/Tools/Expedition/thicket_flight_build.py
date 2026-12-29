"""Apply verified edits to the follower for the interrupted 5 to 2 flight."""
def integrate(s):
    def insert(old,new):
        nonlocal s
        if s.count(old)!=1:
            raise ValueError('Unexpected source at '+old[:65])
        s=s.replace(old,new)
    if '#include "thicket_flight.h"' in s:
        raise ValueError('Already transformed')
    anchor='static ThicketHistory thicket;'
    insert(anchor,anchor+'\n#include "thicket_flight.h"\nstatic ThicketFlight departure;')
    for anchor in ('if(bound_actor!=en||bound_info!=info){','if(epoch!=bound_epoch){',
                   'reset:\n    ledge=(LedgeHold){0};','else {hops=(HopWindow){0};follower=(FollowState){0};'):
        insert(anchor,anchor+'tf_clear(&departure);')
    anchor='bool identified=latest_track.tag==FIELD_TRACK_TAG && latest_track.id==id && latest_track.health;'
    insert(anchor,anchor+'\n    FieldTrack departure_marker=latest_track; /* under track_lock */')
    anchor='if(!live || receipt_age>.9 || now-p.time>.18){'
    insert(anchor,anchor+'''
        bool had_departure=departure.pause>0.;
        if(tf_interrupt(&departure,epoch,en,info,p,action,now,
                live && receipt_age<=.9 && marker_age<.30 &&
                departure_marker.health==p.health && tf_origin(departure_marker.pos),owner_agrees)
           && !had_departure && trace)
            host->log("[thicket] interrupted-lift %u epoch %u age %.4f\\n",p.serial,epoch,now-p.time);
        ''')
    anchor='    if(trace && (runout || (approach.landed && !approach.departed &&'
    insert(anchor,'''    bool recovered_departure=false;
    if(move!=TRAVEL_NONE || contact || align || runout || trip.airborne || trip.landed ||
       trip.settling || deck!=LEDGE_IDLE)tf_clear(&departure);
    else if(tf_step(&departure,epoch,en,info,p,action,now,pos,before,departure_marker,marker_age,
                    owner_agrees,trip.armed && follower.good>=3 && !follower.paused &&
                    !follower.bridge && !follower.recovering && now>=follower.matched_at &&
                    now-follower.matched_at<.25)){
        /* Route proof is consumed. Use the unmodified current-pose commit
           and its final actor/ownership/HP checks. No replay HP path. */
        recovered_departure=true;
        move=TRAVEL_LAND;
        forget_trip(&trip);
    }
'''+anchor)
    anchor='        commit_pose(en,info,epoch,p,action);\n        if(replay){'
    insert(anchor,'''        commit_pose(en,info,epoch,p,action);
        if(trace && recovered_departure)
            host->log("[thicket] interrupted-land %u epoch %u marker %u at %.2f %.2f %.2f hp %u\\n",
                      p.serial,epoch,departure_marker.seq,p.pos[0],p.pos[1],p.pos[2],before);
        if(replay){''')
    return s
