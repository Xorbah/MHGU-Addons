/* Offline guest chart regression. Compile with birch_chart.h and the C math library.
   Four five-draw excerpts, comprising two pending positive HP changes and
   two actual reversals. Recorded numbers, timestamps, XYZ, marker sequence
   and receipt sums are replay inputs. There are no game addresses or files.
   The status position, ground action and live binding use local stubs.
   Missing heartbeat timing is tested both absent and at a simulated 120 ms.
   Without that independent freshness condition there must be no override.
   The two actual reversals preserve the original fallback in both modes.
   No native actor or receipt is written. The imported chart routine is
   exercised with an isolated buffer and a mock renderer. */
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <math.h>
typedef int SRWLOCK;
typedef int32_t LONG;
#define SRWLOCK_INIT 0
#define AcquireSRWLockShared(p) ((void)(p))
#define ReleaseSRWLockShared(p) ((void)(p))
#define AcquireSRWLockExclusive(p) ((void)(p))
#define ReleaseSRWLockExclusive(p) ((void)(p))
enum { RECEIPT_TAG=0x064448cf, TAIL=12, HISTORY=128 };
typedef struct {
    uint32_t tag,epoch,seq,total;
    uint16_t id;
    uint8_t area,reserved;
    uint16_t amount[TAIL]; /* newest first, zero marks an oversized value */
} Receipt;
typedef struct { uint32_t seq,amount,epoch; } SeenHit;
typedef struct {
    Receipt paid;
    SeenHit seen[HISTORY];
    double last,waiting;
} ReceiptCursor;
typedef struct {
    unsigned count,total,values[4],detail;
    double start;
} Recap;

static bool receipt_valid(const Receipt *r){
    if(r->tag!=RECEIPT_TAG||!r->epoch||r->area!=1||r->reserved||r->id>=10000||
       r->seq>1000000||r->total>100000000||r->total<r->seq||(!r->seq&&r->total))return false;
    unsigned sum=0;
    for(unsigned i=0;i<TAIL;i++){
        if(i>=r->seq && r->amount[i])return false;
        sum+=r->amount[i];
    }
    return sum<=r->total;
}

enum { FIELD_TRACK_TAG=0x054448cf };
typedef struct {
    uint32_t tag,seq,health;
    uint16_t id;
    uint8_t area,reserved;
    float pos[3];
} FieldTrack;
static SRWLOCK track_lock=SRWLOCK_INIT;
static FieldTrack latest_track;
static double latest_at;

static bool valid_track(const FieldTrack *p){
    if(p->tag!=FIELD_TRACK_TAG||!p->seq||p->id>=10000||p->area!=1||p->reserved||p->health>99999)return false;
    for(int i=0;i<3;i++)if(!(fabsf(p->pos[i])<150000.f))return false;
    return true;
}

typedef struct {
    uint32_t serial, health, id;
    float pos[3];
    double time;
} FieldSample;

static float separation(const float a[3],const float b[3]){
    float x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
    return sqrtf(x*x+y*y+z*z);
}
typedef struct {
    FieldSample sample;
    uint32_t epoch,en,info;
    unsigned action;
} ChartPose;

static bool pose_current(ChartPose c,uint32_t en,uint32_t info,uint32_t epoch,
                         uint32_t id,uint32_t hp,double now,const float native[3]){
    FieldSample s=c.sample;
    if(!s.serial||!epoch||c.epoch!=epoch||c.en!=en||c.info!=info||
       s.id!=id||id>=10000||!hp||hp>99999||s.health!=hp||
       !(now>=s.time && now-s.time<=.090))return false;
    for(int j=0;j<3;j++)if(!(fabsf(s.pos[j])<150000.f && fabsf(native[j])<150000.f))return false;
    return separation(s.pos,native)<350.f;
}


