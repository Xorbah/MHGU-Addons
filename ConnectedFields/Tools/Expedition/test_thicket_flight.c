/* Portable C11 replay. Draw-native positions are proxies for the synchronous
   publication. The release log does not store every status bit or exact
   packet arrival time. See CONVERSION.md for the flight checks. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include "thicket_flight_fixture.h"

typedef struct {uint32_t serial,health,id;float pos[3];double time;} FieldSample;
typedef struct {uint32_t seq,health,id,area;float pos[3];} FieldTrack;
enum {GU_TRAVEL=0x6402};
static float separation(const float a[3],const float b[3]){
    return hypotf(hypotf(a[0]-b[0],a[2]-b[2]),a[1]-b[1]);
}
#include "thicket_flight.h"

enum {OK,NO_BREAK,NO_APPROACH,NO_GROUND,NO_MID,NO_HIGH,NO_END,ONLY_ONE_MARKER,
      NEW_ACTOR,NEW_INFO,NEW_HUNT,NEW_ID,HP_SKEW,WRONG_ACTION,UNCONFIRMED,STALE_END,
      WRONG_LOCALE,UNMATCHED,OFF_PATH,WRONG_HEIGHT,STALE_MARKER,LOW_PEAK,ALREADY_LEFT,
      BAD_PAUSE,EXPIRED,ONLY_TWO_LANDINGS,MARKER_HP,BAD_ROOM,UNSTABLE,REPEATED,NO_EPOCH,
      OLD_SEQ,REVERSED_TIME,NO_LIVE_PARTY,TEST_COUNT};

static unsigned replay(unsigned fault){
    ThicketFlight s={0};unsigned approved=0,step=0;
    for(unsigned i=0;i<sizeof trace/sizeof trace[0];i++){
        Row r=trace[i];
        bool land=r.serial>=22551;
        uint32_t epoch=1948230522u,actor=1,info=2,action=GU_TRAVEL,hp=645;
        FieldSample p={r.serial,645,7,{r.host[0],r.host[1],r.host[2]},r.time};
        FieldTrack q={r.marker,645,7,1,{r.packet[0],r.packet[1],r.packet[2]}};
        bool owner=true,matched=true;
        double now=p.time+r.age;
        if(fault==NO_APPROACH && p.serial<22515)continue;
        if(fault==NO_GROUND && p.serial<=22515)p.pos[0]+=500;
        if(fault==NO_EPOCH)epoch=0;
        if(p.serial==22516){
            if(fault!=NO_BREAK){
                bool armed=tf_interrupt(&s,epoch,actor,info,p,action,
                         fault==BAD_PAUSE?p.time+.12:now,fault!=NO_LIVE_PARTY,owner);
                if(fault==OK)assert(armed && s.lifts>=3 && !s.land);
            }
            continue;
        }
        if(fault==NO_MID && p.serial>22516 && !land)continue;
        if(fault==NO_HIGH && p.serial>22516 && !land)owner=false;
        if(fault==OFF_PATH && p.serial==22532)p.pos[2]+=600;
        if(fault==LOW_PEAK && p.serial>=22537 && !land)continue;
        if(fault==UNMATCHED)matched=false;
        if(land){
            ++step;
            if(fault==NO_END || (fault==ONLY_TWO_LANDINGS && step>2))continue;
            if(fault==ONLY_ONE_MARKER)q.seq=7674;
            if(fault==NEW_ACTOR)actor++;
            if(fault==NEW_INFO)info++;
            if(fault==NEW_HUNT)epoch++;
            if(fault==NEW_ID)p.id++;
            if(fault==HP_SKEW)hp++;
            if(fault==WRONG_ACTION)action=0;
            if(fault==UNCONFIRMED)owner=false;
            if(fault==STALE_END)now=p.time+.09;
            if(fault==WRONG_LOCALE){q.pos[0]+=200;p.pos[0]+=200;}
            if(fault==WRONG_HEIGHT){q.pos[1]+=55;p.pos[1]+=55;}
            if(fault==STALE_MARKER)r.marker_age=.20;
            if(fault==ALREADY_LEFT)r.guest[0]+=450;
            if(fault==EXPIRED){p.time+=4.;now+=4.;}
            if(fault==MARKER_HP)q.health++;
            if(fault==BAD_ROOM)q.area=0;
            if(fault==UNSTABLE && step==2)p.pos[0]-=100;
            if(fault==REPEATED)p.serial=22552;
            if(fault==OLD_SEQ)p.serial=10;
            if(fault==REVERSED_TIME){p.time-=3.;now-=3.;}
        }
        bool granted=tf_step(&s,epoch,actor,info,p,action,now,r.guest,hp,q,r.marker_age,owner,matched);
        if(granted){
            assert(land && !s.epoch);
            if(fault==OK)printf("Landing authorization #%u, party #%u, %.3f s after pause\n",
                                 r.serial,q.seq,now-1.269004);
            ++approved;
        }
    }
    return approved;
}

/* Independent 4 -> 1 samples, seconds from capture start. A replayed
   position and HP preceded a late takeoff. Neither a perfect marker nor a
   previous route's armed state should authorize 5 -> 2 recovery here. */
