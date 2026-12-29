"""Replay both interruption schedules with simulated cart, room and network states."""
from pathlib import Path
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HARNESS = r'''
/* Replay policy only. Guest memory, network and frame scheduling are stubs.
   Ledger, event amounts, timestamps and settle policy come from the trial. */
#include <stdbool.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "receipt.h"
#include "thicket_events.h"

typedef struct {unsigned seq; int sent,at,amount;} Event;
/* Numbered ID, send ms, receipt/settle ms, amount. Negative means aggregate. */
static const Event period1[]={
    {44,237,244,1},
    {45,337,354,1},
    {46,1022,1035,1},
    {47,1092,1112,1},
    {48,1306,1366,1},
    {49,1617,1626,1},
    {50,1870,1881,8},
    {51,1902,1928,8},
    {52,3370,3445,10},
    {53,3598,3642,1},
    {54,3703,3722,1},
    {55,4106,4122,1},
    {56,5759,5777,2},
    {57,6082,6135,3},
    {58,6115,6135,2},
    {59,6836,6862,1},
    {60,8014,8054,2},
    {61,8416,8443,6},
    {62,8593,8621,1},
    {63,8675,8678,1},
    {64,9132,9155,1},
    {65,9646,9666,11},
    {66,29592,29609,1},
    {67,31080,35117,-1},
    {68,40815,40819,1},
    {69,44566,44574,1},
    {70,44737,44749,1},
    {71,51583,51623,2},
};
enum { RESUME1=52884 };
static const Event period2[]={
    {133,692,718,11},
    {134,1081,1096,1},
    {135,6282,6314,1},
    {136,11635,11642,1},
    {137,12567,12587,1},
    {138,12648,12655,1},
    {139,17207,17223,6},
    {140,30435,30456,11},
    {141,33838,33856,1},
    {142,34183,34189,2},
    {143,34241,34257,2},
    {144,39746,39774,1},
    {145,39925,39942,1},
    {146,41037,41045,11},
    {147,41225,41246,1},
    {148,41258,41278,1},
    {149,41382,41412,1},
    {150,42375,42399,1},
    {151,42408,42433,1},
    {152,42516,42533,1},
    {153,44081,44086,11},
    {154,47092,47122,6},
    {155,48194,48221,6},
    {156,48842,48861,1},
    {157,50387,50397,1},
    {158,51751,51770,1},
    {159,55958,55972,11},
    {160,56000,56004,1},
};
enum { RESUME2=56919 };
enum { FAINT=27029, ROOM0=31808, REENTER=35384 };


static bool pair_mode=true,show_damage=true,clock_rate=true,link_enabled=true,trace=false;
static bool online=true,foreign=false,publisher=false,live_actor=true;
static bool connected(void){return online;}
static bool crossplay(void){return foreign;}
static uint32_t gc=0x1000,quest=0x2000,data=0x3000,room=0x101,slot=1,number=10106,hp=100;
static void *local_page=&gc;
static uint32_t word(uint32_t addr){
    if(addr==0x1a8ca48)return gc;
    if(addr==0x1a8ad90)return quest;
    if(addr==quest+0xa4)return data;
    if(addr==data+8)return number;
    if(addr==gc+0x30)return slot;
    if(addr==gc+0x48)return room;
    if(addr==0x1a85b58)return 0x4000;
    if(addr==0x4020)return 0x5000;
    return 0;
}
static bool guest(uint32_t addr,void *value,size_t n){
    if(addr!=0x5000+0x13d4 || n!=4)return false;
    uint32_t v=hp<<16;memcpy(value,&v,4);return true;
}
static bool local_quest(void){return number==10106;}
static bool field_link(void){return pair_mode && link_enabled && connected() && !crossplay() && room==0x101;}
static void AcquireSRWLockExclusive(int *p){assert(!*p);*p=1;}
static void ReleaseSRWLockExclusive(int *p){assert(*p);*p=0;}
static int receipt_lock,thicket_lock;
static double now,receipt_at;
static double seconds(void){return now;}
static struct Host {int (*log)(const char *,...);} logger={printf},*host=&logger;
static int held_logs,rejoined_logs,abandoned_logs;
static int count_logs(const char *fmt,...){
    if(strstr(fmt,"cart hold"))held_logs++;
    if(strstr(fmt,"cart rejoin"))rejoined_logs++;
    if(strstr(fmt,"cart abandon"))abandoned_logs++;
    return 0;
}
static Receipt latest_receipt;
static ReceiptCursor cursor;
static Recap recap,resumed_recap;
static uint32_t resumed_epoch;
static bool thicket_visible;
static ThicketLabels unseen;
static unsigned folds;
static const Event *incoming;
static void take_numbers(void){
    if(!incoming)return;
    unsigned n=incoming->seq,v=(unsigned)incoming->amount;
    uint32_t epoch=latest_receipt.epoch;
    incoming=NULL;
    if(!field_link() || already_shown(&cursor,epoch,n))return;
    mark_shown(&cursor,epoch,n,v);
    thicket_note(&unseen,epoch,v,now);
}
static bool update_recap(double t){
    if(!field_link() || !live_actor || t<receipt_at || t-receipt_at>.55)return false;
    if(cursor.paid.epoch!=latest_receipt.epoch || t-cursor.last>45.)recap=(Recap){0};
    if(settle(&cursor,&latest_receipt,t,&recap))folds++;
    return recap.count && t>=recap.start && t-recap.start<5.;
}
#include "thicket_pump.h"

static void tick(int ms,bool draw,bool fresh){
    now=10.+ms/1000.;
    if(fresh)receipt_at=now;
    thicket_pump(draw);
    assert(!thicket_lock && !receipt_lock);
}
static void start(unsigned seq){
    thicket_discard();
    cursor=(ReceiptCursor){0};
    recap=(Recap){0};
    latest_receipt=(Receipt){.tag=RECEIPT_TAG,.epoch=1946630620,.area=1,.seq=seq,.total=seq,.id=7};
    folds=0;incoming=NULL;room=0x101;number=10106;slot=1;gc=0x1000;quest=0x2000;data=0x3000;
    hp=100;online=true;foreign=false;live_actor=true;publisher=false;local_page=&gc;
    tick(0,true,true);
}
static void deliver(const Event *e){
    assert(latest_receipt.seq+1==e->seq);
    receipt_add(&latest_receipt,(unsigned)e->amount);
    incoming=e;tick(e->at,false,true);
    incoming=e;tick(e->at,false,true); /* repeated delivery cannot add a second label */
}
static void replay(const Event *events,int resume,bool with_cart){
    start(events[0].seq-1);
    int prev=0;
    for(unsigned j=0;j<28;j++){
        const Event *e=&events[j];
        if(e->amount<0){
            assert(with_cart && e->seq==67 && e->amount==-1);
            /* Room messages lag the local gate. Infer its latest plausible
               return from the actual aggregate and 450 ms settle minimum.
               Entry is bracketed by the last replica check and owner #67.
               The unavailable connection and room bytes are assumptions. */
            for(int ms=prev+100;ms<e->sent;ms+=100){
                if(ms>=FAINT)hp=0;
                tick(ms,false,true);
            }
            room=0;
            tick(e->sent,false,false);
            receipt_add(&latest_receipt,1);
            for(int ms=e->sent+100;ms<e->at-451;ms+=100)tick(ms,false,false);
            assert(cart.held && e->sent<=ROOM0 && e->at<REENTER);
            room=0x101;hp=100;
            tick(e->at-451,false,true);
            assert(!cart.held && cursor.waiting);
            tick(e->at,false,true);
            assert(folds==1 && !recap.count && cursor.paid.seq==67);
        }else{
            for(int ms=prev+100;ms<e->at;ms+=100)tick(ms,false,true);
            deliver(e);
        }
        prev=e->at;
    }
    for(int ms=prev+100;ms<resume;ms+=100)tick(ms,false,true);
    tick(resume,true,true);
    Recap r;
    assert(thicket_snapshot(now,&r));
    assert(r.count==(with_cart?28u:27u) && r.total==(with_cart?72u:94u));
    assert(!r.detail && !unseen.count && !unseen.old.count);
    assert(folds==(unsigned)with_cart && cursor.paid.seq==events[27].seq);
    printf("IDs %u..%u: %u expired / %u damage, %u live, %u settled gap\n",
           events[0].seq,events[27].seq,r.count,r.total,28-r.count,folds);
    tick(resume+25,true,true);
    assert(thicket_snapshot(now,&r) && r.start==resumed_recap.start && r.start<now);
    assert(!thicket_snapshot(now+5.,&r));
}
static void held(void){
    start(0);
    static const Event e={1,15,20,4};
    deliver(&e);hp=0;tick(90,false,true);room=0;tick(100,false,false);
    assert(cart.held && unseen.count==1);
}
static void guards(void){
    for(int i=0;i<12;i++){
        held();
        switch(i){
        case 0:online=false;break;
        case 1:foreign=true;break;
        case 2:slot=0;break;
        case 3:quest+=8;break;
        case 4:data+=4;break;
        case 5:number=10107;break;
        case 6:gc+=4;break;
        case 7:publisher=true;break;
        case 8:room=0x202;break;
        case 9:local_page=NULL;break;
        case 10:cursor.paid.epoch++;break;
        case 11:break;
        }
        tick(i==11?1300:150,false,false);
        assert(!cart.held && !unseen.count && !unseen.old.count);
    }
    /* The second transition in Bracken took about 10.24 seconds.
       A fresh validated receipt is still required before any presentation. */
    held();for(int i=200;i<=10300;i+=100)tick(i,false,false);
    assert(cart.held && !thicket_publication_allowed());
    room=0x101;hp=100;tick(10340,true,true);
    assert(!cart.held && resumed_recap.count==1 && resumed_recap.total==4);
    publisher=true;assert(thicket_publication_allowed());publisher=false;
    number=10107;assert(thicket_publication_allowed());number=10106;
    local_page=NULL;assert(thicket_publication_allowed());local_page=&gc;
    held();for(int i=200;i<=12200;i+=100)tick(i,false,false);
    assert(!cart.held && !unseen.count);
    held();room=0x101;tick(200,true,false);
    Recap old;
    assert(cart.held && !thicket_snapshot(now,&old)); /* no post-return receipt */
    tick(500,true,true);assert(!cart.held && !resumed_recap.count);
    held();room=0x101;latest_receipt.epoch++;tick(200,true,true);
    assert(!cart.held && !unseen.count && !resumed_recap.count);
    held();room=0x101;latest_receipt.id++;tick(200,true,true);
    assert(!cart.held && !unseen.count && !resumed_recap.count);
    held();room=0x101;live_actor=false;tick(200,true,true);tick(1150,true,true);
    assert(!cart.held && !unseen.count && !resumed_recap.count);
    start(0);room=0;tick(100,false,false);assert(!cart.held);
    start(0);hp=0;tick(580,false,false);room=0;tick(610,false,false);assert(!cart.held);
    start(0);hp=0;tick(100,false,true);room=0;tick(50,false,false);assert(!cart.held);
    start(0);Recap g={.start=1.,.count=1,.total=9,.detail=1,.values={9}};
    thicket_note(&unseen,3,2,.01);
    assert(!thicket_fold(&unseen,4,1.,&g) && !thicket_fold(&unseen,3,1.2,&g));
    assert(thicket_fold(&unseen,3,1.,&g));
    assert(thicket_presented(&unseen,3,1.,&old) && old.count==2 && old.total==11 &&
           old.detail==2 && old.values[0]==2 && old.values[1]==9);
    assert(!thicket_presented(&unseen,3,1.1,&old));
    puts("Cart, stale, identity, duplicate, expiry and connection guards passed.");
}
static void diagnostics(void){
    logger.log=count_logs;trace=true;
    held();
    for(int ms=200;ms<=1200;ms+=100)tick(ms,false,false);
    room=0x101;hp=100;
    for(int ms=1300;ms<=1800;ms+=100)tick(ms,false,true);
    assert(held_logs==1 && rejoined_logs==1 && abandoned_logs==0);
    held();online=false;
    for(int ms=200;ms<=1200;ms+=100)tick(ms,false,false);
    assert(held_logs==2 && rejoined_logs==1 && abandoned_logs==1);
    start(0);room=0;
    for(int ms=100;ms<=1200;ms+=100)tick(ms,false,false);
    assert(held_logs==2 && rejoined_logs==1 && abandoned_logs==1);
    start(0);hp=0;tick(580,false,false);room=0;
    for(int ms=600;ms<=1200;ms+=100)tick(ms,false,false);
    assert(held_logs==2 && rejoined_logs==1 && abandoned_logs==2);
    puts("One-shot cart diagnostics passed.");
}
int main(void){
    replay(period1,RESUME1,true);replay(period2,RESUME2,false);guards();diagnostics();return 0;
}

'''

class ThicketCart(unittest.TestCase):
    def test_interruptions_and_safe_reentry(self):
        cc = os.environ.get("CC")
        if cc:
            compiler = [cc] if Path(cc).is_file() else shlex.split(cc, posix=os.name != "nt")
        elif shutil.which("zig"):
            compiler = ["zig", "cc"]
        else:
            compiler = [next((c for c in ("cc", "clang", "gcc") if shutil.which(c)), "")]
        if not compiler[0]:
            self.skipTest("A C11 compiler or Zig is required")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "labels.c"
            exe = Path(tmp) / ("labels.exe" if os.name == "nt" else "labels")
            source.write_text(HARNESS, encoding="utf-8")
            subprocess.run([*compiler, "-std=c11", "-O0", "-I", str(HERE),
                            str(source), "-o", str(exe), "-lm"], check=True, cwd=tmp)
            subprocess.run([str(exe)], check=True, cwd=tmp)


if __name__ == "__main__":
    unittest.main()
