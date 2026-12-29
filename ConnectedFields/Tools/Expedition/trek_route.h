/* Jurassic Frontier ground routes. The route coordinate measures travelled
 * distance along 5 - 4 - 2 - 1. It is never an actor coordinate. */
#ifndef CF_TREK_ROUTE_H
#define CF_TREK_ROUTE_H
#include "travel_join.h"
#define TREK_N52 (sizeof travel_52 / sizeof *travel_52)
#define TREK_N21 (sizeof travel_21 / sizeof *travel_21)
#define TREK_N (TREK_N52 + TREK_N21 - 1)
#define TREK_TWO (travel_52[TREK_N52-1].s)
#define TREK_ONE (TREK_TWO+travel_21[TREK_N21-1].s)
typedef struct {
    unsigned from,to,via;
    int direction;
    float station,finish,offset,gap,aim[3],remaining;
    bool joined,arrived;
} TrekRoute;
static bool trek_xyz(const float *p){
    return p && fabsf(p[0])<100000.f && fabsf(p[2])<100000.f && fabsf(p[1])<16000.f;
}
static float trek_dist(const float *a,const float *b){
    return hypotf(a[0]-b[0],a[2]-b[2]);
}
static TravelPoint trek_point(unsigned i){
    if(i<TREK_N52)return travel_52[i];
    TravelPoint v=travel_21[i-TREK_N52+1];v.s+=TREK_TWO;return v;
}
static void trek_sample(float at,float *v){
    unsigned a=0,b=TREK_N-1;
    while(a+1<b){unsigned m=(a+b)/2;if(trek_point(m).s<at)a=m;else b=m;}
    TravelPoint p=trek_point(a),q=trek_point(b);
    float t=fmaxf(0.f,fminf(1.f,(at-p.s)/(q.s-p.s)));
    v[0]=p.x+(q.x-p.x)*t;v[1]=p.y+(q.y-p.y)*t;v[2]=p.z+(q.z-p.z)*t;
}
static float trek_station(unsigned area){
    switch(area){case 5:return 0;case 4:return TRAVEL_4_S;case 2:return TREK_TWO;case 1:return TREK_ONE;default:return -1;}
}
/* Only admit the actual floor near the actor. Project onto nearby segments
 * each tick, never a parallel bend, a lower shelf, or an unwitnessed leg. */
static bool trek_lower_floor(float station,float offset,float upper,float y){
    /* The packed Area 1 floor has two overlapping surfaces on this
       short flat. Only the centered strip falls outside the ordinary
       slope tolerance. Keep the measured vertical error in the log. */
    return station>=45630.f && station<=46390.f && offset<=6.f &&
           fabsf(upper+338.628f)<=.10f && fabsf(y+358.628f)<=2.10f;
}
static bool trek_project(TrekRoute *r,const float p[3],bool first){
    float best=1e30f,station=0,off=0,gap=0;
    for(unsigned i=1;i<TREK_N;i++){
        TravelPoint v=trek_point(i),u=trek_point(i-1);
        if(!first && (u.s>r->station+240.f||v.s<r->station-240.f))continue;
        float dx=v.x-u.x,dz=v.z-u.z,x=p[0]-u.x,z=p[2]-u.z;
        float d=dx*dx+dz*dz;
        if(d<.01f)continue;
        float t=fminf(1.f,fmaxf(0.f,(x*dx+z*dz)/d));
        float h=p[1]-u.y-t*(v.y-u.y),e=hypotf(x-t*dx,z-t*dz);
        float at=u.s+t*(v.s-u.s);
        if(e>fminf(first?85.f:220.f,.89f*fminf(u.half_width,v.half_width)) ||
           (fabsf(h)>18.f+.38f*e && !trek_lower_floor(at,e,p[1]-h,p[1])))continue;
        float err=e*e+h*h;
        if(err<best){best=err;station=at;off=e;gap=h;}
    }
    if(best==1e30f||(!first&&fabsf(station-r->station)>160.f))return false;
    r->station=station;r->offset=off;r->gap=gap;r->joined=true;
    return true;
}
/* Check a single delayed native stride against the packed trail. A
 * straight sweep must have support along its whole length. Never bridge
 * a corner, a layer change, a stale frame or a lateral displacement.
 * The proof tool still flags every actual displacement over 160. */