enum {GU_TRAVEL=0x6402,EN=0x10000,IN=0x20000};
static int receipt_lock,pose_lock;
static bool trace=true,publisher=false,pair_mode=true,valid_hunt=true;
static uint32_t raw,owner,area=1,action=0x802,binding=IN,entity=7;
static unsigned bad_version,barriers,probes,guards,draws;
static unsigned long long ticks;
static unsigned long long *frame=&ticks;
static double receipt_at,clock_rate=1,at;
static Receipt latest_receipt;
static float status[3];
static ChartPose chart_pose;
static struct {LONG version;uint32_t epoch,owner_agrees,action;FieldSample sample,previous;} page,*local_page=&page;
#define MemoryBarrier() do{if(++barriers==bad_version)page.version+=2;}while(0)
static double seconds(void){return at;}
static uint32_t GetCurrentThreadId(void){return 1;}
static bool field_link(void){return valid_hunt;}
static bool local_quest(void){return valid_hunt;}
static bool guest(uint32_t ptr,void *p,size_t n){
    assert(ptr==IN+0x40 && n==sizeof status);
    memcpy(p,status,n);return true;
}
static uint32_t word(uint32_t p){
    switch(p){
    case EN+0x1428:return binding;
    case EN+0x1054:return area;
    case EN+0x7420:return owner;
    case EN+0x73e0:return action;
    case IN+0x370:return raw;
    case IN+0x1b6:return entity;
    default:assert(0);return 0;
    }
}
static void observe(const char *fmt,...){
    if(strstr(fmt,"[birch-chart]"))guards++;
    if(strstr(fmt,"[birch-hp] rise"))probes++;
    if(strstr(fmt,"[glide]"))draws++;
}
static struct {void (*log)(const char*,...);} api={observe},*host=&api;
static FieldTrack track_marker(uint32_t en,uint32_t info,float *marker){
    if(!clock_rate||!field_link()||(word(en+0x7420)&255))return (FieldTrack){0};
    AcquireSRWLockShared(&track_lock);
    FieldTrack p=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    double age=seconds()-at;
    if(age<0 || age>.60 || p.tag!=FIELD_TRACK_TAG || p.id!=(word(info+0x1b6)&65535))return (FieldTrack){0};
    if(trace){
        static uint32_t shown;
        if(shown!=p.seq){
            shown=p.seq;
            host->log("[field-track] used %u hp %u pos %.0f %.0f %.0f native %u %.0f %.0f %.0f\n",
               p.seq,p.health,p.pos[0],p.pos[1],p.pos[2],word(info+0x370),marker[0],marker[1],marker[2]);
        }
    }
    if(!p.health)marker[0]=-500000.f;
    else memcpy(marker,p.pos,sizeof p.pos);
    return p;
}
#include "birch_chart.h"
static bool night_marker(uint32_t en,uint32_t info,float *marker){
    float native[3]={marker[0],marker[1],marker[2]};
    FieldTrack packet=track_marker(en,info,marker);
    if(!local_page || !clock_rate || !field_link() || !local_quest())return false;
    if(publisher && !trace)return true;
    double now=seconds();
    AcquireSRWLockShared(&pose_lock);
    ChartPose c=chart_pose;
    ReleaseSRWLockShared(&pose_lock);
    uint32_t hp=word(info+0x370);
    bool use=false;
    if(!publisher && packet.health && hp==packet.health && !(word(en+0x7420)&255)){
        AcquireSRWLockShared(&receipt_lock);
        uint32_t epoch=latest_receipt.id==packet.id && now>=receipt_at &&
                       now-receipt_at<=.9 ? latest_receipt.epoch:0;
        ReleaseSRWLockShared(&receipt_lock);
        if(pose_current(c,en,info,epoch,packet.id,hp,now,native)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }
    if(!publisher && hp && packet.health){
        if(trace)birch_watch("chart",en,info,hp);
        if(birch_display(c,packet,en,info,hp,now,native,use)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }
    if(trace){
        static uint64_t shown;
        if(shown!=*frame){
            shown=*frame;
            host->log("[glide] %llu %.6f %u %u %.6f %u %u %u %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f\n",
               (unsigned long long)shown,now,c.epoch,c.sample.serial,c.sample.time,
               hp,packet.seq,use,native[0],native[1],native[2],packet.pos[0],packet.pos[1],
               packet.pos[2],marker[0],marker[1],marker[2]);
        }
    }
    return true;
}

typedef struct {
    const char *pair;
    uint32_t frame;
    double time;
    uint32_t epoch,hp,mark,packet_hp,seq,total,amount;
    double last_hit,marker_age;
    float xyz[3],marker[3];
    FieldSample pose,current,prior;
    unsigned event,rise;
} Trial;
static const Trial rows[]={
{"rowan",18677,1966278.045465,1965976471u,905,2628,905,121,315,6,11.29500,0.02700,{32437.95f,808.30f,-15333.20f},{32437.15f,808.33f,-15331.98f},{8401,905,7,{32437.15f,808.33f,-15331.98f},1966278.019391},{8401,905,7,{32437.15f,808.33f,-15331.98f},1966278.019391},{8400,905,7,{32456.66f,807.52f,-15361.71f},1966277.987415},0,0},
{"rowan",18678,1966278.076976,1965976471u,905,2628,905,121,315,6,11.32600,0.05800,{32420.62f,809.02f,-15306.79f},{32437.15f,808.33f,-15331.98f},{8402,905,7,{32419.82f,809.03f,-15305.57f},1966278.053058},{8402,905,7,{32419.82f,809.03f,-15305.57f},1966278.053058},{8401,905,7,{32437.15f,808.33f,-15331.98f},1966278.019391},0,0},
{"rowan",18679,1966278.113618,1965976471u,905,2628,905,122,316,1,0.01200,0.09500,{32403.29f,808.49f,-15280.38f},{32437.15f,808.33f,-15331.98f},{8403,905,7,{32402.49f,808.46f,-15279.16f},1966278.088067},{8403,905,7,{32402.49f,808.46f,-15279.16f},1966278.088067},{8402,905,7,{32419.82f,809.03f,-15305.57f},1966278.053058},0,0},
{"rowan",18680,1966278.146446,1965976471u,905,2629,904,122,316,1,0.04400,0.00700,{32385.95f,807.93f,-15253.95f},{32381.52f,807.78f,-15247.21f},{8403,905,7,{32402.49f,808.46f,-15279.16f},1966278.088067},{8404,904,7,{32381.52f,807.78f,-15247.21f},1966278.138475},{8403,905,7,{32402.49f,808.46f,-15279.16f},1966278.088067},0,0},
{"rowan",18681,1966278.179999,1965976471u,905,2629,904,122,316,1,0.07800,0.04100,{32358.44f,807.05f,-15212.04f},{32381.52f,807.78f,-15247.21f},{8405,904,7,{32357.31f,807.02f,-15210.32f},1966278.160840},{8405,904,7,{32357.31f,807.02f,-15210.32f},1966278.160840},{8404,904,7,{32381.52f,807.78f,-15247.21f},1966278.138475},1,0},
{"rowan",35327,1966887.935911,1965976471u,132,7869,132,462,1088,1,5.41700,0.07800,{34107.92f,757.42f,-15794.69f},{34127.87f,758.09f,-15705.81f},{24942,132,7,{34118.81f,758.09f,-15746.18f},1966887.890976},{24943,132,7,{34109.73f,757.71f,-15786.64f},1966887.924888},{24942,132,7,{34118.81f,758.09f,-15746.18f},1966887.890976},0,0},
{"rowan",35328,1966887.986881,1965976471u,132,7870,132,462,1088,1,5.46800,0.02000,{34108.64f,757.53f,-15791.51f},{34100.68f,756.23f,-15827.00f},{24943,132,7,{34109.73f,757.71f,-15786.64f},1966887.924888},{24944,132,7,{34100.68f,756.23f,-15827.00f},1966887.966079},{24943,132,7,{34109.73f,757.71f,-15786.64f},1966887.924888},0,0},
{"rowan",35329,1966888.002542,1965976471u,132,7870,132,462,1088,1,5.48500,0.03700,{34099.07f,755.97f,-15834.16f},{34100.68f,756.23f,-15827.00f},{24944,132,7,{34100.68f,756.23f,-15827.00f},1966887.966079},{24944,132,7,{34100.68f,756.23f,-15827.00f},1966887.966079},{24943,132,7,{34109.73f,757.71f,-15786.64f},1966887.924888},0,0},
{"rowan",35330,1966888.053431,1965976471u,132,7871,131,463,1089,1,0.01300,0.00300,{34088.68f,754.26f,-15880.45f},{34079.44f,752.75f,-15921.62f},{24945,132,7,{34089.36f,754.37f,-15877.43f},1966888.004732},{24946,131,7,{34079.44f,752.75f,-15921.62f},1966888.050194},{24945,132,7,{34089.36f,754.37f,-15877.43f},1966888.004732},0,0},
{"rowan",35331,1966888.098031,1965976471u,132,7871,131,463,1089,1,0.05800,0.04800,{34068.85f,751.01f,-15968.79f},{34079.44f,752.75f,-15921.62f},{24947,131,7,{34068.05f,750.88f,-15972.38f},1966888.078138},{24947,131,7,{34068.05f,750.88f,-15972.38f},1966888.078138},{24946,131,7,{34079.44f,752.75f,-15921.62f},1966888.050194},1,0},
{"rowan",24988,1966518.850820,1965976471u,600,4633,600,259,620,6,0.63200,0.04400,{30757.89f,784.04f,-14018.95f},{30751.57f,785.66f,-14020.82f},{14585,600,7,{30751.57f,785.66f,-14020.82f},1966518.807187},{14585,600,7,{30751.57f,785.66f,-14020.82f},1966518.807187},{14584,600,7,{30751.57f,785.66f,-14020.82f},1966518.771748},0,0},
{"rowan",24989,1966518.902856,1965976471u,600,4633,600,259,620,6,0.68300,0.09500,{30757.89f,784.04f,-14018.95f},{30751.57f,785.66f,-14020.82f},{14586,600,7,{30751.57f,785.66f,-14020.82f},1966518.874455},{14586,600,7,{30751.57f,785.66f,-14020.82f},1966518.874455},{14585,600,7,{30751.57f,785.66f,-14020.82f},1966518.807187},0,0},
{"rowan",24990,1966519.012638,1965976471u,600,4634,600,259,620,6,0.79300,0.07000,{30732.13f,790.65f,-14026.58f},{30729.27f,791.39f,-14027.43f},{14588,600,7,{30729.27f,791.39f,-14027.43f},1966518.942178},{14588,600,7,{30729.27f,791.39f,-14027.43f},1966518.942178},{14587,600,7,{30745.12f,787.32f,-14022.73f},1966518.906326},0,0},
{"rowan",24991,1966519.029480,1965976471u,600,4634,600,259,620,6,0.81000,0.08700,{30732.13f,790.65f,-14026.58f},{30729.27f,791.39f,-14027.43f},{14588,600,7,{30729.27f,791.39f,-14027.43f},1966518.942178},{14588,600,7,{30729.27f,791.39f,-14027.43f},1966518.942178},{14587,600,7,{30745.12f,787.32f,-14022.73f},1966518.906326},0,0},
{"rowan",24992,1966519.070581,1965976471u,608,4635,600,259,620,6,0.85100,0.00700,{30732.13f,790.65f,-14026.58f},{30620.75f,818.79f,-14095.01f},{14588,600,7,{30729.27f,791.39f,-14027.43f},1966518.942178},{14589,600,7,{30620.75f,818.79f,-14095.01f},1966519.063588},{14588,600,7,{30729.27f,791.39f,-14027.43f},1966518.942178},1,1},
{"willow",45154,1976682.724595,1975438520u,23,10878,23,741,1317,1,0.13200,0.00500,{31115.15f,106.81f,2542.88f},{31115.15f,106.81f,2542.88f},{37073,23,7,{31115.15f,106.81f,2542.88f},1976682.686070},{37074,23,7,{31115.15f,106.81f,2542.88f},1976682.719461},{37073,23,7,{31115.15f,106.81f,2542.88f},1976682.686070},0,0},
{"willow",45155,1976682.757366,1975438520u,23,10879,22,742,1318,1,0.03200,0.00500,{31115.15f,106.81f,2542.88f},{31115.15f,106.81f,2542.88f},{37074,23,7,{31115.15f,106.81f,2542.88f},1976682.719461},{37075,22,7,{31115.15f,106.81f,2542.88f},1976682.752125},{37074,23,7,{31115.15f,106.81f,2542.88f},1976682.719461},0,0},
{"willow",45156,1976682.794044,1975438520u,23,10879,22,742,1318,1,0.06900,0.04200,{31115.15f,106.81f,2542.88f},{31115.15f,106.81f,2542.88f},{37075,22,7,{31115.15f,106.81f,2542.88f},1976682.752125},{37076,22,7,{31115.15f,106.81f,2542.88f},1976682.786805},{37075,22,7,{31115.15f,106.81f,2542.88f},1976682.752125},0,0},
{"willow",45157,1976682.826858,1975438520u,22,10879,22,742,1318,1,0.10100,0.07400,{31115.15f,106.81f,2542.88f},{31115.15f,106.81f,2542.88f},{37076,22,7,{31115.15f,106.81f,2542.88f},1976682.786805},{37077,22,7,{31115.15f,106.81f,2542.88f},1976682.819726},{37076,22,7,{31115.15f,106.81f,2542.88f},1976682.786805},0,0},
{"willow",45158,1976682.862112,1975438520u,23,10880,22,742,1318,1,0.13700,0.00600,{31115.15f,106.81f,2542.88f},{31115.15f,106.81f,2542.88f},{37077,22,7,{31115.15f,106.81f,2542.88f},1976682.819726},{37078,22,7,{31115.15f,106.81f,2542.88f},1976682.855891},{37077,22,7,{31115.15f,106.81f,2542.88f},1976682.819726},1,1},
};
static void set(Trial q,bool heartbeat){
    bad_version=barriers=0;trace=true;valid_hunt=true;publisher=false;owner=0;
    area=1;action=0x802;binding=IN;entity=7;
    ticks=q.frame;raw=q.hp;at=q.time;
    page.version=2*q.current.serial;page.sample=q.current;page.previous=q.prior;
    page.epoch=q.epoch;page.action=action;page.owner_agrees=2;
    memcpy(status,q.xyz,sizeof status);
    latest_track=(FieldTrack){.id=7,.tag=FIELD_TRACK_TAG,.seq=q.mark,.health=q.packet_hp,.area=1};
    memcpy(latest_track.pos,q.marker,sizeof q.marker);
    latest_at=at-q.marker_age;
    latest_receipt=(Receipt){.tag=RECEIPT_TAG,.epoch=q.epoch,.id=7,.seq=q.seq,.area=1,
        .amount={q.amount},.total=q.total};
    receipt_at=at-(heartbeat && q.last_hit>.16?.12:q.last_hit);
    chart_pose=(ChartPose){q.pose,q.epoch,EN,IN,action};
}
static bool render(Trial q){
    float buffer[3];memcpy(buffer,q.xyz,sizeof buffer);
    Receipt checkpoint=latest_receipt;
    unsigned prev=guards,pre_hp=raw,pre_owner=owner;
    night_marker(EN,IN,buffer);
    assert(pre_hp==raw && pre_owner==owner && !memcmp(&checkpoint,&latest_receipt,sizeof checkpoint));
    if(guards!=prev){
        assert(!memcmp(buffer,q.pose.pos,sizeof buffer));
        return true;
    }
    return false;
}
static unsigned kills;
static void negatives(Trial q,BirchChart history){
#define DENY(action_) do{birch_chart=history;set(q,true);action_;assert(!render(q));kills++;}while(0)
    DENY(raw=0);
    DENY(raw=q.packet_hp-1);
    DENY(raw=q.packet_hp);
    DENY(raw+=32);
    DENY(publisher=true);
    DENY(owner=1);
    DENY(valid_hunt=false);
    DENY(area=3);
    DENY(binding++);
    DENY(entity++);
    DENY(action=GU_TRAVEL);
    DENY(page.action=GU_TRAVEL);
    DENY(chart_pose.action=GU_TRAVEL);
    DENY(chart_pose.epoch++);
    DENY(page.epoch++);
    DENY(page.owner_agrees=0);
    DENY(page.sample.serial++);
    DENY(page.sample.health=0);
    DENY(page.previous.health++);
    DENY(page.previous.serial--);
    DENY(page.previous.pos[0]+=8);
    DENY(page.version++);
    DENY(bad_version=2);
    DENY(bad_version=3);
    DENY(status[0]+=40);
    DENY(status[1]=NAN);
    DENY(latest_track.health=0);
    DENY(latest_track.seq--);
    DENY(latest_at-=.2);
    DENY(receipt_at-=.4);
    DENY(latest_receipt.id++);
    DENY(latest_receipt.epoch++);
    DENY(latest_receipt.seq++);
    DENY(latest_receipt.total++);
    DENY(latest_receipt.amount[0]++);
    DENY(at+=.12);
    DENY(birch_chart=(BirchChart){0});
    DENY(birch_chart.used=q.seq);
    DENY(birch_chart.shown=q.frame);
    DENY(birch_chart.last.now=q.time-.5);
#undef DENY
}
static unsigned replay(bool heartbeat){
    unsigned events=0,rises=0,chosen=0;
    birch_chart=(BirchChart){0};
    for(unsigned i=0;i<sizeof rows/sizeof *rows;i++){
        Trial q=rows[i];set(q,heartbeat);
        BirchChart history=birch_chart;
        bool picked=render(q);
        if(!q.event)continue;
        events++;rises+=q.rise;
        if(picked){
            assert(!q.rise);
            chosen++;
            printf("pulse %d %s frame %u local %u hp %u owner %u from %.2f to %.2f\n",
                heartbeat,q.pair,q.frame,q.pose.serial,q.hp,q.pose.health,separation(q.xyz,q.marker),separation(q.xyz,q.pose.pos));
            assert(!render(q));++ticks;assert(!render(q));
            negatives(q,history);
        }
        birch_chart=(BirchChart){0};
    }
    assert(rises==2 && events==4);
    printf("heartbeat %d | upward reversals %u changed 0 | total candidates granted %u\n",heartbeat,rises,chosen);
    return chosen;
}
static void release_checks(void){
    /* A prior qualifying display may not conceal a terminal packet, a
       changed native life state, or an expiring pose on subsequent draws. */
    Trial q=rows[4];
    set(q,true);
    unsigned before=guards;
    float shown[3];memcpy(shown,q.xyz,sizeof shown);
    latest_track.health=0;
    night_marker(EN,IN,shown);
    assert(shown[0]==-500000.f && guards==before && raw==q.hp);
    set(q,true);raw=0;assert(!render(q));
    set(q,true);at+=.10;memcpy(shown,q.xyz,sizeof shown);
    night_marker(EN,IN,shown);
    assert(!memcmp(shown,q.marker,sizeof shown) && guards==before);
    set(q,true);trace=false;
    unsigned old=probes;
    birch_watch("apply-in",EN,IN,5);birch_watch("apply-out",EN,IN,6);
    assert(probes==old);
    trace=true;birch_previous=(BirchWatch){0};
    birch_watch("collision-out",EN,IN,5);birch_watch("follow-in",EN,IN,6);
    assert(probes==old+1);
    /* An actor epoch transition must never be reported as a rise. */
    chart_pose.epoch++;birch_watch("chart",EN,IN,7);assert(probes==old+1);
}
int main(void){
    release_checks();
    unsigned first=replay(false),second=replay(true);
    printf("Negative checks %u, rise brackets %u, raw draws observed %u\n",kills,probes,draws);
    fflush(stdout);
    assert(first==0 && second==2 && kills==80 && probes && draws);
}
