/* No gameplay writes or actor lookups from the auxiliary receive callback. */
static Receipt sending,latest_receipt;
static SRWLOCK receipt_lock=SRWLOCK_INIT;
static double receipt_at,owner_at,sent_at;
static uint32_t owner_actor,owner_info;
static ReceiptCursor cursor;
static Recap recap;

static void bind_receipt(uint32_t en,uint32_t info,uint16_t id,double now){
    if(!sending.epoch || owner_actor!=en || owner_info!=info || sending.id!=id ||
       now<owner_at || now-owner_at>5.){
        uint32_t stamp=(uint32_t)(uint64_t)(now*1000.);
        if(!stamp||stamp==sending.epoch)stamp=sending.epoch+1;
        sending=(Receipt){.tag=RECEIPT_TAG,.epoch=stamp,.area=1,.id=id};
        owner_actor=en;owner_info=info;sent_at=0;
    }
    owner_at=now;
}
static void share_receipt(uint32_t en,uint32_t info){
    if(!clock_rate||!field_link()||word(en+0x1428)!=info||
       (word(en+0x1054)&255)!=1||!(word(en+0x7420)&255))return;
    double now=seconds();
    uint16_t id=(uint16_t)word(info+0x1b6);
    if(id>=10000)return;
    AcquireSRWLockExclusive(&receipt_lock);
    bind_receipt(en,info,id,now);
    bool due=now-sent_at>=.16;
    Receipt snapshot=sending;
    if(due)sent_at=now;
    ReleaseSRWLockExclusive(&receipt_lock);
    if(due)transmit(&snapshot,sizeof snapshot);
}
static void receive_receipt(const void *data,uint32_t len){
    if(!pair_mode||!clock_rate||len!=sizeof(Receipt))return;
    Receipt r;memcpy(&r,data,sizeof r);
    if(!receipt_valid(&r))return;
    double now=seconds();
    AcquireSRWLockExclusive(&receipt_lock);
    if(!latest_receipt.epoch || now-receipt_at>45. ||
       (int32_t)(r.epoch-latest_receipt.epoch)>0 ||
       (r.epoch==latest_receipt.epoch && r.id==latest_receipt.id &&
        r.seq>=latest_receipt.seq && r.total>=latest_receipt.total)){
        latest_receipt=r;receipt_at=now;
    }
    ReleaseSRWLockExclusive(&receipt_lock);
}
/* Validate the single follower again on return. A changing marker,
   disconnect, ambiguous match or dead target cannot claim an old hit. */
static bool update_recap(double now){
    if(!pair_mode||!show_damage||!field_link())return false;
    AcquireSRWLockExclusive(&receipt_lock);
    Receipt r=latest_receipt;
    double age=now-receipt_at;
    ReleaseSRWLockExclusive(&receipt_lock);
    if(!r.epoch||age<0||age>.55)return false;
    uint32_t actors[10],em=word(0x1a51fe0);
    if(!em||!guest(em+0x1c,actors,sizeof actors))return false;
    unsigned found=0;
    for(int i=0;i<10;i++){
        uint32_t a=actors[i],info=a?word(a+0x1428):0;
        if(!info || (word(a+0x1054)&255)!=1 || (word(info+0x1b6)&65535)>=10000)continue;
        if((word(a+0x7420)&255) || (word(info+0x1b6)&65535)!=r.id ||
           !word(info+0x370) || ++found>1)return false;
    }
    if(found!=1)return false;
    if(cursor.paid.epoch!=r.epoch || now-cursor.last>45.)recap=(Recap){0};
    if(settle(&cursor,&r,now,&recap) && trace)
        host->log("[field-recap] through %u count %u total %u values %u %u %u %u\n",
            r.seq,recap.count,recap.total,recap.values[0],recap.values[1],recap.values[2],recap.values[3]);
    return recap.count && now>=recap.start && now-recap.start<5.;
}