static void late_departure(void){
    static const struct {
        double time;
        float host[3],guest[3];
        uint32_t hp,shown;
    } path[]={
        {655.3205,{28718.87f,613.01f,2220.61f},{28609.92f,613.01f,2351.53f},484,484},
        {656.8125,{28596.19f,613.01f,2220.70f},{28597.79f,613.01f,2220.70f},483,483},
        {657.0705,{28574.84f,613.01f,2220.72f},{28585.39f,613.01f,2220.71f},483,483},
        {657.2105,{28254.92f,1295.46f,2220.96f},{28478.72f,613.01f,2220.79f},483,483},
        {657.8435,{23112.30f,6506.11f,2224.91f},{28478.72f,613.01f,2220.80f},483,483},
        {657.9995,{21853.38f,7421.47f,2225.87f},{28718.87f,613.01f,2220.61f},483,484},
        {658.8280,{14799.72f,9929.38f,2231.29f},{28718.87f,613.01f,2220.61f},483,484},
        {659.7735,{6706.68f,7327.74f,2237.50f},{28587.15f,613.01f,2220.71f},483,484},
        {660.0310,{4207.47f,5341.09f,2239.41f},{27594.46f,2114.04f,2221.47f},483,484},
        {660.5155,{383.14f,1220.16f,2242.35f},{23743.24f,6004.46f,2224.42f},483,484},
        {660.7030,{-860.90f,-327.75f,2243.30f},{21691.24f,7536.48f,2226.00f},483,484},
        {660.9215,{-904.91f,-328.32f,2243.34f},{20227.44f,8399.57f,2227.12f},483,484},
        {661.4060,{-917.51f,-328.48f,2243.35f},{15788.79f,9846.88f,2230.52f},483,484},
        {661.9215,{-917.51f,-328.48f,2243.35f},{11211.97f,9496.88f,2234.03f},483,484},
        {662.2495,{-707.09f,-325.89f,2238.86f},{8544.05f,8429.85f,2236.08f},483,484},
        {662.4060,{-706.30f,-325.88f,2238.83f},{-707.09f,-325.89f,2238.86f},483,483},
    };
    const unsigned count=sizeof path/sizeof path[0];
    assert(path[0].hp==path[5].shown && path[4].shown<path[5].shown);
    assert(separation(path[0].host,path[5].guest)<.01f);
    assert(path[4].host[1]>6000.f && path[4].guest[1]<700.f);
    assert(path[8].guest[1]>2000.f && path[8].host[0]<5000.f);
    assert(separation(path[10].host,path[10].guest)>23880.f);
    assert(path[count-2].guest[1]>8000.f);
    assert(separation(path[count-1].host,path[count-1].guest)<1.f);
    assert(fabs(path[count-1].time-path[10].time-1.703)<.001);
    for(unsigned i=0;i<count;i++){
        const float *v=path[i].host;
        FieldSample p={i+1,path[i].hp,7,{v[0],v[1],v[2]},path[i].time};
        FieldTrack m={i+1,p.health,p.id,1,{v[0],v[1],v[2]}};
        for(unsigned seeded=0;seeded<2;seeded++){
            ThicketFlight s={0};
            if(seeded){
                s.epoch=1;s.actor=2;s.info=3;s.id=p.id;s.hp=p.health;
                s.serial=p.serial;s.lifts=4;s.first=p.time-.3;s.last=p.time;
            }
            assert(!tf_interrupt(&s,1,2,3,p,GU_TRAVEL,p.time+.20,true,true));
            assert(!s.epoch);
            assert(!tf_step(&s,1,2,3,p,GU_TRAVEL,p.time+.01,path[i].guest,
                            seeded?p.health:path[i].shown,m,.01,true,true));
            assert(!s.epoch);
        }
    }
    printf("Area 4 to 1: %u recorded pairs excluded from Area 5 recovery\n",count);
}
int main(void){
    late_departure();
    assert(replay(OK)==1);
    for(unsigned i=1;i<TEST_COUNT;i++){
        if(replay(i)!=0){printf("Unexpected approval: %u\n",i);return 1;}
    }
    printf("One position authorization and %u negative scenarios passed.\n",TEST_COUNT-1);
    return 0;
}
