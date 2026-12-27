"""Assemble the optional west Area 2 descent after valley_pause.integrate()."""
from pathlib import Path

HERE=Path(__file__).resolve().parent


def policy():
    """Return the same two policy blocks for the builder and offline tests."""
    route=(HERE/'migration.h').read_text().strip()
    rise=(HERE/'summit.h').read_text().strip()
    helper=(HERE/'ridge_west.h').read_text().strip()
    start='static int migration('
    cutoff='    if(along< -400.f || along>length+1200.f ||'
    landing='if(fabsf(p.pos[1]+45.f)>240.f || hypotf(p.pos[0]-12750.f,p.pos[2]+3350.f)>1000.f ||'
    band='dy>=368.f && dy<=375.f'
    if any(route.count(t)!=1 for t in (start,cutoff,landing)) or rise.count(band)!=1:
        raise ValueError('Unexpected prior launch or migration policy')
    route=route.replace(start,helper+'\n\n'+start)
    # A west continuation cannot turn back into the normal destination.
    route=route.replace(cutoff,'''    bool west=along>length+1200.f;
    float previous_along=(vx*(prev.pos[0]-m->ground.pos[0])+vz*(prev.pos[2]-m->ground.pos[2]))/length;
    if(along< -400.f || (!west && previous_along>length+1200.f) ||
       (west && !ridge_tail(m,prev,p,now,action,agree)) ||''')
    route=route.replace(landing,'''if((west ? !ridge_tip(p.pos) :
            (fabsf(p.pos[1]+45.f)>240.f || hypotf(p.pos[0]-12750.f,p.pos[2]+3350.f)>1000.f)) ||''')
    return route,rise.replace(band,'(('+band+') || ridge_rise(prior,p,native))')


def integrate(combat: str) -> str:
    """Apply to a valley-pause-enabled Ridgeway source string. No disk writes."""
    baseline=[(HERE/f).read_text().strip() for f in ('migration.h','summit.h')]
    if (any(combat.count(t)!=1 for t in (*baseline,'static bool valley_resume(',
            'static bool crest_departure(','summit_step(prior,next,trail,p,native)'))
            or 'ridge_tail(' in combat):
        raise ValueError('Expected Crest and valley pause on the unmodified Summit release')
    for old,new in zip(baseline,policy()):
        combat=combat.replace(old,new)
    return combat
