/* A deterministic owner, receipt ledger and clock. The settlement code is
   compiled unmodified. No installed game, process or network is required. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct {float pos[3];int amount;double start;uint32_t target;int lane,tone;} Number;
typedef int SRWLOCK;
#define SRWLOCK_INIT 0
#define AcquireSRWLockExclusive(p) do{assert(!*(p));*(p)=1;}while(0)
#define ReleaseSRWLockExclusive(p) do{assert(*(p));*(p)=0;}while(0)
#define AcquireSRWLockShared AcquireSRWLockExclusive
#define ReleaseSRWLockShared ReleaseSRWLockExclusive
static SRWLOCK receipt_lock;
static double clock_rate,owner_at,now;
static unsigned hp,marker,quest,owner_actor,owner_info;
static bool owned,publisher,linked,local_page,right,show_damage,trace,readable;
static unsigned credits,labels,packets,total;
static struct {unsigned epoch,id;} sending;
static const char *last;
static void log_unused(const char *fmt,...){(void)fmt;assert(0);}
static struct {void (*log)(const char *,...);} logger={log_unused},*host=&logger;
enum {E=0x10000,I=0x20000};
static bool field_link(void){return linked;}
static bool local_quest(void){return right;}
static double seconds(void){return now;}
static unsigned word(unsigned a){
    switch(a){
        case 0x1a8ad90:return quest;
        case E+0x1428:return I;
        case E+0x1054:return 1;
        case E+0x7420:return owned;
        case I+0x1b6:return marker;
        default:return 0;
    }
}
static bool guest(unsigned a,void *out,size_t n){
    if(!readable || a!=I+0x370 || n!=sizeof hp)return false;
    memcpy(out,&hp,n);return true;
}
static void record_number(Number n,unsigned info,unsigned id){
    assert(n.target==E && n.start==now && info==I && id==7 && !hp);
    ++credits;
}
static uint64_t send_number(Number n,uint16_t id,const char *kind,const float c[3]){
    assert(!hp && id==7 && c[1]==50 && n.start==now);
    assert(!strcmp(kind,"unassigned") ? n.tone==3 : n.tone<3);
    ++packets;total+=n.amount;last=kind;return 5;
}
static void queue_number(Number n,const char *kind,uint64_t key,bool remote){
    assert(n.start==now && kind==last && key==5 && !remote);++labels;
}
#include "birch_floor.h"
static void reset(void){
    birch_reset();clock_rate=1.;now=owner_at=100.;hp=1;
    quest=160;owner_actor=E;owner_info=I;marker=sending.id=7;sending.epoch=22;
    owned=publisher=linked=local_page=right=show_damage=readable=true;
    credits=labels=packets=total=0;last=NULL;
}
static bool stage(BirchTicket t,int amount,const char *kind){
    Number n={.start=now,.amount=amount,.target=E};
    return birch_stage(t,n,I,7,kind,(float[3]){11,50,0});
}
static void hold(void){assert(stage(birch_before(E,I),1,"melee"));}
static void verify(unsigned count,unsigned sum){
    assert(packets==count && credits==count && labels==(show_damage?count:0) && total==sum);
    assert(!receipt_lock && !birch_lock);
}
int main(void){
    const char *kinds[]={"melee","projectile","explosion","report","peer","blast"};
    for(unsigned i=0;i<6;i++){
        reset();hp=2;BirchTicket t=birch_before(E,I);hp=1;
        assert(!stage(t,1,kinds[i])); /* 2 -> 1 uses normal credit */
        reset();t=birch_before(E,I);hp=0;
        assert(stage(t,11,kinds[i]));verify(1,11);assert(last==kinds[i]);
        birch_resolve(E,I);verify(1,11); /* immediate lethal overkill */
        reset();assert(stage(birch_before(E,I),1,kinds[i]));
        now+=.033;birch_resolve(E,I);verify(0,0);
        now+=.033;hp=0;birch_resolve(E,I);verify(1,1);assert(last==kinds[i]);
        birch_resolve(E,I);verify(1,1);
    }
    /* Willow #764-767 then #768. Arrival offsets and first zero marker
       are recorded. Individual callback return values are modeled. */
    reset();
    const double stamps[]={.442,.907,1.207,1.676};
    for(unsigned i=0;i<4;i++){
        now=owner_at=100.+stamps[i];hold();
        for(unsigned j=0;j<4;j++){now+=.033;birch_resolve(E,I);}
        verify(0,0);assert(!birch_pending.epoch);
    }
    now=owner_at=137.447;hold();now=137.482;hp=0;birch_resolve(E,I);
    verify(1,1);assert(!strcmp(last,"melee"));
    for(int i=0;i<16;i++){
        reset();hold();now+=.040;hp=0;
        switch(i){
            case 0:now+=1.;break;
            case 1:owner_actor++;break;
            case 2:owner_info++;break;
            case 3:quest++;break;
            case 4:sending.epoch++;break;
            case 5:publisher=false;break;
            case 6:local_page=false;break;
            case 7:linked=false;break;
            case 8:right=false;break;
            case 9:readable=false;break;
            case 10:hp=2;break;
            case 11:marker++;break;
            case 12:owned=false;break;
            case 13:now-=.100;break;
            case 14:owner_at-=1.;break;
            case 15:birch_reset();break;
        }
        birch_resolve(E,I);verify(0,0);assert(!birch_pending.epoch);
    }
    reset();hold();now+=.015;hold();now+=.020;hp=0;birch_resolve(E,I);
    verify(1,1);assert(!strcmp(last,"unassigned"));
    reset();hold();now+=.025;BirchTicket t=birch_before(E,I);hp=0;assert(stage(t,6,"blast"));
    birch_resolve(E,I);verify(1,6);assert(!strcmp(last,"blast"));
    reset();owner_at-=1.;hold();verify(0,0);assert(!birch_pending.epoch);
    t=birch_before(E,I);hp=0;assert(!stage(t,1,"melee")); /* direct kill */
    reset();show_damage=false;hold();now+=.035;hp=0;birch_resolve(E,I);verify(1,1);
    reset();hold();now+=.1;birch_resolve(E,I);hp=0;birch_resolve(E,I);verify(0,0);
    puts("Willow 4 held + 1 finisher, six attack sources and 16 rejection cases passed.");
}
