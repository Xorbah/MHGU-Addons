/* Replay the actual loss accounting and two-client packet path without the game. */
#ifdef NDEBUG
#error The replay requires active assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef int SRWLOCK;
typedef int LONG;
#define SRWLOCK_INIT 0
#define AcquireSRWLockExclusive(l) ((void)(l))
#define ReleaseSRWLockExclusive(l) ((void)(l))
#define InterlockedIncrement(a) (++*(a))
typedef struct {float pos[3];int amount;double start;uint32_t target;int lane,tone;} Number;
static bool show_damage=true, trace=false, link_enabled=true, owning=true, extra=false;
static bool connected(void){return link_enabled;}
static bool connected_hunt(void){return true;}
static bool crossplay(void){return false;}
static double clock_rate=1.,now;
static double seconds(void){return now;}
static struct {int (*log)(const char*,...);} sink={printf},*host=&sink;
enum {ACTOR=0x1000,INFO=0x10000, EM=0x30000, OTHER=0x40000};
static unsigned hp=240;
static uint32_t word(uint32_t addr){
    switch(addr){
        case 0x1a51fe0:return EM;
        case OTHER+0x1428:case ACTOR+0x1428:return INFO;
        case OTHER+0x1054:case ACTOR+0x1054:return 1;
        case ACTOR+0x7420:return owning;
        case INFO+0x1b6:return 17;
        case INFO+0x370:return hp;
        default:assert(0);return 0;
    }
}
static bool guest(uint32_t addr,void *out,size_t len){
    const float p[3]={50,60,70};
    uint32_t actors[10]={ACTOR,extra?OTHER:0};
    if(addr==EM+0x1c){assert(len==sizeof actors);memcpy(out,actors,len);return true;}
    if(addr==INFO+0x370){assert(len==sizeof hp);memcpy(out,&hp,len);return true;}
    assert(addr==ACTOR+64 && len==sizeof p);memcpy(out,p,len);return true;
}
static void transmit(const void *,uint32_t);
#include "pair_hits.h"
#include "loss.h"
#include "pair_loss.h"
static int owner,peer;
static FieldHit packet;
static void transmit(const void *p,uint32_t n){
    if(n==sizeof(Receipt)){receive_receipt(p,n);return;}
    assert(n==sizeof packet);
    memcpy(&packet,p,n);
    accept_number(p,n);
    accept_number(p,n); /* retry of the same packet */
}
static void queue_number(Number n,const char *kind){
    assert(!strcmp(kind,"unassigned") && n.tone==3 && n.target==ACTOR);
    assert(n.pos[0]==50 && n.pos[1]==170 && n.pos[2]==70);
    if(owning)owner+=n.amount;else peer+=n.amount;
}
static void observe(double t,unsigned health){
    now=t;hp=health;observe_loss(ACTOR,INFO,owning);
}
static void check(void){
    pair_mode=true;now=.5;share_receipt(ACTOR,INFO);owning=false;assert(!update_recap(now));owning=true;
    observe(1.,240);
    observe(1.1,237);
    record_number((Number){.target=ACTOR,.amount=3,.start=1.2},INFO,17);
    observe(1.31,237);assert(owner==0); /* late hit */
    record_number((Number){.target=ACTOR,.amount=2,.start=1.35},INFO,17);
    observe(1.4,234);observe(1.59,234);assert(owner==1);
    owning=false;take_numbers();take_numbers();assert(peer==1);
    packet.seq++;packet.tone=4;accept_number(&packet,sizeof packet);take_numbers();assert(peer==1);
    owning=true;observe(1.7,233);observe(1.8,234);observe(2.1,234); /* heal */
    observe(2.2,233);owning=false;observe(2.3,232);owning=true;observe(2.5,231);
    observe(2.6,230);link_enabled=false;observe(2.7,230);link_enabled=true;observe(2.9,229);
    observe(3.,228);extra=true;observe(3.2,228);extra=false;observe(3.3,227);
    observe(3.4,226);observe(4.2,221);observe(4.5,221);assert(owner==1);
    observe(4.6,220);observe_loss(ACTOR,INFO+4,false);observe(4.82,219);observe(5.1,219);
    assert(owner==1);
    show_damage=false;observe(5.2,218);observe(5.4,218);assert(owner==1);
    show_damage=true;owning=false;take_numbers();assert(peer==2);
    owning=true;observe(5.5,217);observe(5.7,217);owning=false;now=6.7;
    take_numbers();assert(peer==2); /* expired after a reload */
    owning=true;ledger=(LossLedger){0};owner=peer=0;
    /* Night 10106, 16:53:04.096 melee, 04.495 new HP, 04.734 duplicate.
       The internal observer runs more often than the outgoing marker. */
    observe(10.05,1255);
    record_number((Number){.target=ACTOR,.amount=1,.start=10.096},INFO,17);
    observe(10.495,1254);observe(10.734,1254);
    assert(!owner && !ledger.count);
    /* A credit that never produced an HP drop cannot hide a later loss. */
    record_number((Number){.target=ACTOR,.amount=1,.start=10.80},INFO,17);
    observe(11.1,1254);observe(11.31,1254);observe(11.42,1253);observe(11.65,1253);
    assert(owner==1);
    owning=false;take_numbers();assert(peer==1);
    owning=true;ledger=(LossLedger){0};owner=peer=0;
}
int main(void){
    check();
    double t;
    char kind;
    unsigned value;
    while(scanf("%lf %c %u",&t,&kind,&value)==3){
        if(kind=='H'){
            record_number((Number){.target=ACTOR,.amount=(int)value,.start=t},INFO,17);
        }else{
            int before=owner;
            assert(kind=='S');observe(t,value);
            owning=false;take_numbers();owning=true;
            assert(owner==peer);
            if(owner!=before)printf("%.3f %d\n",t,owner-before);
        }
    }
    assert(feof(stdin));
    return 0;
}
