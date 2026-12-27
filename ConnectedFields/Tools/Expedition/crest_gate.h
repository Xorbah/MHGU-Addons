/* The guest can miss just the vertical step on the Area 5 departure.
   Validate both owner publications on a private copy of Migration. Only
   the current sample may reach the existing TRAVEL_AIR commit. */
static bool crest_departure(Migration *m,const FlightHistory *trail,uint32_t epoch,
                            FieldSample middle,FieldSample p,double now,unsigned action,
                            const float pos[3],uint32_t hp,bool matched,bool on_path,bool owner){
    FieldSample a=m->last,g=m->ground;
    if(!matched || !owner || !on_path || action!=GU_TRAVEL || !hp || hp!=p.health ||
       !epoch || epoch!=trail->epoch || !trail->actor || !trail->info ||
       m->armed<10 || m->rising || m->airborne || m->settling || m->landed ||
       !g.serial || g.id!=p.id || g.health!=hp || !near_gate(g.pos,32100,790,-13000,4500,600) ||
       !a.serial || !middle.serial || !p.serial || a.serial+1!=middle.serial ||
       middle.serial+1!=p.serial || a.id!=p.id || middle.id!=p.id ||
       a.health!=hp || middle.health!=hp)return false;
    if(!(now>=p.time && now-p.time<=.050 && now-middle.time<=.090 &&
         now>=m->contact && now-m->contact<=.12 && g.time<a.time &&
         middle.time-a.time>=.015 && middle.time-a.time<=.080 &&
         p.time-middle.time>=.015 && p.time-middle.time<=.080 &&
         p.time-a.time<=.120 && separation(a.pos,g.pos)<=320.f &&
         separation(a.pos,pos)<=65.f))return false;
    FieldSample samples[3]={a,middle,p};
    for(unsigned i=0;i<3;i++){
        FieldSample s=samples[i],h=trail->path[s.serial%FLIGHT_SAMPLES];
        if(h.serial!=s.serial || h.time!=s.time || h.health!=hp || h.id!=p.id ||
           !(separation(s.pos,h.pos)<.01f))return false;
    }
    float rise=middle.pos[1]-a.pos[1],dy=p.pos[1]-middle.pos[1];
    float vx=12750.f-a.pos[0],vz=-3350.f-a.pos[2],length=hypotf(vx,vz);
    float dx=p.pos[0]-middle.pos[0],dz=p.pos[2]-middle.pos[2];
    if(!(rise>=335.f && rise<=365.f && dy>=300.f && dy<=490.f &&
         hypotf(middle.pos[0]-a.pos[0],middle.pos[2]-a.pos[2])<=4.f &&
         vx*dx+vz*dz>=250.f*length && hypotf(dx,dz)<=500.f &&
         fabsf(vx*dz-vz*dx)<=45.f*length))return false;
    Migration trial=*m;
    /* No historical marker agreement is invented. Keep the existing last
       contact and require current live evidence for the actual second rise. */
    if(field_travel(&trial,middle,now,action,pos,false,false)!=TRAVEL_NONE ||
       trial.rising!=1 || trial.airborne || trial.last.serial!=middle.serial ||
       field_travel(&trial,p,now,action,pos,matched,on_path)!=TRAVEL_AIR ||
       !trial.airborne || trial.last.serial!=p.serial)return false;
    *m=trial;
    return true;
}
