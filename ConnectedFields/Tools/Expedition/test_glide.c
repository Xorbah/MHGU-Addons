/* Game-thread handoff and drop recovery. No Windows or GPU dependencies. */
#ifdef NDEBUG
#error Checks require assertions
#endif
#include <assert.h>
#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include "replica.h"
#include "migration.h"
#include "hop.h"
#include "glide.h"

int main(void){
    FieldSample a={7898,1112,7,{33158,1017.94f,-13416}, 1.0};
    FieldSample b={7899,1112,7,{33167,1022.45f,-13305},1.06};
    FieldSample p={7900,1112,7,{33175.73f,748.36f,-13203.55f},1.101};
    float guest[]={33170.f,1023.53f,-13262.f};
    /* Recorded Y and final XZ. Recreate a missed, level approach with
       illustrative timing and intermediate XZ, absent in the old trace. */
    HopWindow w={0};
    const double now=1.12;
    FollowState follow={.previous=a,.good=3,.last=1.04,.matched_at=1.04};
    bool ready=follow.good>=3 && !follow.paused && !follow.recovering && !follow.bridge &&
               now>=follow.matched_at && now-follow.matched_at<=.09;
    assert(ready);
    Migration trip={0};
    uint32_t hp=p.health;
    float applied[]={guest[0],guest[1],guest[2]};
    assert(migration(&trip,p,1.12,7943,guest,true,true)==TRAVEL_NONE);
    assert(follow_sample(&follow,p,1.12,7,applied,&hp,true));
    assert(applied[1]-p.pos[1]>100.f && hp==1112);
    float y=applied[1];
    assert(!hop_height(&w,a,p,1.12,guest,1112,true,true,7943,&y));
    FieldSample origin=hop_origin(a,b,p);
    assert(origin.serial==7899);
    /* A previously matched guest may still be outside the 90 ms window. */
    assert(!hop_height(&w,origin,p,now,guest,1112,now-1.02<=.09,true,7943,&y));
    assert(hop_height(&w,origin,p,now,guest,1112,ready,true,7943,&y)==HOP_EDGE);
    assert(y==p.pos[1]);
    assert(!hop_height(&w,origin,p,1.12,guest,1113,true,true,7943,&y));
    assert(!hop_height(&w,origin,p,1.12,guest,1112,true,true,GU_TRAVEL,&y));
    assert(!hop_height(&w,origin,p,1.12,guest,1112,true,false,7943,&y));
    assert(!hop_height(&w,origin,p,1.16,guest,1112,true,true,7943,&y));
    FieldSample wrong=b;
    wrong.id++;assert(hop_origin(a,wrong,p).serial==a.serial);
    wrong=b;wrong.health--;assert(hop_origin(a,wrong,p).serial==a.serial);
    wrong=b;wrong.pos[1]+=60;assert(hop_origin(a,wrong,p).serial==a.serial);
    wrong=b;wrong.time+=.08;assert(hop_origin(a,wrong,p).serial==a.serial);
    wrong=b;wrong.serial--;assert(hop_origin(a,wrong,p).serial==a.serial);
    wrong=b;wrong.pos[2]=NAN;assert(hop_origin(a,wrong,p).serial==a.serial);
    wrong=b;wrong.pos[0]+=400;assert(hop_origin(a,wrong,p).serial==a.serial);
    ChartPose pose={p,9,123,456,7943};
    assert(pose_current(pose,123,456,9,7,1112,1.12,guest));
    assert(!pose_current(pose,123,456,9,7,1112,1.20,guest));
    assert(!pose_current(pose,123,456,9,7,1112,1.10,guest));
    assert(!pose_current(pose,124,456,9,7,1112,1.12,guest));
    assert(!pose_current(pose,123,457,9,7,1112,1.12,guest));
    assert(!pose_current(pose,123,456,8,7,1112,1.12,guest));
    assert(!pose_current(pose,123,456,9,8,1112,1.12,guest));
    assert(!pose_current(pose,123,456,9,7,1113,1.12,guest));
    assert(!pose_current(pose,123,456,9,7,0,1.12,guest));
    guest[1]+=400;assert(!pose_current(pose,123,456,9,7,1112,1.12,guest));
    guest[1]=NAN;assert(!pose_current(pose,123,456,9,7,1112,1.12,guest));
    /* Glide 13761-13764. Heights and offsets are from the first live
       hunt. The test places the lateral error along X. */
    const float heights[]={754.71f,960.71f,1037.34f,1102.44f,1159.27f};
    const float restore[]={754.02f,747.41f,742.74f,738.25f};
    const float offset[]={135.99f,110.19f,108.95f,108.84f};
    HopWindow rise={0};
    FieldSample prev={13760,1119,7,{32000,heights[0],-13000},2.};
    for(int i=0;i<4;i++){
        FieldSample next=prev;
        next.serial++;
        next.time+=1./30;
        next.pos[1]=heights[i+1];
        float animated[]={32000+offset[i],restore[i],-13000};
        if(i==1){
            HopWindow reject=rise;
            assert(!hop_height(&reject,prev,next,next.time+.012,animated,1119,true,true,7943,&y));
            reject=rise;
            assert(!hop_height(&reject,prev,next,next.time+.012,animated,1119,true,false,7682,&y));
            reject=rise;
            assert(!hop_height(&reject,prev,next,next.time+.012,animated,1120,true,true,7682,&y));
            reject=rise;
            float wrong_level[]={32000,820,-13000};
            assert(!hop_height(&reject,prev,next,next.time+.012,wrong_level,1119,true,true,7682,&y));
        }
        assert(hop_height(&rise,prev,next,next.time+.012,animated,1119,true,true,7682,&y)
               ==(i?HOP_CLIMB:HOP_EDGE));
        assert(y==next.pos[1]);
        prev=next;
    }
    assert(rise.repeats==3);
    /* Exact 5-to-2 ascent before the guest lost contact on update 5646.
       The last packet describes 5643, well behind the current position. */
    FieldSample air[]={
        {5643,1285,7,{31329.16f,2703.16f,-11783.33f},51.522},
        {5644,1285,7,{30990.11f,3039.76f,-11630.46f},51.547},
        {5645,1285,7,{30599.88f,3417.55f,-11454.52f},51.581},
        {5646,1285,7,{30172.92f,3819.09f,-11262.03f},51.618}
    };
    FlightHistory path={0};
    for(int i=0;i<4;i++)flight_note(&path,17,123,456,air[i],GU_TRAVEL);
    FieldSample cur=air[3];
    const float *marker=air[0].pos;
    assert(separation(cur.pos,marker)>1500 && separation(air[2].pos,marker)>320);
    assert(flight_seen(&path,17,cur,51.634,51.55,marker));
    assert(!flight_seen(&path,17,cur,51.73,51.55,marker));
    assert(!flight_seen(&path,17,cur,51.634,51.45,marker));
    assert(!flight_seen(&path,18,cur,51.634,51.55,marker));
    float off[]={31331.16f,2703.16f,-11783.33f};
    assert(!flight_seen(&path,17,cur,51.634,51.55,off));
    Migration t={.last=cur,.airborne=true};
    assert(flight_repeat(&t,cur,GU_TRAVEL,51.66,1285,true,0));
    assert(!flight_repeat(&t,cur,GU_TRAVEL,51.66,1285,true,5646));
    assert(!flight_repeat(&t,cur,GU_TRAVEL,51.68,1285,true,0));
    assert(!flight_repeat(&t,cur,GU_TRAVEL,51.66,1284,true,0));
    assert(!flight_repeat(&t,cur,GU_TRAVEL,51.66,1285,false,0));
    t.settling=51.63;
    assert(!flight_repeat(&t,cur,GU_TRAVEL,51.66,1285,true,0));
    flight_note(&path,17,124,456,cur,GU_TRAVEL);
    assert(!flight_seen(&path,17,cur,51.634,51.55,marker));
    flight_note(&path,17,124,456,cur,7682);
    assert(!flight_seen(&path,17,cur,51.634,51.62,cur.pos));
    puts("Chart, jump, climb, matching flight history and bounded repeat tests passed");
}
