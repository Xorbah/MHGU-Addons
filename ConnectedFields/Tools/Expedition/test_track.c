/* Standalone harness for the real paired marker sender, receiver and fallback.
   Compile with cc -std=c11 -Wall -Wextra -Werror test_track.c -lm. */
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int SRWLOCK;
#define SRWLOCK_INIT 0
#define AcquireSRWLockShared(l) ((void)(l))
#define ReleaseSRWLockShared(l) ((void)(l))
#define AcquireSRWLockExclusive(l) ((void)(l))
#define ReleaseSRWLockExclusive(l) ((void)(l))
static bool pair_mode=true, trace=false, owning=true;
static double clock_rate=1., now=2.;
static double seconds(void){return now;}
static bool field_link(void){return pair_mode;}
static struct {int (*log)(const char*,...);} sink={printf},*host=&sink;
enum {ACTOR=0x1000, INFO=0x10000};
static unsigned target=17, health=1350;
static uint32_t word(uint32_t addr){
    switch(addr){
        case ACTOR+0x1428:return INFO;
        case ACTOR+0x1054:return 1;
        case ACTOR+0x7420:return owning;
        case INFO+0x1b6:return target;
        case INFO+0x370:return health;
        default:assert(0);return 0;
    }
}
static bool guest(uint32_t addr,void *out,size_t len){
    const float p[3]={50,60,70};
    assert(addr==ACTOR+64 && len==sizeof p);memcpy(out,p,len);return true;
}
static void transmit(const void *,uint32_t);
#include "pair_track.h"
static int transmitted;
static void transmit(const void *p,uint32_t n){transmitted++;receive_track(p,n);}
static void expect(float x){
    float m[3]={11,22,33};
    track_marker(ACTOR,INFO,m);
    assert(m[0]==x);
}
int main(void){
    share_track(ACTOR,INFO);expect(11);
    share_track(ACTOR,INFO);assert(transmitted==1);
    health--;share_track(ACTOR,INFO);assert(transmitted==2);
    owning=false;expect(50);
    target++;expect(11);target--;
    pair_mode=false;expect(11);pair_mode=true;
    FieldTrack p=latest_track;
    p.seq--;p.pos[0]=45;receive_track(&p,sizeof p);expect(50);
    p.seq+=2;receive_track(&p,sizeof p-1);expect(50);
    p.pos[0]=NAN;receive_track(&p,sizeof p);expect(50);
    p.pos[0]=45;p.area=2;receive_track(&p,sizeof p);expect(50);
    p.area=1;p.tag++;receive_track(&p,sizeof p);expect(50);
    p.tag--;p.health=100000;receive_track(&p,sizeof p);expect(50);
    p.health=100;receive_track(&p,sizeof p);expect(45);
    now+=.61;expect(11);
    p.health=0;p.seq++;receive_track(&p,sizeof p);expect(-500000);
    now+=1.01;p.seq=1;p.health=200;receive_track(&p,sizeof p);expect(45);
    puts("Marker checks passed");
}
