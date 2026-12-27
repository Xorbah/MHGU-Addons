/* The only permitted delay is an already established high valley arc.
   Keeping identity during a late tick does not refresh contact or write. */
static bool valley_high(const Migration *m,const FlightHistory *trail,uint32_t epoch,
                        FieldSample p,double now,unsigned action,bool owner){
    FieldSample a=m->last,g=m->ground;
    return owner && action==GU_TRAVEL && epoch && epoch==trail->epoch &&
        trail->actor && trail->info && m->airborne && !m->settling && !m->landed &&
        m->high>=3 && m->armed>=4 && a.serial && g.serial && p.serial &&
        p.health && p.id==a.id && p.id==g.id && p.health==a.health && p.health==g.health &&
        near_gate(g.pos,13520,-95,-3655,115,65) &&
        a.pos[1]>=7600.f && a.pos[1]<=10000.f && p.pos[1]>=7600.f && p.pos[1]<=10000.f &&
        now>=m->contact && now-m->contact<=.650 && now>=a.time && now-a.time<=.650 &&
        now>=p.time && now-p.time<=.320 && p.time>=a.time &&
        (uint32_t)(p.serial-a.serial)<FLIGHT_SAMPLES;
}

/* Require the entire high-altitude sequence, including a measured long
   publication interval. Current marker and local owner evidence are both
   mandatory. This exception affects only the two usual timing cutoffs.
   field_travel retains its speed, trajectory, action, HP and landing checks. */
static bool valley_resume(const Migration *m,const FlightHistory *trail,uint32_t epoch,
                          FieldSample p,double now,unsigned action,uint32_t hp,
                          bool direct,bool on_path,bool owner){
    FieldSample a=m->last;
    if(!direct || !on_path || hp!=p.health ||
       !valley_high(m,trail,epoch,p,now,action,owner) ||
       !(now-p.time<=.050 && p.time-a.time>.215 && p.time-a.time<=.600))return false;
    float vx=-m->ground.pos[0],vz=2358.f-m->ground.pos[2],length=hypotf(vx,vz);
    FieldSample b=a;
    unsigned pauses=0;
    for(uint32_t j=0;j<=p.serial-a.serial;j++){
        FieldSample s=trail->path[(a.serial+j)%FLIGHT_SAMPLES];
        if(s.serial!=a.serial+j || s.id!=p.id || s.health!=hp ||
           !(s.pos[1]>=7600.f && s.pos[1]<=10000.f))return false;
        if(!j){
            if(s.time!=a.time || !(separation(a.pos,s.pos)<.01f))return false;
            continue;
        }
        double dt=s.time-b.time;
        float dx=s.pos[0]-b.pos[0],dz=s.pos[2]-b.pos[2];
        if(!(dt>=.012 && dt<=.300 && fabsf(s.pos[1]-b.pos[1])<=450.f &&
             vx*dx+vz*dz>=1900.f*dt*length && hypotf(dx,dz)<=7000.f*dt &&
             fabsf(vx*dz-vz*dx)<=32.f*length))return false;
        if(dt>.215)pauses++;
        b=s;
    }
    return pauses==1 && b.time==p.time && separation(b.pos,p.pos)<.01f;
}
