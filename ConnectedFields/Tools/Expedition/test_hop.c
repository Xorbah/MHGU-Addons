/* Feed measured heights through both the base follower and the narrow
   transition policy. These are controlled one-tick tests, not game frames. */
#ifdef NDEBUG
#error The hop replay requires assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "hop.h"

static FieldSample sample(uint32_t serial,float y){
    return (FieldSample){.serial=serial,.id=7,.health=1187,
                         .pos={19161.f,y,-11804.f},.time=1.+serial/30.};
}

static void rejected(FieldSample a,FieldSample b,float x,float y,double age,
                     unsigned hp,bool ready,bool match,unsigned action){
    HopWindow w={0};
    float pos[3]={x,y,-11804.f},adjusted=123.f;
    assert(!hop_height(&w,a,b,b.time+age,pos,hp,ready,match,action,&adjusted));
    assert(adjusted==123.f);
}

/* The production dispatch functions come from local_pair.h. Stub just the
   actor table, the observed action and the commit to the local page. */
static bool publisher=true,local_page=true;
static unsigned action,publishes;
static float position,published;
static uint32_t word(uint32_t a){
    if(a==100+0x73e0)return action;
    if(a==100+0x1428)return 200;
    if(a==200+0x1b6)return 7;
    assert(0);
    return 0;
}
static void local_publish(uint32_t actor,uint32_t info){
    assert(actor==100 && info==200);
    published=position;
    ++publishes;
}
static unsigned markers;
static float marker_y;
static void share_track(uint32_t actor,uint32_t info){
    assert(actor==100 && info==200);
    marker_y=position;
    ++markers;
}
#include "phase.h"
static void dispatch(void){
    uint32_t actors[10]={100};
    /* The actor and map must be from the same final collision update
       during a jump, a flight and the first grounded frame. */
    action=0x1f07;
    position=351;local_after_collision(actors);
    assert(publishes==1 && markers==1 && marker_y==published && published==351);
    action=GU_TRAVEL;
    position=4472.39f;local_after_collision(actors);
    assert(publishes==2 && markers==2 && marker_y==published && published==4472.39f);
    action=0x1f07;position=250;local_after_collision(actors);
    assert(publishes==3 && markers==3 && marker_y==published && published==250);
    actors[1]=100;local_after_collision(actors);
    assert(publishes==3);
    actors[1]=0;publisher=false;local_after_collision(actors);
    assert(publishes==3);
}

