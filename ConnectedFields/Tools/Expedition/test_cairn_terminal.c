/* Compile the real contact, blast and hitsync observer bodies extracted from
 * each HUD. Native calls below operate on a single in-memory fixture only. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct {uint32_t r[16];} GuestCpu;
typedef void (*GuestHandler)(GuestCpu *);
enum {HIT=1, BLAST=2, AGGRO=3, ACTOR=0xc2700b0, INFO=0xc2714f0};
static bool pair_mode,linked,quest_ok,hp_read,id_read,owner,trace,local_page,publisher,show_status;
static uint32_t hp,result_hp,room,id,damage;
static int16_t parts[8];
static unsigned hit_calls,blast_calls,aggro_calls,apply_calls,receipts,tracks,losses,effects,focused;
static unsigned numbers,amount;
static const char *kind;
static int who;
static bool projectile,burst_flag,inside_blast;
static uint64_t counter,*frame=&counter;
static double seconds(void){return 0.;}
static void fail_log(const char *msg,...){(void)msg;assert(false);}
static struct Host {void (*log)(const char *,...);} logger={fail_log},*host=&logger;
static bool local_quest(void){return quest_ok;}
static bool field_link(void){return linked;}
static uint32_t monster_info(uint32_t en){return en==ACTOR?INFO:0;}
static int hunter_of(uint32_t attack,bool *shot,bool *burst){
    assert(attack==9);*shot=projectile;*burst=burst_flag;return who;
}
static uint32_t word(uint32_t where){
    if(where==ACTOR+0x1428)return INFO;
    if(where==ACTOR+0x7420)return owner;
    if(where==ACTOR+0x1054)return room;
    if(where==INFO+0x1b6)return id;
    if(where==INFO+0x370)return hp;
    assert(false);return 0;
}
static bool guest(uint32_t where,void *out,size_t n){
    if(where==INFO+0x488 && n==sizeof parts){memcpy(out,parts,n);return true;}
    if(where==INFO+0x370 && n==4 && hp_read){memcpy(out,&hp,n);return true;}
    if(where==INFO+0x1b6 && n==2 && id_read){uint16_t v=id;memcpy(out,&v,n);return true;}
    return false;
}
static void focus(uint32_t a,uint32_t i,bool own){assert(a==ACTOR&&i==INFO);(void)own;focused++;}
static void emit_hit(uint32_t a,uint32_t i,int value,int tone,const char *source){
    assert(a==ACTOR&&i==INFO&&tone>=0&&tone<=2);
    if(value>0){kind=source;numbers++;amount+=value;}
}
static void share_track(uint32_t a,uint32_t i){assert(a==ACTOR&&i==INFO);tracks++;}
static void share_receipt(uint32_t a,uint32_t i){assert(a==ACTOR&&i==INFO);receipts++;}
static void share_effects(uint32_t a,uint32_t i){assert(a==ACTOR&&i==INFO);effects++;}
static void observe_loss(uint32_t a,uint32_t i,bool active){
    assert(a==ACTOR&&i==INFO&&active==owner);losses++;
}
static void deal(void){parts[0]+=(int16_t)damage;hp=result_hp;}
static void call_next(GuestCpu *cpu,uint32_t cb){
    (void)cpu;
    if(cb==HIT){hit_calls++;deal();}
    else if(cb==BLAST){blast_calls++;deal();}
    else {assert(cb==AGGRO);aggro_calls++;}
}

/* The runner inserts the untouched delta function and observer block here. */
#include "callbacks.h"

static void fake_native(GuestCpu *cpu){
    apply_calls++;
    if(inside_blast)observe_blast(cpu);
    else deal();
    observe_aggro(cpu);
}
static void reset(uint32_t before,uint32_t after,unsigned value){
    pair_mode=linked=quest_ok=hp_read=id_read=owner=show_status=true;
    projectile=burst_flag=inside_blast=trace=local_page=publisher=false;
    hp=before;result_hp=after;damage=value;room=1;id=11;who=0;
    hit_calls=blast_calls=aggro_calls=apply_calls=receipts=tracks=losses=effects=focused=0;
    numbers=amount=0;kind=NULL;
    memset(parts,0,sizeof parts);
    native_apply=fake_native;
    assert(!pending_report);
}
static void exercise(const char *source,bool expected){
    GuestCpu cpu={.r={ACTOR,0,0}};
    if(!strcmp(source,"report")||inside_blast){
        observe_apply(&cpu);
        assert(apply_calls==1 && aggro_calls==1 && losses==1 && !pending_report);
        assert(receipts==owner && tracks==owner && effects==owner);
        assert(focused==(unsigned)(owner&&!inside_blast&&damage>0));
        assert(blast_calls==inside_blast);
    }else if(!strcmp(source,"blast")){
        observe_blast(&cpu);assert(blast_calls==1);
    }else{
        cpu.r[1]=9;cpu.r[2]=ACTOR;
        who=!strcmp(source,"peer");
        burst_flag=!strcmp(source,"explosion");
        projectile=burst_flag||!strcmp(source,"projectile");
        observe_hit(&cpu);assert(hit_calls==1 && focused==1);
    }
    assert(hp==result_hp && parts[0]==(int16_t)damage);
    assert(numbers==expected && amount==(expected?damage:0));
    if(expected)assert(!strcmp(kind,source));
}
static void controls(void){
    const char *types[]={"melee","projectile","peer","explosion","report","blast"};
    for(unsigned i=0;i<sizeof types/sizeof *types;i++){
        const char *type=types[i];
        reset(1,0,11);exercise(type,true);          /* genuine overkill */
        reset(1,0,1);exercise(type,true);           /* exact killing hit */
        reset(20,9,11);exercise(type,true);
        reset(0,0,11);exercise(type,!GUARDED);
        reset(0,5,11);exercise(type,!GUARDED);     /* sampled before callback */
        reset(0,0,11);hp_read=false;exercise(type,true);
        reset(0,0,11);id_read=false;exercise(type,true);
        reset(0,0,11);pair_mode=false;exercise(type,true);
        reset(0,0,11);linked=false;exercise(type,true);
        reset(0,0,11);quest_ok=false;exercise(type,true);
        reset(0,0,11);room=2;exercise(type,true);
        if(strcmp(type,"report")){reset(0,0,11);id=10000;exercise(type,true);}
    }
    reset(0,0,11);inside_blast=true;exercise("blast",!GUARDED);
    reset(11,0,11);inside_blast=true;exercise("blast",true);
    reset(5,5,0);exercise("report",false);
    reset(10,0,10);owner=false;exercise("report",false);
    /* Exercise restoration of a previously suspended remote callback. */
    reset(0,0,9);
    Pending outer={.en=ACTOR+1};pending_report=&outer;
    GuestCpu nested={.r={ACTOR,0,0}};
    observe_apply(&nested);
    assert(pending_report==&outer && numbers==!GUARDED && receipts==1 && effects==1);
    pending_report=NULL;
}
int main(void){
    controls();
    unsigned seq,before,after,value;
    char source[24];
    while(scanf("%u %23s %u %u %u",&seq,source,&before,&after,&value)==5){
        reset(before,after,value);
        exercise(source,!GUARDED||before!=0);
        printf("%u %u %u\n",seq,numbers,amount);
    }
    assert(feof(stdin));
    return 0;
}
