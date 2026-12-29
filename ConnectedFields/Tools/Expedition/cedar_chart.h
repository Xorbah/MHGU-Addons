/* A high party packet can outlive the first two native ground draws.
   Only update the map cache when the actor is already on the owner's
   landing deck. This helper cannot advance the travel state. */
#ifndef MHGU_CEDAR_CHART_H
#define MHGU_CEDAR_CHART_H
static bool cedar_touch(const Migration *trip,const FlightHistory *path,uint32_t epoch,
                        FieldSample p,FieldTrack packet,double now,double marker_age,
                        double receipt_age,unsigned action,const float native[3],
                        const float status[3],uint32_t hp,bool on_path,bool owner_agrees){
    if(!on_path || !owner_agrees || action!=GU_TRAVEL || !epoch || path->epoch!=epoch ||
       !path->actor || !path->info || !trip->airborne || trip->landed ||
       !trip->settling || trip->high<3 || trip->stable<1 || trip->stable>2 ||
       p.serial<=trip->stable || p.id>=10000 || !hp || hp>99999 ||
       p.health!=hp || packet.id!=p.id || packet.health!=hp || !valid_track(&packet) ||
       !(now>=p.time && now-p.time<=.050 && now>=trip->settling &&
         now-trip->settling<=.090 && marker_age>=0. && marker_age<=.120 &&
         receipt_age>=0. && receipt_age<=.45))return false;
    if(area_two_launch(trip->ground.pos)!=ROUTE_NATIVE ||
       !near_gate(trip->ground.pos,32100,790,-13000,4500,600) ||
       !settle_site(ROUTE_NATIVE,p.pos) || !settle_site(ROUTE_NATIVE,native) ||
       !(separation(p.pos,native)<=12.f && separation(p.pos,status)<=12.f &&
         separation(native,status)<=12.f) || !larch_equal(p,trip->last))return false;

    uint32_t high=p.serial-trip->stable;
    FieldSample prev=path->path[high%FLIGHT_SAMPLES];
    if(prev.serial!=high || prev.id!=p.id || prev.health!=hp ||
       !(prev.pos[1]-p.pos[1]>8000.f && separation(packet.pos,prev.pos)<=1.f &&
         prev.time<=now-marker_age+.005 && now-prev.time<=.14 &&
         hypotf(packet.pos[0]-p.pos[0],packet.pos[2]-p.pos[2])>200.f))return false;
    for(unsigned k=1;k<=trip->stable;k++){
        FieldSample low=path->path[(high+k)%FLIGHT_SAMPLES];
        if(low.serial!=high+k || low.id!=p.id || low.health!=hp ||
           !settle_site(ROUTE_NATIVE,low.pos) ||
           !(low.time>prev.time && low.time-prev.time<=.075 &&
             (k==1 || separation(low.pos,prev.pos)<=40.f)))return false;
        prev=low;
    }
    return larch_equal(p,prev);
}
#endif