int main(void){
    dispatch();
    uint32_t hp=1187;
    FieldSample a=sample(4,58),b=sample(5,351);
    float x=a.pos[0];
    Migration trip={0};
    assert(migration(&trip,b,b.time+.01,0x1f07,a.pos,true,true)==TRAVEL_NONE && !trip.armed);
    rejected(a,b,x,58,.051,hp,true,true,0x1f07);
    rejected(a,b,x,58,-.001,hp,true,true,0x1f07);
    rejected(a,b,x,58,.01,hp,false,true,0x1f07);
    rejected(a,b,x,58,.01,hp,true,false,0x1f07);
    rejected(a,b,x,58,.01,hp,true,true,GU_TRAVEL);
    rejected(a,b,x,58,.01,hp+1,true,true,0x1f07);
    rejected(a,b,x,58,.01,0,true,true,0x1f07);
    rejected(a,b,x+211,58,.01,hp,true,true,0x1f07);
    rejected(a,b,x,350,.01,hp,true,true,0x1f07);
    rejected(a,b,x,200,.01,hp,true,true,0x1f07);
    rejected(a,b,x,440,.01,hp,true,true,0x1f07);
    rejected(a,b,NAN,58,.01,hp,true,true,0x1f07);
    rejected(a,sample(5,500),x,58,.01,hp,true,true,0x1f07);
    rejected(a,sample(5,142),x,58,.01,hp,true,true,0x1f07);
    rejected(a,sample(7,351),x,58,.01,hp,true,true,0x1f07);
    FieldSample bad=b;
    bad.id++;rejected(a,bad,x,58,.01,hp,true,true,0x1f07);
    bad=b;bad.serial=a.serial;rejected(a,bad,x,58,.01,hp,true,true,0x1f07);
    bad=b;bad.pos[1]=NAN;rejected(a,bad,x,58,.01,hp,true,true,0x1f07);

    /* A late native replay of the same edge must not double the jump. */
    HopWindow w={0};
    float pos[3]={x,111,-11804.f},result=0;
    assert(hop_height(&w,sample(10,111),sample(11,408),1.38,pos,hp,true,true,0x1f07,&result)==HOP_EDGE);
    HopWindow expired=w;
    pos[1]=705;
    assert(hop_height(&w,sample(13,408),sample(14,408),1.48,pos,hp,true,true,0x1f07,&result)==HOP_ECHO);
    assert(result==408);
    assert(!hop_height(&w,sample(14,408),sample(15,408),1.51,pos,hp,true,true,0x1f07,&result));
    assert(!hop_height(&expired,sample(18,408),sample(19,408),1.64,pos,hp,true,true,0x1f07,&result));
    /* The second field trial restored the earlier airborne pose for two
       updates at landing. Replay both native readings, then check expiry. */
    a=sample(20,1023.64f);b=sample(21,764.93f);
    pos[1]=1055.62f;
    assert(hop_height(&w,a,b,b.time+.0292,pos,hp,true,true,0x5607,&result)==HOP_EDGE);
    assert(result==b.pos[1]);
    HopWindow stale=w;
    pos[1]=1039.18f;
    a=b;b=sample(22,765.99f);
    assert(!hop_height(&stale,a,b,b.time+.0287,pos,hp,true,false,0x5607,&result));
    assert(hop_height(&w,a,b,b.time+.0287,pos,hp,true,true,0x5607,&result)==HOP_REPLAY);
    assert(result==765.99f);
    pos[1]=1036.19f;
    a=b;b=sample(23,766.25f);
    assert(hop_height(&w,a,b,b.time+.016,pos,hp,true,true,0x5607,&result)==HOP_REPLAY);
    assert(result==766.25f);
    assert(hop_height(&w,b,sample(24,766),1.81,pos,hp,true,true,0x5607,&result)==HOP_REPLAY);
    assert(!hop_height(&w,sample(24,766),sample(25,766),1.84,pos,hp,true,true,0x5607,&result));
    /* Start with a fully acquired guest. Preserve the horizontal budget,
       health and identity, observing the jump once after collision. */
    unsigned seq,count=0;
    float from,to,dx,dz;
    while(scanf("%u %f %f %f %f",&seq,&from,&to,&dx,&dz)==5){
        FollowState state={0};
        HopWindow gate={0};
        pos[0]=x+dx;pos[1]=from;pos[2]=-11804.f+dz;
        for(unsigned i=1;i<5;i++){
            FieldSample r=sample(i,from);
            r.pos[0]+=dx;r.pos[2]+=dz;
            bool ok=follow_sample(&state,r,r.time+.01,7,pos,&hp,true);
            assert(ok==(i>=3));
        }
        FieldSample prior=state.previous,current=sample(5,to);
        float before[3]={pos[0],pos[1],pos[2]};
        assert(follow_sample(&state,current,current.time+.01,7,pos,&hp,true));
        float regular=pos[1];
        float hx=pos[0],hz=pos[2];
        int kind=hop_height(&gate,prior,current,current.time+.01,before,hp,
                            true,true,0x1f07,&pos[1]);
        assert(kind==HOP_EDGE && pos[1]==to && hp==1187);
        assert(hx==pos[0] && hz==pos[2] && hypotf(hx-before[0],hz-before[2])<=160.01f);
        printf("%u %.3f %.3f %.3f\n",seq,fabsf(to-from),fabsf(to-regular),fabsf(to-pos[1]));
        count++;
    }
    assert(feof(stdin) && count>=6);
    return 0;
}
