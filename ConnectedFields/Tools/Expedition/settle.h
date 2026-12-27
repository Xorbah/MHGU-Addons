/* Between the first ground reading and TRAVEL_LAND, native travel can
   keep pushing the guest along the old flight vector. Only consume a new,
   independently observed pair of ground positions. This helper cannot
   advance a flight, authorize a rewind or change HP. */
static bool settle_site(int route,const float v[3]){
    switch(route){
    case ROUTE_NATIVE:   return near_gate(v,12750,-45,-3350,850,200);
    case ROUTE_BOUNDARY: return near_gate(v,7476,-50,-531,300,110);
    case ROUTE_PARALLEL: return near_gate(v,7558,-82,61,250,90);
    case ROUTE_NORTH:    return near_gate(v,8054,-97,-1335,250,95);
    default:             return false;
    }
}

static bool settle_history(const FlightHistory *path,FieldSample p,FieldSample prev,int route){
    unsigned delta=p.serial-prev.serial,hp=p.health;
    FieldSample tip=path->path[p.serial%FLIGHT_SAMPLES];
    FieldSample prior=path->path[prev.serial%FLIGHT_SAMPLES];
    if(tip.serial!=p.serial || tip.time!=p.time || tip.health!=hp || tip.id!=p.id ||
       prior.serial!=prev.serial || prior.time!=prev.time || prior.health!=hp || prior.id!=p.id ||
       !(separation(tip.pos,p.pos)<.01f && separation(prev.pos,prior.pos)<.01f))return false;
    if(delta==2){
        FieldSample mid=path->path[(p.serial-1)%FLIGHT_SAMPLES];
        if(mid.serial!=p.serial-1 || mid.id!=p.id || mid.health!=hp ||
           !(prev.time<mid.time && mid.time<p.time && settle_site(route,mid.pos) &&
             separation(prev.pos,mid.pos)<=65.f && separation(mid.pos,p.pos)<=65.f))return false;
    }
    return true;
}

static bool settle_ready(const Migration *before,const Migration *after,
                        const FlightHistory *path,uint32_t epoch,FieldSample p,
                        double now,unsigned action,uint32_t hp,
                        bool on_path,bool owner_agrees){
    FieldSample prev=before->last;
    unsigned delta=p.serial-prev.serial;
    if(!on_path || !owner_agrees || action!=GU_TRAVEL ||
       !epoch || path->epoch!=epoch || !path->actor || !path->info ||
       !hp || hp>99999 || p.id>=10000 || hp!=p.health || hp!=prev.health ||
       p.id!=prev.id || !prev.serial || !p.serial || !delta || delta>2 ||
       !before->airborne || !before->settling || before->landed || before->high<3 ||
       !after->airborne || after->landed || after->settling!=before->settling ||
       before->stable<1 || before->stable>2 || after->stable!=before->stable+1 ||
       !(now>=p.time && now-p.time<=.050 && now>=before->settling &&
         now-before->settling<=.120 && p.time>prev.time && p.time-prev.time<=.085))
        return false;
    int route=area_two_launch(before->ground.pos);
    if((route==ROUTE_NATIVE && !near_gate(before->ground.pos,32100,790,-13000,4500,600)) ||
       !settle_site(route,prev.pos) || !settle_site(route,p.pos) ||
       !(separation(prev.pos,p.pos)<=65.f && fabsf(prev.pos[1]-p.pos[1])<=35.f))return false;
    return after->last.serial==p.serial && after->last.time==p.time &&
           separation(p.pos,after->last.pos)<.01f && settle_history(path,p,prev,route);
}

static bool settle_step(const Migration *before,const Migration *after,
                        const FlightHistory *path,uint32_t epoch,FieldSample p,
                        double now,unsigned action,const float pos[3],uint32_t hp,
                        bool on_path,bool owner_agrees){
    if(!settle_ready(before,after,path,epoch,p,now,action,hp,on_path,owner_agrees))return false;
    float horizontal=hypotf(pos[0]-p.pos[0],pos[2]-p.pos[2]);
    return horizontal>32.f && horizontal<=450.f && fabsf(pos[1]-p.pos[1])<=100.f;
}
