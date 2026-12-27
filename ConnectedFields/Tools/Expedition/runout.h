/* After contact the old travel motion can continue despite a steady host.
   Corrections use the latest host position, never a projected destination.
   A write cannot extend either deadline or confirm a landing. */
static bool parallel_residual(int route,const float pos[3],FieldSample p){
    if(route!=ROUTE_PARALLEL)return false;
    float x=pos[0]-p.pos[0],z=pos[2]-p.pos[2],y=pos[1]-p.pos[1];
    /* Parallel approach runs west and slightly south in field coordinates.
       Do not accept a high guest off this approach or below the landing. */
    return x< -30.f && z>0.f && fabsf(z+.296f*x)<30.f &&
           hypotf(x,z)>32.f && hypotf(x,z)<=240.f && y>100.f && y<=330.f;
}

static int landing_runout(const Migration *before,const Migration *after,
                          const FlightHistory *path,uint32_t epoch,FieldSample p,
                          double now,unsigned action,const float pos[3],uint32_t hp,
                          bool corroborated,bool on_path,bool owner_agrees,uint32_t repeated){
    if(before->settling){
        int route=area_two_launch(before->ground.pos);
        return parallel_residual(route,pos,p) &&
            settle_ready(before,after,path,epoch,p,now,action,hp,on_path,owner_agrees);
    }
    if(!before->landed || before->departed || after->landed!=before->landed ||
       after->departed || before->airborne || after->airborne || before->armed ||
       after->armed || !corroborated || !owner_agrees || action!=GU_TRAVEL ||
       !epoch || path->epoch!=epoch || !path->actor || !path->info ||
       !p.serial || p.id>=10000 || !hp || hp>99999 || hp!=p.health ||
       !(now>=p.time && now-p.time<=.060 && now>=before->landed))return 0;
    FieldSample land=before->ground,prev=before->last;
    if(!land.serial || !prev.serial || land.id!=p.id || prev.id!=p.id ||
       land.health!=hp || prev.health!=hp || land.time>prev.time ||
       (int32_t)(prev.serial-land.serial)<0 || after->last.serial!=p.serial ||
       after->last.time!=p.time || !(separation(p.pos,after->last.pos)<.01f))return 0;
    int route=ROUTE_NATIVE;
    while(route<=ROUTE_NORTH && !settle_site(route,land.pos))++route;
    if(route>ROUTE_NORTH || now-before->landed>(route==ROUTE_PARALLEL?1.25:.250) ||
       !settle_site(route,p.pos) || !settle_site(route,prev.pos) ||
       !(separation(p.pos,land.pos)<=140.f && separation(p.pos,prev.pos)<=65.f &&
         fabsf(p.pos[1]-prev.pos[1])<=35.f))return 0;
    unsigned delta=p.serial-prev.serial;
    if(!delta){
        if(repeated==p.serial || p.time!=prev.time || !(separation(prev.pos,p.pos)<.01f))return 0;
    }else if(delta>2 || !(p.time>prev.time && p.time-prev.time<=.100))return 0;
    if(!settle_history(path,p,prev,route))return 0;
    float xz=hypotf(pos[0]-p.pos[0],pos[2]-p.pos[2]);
    return ((xz>32.f && xz<=450.f && fabsf(pos[1]-p.pos[1])<=100.f) ||
            parallel_residual(route,pos,p)) ? 2 : 0;
}
