/* Replay of stationary and moving Area 5 upper readings using a mock guest.
   The guard itself is the installed header. No game process is needed. */
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int32_t LONG;
enum {TAIL=12,GU_TRAVEL=0x6402,EN=0x10000,IN=0x20000,THICKET_COUNT=8};
typedef struct {uint32_t epoch,id,seq,total;uint16_t amount[TAIL];} Receipt;
typedef struct {uint32_t seq,health,id;float pos[3];} FieldTrack;
typedef struct {uint32_t serial,health,id;float pos[3];double time;} FieldSample;
typedef struct {FieldSample trail[THICKET_COUNT];uint32_t cursor,count,epoch;} ThicketHistory;
static ThicketHistory thicket;
static struct {LONG version;FieldSample sample,previous;uint32_t epoch,action,owner_agrees;} page,*local_page=&page;
static uint32_t hp,action=5122,room=1,unique=1,quest=11,slot=1;
static bool publisher,pair_mode=true,trace=false,active=true,race,unreadable;
static double clock_rate=1.,now,receipt_at,latest_at;
static int receipt_lock,track_lock,locks,edits;
static Receipt latest_receipt;
static FieldTrack latest_track;
static float root[3],status[3];
static uint32_t word(uint32_t p){
    switch(p){
    case 0x1a8ca48:return 0x4000;
    case 0x1a8ad90:return quest;
    case 0x4030:return slot;
    case EN+0x73e0:return action;
    case IN+0x370:return hp;
    default:assert(0);return 0;
    }
}
static bool guest(uint32_t p,void *out,size_t len){
    assert((p==EN+0x40 || p==IN+0x40) && len==sizeof root);
    if(unreadable)return false;
    memcpy(out,p==EN+0x40?root:status,len);return true;
}
static void report(const char *s,...){(void)s;}
static struct {void (*log)(const char*,...);} api={report},*host=&api;
static double seconds(void){return now;}
static bool local_quest(void){return quest!=0;}
static bool field_link(void){return active;}
static bool birch_native(uint32_t en,uint32_t info,uint32_t id,uint32_t *v){
    *v=hp;return en==EN && info==IN && !id && room==1 && !publisher;
}
static bool birch_single(uint32_t en,uint32_t info){return unique && en==EN && info==IN;}
static bool birch_floor(const float *v){
    return v[0]>=30000 && v[0]<=36000 && v[1]>=590 && v[1]<=875 && v[2]>=-18800 && v[2]<=-11500;
}
static bool receipt_valid(const Receipt *r){return r->epoch && r->total>=r->seq;}
static bool valid_track(const FieldTrack *t){return t->seq && t->health;}
static float separation(const float *a,const float *b){
    return hypotf(hypotf(a[0]-b[0],a[2]-b[2]),a[1]-b[1]);
}
#define MemoryBarrier() ((void)0)
#define AcquireSRWLockShared(x) ((void)(x),++locks)
#define ReleaseSRWLockShared(x) ((void)(x),--locks)
static LONG InterlockedCompareExchange(volatile LONG *addr,LONG low,LONG expected){
    assert((uintptr_t)addr==0x10000000000ull+IN+0x370 && locks==2);
    if(race)hp--;
    LONG prior=(LONG)hp;
    if(prior==expected){hp=low;edits++;}
    return prior;
}
#include "hazel_hp.h"
static void setup(void){
    edits=0;race=unreadable=publisher=false;room=unique=slot=1;active=pair_mode=true;
    hazel=(HazelState){0};local_page=&page;action=5122;quest=11;
    now=100.;receipt_at=99.9;latest_at=99.94;
    hp=1220;
    page.version=42;page.epoch=71;page.action=action;page.owner_agrees=2;
    page.sample=(FieldSample){3068,hp,0,{30724.02f,782.15f,-13512.06f},99.95};
    page.previous=page.sample;page.previous.serial--;page.previous.time-=.033;
    latest_track=(FieldTrack){1168,hp,0,{30724.02f,782.15f,-13512.06f}};
    latest_receipt=(Receipt){71,0,0,0,{0}};
    memcpy(root,page.sample.pos,sizeof root);memcpy(status,root,sizeof root);
    hazel_note(EN,IN,71,page.sample,page.version);
    assert(hazel.initial==1220 && !hazel.ready.serial);
    thicket=(ThicketHistory){.cursor=1,.count=1,.epoch=71};
    thicket.trail[0]=page.sample;thicket.trail[0].time-=1.;
    page.sample.serial=3083;page.previous.serial=3082;
    page.sample.health=page.previous.health=hp=latest_track.health=1214;
    latest_receipt=(Receipt){71,0,3,6,{2,2,2}};
    hazel_note(EN,IN,71,page.sample,page.version);
    assert(hazel.ready.serial==3083);
    hp=1220;now+=.015;
}
int main(void){
    unsigned denied=0;
#define NO(change) do{setup();change;hazel_update(EN,IN);assert(!edits && !locks && !hazel.ready.serial);denied++;}while(0)
    NO(hp=0);NO(hp=1213);NO(hp=1221);NO(hp=1217);NO(hp=1214);
    NO(local_page=NULL);NO(publisher=true);NO(pair_mode=false);NO(room=0);NO(unique=0);
    NO(quest=0);NO(quest++);NO(slot=0);NO(active=false);
    NO(action=GU_TRAVEL);NO(page.action=GU_TRAVEL);NO(action++);NO(page.epoch++);
    NO(page.version++);NO(page.owner_agrees=0);NO(page.sample.health=1);
    NO(page.sample.health=0);NO(page.sample.serial++);NO(page.previous.health++);
    NO(page.previous.pos[0]+=84.39f);NO(root[0]+=426.69f);NO(status[1]+=25.f);
    NO(latest_track.pos[2]+=95.f);NO(latest_track.seq--);NO(latest_track.health++);
    NO(latest_receipt.epoch++);NO(latest_receipt.seq++);NO(latest_receipt.total++);
    NO(latest_receipt.amount[1]=0);NO(receipt_at-=.4);NO(latest_at+=.2);
    NO(now-=.04);NO(now+=.105);NO(thicket.trail[0].health=1200);
    NO(thicket.trail[0].time-=5);NO(thicket.epoch++);NO(unreadable=true);NO(race=true);
    NO(thicket.trail[1]=thicket.trail[0];thicket.trail[1].pos[0]+=496.5f;thicket.cursor=thicket.count=2);
    setup();hazel_update(EN+4,IN);assert(!edits && hazel.ready.serial==3083);
    hazel_update(EN,IN);assert(edits==1 && hp==1214 && !hazel.ready.serial);
    hp=1220;hazel_update(EN,IN);assert(edits==1 && hp==1220);
    NO(hp=1218); /* partial tail without a recorded matching high */
    setup();hp=1218;thicket.trail[0].health=1218;hazel_update(EN,IN);assert(edits==1 && hp==1214);
    setup();trace=true;hazel_update(EN,IN);assert(edits==1 && hp==1214 && !locks);
    printf("Stationary HP, multi-hit tail, single-use and trace parity passed. %u refusals passed.\n",denied);
    return 0;
}
