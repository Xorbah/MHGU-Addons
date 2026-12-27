/* Supplement the ordinary ascent height gate only. All of takeoff_step's
   identity, live path, owner, action and first-rise checks still apply.
   A higher step needs observed ground motion toward a known exit followed
   by a vertical launch. This helper cannot arm a flight or move an actor. */
static bool summit_step(const Migration *prior,const Migration *next,
                        const FlightHistory *trail,FieldSample p,const float native[3]){
    FieldSample a=prior->last,g=prior->ground;
    float dy=p.pos[1]-a.pos[1];
    if(!(dy>=368.f && dy<=375.f && prior->armed>=12 &&
         g.serial && g.serial<a.serial && g.id==p.id && g.health==p.health &&
         g.time<a.time && p.time-g.time>=.35 && p.time-g.time<2.5 &&
         next->last.time==p.time && next->last.id==p.id && next->last.health==p.health &&
         separation(next->last.pos,p.pos)<.01f && separation(native,a.pos)<=24.f &&
         separation(a.pos,g.pos)<=320.f &&
         hypotf(p.pos[0]-a.pos[0],p.pos[2]-a.pos[2])<=.25f))return false;
    bool parallel=area_two_launch(g.pos)==ROUTE_PARALLEL;
    if(!parallel && !near_gate(g.pos,32100.f,790.f,-13000.f,4500.f,600.f))return false;
    float vx=(parallel?7558.f:12750.f)-g.pos[0],vz=(parallel?61.f:-3350.f)-g.pos[2];
    float length=hypotf(vx,vz);
    /* Require two consecutive low, forward ground steps before the rise.
       Never interpolate across a missing or sideways approach. */
    for(unsigned k=2;k<=3;k++){
        FieldSample b=trail->path[(p.serial-k)%FLIGHT_SAMPLES];
        float dx=a.pos[0]-b.pos[0],dz=a.pos[2]-b.pos[2];
        if(!(b.serial && b.serial+1==a.serial && b.id==p.id && b.health==p.health &&
             b.time>g.time && a.time-b.time>=.015 && a.time-b.time<=.080 &&
             fabsf(a.pos[1]-b.pos[1])<=12.f && separation(a.pos,b.pos)<=30.f &&
             vx*dx+vz*dz>=4.f*length && fabsf(vx*dz-vz*dx)<=4.f*length))return false;
        a=b;
    }
    return true;
}
