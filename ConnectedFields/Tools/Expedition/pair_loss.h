/* Keep unassigned HP changes separate from hunter damage and status buildup.
   Only the paired quest's owner emits them. No reading from a follower replica. */
#include "stall_credit.h"
static LossLedger ledger;
static SRWLOCK loss_lock=SRWLOCK_INIT;
static void record_number(Number n,uint32_t info,unsigned id){
    AcquireSRWLockExclusive(&loss_lock);
    settled_loss_credit(&ledger,n.target,info,id,n.amount,n.start);
    ReleaseSRWLockExclusive(&loss_lock);
}
static void observe_loss(uint32_t en,uint32_t info,bool owner){
    if(!pair_mode)return;
    uint32_t actors[10],em=word(0x1a51fe0),hp=0;
    unsigned id=owner && en && info && word(en+0x1428)==info ? word(info+0x1b6)&65535:10000,matches=0;
    float center[3]={0};
    bool valid=owner && clock_rate && field_link() && en && info && id<10000 &&
        (word(en+0x7420)&255) && (word(en+0x1054)&255)==1 &&
        em && guest(em+0x1c,actors,sizeof actors) && guest(info+0x370,&hp,sizeof hp) &&
        guest(en+0x40,center,sizeof center);
    if(valid){
        bool live=false;
        for(int i=0;i<10;i++){
            uint32_t a=actors[i],ref=a?word(a+0x1428):0;
            if(!ref || (word(a+0x1054)&255)!=1 || (word(ref+0x1b6)&65535)>=10000)continue;
            matches++;
            if(a==en)live=true;
        }
        valid=live && matches==1;
        for(int j=0;j<3;j++)if(!(fabsf(center[j])<150000.f))valid=false;
    }
    double now=valid?seconds():0.;
    AcquireSRWLockExclusive(&loss_lock);
    int amount=0;
    if(valid)amount=settled_loss_sample(&ledger,en,info,id,hp,now);
    else if(ledger.actor==en || matches>1)ledger=(LossLedger){0};
    ReleaseSRWLockExclusive(&loss_lock);
    if(!amount)return;
    Number n={.start=now,.target=en,.amount=amount,.tone=3};
    memcpy(n.pos,center,sizeof center);
    n.pos[1]+=110.f;
    send_number(n,(uint16_t)id,"unassigned",center);
    if(show_damage)queue_number(n,"unassigned");
}
