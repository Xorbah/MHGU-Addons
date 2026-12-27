/* The final travel step can drop almost 10,000 units at once. Mirror the
   verified collision pose on the first available tick, without granting
   a landing, a rewind window, or authority to change health or actions. */
static bool first_contact(const Migration *before,const Migration *after,
                          const FlightHistory *path,uint32_t epoch,FieldSample p,
                          double now,unsigned action,const float pos[3],uint32_t hp,
                          bool on_path,bool owner_agrees){
    if(!on_path || !owner_agrees || action!=GU_TRAVEL || !epoch || path->epoch!=epoch ||
       !path->actor || !path->info || !p.serial || p.id>=10000 || !hp || hp>99999 ||
       hp!=p.health || hp!=before->last.health || p.id!=before->last.id ||
       !before->airborne || before->settling || before->landed || before->high<3 ||
       !after->airborne || !after->settling || after->stable!=1 || after->landed ||
       after->last.serial!=p.serial || after->last.time!=p.time ||
       !(now>=p.time && now-p.time<=.050 && now==after->settling))return false;
    unsigned steps=p.serial-before->last.serial;
    if(!steps || steps>3 || !(p.time>before->last.time && p.time-before->last.time<=.14))
        return false;
    int route=area_two_launch(before->ground.pos);
    if(route==ROUTE_BOUNDARY){
        if(!near_gate(p.pos,7476,-50,-531,300,110))return false;
    }else if(route==ROUTE_PARALLEL){
        if(!near_gate(p.pos,7558,-82,61,250,90))return false;
    }else if(route==ROUTE_NORTH){
        if(!near_gate(p.pos,8054,-97,-1335,250,95))return false;
    }else if(route!=ROUTE_NATIVE ||
             !near_gate(before->ground.pos,32100,790,-13000,4500,600) ||
             !near_gate(p.pos,12750,-45,-3350,850,200))return false;
    /* Require contiguous, recent evidence of the steep drop on the same
       local path. A slow party point alone cannot establish touchdown. */
    FieldSample tip=path->path[p.serial%FLIGHT_SAMPLES];
    if(tip.serial!=p.serial || tip.id!=p.id || tip.health!=hp || tip.time!=p.time ||
       !(separation(tip.pos,p.pos)<.01f && separation(after->last.pos,p.pos)<.01f))return false;
    FieldSample high=path->path[(p.serial-1)%FLIGHT_SAMPLES];
    FieldSample prior=path->path[(p.serial-2)%FLIGHT_SAMPLES];
    if(high.serial+1!=p.serial || prior.serial+1!=high.serial || !prior.serial ||
       high.id!=p.id || prior.id!=p.id || high.health!=hp || prior.health!=hp ||
       !(prior.time<high.time && high.time<p.time && p.time-prior.time<=.14 &&
         p.time-high.time<=.085 && high.pos[1]-p.pos[1]>8000.f &&
         prior.pos[1]-p.pos[1]>8000.f && fabsf(high.pos[1]-prior.pos[1])<550.f &&
         separation(prior.pos,high.pos)<1150.f &&
         hypotf(high.pos[0]-p.pos[0],high.pos[2]-p.pos[2])<1100.f))return false;
    FieldSample last=path->path[before->last.serial%FLIGHT_SAMPLES];
    return last.serial==before->last.serial && last.id==p.id && last.health==hp &&
        last.time==before->last.time && separation(last.pos,before->last.pos)<.01f &&
        last.pos[1]-p.pos[1]>8000.f && pos[1]-p.pos[1]>6000.f &&
        fabsf(pos[1]-high.pos[1])<2600.f &&
        hypotf(pos[0]-p.pos[0],pos[2]-p.pos[2])<1350.f;
}