static bool trek_on_bearing(const TrekRoute *r,const float a[3],const float b[3]){
    float x=r->aim[0]-a[0],z=r->aim[2]-a[2],dx=b[0]-a[0],dz=b[2]-a[2];
    return x*dx+z*dz>0 && fabsf(x*dz-z*dx)<=.25f*hypotf(x,z);
}
static bool trek_long_stride(TrekRoute *r,const float a[3],const float b[3],
                             double delay,double unspent){
    float d=trek_dist(a,b);
    if(!r->joined || r->arrived || r->offset>8.f || fabsf(r->gap)>4.f ||
       !(d>160.f && d<=288.f) || r->remaining<230.f+d || fabsf(b[1]-a[1])>55.f)return false;
    bool recenter=r->offset>6.f;
    if(recenter && (d>210.f || !trek_on_bearing(r,a,b)))return false;
    if(d>210.f){
        /* A typical 30 Hz run advances about 35 units per update and
           caps near eight strides. An identical displacement without a
           matching recent stall must still drop the steering hint. */
        double length=hypot(d,b[1]-a[1]);
        double expected=1050.*fmin(delay,8./30.);
        bool normal=delay>=.18 && delay<=.5 && fabs(expected-d)<=18.;
        if(!normal){
            if(!trek_on_bearing(r,a,b))return false;
            bool slope=delay>=.18 && delay<=.5 && fabs(expected-length)<=18.;
            bool capped=delay>.5 && delay<=.6 && d>=262.f && r->offset<=4.f;
            bool second=unspent>0 && delay>=.012 && delay<=.11 &&
                        fabs(unspent+1050.*delay-length)<=18.;
            if(!slope && !capped && !second)return false;
        }
    }
    TrekRoute projected=*r;
    projected.station+=d*r->direction;
    if(!trek_project(&projected,b,false) || projected.offset>(recenter?2.f:8.f) || fabsf(projected.gap)>4.f)return false;
    float delta=projected.station-r->station;
    if(fabsf(delta*r->direction-d)>10.f)return false;
    int probes=d>210.f?20:12;
    for(int i=0;i<=probes;i++){
        float t=(float)i/probes,q[3],p[3];
        trek_sample(r->station+t*delta,q);
        for(int k=0;k<3;k++)p[k]=a[k]+t*(b[k]-a[k]);
        if(trek_dist(q,p)>9.f || fabsf(q[1]-p[1])>5.f)return false;
    }
    *r=projected;
    return true;
}
/* A faster native jog can advance eight ordinary updates during one
 * stall. Learn only from this same run on the joined 5 to 4 leg. An
 * ordinary interval is paired with its displacement two updates later.
 * Keep the pre-existing 288-unit rule independent of this extra proof. */
