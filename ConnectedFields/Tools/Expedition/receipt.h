/* A display-only checkpoint for a single hunt. The last 12 amounts allow
   a short recap even if the game discarded every hit packet during a cart. */
enum { RECEIPT_TAG=0x064448cf, TAIL=12, HISTORY=128 };
typedef struct {
    uint32_t tag,epoch,seq,total;
    uint16_t id;
    uint8_t area,reserved;
    uint16_t amount[TAIL]; /* newest first, zero marks an oversized value */
} Receipt;
typedef struct { uint32_t seq,amount,epoch; } SeenHit;
typedef struct {
    Receipt paid;
    SeenHit seen[HISTORY];
    double last,waiting;
} ReceiptCursor;
typedef struct {
    unsigned count,total,values[4],detail;
    double start;
} Recap;

static bool receipt_valid(const Receipt *r){
    if(r->tag!=RECEIPT_TAG||!r->epoch||r->area!=1||r->reserved||r->id>=10000||
       r->seq>1000000||r->total>100000000||r->total<r->seq||(!r->seq&&r->total))return false;
    unsigned sum=0;
    for(unsigned i=0;i<TAIL;i++){
        if(i>=r->seq && r->amount[i])return false;
        sum+=r->amount[i];
    }
    return sum<=r->total;
}
static void receipt_add(Receipt *r,unsigned amount){
    memmove(r->amount+1,r->amount,sizeof(r->amount)-sizeof(r->amount[0]));
    r->amount[0]=amount<=65535?amount:0;
    r->seq++;r->total+=amount;
}
static bool already_shown(const ReceiptCursor *c,uint32_t epoch,uint32_t seq){
    const SeenHit *s=&c->seen[seq%HISTORY];
    return (c->paid.epoch==epoch && seq<=c->paid.seq) || (s->epoch==epoch && s->seq==seq);
}
static void mark_shown(ReceiptCursor *c,uint32_t epoch,uint32_t seq,unsigned amount){
    c->seen[seq%HISTORY]=(SeenHit){seq,amount,epoch};
}
/* Called on the drawing thread only, after the normal label queue. */
static bool settle(ReceiptCursor *c,const Receipt *r,double now,Recap *out){
    if(!receipt_valid(r))return false;
    Receipt *p=&c->paid;
    if(p->epoch!=r->epoch || p->id!=r->id || now<c->last || now-c->last>45.){
        *p=*r;c->waiting=0;c->last=now;
        return false; /* initial join or new hunt, never recap pre-join hits */
    }
    c->last=now;
    if(r->seq<=p->seq||r->total<p->total)return false;
    if(r->seq-p->seq>HISTORY){
        *p=*r;c->waiting=0;return false; /* insufficient local history */
    }
    Recap gap={.start=now};
    unsigned remaining=r->total-p->total,known=0;
    for(uint32_t n=p->seq+1;n<=r->seq;n++){
        const SeenHit *s=&c->seen[n%HISTORY];
        unsigned back=r->seq-n;
        unsigned exact=back<TAIL?r->amount[back]:0;
        if(s->epoch==r->epoch && s->seq==n){
            if(s->amount>remaining || (exact && exact!=s->amount))return false;
            remaining-=s->amount;
        }else{
            gap.count++;
            if(exact && gap.detail<4){gap.values[gap.detail++]=exact;known+=exact;}
        }
    }
    if(!gap.count && remaining)return false;
    if(gap.count){
        if(remaining<gap.count || remaining>99999 || known>remaining ||
           (gap.detail==gap.count && known!=remaining))return false;
        if(!c->waiting){c->waiting=now;return false;}
        if(now-c->waiting<.45)return false; /* allow late UDP delivery */
    }
    *p=*r;c->waiting=0;
    if(!gap.count)return false;
    gap.total=remaining;
    if(gap.detail!=gap.count)gap.detail=0;
    *out=gap;
    return true;
}
