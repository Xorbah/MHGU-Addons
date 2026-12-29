#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include "replica_actual.h"
enum { GU_TRAVEL=0x6402 };
#include "timing.h"
#include "elm_ground.h"
#include "elm_fixture.h"
#ifdef NDEBUG
#error Assertions must remain enabled
#endif

enum Case {
    CLEAN,NO_HISTORY,ONE_RECORD,UNRELATED_HISTORY,ALREADY_USED,OLD_MATCH,
    CROWD,OWNER_CHANGED,QUEST_CHANGE,EPOCH_CHANGE,WRONG_ID,SWAPPED_INFO,
    BAD_BOUND,HIGH_ACTION,TRAVEL,LOCAL_TRAVEL,BAD_MARKER,BAD_MARKER_AGE,
    BAD_RECEIPT_AGE,BAD_TIME,FUTURE_TIME,MISSING_RECEIPT,WRONG_TOTAL,
    WRONG_DELTA,NO_PREV,MISSING_MIDDLE,PRIOR_BAD_MARK,WRONG_PUBLISH_TIME,
    NEWER_HEALTH,OUTSIDE_DECK,INVALID_X,INVALID_STATUS,GUEST_DEAD,OWNER_DEAD,
    EQUAL_HP,NO_FOLLOW,REJECTED,UNMATCHED,PAUSED,BRIDGING,RECOVERING,
    HOLDING,PERMISSION,DEPARTING,ACTIVE_FLIGHT,NO_PARTY,NO_PAGE_STATUS,
    FINAL_SNAPSHOT_CHANGED,FINAL_VERSION_CHANGED,LIFTING,HOPPING,CASES
};
static ElmHistory elm_history;
static ElmReading mock;
static uint32_t native_hp;
static uint32_t word(uint32_t addr){
    if(addr==mock.info+0x370)return native_hp;
    if(addr==mock.actor+0x1428)return mock.info;
    assert(addr==mock.actor+0x7420);
    return 0;
}
static ElmReading elm_read(uint32_t en,uint32_t info,uint32_t epoch,
    FieldSample p,unsigned action,int v,uint32_t marker,const float pos[3],uint32_t hp){
    (void)en;(void)info;(void)epoch;(void)p;(void)action;(void)v;(void)marker;(void)pos;(void)hp;
    return mock;
}
static ElmReading reading(Row r,bool high){
    return (ElmReading){
        .point=r.p,.actor=31,.info=32,.quest=33,.epoch=34,.marker=r.marker,
        .seq=high?568:569,.total=1460-r.p.health,.amount=1,.action=0x1402,.local_action=0x1402,
        .now=r.p.time+r.age,.marker_age=.105,.receipt_age=.125,
        .party={r.packet[0],r.packet[1],r.packet[2]},.matched=true,.status=true,.bound=true};
}
static int run(unsigned i,unsigned bad){
    elm_clear(&elm_history);
    for(unsigned j=0;j<3;j++){
        Row r=recorded[j];
        ElmReading m=reading(r,true);
        if(bad==NO_HISTORY || (bad==ONE_RECORD && j))continue;
        if(bad==UNRELATED_HISTORY)m.point.health++;
        if(bad==OLD_MATCH){m.point.time-=4.;m.now-=4.;}
        if(bad==HIGH_ACTION)m.local_action=GU_TRAVEL;
        elm_record(&elm_history,m,r.native);
    }
    Row prior=recorded[i-1],cur=recorded[i];
    ElmReading m=reading(prior,false);
    if(bad==PRIOR_BAD_MARK)m.party[0]+=500.f;
    if(bad!=NO_PREV)elm_record(&elm_history,m,prior.native);
    mock=reading(cur,false);
    FieldSample p=cur.p,prev=prior.p,middle=prev;
    if(bad==ALREADY_USED)elm_history.consumed=p.serial;
    if(bad==CROWD)mock.bound=false;
    if(bad==OWNER_CHANGED)mock.actor++;
    if(bad==QUEST_CHANGE)mock.quest++;
    if(bad==EPOCH_CHANGE)mock.epoch++;
    if(bad==WRONG_ID)mock.point.id++;
    if(bad==SWAPPED_INFO)mock.info++;
    if(bad==BAD_BOUND)mock.actor=0;
    if(bad==TRAVEL)mock.action=GU_TRAVEL;
    if(bad==LOCAL_TRAVEL)mock.local_action=GU_TRAVEL;
    if(bad==BAD_MARKER)mock.party[0]+=300.f;
    if(bad==BAD_MARKER_AGE)mock.marker_age=.20;
    if(bad==BAD_RECEIPT_AGE)mock.receipt_age=.36;
    if(bad==BAD_TIME)mock.now+=.1;
    if(bad==FUTURE_TIME)mock.now=p.time-.01;
    if(bad==MISSING_RECEIPT)mock.seq=0;
    if(bad==WRONG_TOTAL)mock.total++;
    if(bad==WRONG_DELTA)mock.amount++;
    if(bad==MISSING_MIDDLE)middle.serial--;
    if(bad==WRONG_PUBLISH_TIME)middle.time+=.01;
    if(bad==NEWER_HEALTH)prev.health++;
    if(bad==OUTSIDE_DECK)cur.native[0]+=20;
    if(bad==INVALID_X)cur.native[0]=NAN;
    if(bad==INVALID_STATUS)mock.status=false;
    if(bad==OWNER_DEAD)p.health=0;
    if(bad==UNMATCHED)mock.matched=false;
    unsigned before=bad==GUEST_DEAD?0:bad==EQUAL_HP?p.health:p.health+1u;
    uint32_t hp=before,id=p.id,en=mock.actor,info=mock.info,epoch=mock.epoch;
    native_hp=before;
    struct {int version;uint32_t owner_agrees;} page={4,bad==NO_PAGE_STATUS?0:ELM_OWNER_STATUS},*local_page=&page;
    struct {unsigned actor,epoch,pause,seq;} relock={0},departure={.pause=bad==DEPARTING},
        larch={.epoch=bad==ACTIVE_FLIGHT},departure_marker={.seq=mock.marker};
    int version=4;
    unsigned action=mock.action;
    float pos[3]={cur.native[0],cur.native[1],cur.native[2]},native[3]={pos[0],pos[1],pos[2]};
    double now=mock.now;
    bool permission=bad==PERMISSION,ready=bad!=NO_FOLLOW,plain=true,distinct=true,
         held=false,holding=bad==HOLDING,corroborated=bad!=NO_PARTY,hop=bad==HOPPING,lift=bad==LIFTING;
    FollowState follower={.previous=prev,.last=m.now,.good=3,.matched_at=m.now,
            .bridge=bad==BRIDGING,.paused=bad==PAUSED,.recovering=bad==RECOVERING};
    if(bad==REJECTED)follower.good=0;
    float baseline_pos[3]={pos[0],pos[1],pos[2]};
    uint32_t baseline_hp=hp;
    FollowState baseline=follower;
    bool ok=!holding && follow_sample(&baseline,p,now,id,baseline_pos,&baseline_hp,corroborated,permission);
    (void)held;
#include "check.inc"
    assert(ok && native_hp==baseline_hp && hp==baseline_hp);
    if(elm_commit){
        assert(separation(pos,p.pos)==0.f && hp==p.health && hp<before);
        assert(elm_history.consumed==p.serial && !elm_history.low.point.serial);
        assert(!elm_proof(&elm_history,&mock,middle,prev,native,before));
        if(!bad)printf("owner %u witness %u ordinary %.2f corrected %.2f HP %u -> %u unchanged from ordinary\n",
            p.serial,elm_witness,separation(baseline_pos,p.pos),separation(pos,p.pos),before,hp);
    }else if(bad!=INVALID_X)assert(separation(pos,baseline_pos)<.001f);
    return elm_commit;
}
int main(void){
    for(unsigned i=4;i<=8;i+=2){
        assert(run(i,CLEAN));
        for(unsigned bad=1;bad<CASES;bad++){
            if(run(i,bad)){printf("unexpected grant at %u case %u\n",i,bad);fflush(stdout);return 1;}
        }
    }
    printf("%d refusals per case / %d total, ordinary HP and XYZ fallback unchanged.\n",CASES-1,3*(CASES-1));
}
