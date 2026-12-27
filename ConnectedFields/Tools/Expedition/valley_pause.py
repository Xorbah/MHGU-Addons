"""Optional follow-up to Crest. Access to old source is read-only."""
from crest_gate import HERE, arrivals


def gates():
    old=arrivals()
    name='static int field_travel('
    params='const float pos[3],bool matched,bool agree){'
    timing='!(dt>0 && dt<=.215 && now>=m->contact && now-m->contact<=.24)'
    if any(old.count(k)!=1 for k in (name,params,timing)):
        raise ValueError('Unexpected migration policy')
    return (old.replace(name,'static int valley_travel(')
        .replace(params,params[:-2]+',bool timing_proven){')
        .replace(timing,'!(dt>0 && now>=m->contact && ((dt<=.215 && now-m->contact<=.24) ||\n'
                        '           (timing_proven && dt<=.600 && now-m->contact<=.650)))')
        +'''

static int field_travel(Migration *m,FieldSample p,double now,unsigned action,
                        const float pos[3],bool matched,bool agree){
    return valley_travel(m,p,now,action,pos,matched,agree,false);
}''')


def integrate(combat: str) -> str:
    """Apply only to the assembled Crest source, including the stored-step handoff."""
    old=arrivals()
    anchor=(HERE/'crest_gate.h').read_text().strip()
    policy=(HERE/'valley_pause.h').read_text().strip()
    stale='        if(!trip.landed || now-trip.last.time>=1.)forget_trip(&trip);'
    hold='''        bool keep=live && receipt_age<=.9 && now-p.time>.18 &&
            valley_high(&trip,&trail,epoch,p,now,action,owner_agrees);
        if(!keep && (!trip.landed || now-trip.last.time>=1.))forget_trip(&trip);
        if(trace && keep)host->log("[valley-hold] %u last %u age %.5f\\n",
                                  p.serial,trip.last.serial,now-p.time);'''
    use='''    int move=crest ? TRAVEL_AIR : deck==LEDGE_RECOVER ? TRAVEL_REWIND : field_travel(&trip,p,now,action,pos,resumed || (follower.good>=3 &&
        now-follower.matched_at<.25),flight_match);'''
    substitute='''    bool valley=deck==LEDGE_IDLE && !resumed && !crest &&
        valley_resume(&trip,&trail,epoch,p,now,action,before,corroborated,on_path,owner_agrees);
    int move=crest ? TRAVEL_AIR : deck==LEDGE_RECOVER ? TRAVEL_REWIND : valley_travel(&trip,p,now,action,pos,resumed || (follower.good>=3 &&
        now-follower.matched_at<.25),flight_match,valley);
    if(trace && valley)host->log("[valley-resume] %u last %u dt %.5f age %.5f move %d\\n",
        p.serial,approach.last.serial,p.time-approach.last.time,now-p.time,move);'''
    if any(combat.count(k)!=1 for k in (old,anchor,stale,use)) or 'valley_resume(' in combat:
        raise ValueError('Expected unmodified Crest departure logic')
    return (combat.replace(old,gates()).replace(anchor,policy+'\n\n'+anchor)
            .replace(stale,hold).replace(use,substitute))
