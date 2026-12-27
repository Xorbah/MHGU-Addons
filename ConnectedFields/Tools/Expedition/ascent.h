/* Only the first vertical step of a verified departure. The normal
   direction, corridor and second-rise checks still own flight entry. */
static bool takeoff_step(const Migration *prior,const Migration *next,
                         const FlightHistory *trail,uint32_t epoch,FieldSample p,
                         double now,unsigned action,const float native[3],
                         uint32_t hp,bool on_path,bool owner_agrees){
    FieldSample a=prior->last;
    if(!epoch || trail->epoch!=epoch || !trail->actor || !trail->info ||
       !on_path || !owner_agrees || action!=GU_TRAVEL || !hp || hp!=p.health ||
       !p.serial || !a.serial || a.serial+1!=p.serial || a.id!=p.id || a.health!=hp ||
       prior->armed<3 || prior->airborne || prior->settling || prior->landed ||
       prior->rising || next->rising!=1 || next->armed!=prior->armed+1 ||
       next->airborne || next->settling || next->landed || next->last.serial!=p.serial ||
       !(now>=p.time && now-p.time<=.05 && p.time-a.time>=.015 && p.time-a.time<=.08))
        return false;
    FieldSample b=trail->path[a.serial%FLIGHT_SAMPLES];
    FieldSample c=trail->path[p.serial%FLIGHT_SAMPLES];
    float dy=p.pos[1]-a.pos[1];
    return b.serial==a.serial && c.serial==p.serial && b.id==a.id && c.id==p.id &&
        b.health==hp && c.health==hp && b.time==a.time && c.time==p.time &&
        separation(b.pos,a.pos)<.01f && separation(c.pos,p.pos)<.01f &&
        dy>=335.f && dy<=365.f && hypotf(p.pos[0]-a.pos[0],p.pos[2]-a.pos[2])<=4.f &&
        separation(native,a.pos)<=65.f;
}

/* One bounded retry at the 30 Hz publication boundary. Never predict a
   position, wait on the renderer or spin while holding any lock. */
static bool retry_flight(const Migration *m,FieldSample p,unsigned action,
                         uint32_t epoch,uint32_t previous_epoch,double now,uint32_t tried){
    return action==GU_TRAVEL && m->airborne && !m->settling && !m->landed &&
        epoch && previous_epoch==epoch && p.serial && p.serial!=tried &&
        p.serial==m->last.serial && p.time==m->last.time && p.id==m->last.id &&
        p.health && p.health==m->last.health && separation(p.pos,m->last.pos)<.01f &&
        now-p.time>=.029 && now-p.time<=.041;
}
