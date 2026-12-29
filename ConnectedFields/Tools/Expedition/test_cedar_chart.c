/* Measured 5 -> 2 touchdown on the paired Hazel run. The actor is already
   grounded while the party marker still points at the final high sample. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "replica.h"
#ifdef NDEBUG
#error Enable assertions for the touchdown replay
#endif
enum {GU_TRAVEL=0x6402, FIELD_TRACK_TAG=0x054448cf, ROUTE_NATIVE=0};
typedef struct {bool airborne; double settling,landed; FieldSample last,ground; unsigned high,stable;} Migration;
typedef struct {uint32_t seq,health,id,area,tag,reserved;float pos[3];} FieldTrack;
#include "glide.h"
#include "cedar_flight.h"
/* Mirror the native deck predicate. Other destinations are intentionally
   unsupported. The departure check independently restricts the origin. */
static bool near_gate(const float v[3],float x,float y,float z,float r,float h){
    return fabsf(v[1]-y)<=h && hypotf(v[0]-x,v[2]-z)<=r;
}
static int area_two_launch(const float v[3]){return v[0]<21000.f?1:ROUTE_NATIVE;}
static bool settle_site(int route,const float v[3]){
    return route==ROUTE_NATIVE && near_gate(v,12750,-45,-3350,850,200);
}
static bool valid_track(const FieldTrack *p){
    if(p->tag!=FIELD_TRACK_TAG||!p->seq||p->id>=10000||p->area!=1||p->reserved||p->health>99999)return false;
    for(int i=0;i<3;i++)if(!(fabsf(p->pos[i])<150000.f))return false;
    return true;
}
#include "cedar_chart.h"
static const FieldSample run[]={
    {6606,1335,0,{13129.92f,9815.96f,-3533.68f},1993900.609623},
    {6607,1335,0,{12804.79f,-6.69f,-3388.51f},1993900.642803},
    {6608,1335,0,{12797.04f,-6.69f,-3385.06f},1993900.675672}
};
static const float actor[][3]={{0},{12808.48f,-7.32f,-3390.16f},{12800.75f,-7.32f,-3386.71f}};
static void test(unsigned tick,int edit){
    uint32_t epoch=1993679013u,hp=1335,action=GU_TRAVEL;
    FieldSample p=run[tick];
    FlightHistory path={0};
    for(unsigned i=0;i<=tick;i++)flight_note(&path,epoch,15,29,run[i],action);
    Migration trip={.airborne=true,.high=54,.last=p,.stable=tick,
        .ground={.pos={32758.55f,826.7f,-12297.59f}},.settling=run[1].time+.00634};
    FieldTrack marker={.tag=FIELD_TRACK_TAG,.seq=1895,.health=hp,.area=1};
    memcpy(marker.pos,run[0].pos,sizeof marker.pos);
    float status[3];
    memcpy(status,actor[tick],sizeof status);
    double now=p.time+(tick==1?.00634:.00609);
    double age=now-(run[0].time+.009),receipt=.12;
    bool found=flight_seen(&path,epoch,p,now,now-age,marker.pos),owner=true;
    assert(found);
    switch(edit){
    case 1:epoch++;break;
    case 2:trip.last.serial--;break;
    case 3:trip.ground.pos[0]-=9000.f;break;
    case 4:trip.airborne=false;break;
    case 5:trip.landed=now;break;
    case 6:trip.settling=now-.2;break;
    case 7:trip.stable=3;break;
    case 8:trip.high=2;break;
    case 9:age=.19;break;
    case 10:receipt=.46;break;
    case 11:marker.seq=0;break;
    case 12:marker.health--;break;
    case 13:marker.pos[0]+=2.f;break;
    case 14:marker.id++;break;
    case 15:marker.area++;break;
    case 16:marker.pos[2]=NAN;break;
    case 17:owner=false;break;
    case 18:found=false;break;
    case 19:hp=0;break;
    case 20:hp--;break;
    case 21:action=0;break;
    case 22:path.actor=0;break;
    case 23:path.info=0;break;
    case 24:status[1]+=16.f;break;
    case 25:status[0]=NAN;break;
    case 26:path.path[6606%FLIGHT_SAMPLES].serial--;break;
    case 27:path.path[6607%FLIGHT_SAMPLES].health--;break;
    case 28:path.path[p.serial%FLIGHT_SAMPLES].time+=.01;break;
    case 29:now=p.time+.060;break;
    case 30:now=p.time-.001;break;
    case 31:age=-.001;break;
    case 32:receipt=NAN;break;
    case 33:path.path[6606%FLIGHT_SAMPLES].time=now;break;
    case 34:trip.stable=0;break;
    case 35:trip.ground.pos[2]+=4600.f;break;
    case 36:trip.settling=now+.001;break;
    }
    Migration prev=trip;
    FlightHistory history=path;
    bool ok=cedar_touch(&trip,&path,epoch,p,marker,now,age,receipt,action,actor[tick],status,hp,found,owner);
    assert(!memcmp(&prev,&trip,sizeof trip) && !memcmp(&history,&path,sizeof path));
    assert(ok==(edit==0));
    if(ok){
        double frame=tick==1?1993900.654921:1993900.687150;
        ChartPose c={run[0],epoch,100,200,action};
        assert(!pose_current(c,100,200,epoch,0,hp,frame,actor[tick]));
        c.sample=p;
        assert(pose_current(c,100,200,epoch,0,hp,frame,actor[tick]));
        assert(!pose_current(c,100,200,epoch,0,hp,frame+.1,actor[tick]));
        assert(!pose_current(c,100,200,epoch,0,hp-1,frame,actor[tick]));
        assert(separation(actor[tick],c.sample.pos)<4.2f);
    }
}
int main(void){
    for(unsigned i=1;i<=2;i++)for(int k=0;k<=36;k++)test(i,k);
    puts("2 touchdowns, 72 vetoes, unchanged travel history");
    return 0;
}
