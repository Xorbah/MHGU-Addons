/* A native replay just before takeoff can put an already matched guest
   briefly outside FOLLOW_FAR. Keep only the prior identity, never move at
   that range. The normal five-sample bridge must qualify from scratch. */
static bool ground_hold(FollowState *s,FieldSample p,double now,unsigned action,
                        const float pos[3],uint32_t hp,bool corroborated){
    FieldSample prev=s->previous;
    if(!corroborated || action==GU_TRAVEL || !p.serial || !prev.serial ||
       !hp || hp>99999 || p.health!=hp || prev.health!=hp ||
       p.id>=10000 || p.id!=prev.id || !s->matched_at ||
       !(now>=s->matched_at && now-s->matched_at<=.55 &&
         now>=p.time && now-p.time<=.09) ||
       !(s->good>=3 || (s->paused && !s->bridge)))return false;
    float distance=separation(pos,p.pos);
    if(!(distance>=FOLLOW_FAR && distance<4000.f &&
         fabsf(pos[1]-p.pos[1])<300.f &&
         fabsf(p.pos[1]-790.f)<=600.f &&
         hypotf(p.pos[0]-32100.f,p.pos[2]+13000.f)<4500.f &&
         hypotf(pos[0]-32100.f,pos[2]+13000.f)<4500.f))return false;
    if(p.serial==prev.serial)
        return s->paused && p.time==prev.time && separation(p.pos,prev.pos)<.01f;
    if((int32_t)(p.serial-prev.serial)<0 || !(p.time>prev.time &&
       p.time-prev.time<=.125 && separation(prev.pos,p.pos)<100.f))return false;
    pause_follow(s,now);
    s->previous=p;
    return true;
}