typedef struct {
    double seconds[8];
    float distance[8];
    unsigned next,count;
} TrekPace;
static bool trek_pace_line(const TrekRoute *r,const float a[3],const float b[3],
                           float delta,float width){
    if(r->from!=5 || r->to!=1 || r->direction!=1 || !r->joined || r->arrived ||
       !(r->station>=850.f && delta>0 && delta<=322.f && r->station+delta<TRAVEL_4_S) ||
       !(r->remaining>=delta+230.f && r->offset<=width && fabsf(r->gap)<=1.f) ||
       !trek_xyz(a) || !trek_xyz(b) || !trek_on_bearing(r,a,b))return false;
    int n=(int)ceilf(delta/8.f);
    for(int i=0;i<=n;i++){
        float t=(float)i/n,p[3],q[3];
        for(int k=0;k<3;k++)p[k]=a[k]+t*(b[k]-a[k]);
        trek_sample(r->station+t*delta,q);
        if(!(trek_dist(q,p)<=width && fabsf(q[1]-p[1])<=1.f))return false;
    }
    return true;
}
static void trek_pace_note(TrekPace *v,const TrekRoute *r,const float a[3],const float b[3],
                           double delay){
    float d=trek_dist(a,b);
    if(!(delay>=.029 && delay<=.10 && d>=30.f && d<=122.f &&
         d>=delay*1060. && d<=delay*1260.) || !trek_pace_line(r,a,b,d,4.f)){
        *v=(TrekPace){0};return;
    }
    v->seconds[v->next]=delay;v->distance[v->next]=d;
    v->next=(v->next+1)%8;
    if(v->count<8)v->count++;
}
static bool trek_pace_stride(TrekRoute *r,const float a[3],const float b[3],
                             double delay,const TrekPace *v){
    float d=trek_dist(a,b);
    if(!(d>288.f && d<=321.f && delay>=.30 && delay<.365 && v->count==8 &&
         fabsf(b[1]-a[1])<=20.f))return false;
    double distance=0,elapsed=0;
    for(unsigned i=0;i<8;i++){distance+=v->distance[i];elapsed+=v->seconds[i];}
    if(!(elapsed>0))return false;
    double speed=distance/elapsed;
    if(!(speed>=1100. && speed<=1205. && fabs(d-speed*(8./30.))<=3.))return false;
    for(unsigned i=0;i<8;i++)
        if(!(fabs(v->distance[i]-v->seconds[i]*speed)<=2.5))return false;
    TrekRoute next=*r;
    next.station+=d;
    if(!trek_project(&next,b,false) || next.offset>2.f || fabsf(next.gap)>1.f)return false;
    float delta=next.station-r->station;
    if(!(fabsf(delta-d)<=1.f) || !trek_pace_line(r,a,b,delta,2.f))return false;
    *r=next;return true;
}
static bool trek_advance(TrekRoute *r,const float p[3]){
    if(!trek_xyz(p)||r->arrived)return false;
    if(!r->joined){
        float at,q[3];
        if(!travel_join(r->from,p,r->via,r->aim,&at))return false;
        r->station=at+((r->from==1 || (r->from==2 && r->via==1))?TREK_TWO:0.f);
        trek_sample(r->station,q);
        r->offset=trek_dist(p,q);r->gap=p[1]-q[1];
        if(r->offset>82.f || fabsf(r->gap)>42.f){
            r->remaining=r->offset+fabsf(r->finish-r->station);
            return trek_xyz(r->aim);
        }
        r->joined=true;
    }
    if(!trek_project(r,p,false))return false;
    float delta=(r->finish-r->station)*r->direction;
    float terminal[3];trek_sample(r->finish,terminal);
    float last=trek_dist(p,terminal);
    if(delta<105.f && last<=100.f && fabsf(p[1]-terminal[1])<50.f){
        r->arrived=true;r->remaining=0;
        trek_sample(r->finish,r->aim);return true;
    }
    if(delta< -90.f)return false;
    r->remaining=fmaxf(last,delta);
    /* Shorten the look ahead in bends to keep the inside line off rails. */
    float ahead=fminf(fmaxf(0.f,delta),200.f),u[3],m[3];
    for(;;){
        trek_sample(r->station+r->direction*ahead,r->aim);
        if(ahead<=155.f)break;
        trek_sample(r->station,u);trek_sample(r->station+r->direction*ahead*.5f,m);
        if(hypotf(m[0]-.5f*(u[0]+r->aim[0]),m[2]-.5f*(u[2]+r->aim[2]))<=34.f)break;
        ahead*=.68f;
    }
    /* The Area 5 lip overlaps a shelf. Bias only the steering target
       across the bend, tapering back to the original centerline at
       the endpoint. Projection and arrival still use the real path. */
    if((r->direction>0 && r->from==5) || (r->direction<0 && r->to==5)){
        float at=r->station+200.f*r->direction;
        if(at>0.f && at<850.f)
            r->aim[2]-=160.f*fminf(1.f,fminf(at/400.f,(850.f-at)/200.f));
    }
    return trek_xyz(r->aim);
}
static bool trek_plan(TrekRoute *r,unsigned from,unsigned to,const float p[3]){
    const float a=trek_station(from),b=trek_station(to);
    if(a<0||b<0||a==b||!trek_xyz(p))return false;
    *r=(TrekRoute){.from=from,.to=to,.via=from==1?2:(to==1&&from!=2)?2:to,
                   .direction=b>a?1:-1,.finish=b};
    if(trek_project(r,p,true) && (b-r->station)*r->direction<300.f)return false;
    return trek_advance(r,p)&&!r->arrived;
}
#endif
