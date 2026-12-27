/* Ridgeway's west Area 2 touchdown is reached from a small Area 5
   approach. No motion state or coordinates are written by these checks. */
static bool ridge_origin(const float pos[3]){
    return hypotf(pos[0]-32790.f,pos[2]+12280.f)<=300.f && fabsf(pos[1]-830.f)<=105.f;
}

/* Supplement only the height predicate inside summit_step. The entire
   existing launch history, owner status, guest, state, timing and vertical
   step checks are still applied by summit_step and takeoff_step. */
static bool ridge_rise(const Migration *m,FieldSample p,const float native[3]){
    FieldSample a=m->last,g=m->ground;
    float dy=p.pos[1]-a.pos[1],dx=a.pos[0]-g.pos[0],dz=a.pos[2]-g.pos[2];
    float vx=8720.f-g.pos[0],vz=-400.f-g.pos[2],length=hypotf(vx,vz);
    return dy>=380.f && dy<=390.f && ridge_origin(g.pos) && m->armed>=20 &&
           p.time-g.time>=.65 && p.time-g.time<=1.60 &&
           p.time-a.time>=.020 && p.time-a.time<=.060 &&
           separation(native,a.pos)<=15.f && fabsf(a.pos[1]-g.pos[1])<=65.f &&
           vx*dx+vz*dz>=120.f*length && vx*dx+vz*dz<=240.f*length &&
           fabsf(vx*dz-vz*dx)<=12.f*length;
}

static bool ridge_tip(const float pos[3]){
    return hypotf(pos[0]-8720.f,pos[2]+400.f)<=180.f && fabsf(pos[1]+85.f)<=90.f;
}

/* An established descent may continue beyond the original projection
   only on the measured west track. The normal corridor, motion limits,
   landing continuity and three ground confirmations remain mandatory. */
static bool ridge_tail(const Migration *m,FieldSample prev,FieldSample p,
                       double now,unsigned action,bool agree){
    FieldSample g=m->ground;
    if(!m->airborne || m->landed || m->high<3 || !agree || action!=GU_TRAVEL ||
       !g.serial || !prev.serial || !ridge_origin(g.pos) || g.id!=p.id || prev.id!=p.id ||
       g.health!=p.health || prev.health!=p.health || p.serial-prev.serial>3 ||
       !(now>=p.time && now-p.time<=.090 && p.time>prev.time && p.time-prev.time<=.120))
        return false;
    if(m->settling)return ridge_tip(prev.pos) && ridge_tip(p.pos);
    float vx=8720.f-g.pos[0],vz=-400.f-g.pos[2],length=hypotf(vx,vz);
    float ax=prev.pos[0]-g.pos[0],az=prev.pos[2]-g.pos[2];
    float dx=p.pos[0]-prev.pos[0],dz=p.pos[2]-prev.pos[2];
    float advance=(vx*dx+vz*dz)/length,remaining=length-(vx*ax+vz*az)/length;
    if(!(remaining>=80.f && remaining<=5500.f && advance>=80.f &&
         advance<=remaining+180.f && fabsf(vx*az-vz*ax)<=160.f*length &&
         fabsf(vx*(az+dz)-vz*(ax+dx))<=160.f*length &&
         fabsf(vx*dz-vz*dx)<=70.f*length &&
         prev.pos[1]>=7500.f && prev.pos[1]<=10500.f))return false;
    float drop=prev.pos[1]-p.pos[1];
    if(ridge_tip(p.pos))return drop>=7500.f && remaining<=1250.f;
    return p.pos[1]>=7500.f && drop>0.f && drop<=750.f;
}
