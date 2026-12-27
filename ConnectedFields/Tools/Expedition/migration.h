/* Jurassic Frontier 10106. The owner launches in 0x6402, crosses the
   joined field above the scenery and drops to a separate landing. Only
   same-PC samples may supply transforms. Never copy actions or HP. */
enum { TRAVEL_NONE, TRAVEL_AIR, TRAVEL_LAND, TRAVEL_REWIND, GU_TRAVEL=0x6402 };
typedef struct {
    FieldSample last,ground;
    double contact,first,landed,settling;
    unsigned armed,rising,high,stable;
    bool airborne,departed;
} Migration;

static int forget_trip(Migration *m){
    *m=(Migration){0};
    return TRAVEL_NONE;
}

static int migration(Migration *m,FieldSample p,double now,unsigned action,
                     const float pos[3],bool matched,bool agree){
    double age=now-p.time;
    if(!p.health || p.health>99999 || !p.serial || p.id>=10000 ||
       !(age>=0. && age<=.18))return forget_trip(m);
    for(int j=0;j<3;j++)if(!(fabsf(p.pos[j])<150000.f && fabsf(pos[j])<150000.f))
        return forget_trip(m);
    FieldSample prev=m->last;
    if(prev.serial && (int32_t)(p.serial-prev.serial)<=0)return TRAVEL_NONE;
    double dt=p.time-prev.time;
    float gap=separation(p.pos,pos),dy=p.pos[1]-prev.pos[1];
    float distance=separation(p.pos,prev.pos);
    if(prev.serial && (prev.id!=p.id || !(dt>0. && dt<(m->landed?1.:.25))))return forget_trip(m);
    if(agree)m->contact=now;
    if(!m->contact || !(now>=m->contact && now-m->contact<=.24))return forget_trip(m);
    m->last=p;
    if(m->landed){
        /* Native playback can reapply the departure up to a minute later.
           Only undo discontinuities while the SAME owner's path remains
           continuous. A new departure has to qualify from the ground. */
        if(now-m->landed>105. || distance>300.f+6600.f*dt ||
           fabsf(p.pos[1]-m->ground.pos[1])>1700.f)return forget_trip(m);
        if(action!=GU_TRAVEL)m->departed=true;
        if(m->departed && action==GU_TRAVEL && matched && agree && gap<300.f){
            m->landed=0;m->departed=false;
        }else{
            if(agree && (gap>950.f || fabsf(pos[1]-p.pos[1])>600.f))return TRAVEL_REWIND;
            return TRAVEL_NONE;
        }
    }
    if(!m->airborne){
        if(action!=GU_TRAVEL)return forget_trip(m);
        if(!m->armed){
            /* Only the measured Jurassic Frontier 5 -> 2 route. New maps
               need their own observed action, corridor and landing. */
            if(!matched || !agree || gap>500.f ||
               hypotf(p.pos[0]-32100.f,p.pos[2]+13000.f)>4500.f ||
               fabsf(p.pos[1]-790.f)>600.f)return forget_trip(m);
            m->first=now;m->ground=p;m->armed=1;
            return TRAVEL_NONE;
        }
        if(now-m->first>3. || distance>500.f+23000.f*dt)return forget_trip(m);
        ++m->armed;
        if(dy>35.f)++m->rising;else m->rising=0;
        if(m->armed<4 || m->rising<2 || p.pos[1]-m->ground.pos[1]<380.f)return TRAVEL_NONE;
        m->airborne=true;
    }
    if(now-m->first>8.)return forget_trip(m);
    float rise=p.pos[1]-m->ground.pos[1];
    float dx=p.pos[0]-prev.pos[0],dz=p.pos[2]-prev.pos[2];
    if(hypotf(dx,dz)>500.f+21000.f*dt || rise>15000.f)return forget_trip(m);
    float vx=12750.f-m->ground.pos[0],vz=-3350.f-m->ground.pos[2];
    float ax=p.pos[0]-m->ground.pos[0],az=p.pos[2]-m->ground.pos[2];
    float length=hypotf(vx,vz);
    float along=(vx*ax+vz*az)/length;
    if(along< -400.f || along>length+1200.f || fabsf(vx*az-vz*ax)>1300.f*length ||
       vx*dx+vz*dz< -400.f*length)return forget_trip(m);
    if(m->settling || (m->high>=3 && dy< -2000.f)){
        float x=p.pos[0]-m->ground.pos[0],z=p.pos[2]-m->ground.pos[2];
        if(fabsf(p.pos[1]+45.f)>240.f || hypotf(p.pos[0]-12750.f,p.pos[2]+3350.f)>1000.f ||
           fabsf(rise)>1600.f || hypotf(x,z)<4000.f || hypotf(x,z)>60000.f)
            return forget_trip(m);
        /* The initial drop is discontinuous. Wait at the end of the arc
           for several real, nearby ground readings. No line through the wall. */
        if(!m->settling){m->settling=now;m->stable=1;return TRAVEL_NONE;}
        if(now-m->settling>.6 || distance>350.f)return forget_trip(m);
        if(++m->stable<3 || now-m->settling<.065 || !agree)return TRAVEL_NONE;
        m->ground=p;m->landed=now;m->armed=m->rising=m->high=m->stable=0;
        m->settling=0.;m->airborne=false;
        return TRAVEL_LAND;
    }
    if(action!=GU_TRAVEL || distance>500.f+23000.f*dt || rise<0.)return forget_trip(m);
    if(rise>2600.f)++m->high;
    return TRAVEL_AIR;
}
