/* Four observed Great Maccao routes from Area 2, quest 10106 only.
   All three boundary routes have discontinuous drops. The valley has a continuous
   descent. A flight cannot change its destination after leaving the ground. */
enum { ROUTE_NATIVE, ROUTE_BOUNDARY, ROUTE_VALLEY, ROUTE_PARALLEL, ROUTE_NORTH };

static bool near_gate(const float v[3],float x,float y,float z,float r,float h){
    return fabsf(v[1]-y)<=h && hypotf(v[0]-x,v[2]-z)<=r;
}

static int area_two_launch(const float v[3]){
    if(near_gate(v,16100,-90,-5000,280,110))return ROUTE_NORTH;
    if(near_gate(v,14980,-71,-3386,300,110))return ROUTE_BOUNDARY;
    if(near_gate(v,15131,-113,-2179,250,100))return ROUTE_PARALLEL;
    if(near_gate(v,13030,-46,-3142,450,140) ||
       near_gate(v,13205,506,-2492,450,150) ||
       near_gate(v,12862,372,-1431,300,110))return ROUTE_VALLEY;
    return ROUTE_NATIVE;
}

static int field_travel(Migration *m,FieldSample p,double now,unsigned action,
                        const float pos[3],bool matched,bool agree){
    FieldSample prev=m->last;
    if(m->landed){
        /* Never let the preceding flight swallow a new departure. */
        if(m->departed && action==GU_TRAVEL && matched && agree &&
           separation(pos,p.pos)<300.f && area_two_launch(p.pos) &&
           prev.id==p.id && p.time>prev.time && p.time-prev.time<.25 &&
           (int32_t)(p.serial-prev.serial)>0 && separation(prev.pos,p.pos)<500.f)
            forget_trip(m);
        else return migration(m,p,now,action,pos,matched,agree);
    }
    int route=area_two_launch(m->armed?m->ground.pos:p.pos);
    if(!route)return migration(m,p,now,action,pos,matched,agree);
    if(!p.serial || !p.health || p.health>99999 || p.id>=10000 ||
       !(now>=p.time && now-p.time<=.180))return forget_trip(m);
    for(int j=0;j<3;j++)if(!(fabsf(p.pos[j])<150000.f && fabsf(pos[j])<150000.f))
        return forget_trip(m);
    if(now-p.time>.090)return TRAVEL_NONE;
    if(!m->armed){
        if(action!=GU_TRAVEL || !matched || !agree || separation(pos,p.pos)>300.f)
            return forget_trip(m);
        *m=(Migration){.last=p,.ground=p,.contact=now,.first=now,.armed=1};
        return TRAVEL_NONE;
    }
    double dt=p.time-prev.time;
    if(p.id!=prev.id || p.health!=prev.health || !(now>=m->first && now-m->first<=7.))
        return forget_trip(m);
    if((int32_t)(p.serial-prev.serial)<=0)return TRAVEL_NONE;
    if(!(dt>0 && dt<=.215 && now>=m->contact && now-m->contact<=.24))
        return forget_trip(m);
    if(agree)m->contact=now;
    m->last=p;
    bool parallel=route==ROUTE_PARALLEL;
    bool north=route==ROUTE_NORTH;
    bool boundary=route==ROUTE_BOUNDARY || parallel || north;
    const float *base=m->ground.pos;
    float vx=(north?8054.f:parallel?7558.f:boundary?7476.f:0.f)-base[0];
    float vz=(north?-1335.f:parallel?61.f:boundary?-531.f:2358.f)-base[2];
    float ax=p.pos[0]-base[0],az=p.pos[2]-base[2],rise=p.pos[1]-base[1];
    float dx=p.pos[0]-prev.pos[0],dz=p.pos[2]-prev.pos[2],dy=p.pos[1]-prev.pos[1];
    float length=hypotf(vx,vz),along=(vx*ax+vz*az)/length;
    float span=separation(p.pos,prev.pos);
    if(hypotf(dx,dz)>250.f+8000.f*dt || rise>11500.f ||
       along< -180.f || along>length+850.f || vx*dx+vz*dz< -180.f*length ||
       fabsf(vx*az-vz*ax)>520.f*length)return forget_trip(m);
    if(!m->airborne){
        if(action!=GU_TRAVEL || now-m->first>2.5 || span>450.f+18000.f*dt)
            return forget_trip(m);
        ++m->armed;
        if(dy>35.f)++m->rising;else m->rising=0;
        if(m->armed<4 || m->rising<2 || rise<650.f || along<90.f)return TRAVEL_NONE;
        m->airborne=true;
    }
    bool ground=north?near_gate(p.pos,8054,-97,-1335,250,95):
                parallel?near_gate(p.pos,7558,-82,61,250,90):
                boundary?near_gate(p.pos,7476,-50,-531,300,110):
                         near_gate(p.pos,0,-318,2358,850,130);
    if(m->settling || ground){
        if(!ground || m->high<3 || !prev.serial)return forget_trip(m);
        if(!m->settling){
            if(boundary ? dy>=-6000.f : (dy>=0 || dy< -2200.f || span>450.f+18000.f*dt))
                return forget_trip(m);
            m->settling=now;m->stable=1;
            return TRAVEL_NONE;
        }
        if(now-m->settling>.6 || span>220.f)return forget_trip(m);
        if(++m->stable<3 || now-m->settling<.065 || !agree)return TRAVEL_NONE;
        *m=(Migration){.last=p,.ground=p,.contact=now,.landed=now};
        return TRAVEL_LAND;
    }
    if(action!=GU_TRAVEL || span>450.f+18000.f*dt ||
       (boundary && (dy< -150.f || rise<0.f)) ||
       (!boundary && p.pos[1]< -180.f))return forget_trip(m);
    if(rise>6000.f)++m->high;
    return agree?TRAVEL_AIR:TRAVEL_NONE;
}
