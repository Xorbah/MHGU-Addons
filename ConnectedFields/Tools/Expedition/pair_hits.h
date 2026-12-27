/* Display-only damage for a pair of matching Expedition clients.
   The actor owner observes accepted hit/aggro events. The remote game's
   collision prediction can land on a different frame or body part. */
enum { FIELD_HIT_TAG=0x044448cf, HIT_QUEUE=64 };
typedef struct {
    uint32_t tag,seq,amount,epoch;
    uint16_t id;
    uint8_t area,tone;
    float offset[3]; /* impact relative to the owner actor, in world axes */
} FieldHit;
typedef struct {FieldHit hit; double at;} FieldArrival;
static FieldArrival inbox[HIT_QUEUE];
static SRWLOCK inbox_lock=SRWLOCK_INIT;
static unsigned write_hit,read_hit;

static bool pair_mode;
static bool field_link(void){
    return pair_mode && link_enabled && connected() && !crossplay() && connected_hunt();
}
#include "receipt.h"
#include "pair_receipt.h"
static void queue_number(Number n,const char *kind);
static void accept_number(const void *data,uint32_t len){
    if(!pair_mode || !clock_rate || len!=sizeof(FieldHit))return;
    FieldHit v;
    memcpy(&v,data,sizeof v);
    if(v.tag!=FIELD_HIT_TAG || !v.epoch || v.id>=10000 || v.area!=1 || v.tone>3 ||
       !v.amount || v.amount>99999 || !v.seq)return;
    float distance=0.f;
    for(unsigned j=0;j<3;j++)distance+=v.offset[j]*v.offset[j];
    if(!(distance<4000.f*4000.f))return;
    double now=seconds();
    AcquireSRWLockExclusive(&inbox_lock);
    for(unsigned j=0;j<HIT_QUEUE;j++)if(inbox[j].hit.epoch==v.epoch && inbox[j].hit.seq==v.seq && now-inbox[j].at<3.){
        ReleaseSRWLockExclusive(&inbox_lock);
        return;
    }
    inbox[write_hit++%HIT_QUEUE]=(FieldArrival){v,now};
    if(write_hit-read_hit>HIT_QUEUE)read_hit=write_hit-HIT_QUEUE;
    ReleaseSRWLockExclusive(&inbox_lock);
}
static void send_number(Number n,uint16_t id,const char *kind,const float center[3]){
    uint32_t info=word(n.target+0x1428);
    AcquireSRWLockExclusive(&receipt_lock);
    bind_receipt(n.target,info,id,n.start);
    receipt_add(&sending,(unsigned)n.amount);
    uint32_t sequence=sending.seq,epoch=sending.epoch;
    ReleaseSRWLockExclusive(&receipt_lock);
    /* In a two-player hunt, a report accepted on the owner came from
       the other hunter. Preserve the local colour on that hunter's HUD. */
    FieldHit v={.tag=FIELD_HIT_TAG,.seq=sequence,.epoch=epoch,.amount=n.amount,.id=id,.area=1,
        .tone=n.tone>=2?n.tone:(!strcmp(kind,"report")||!strcmp(kind,"peer"))?0:1};
    for(unsigned j=0;j<3;j++)v.offset[j]=n.pos[j]-center[j];
    transmit(&v,sizeof v);
    if(trace)host->log("[field-%s] sent %u amount %u\n",v.tone==3?"loss":"hit",v.seq,v.amount);
}
/* The network callback never looks up actors or changes game state.
   Resolve the local actor and validate the position on the drawing thread. */
static void take_numbers(void){
    if(!pair_mode)return;
    FieldArrival batch[HIT_QUEUE];
    unsigned count=0;
    AcquireSRWLockExclusive(&inbox_lock);
    while(read_hit!=write_hit && count<HIT_QUEUE)batch[count++]=inbox[read_hit++%HIT_QUEUE];
    ReleaseSRWLockExclusive(&inbox_lock);
    if(!count || !show_damage || !field_link())return;
    uint32_t em=word(0x1a51fe0),actors[10];
    if(!em||!guest(em+0x1c,actors,sizeof actors))return;
    for(unsigned i=0;i<count;i++){
        const FieldHit *v=&batch[i].hit;
        if(seconds()-batch[i].at>.75 || already_shown(&cursor,v->epoch,v->seq))continue;
        if(cursor.paid.epoch && (int32_t)(v->epoch-cursor.paid.epoch)<0)continue;
        for(unsigned j=0;j<10;j++){
            uint32_t en=actors[j],info=en?word(en+0x1428):0;
            if(!info || (word(en+0x7420)&255) || (word(en+0x1054)&255)!=v->area ||
               (word(info+0x1b6)&65535)!=v->id)continue;
            /* The native guest actor can lag behind a fast leap. Resolve the
               hit where this hunter sees the monster. Quest 10106 has one
               large target. Do not project a value onto an ambiguous match. */
            unsigned matches=0;
            for(unsigned k=0;k<10;k++){
                uint32_t other=actors[k],ref=other?word(other+0x1428):0;
                if(ref && (word(other+0x1054)&255)==v->area &&
                   (word(ref+0x1b6)&65535)==v->id)matches++;
            }
            if(matches!=1)break;
            float pos[3];
            if(!guest(en+0x40,pos,sizeof pos))continue;
            if(!(fabsf(pos[0])<150000.f&&fabsf(pos[1])<150000.f&&fabsf(pos[2])<150000.f))continue;
            Number n={.start=batch[i].at,.target=en,.amount=(int)v->amount,.tone=v->tone};
            for(unsigned a=0;a<3;a++)n.pos[a]=pos[a]+v->offset[a];
            if(trace)host->log("[field-anchor] %u center %.1f %.1f %.1f offset %.1f %.1f %.1f\n",
                v->seq,pos[0],pos[1],pos[2],v->offset[0],v->offset[1],v->offset[2]);
            mark_shown(&cursor,v->epoch,v->seq,v->amount);
            queue_number(n,v->tone==3?"unassigned":"confirmed");
            if(trace)host->log("[field-%s] received %u amount %u\n",v->tone==3?"loss":"hit",v->seq,v->amount);
            break;
        }
    }
}
