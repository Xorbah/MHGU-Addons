"""Optional Ridgeway approach from southern Area 2 to the existing valley landing."""
from ridge_west import policy
from valley_pause import gates


ORIGIN='''static bool ridge_valley_origin(const float p[3]){
    return hypotf(p[0]-11515.f,p[2]-1910.f)<=100.f && fabsf(p[1]-78.f)<=55.f;
}'''


def _one(source,old,new):
    if source.count(old)!=1:raise ValueError('Expected a single Ridgeway policy site')
    return source.replace(old,new)


def blocks():
    """Change only launch identification and heading. Preserve the west descent."""
    migration,step=policy()
    migration=_one(migration,'static bool ridge_origin(',ORIGIN+'\n\nstatic bool ridge_origin(')
    # The west and valley recordings share the same vertical step and
    # ground run. Resolve the heading from the actual departure site.
    migration=_one(migration,'''    float vx=8720.f-g.pos[0],vz=-400.f-g.pos[2],length=hypotf(vx,vz);
    return dy>=380.f && dy<=390.f && ridge_origin(g.pos)''',
    '''    bool valley=ridge_valley_origin(g.pos);
    float vx=(valley?0.f:8720.f)-g.pos[0],vz=(valley?2358.f:-400.f)-g.pos[2],length=hypotf(vx,vz);
    return dy>=380.f && dy<=390.f && (valley || ridge_origin(g.pos))''')
    # Do not grant the Summit-only height band to the additional site.
    step=_one(step,'    if(!parallel && !near_gate(g.pos,',
        '''    bool valley=ridge_valley_origin(g.pos);
    if(valley && !ridge_rise(prior,p,native))return false;
    if(!parallel && !valley && !near_gate(g.pos,''')
    step=_one(step,'float vx=(parallel?7558.f:12750.f)-g.pos[0],vz=(parallel?61.f:-3350.f)-g.pos[2];',
        'float vx=(valley?0.f:parallel?7558.f:12750.f)-g.pos[0],vz=(valley?2358.f:parallel?61.f:-3350.f)-g.pos[2];')
    route=_one(gates(),'if(near_gate(v,13520,-95,-3655,115,65) ||',
        'if(ridge_valley_origin(v) || near_gate(v,13520,-95,-3655,115,65) ||')
    return migration,step,route


def integrate(combat: str) -> str:
    """Apply last, after valley_pause and ridge_west. No writes or launches."""
    if 'ridge_valley_origin(' in combat:raise ValueError('Valley approach already present')
    for old,new in zip((*policy(),gates()),blocks()):combat=_one(combat,old,new)
    return combat
