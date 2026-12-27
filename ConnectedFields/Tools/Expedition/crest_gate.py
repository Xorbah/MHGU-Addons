"""Assemble the Summit departure follow-up in memory. No installation or launch."""
from pathlib import Path

HERE=Path(__file__).resolve().parent
GATE='near_gate(v,13520,-95,-3655,115,65)'


def arrivals():
    """Retain the valley destination, flight limits and landing checks verbatim."""
    source=(HERE/'arrivals.h').read_text().strip()
    anchor='if(near_gate(v,13030,-46,-3142,450,140) ||'
    if source.count(anchor)!=1:
        raise ValueError('Unrecognized valley entrance list')
    return source.replace(anchor,'if('+GATE+' ||\n       '+anchor[3:])


def integrate(combat: str) -> str:
    original=(HERE/'arrivals.h').read_text().strip()
    extra=(HERE/'crest_gate.h').read_text().strip()
    anchor=(HERE/'summit.h').read_text().strip()
    old='    int move=deck==LEDGE_RECOVER ? TRAVEL_REWIND : field_travel(&trip,p,now,action,pos,resumed || (follower.good>=3 &&\n        now-follower.matched_at<.25),flight_match);'
    new='''    /* The ordinary previous slot deliberately excludes travel. */
    FieldSample prior_lift=trail.path[(p.serial-1)%FLIGHT_SAMPLES];
    bool crest=deck==LEDGE_IDLE && !resumed && !follower.bridge &&
        crest_departure(&trip,&trail,epoch,prior_lift,p,now,action,pos,before,
            follower.good>=3 && now>=follower.matched_at && now-follower.matched_at<.12,
            on_path,owner_agrees);
    if(trace && crest)host->log("[crest-air] %u previous %u middle %u path %d owner %d age %.5f\\n",
        p.serial,approach.last.serial,prior_lift.serial,on_path,owner_agrees,now-p.time);
    int move=crest ? TRAVEL_AIR : deck==LEDGE_RECOVER ? TRAVEL_REWIND : field_travel(&trip,p,now,action,pos,resumed || (follower.good>=3 &&
        now-follower.matched_at<.25),flight_match);'''
    if any(combat.count(k)!=1 for k in (original,anchor,old)) or 'crest_departure(' in combat:
        raise ValueError('Expected one unmodified Summit travel policy')
    return combat.replace(original,arrivals()).replace(anchor,extra+'\n\n'+anchor).replace(old,new)
