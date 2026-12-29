/* Generated offline by approaches.py. No game, ownership or HP operations.
   A waypoint is a steering target. Never teleport to it or to join_s.
   join_s is in the original 52 or 21 array even when running in reverse. */
#ifndef TRAVEL_JOIN_H
#define TRAVEL_JOIN_H
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include "travel_floor_v2.h"
typedef struct {
    int16_t y4, gx250, gz250;
    uint16_t next_plus_one, station;
} TravelCell;

/* TABLES */

typedef struct {
    float x0,x1,z0,z1,y,gx,gz,tx,ty,tz;
    unsigned station,area;
} TravelEdgeCell;
static const TravelEdgeCell travel_edges[] = {
/* EDGES */
};

static bool travel_cell_waypoint(const TravelCell *cells,int nx,int nz,int x0,int z0,
                                const TravelPoint *road,const float p[3],
                                float waypoint[3],float *join_s){
    float x=p[0]-x0, z=p[2]-z0;
    if(!(x>=0.f && z>=0.f && x<=100.f*(nx-1) && z<=100.f*(nz-1)))return false;
    int ix=(int)((x+50.f)*.01f),iz=(int)((z+50.f)*.01f),idx=iz*nx+ix;
    const TravelCell *c=cells+idx;
    if(!c->next_plus_one)return false;
    float floor_y=c->y4*.25f+((x-ix*100.f)*c->gx250+(z-iz*100.f)*c->gz250)*.004f;
    if(!(fabsf(p[1]-floor_y)<=18.f))return false;
    int next=c->next_plus_one-1;
    const TravelPoint *q=road+c->station;
    float tx,ty,tz;
    if(next==idx){
        tx=q->x;ty=q->y;tz=q->z;
    }else{
        tx=(float)(x0+(next%nx)*100);ty=cells[next].y4*.25f;tz=(float)(z0+(next/nx)*100);
    }
    float dx=tx-p[0],dz=tz-p[2],r=hypotf(dx,dz);
    if(!(r<=213.f && fabsf(ty-p[1])<=20.f+.46f*r))return false;
    waypoint[0]=tx;waypoint[1]=ty;waypoint[2]=tz;
    *join_s=q->s;
    return true;
}

static bool travel_join(unsigned area,const float p[3],unsigned goal,float waypoint[3],float *join_s){
    if(!p || !waypoint || !join_s)return false;
    if((area==5 && (goal==2 || goal==4)) || (area==1 && goal==2)){
        for(unsigned j=0;j<sizeof travel_edges/sizeof *travel_edges;j++){
            const TravelEdgeCell *q=travel_edges+j;
            if(area!=q->area)continue;
            if(!(p[0]>=q->x0 && p[0]<q->x1 && p[2]>=q->z0 && p[2]<q->z1))continue;
            float y=q->y+q->gx*(p[0]-.5f*(q->x0+q->x1))+q->gz*(p[2]-.5f*(q->z0+q->z1));
            float d=hypotf(q->tx-p[0],q->tz-p[2]);
            if(!(fabsf(y-p[1])<=18.f && d<=213.f && fabsf(q->ty-p[1])<=20.f+.46f*d))return false;
            waypoint[0]=q->tx;waypoint[1]=q->ty;waypoint[2]=q->tz;
            *join_s=(area==5 ? travel_52 : travel_21)[q->station].s;
            return true;
        }
    }
/* SELECT */
    return false;
}
#endif
