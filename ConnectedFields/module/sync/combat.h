/* Read-only observers for the 0.22.2 port's game callbacks.
   Preserve the normal handler chain, including the port's hit synchronization. */
enum { HIT=0x370968, VIEW=0x21c33c, PROJECTION=0x21c358, MAX_HITS=40 };
typedef struct { uint32_t r[16]; } GuestCpu;
typedef void (*GuestHandler)(GuestCpu *);
static uint32_t (*register_callback)(const char *,GuestHandler);
static bool (*install_outer)(uint32_t,uint32_t);
static void (*call_next)(GuestCpu *,uint32_t);
static void (*native_hits_init)(void);

typedef struct {float v[16],p[16];uint32_t camera;} Lens;
typedef struct {float pos[3];int amount;double start;uint32_t target;int lane,tone;} Number;
static SRWLOCK combat_lock=SRWLOCK_INIT;
static Lens lens, views[8];
static Number numbers[MAX_HITS];
static unsigned next_hit;
static double clock_rate;
static double seconds(void){
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return t.QuadPart/clock_rate;
}
#include "verdant_boom.h"
static void birch_watch(const char *,uint32_t,uint32_t,uint32_t);
static void camera_matrix(GuestCpu *cpu,uint32_t fn){
    uint32_t dest=cpu->r[0],cam=cpu->r[1];
    static __thread uint64_t observed_view,observed_projection;
    uint64_t *last=fn==VIEW?&observed_view:&observed_projection;
    bool probe=trace && frame && *last!=*frame;
    if(probe){
        *last=*frame;
        birch_watch(fn==VIEW?"view-in":"projection-in",0,0,0);
    }
    call_next(cpu,fn);
    if(probe)birch_watch(fn==VIEW?"view-out":"projection-out",0,0,0);
    float ratio,m[16];
    if(!cam||!guest(cam+0x38,&ratio,4)||
       !(fabsf(ratio-16.f/9)<.01f||fabsf(ratio-*aspect)<.01f)||!guest(dest,m,64))return;
    if(fn==VIEW)verdant_view(cam,dest,m);
    AcquireSRWLockExclusive(&combat_lock);
    int i=0;
    while(i<7 && views[i].camera && views[i].camera!=cam)i++;
    if(fn==VIEW){
        views[i].camera=cam;
        memcpy(views[i].v,m,sizeof m);
    }else if(views[i].camera==cam){
        lens=views[i];
        memcpy(lens.p,m,sizeof m);
    }
    ReleaseSRWLockExclusive(&combat_lock);
}
static void observe_view(GuestCpu *cpu){camera_matrix(cpu,VIEW);}
static void observe_projection(GuestCpu *cpu){camera_matrix(cpu,PROJECTION);}
static bool on_screen(const Lens *cam,const float pos[3],float *x,float *y){
    if(!cam->camera)return false;
    float v[4],clip[4];
    for(int j=0;j<4;j++)v[j]=pos[0]*cam->v[j]+pos[1]*cam->v[j+4]+pos[2]*cam->v[j+8]+cam->v[j+12];
    for(int j=0;j<4;j++)clip[j]=v[0]*cam->p[j]+v[1]*cam->p[j+4]+v[2]*cam->p[j+8]+v[3]*cam->p[j+12];
    if(!(clip[3]>.01f))return false;
    *x=.5f+.5f*clip[0]/clip[3];
    *y=.5f-.5f*clip[1]/clip[3];
    return *x>=0 && *x<=1 && *y>=0 && *y<=1;
}
enum { APPLY=0x297ddc, AGGRO=0x29dd40, BLAST=0x2aac54 };
static bool show_damage,show_status;
static volatile LONG focused;
static uint32_t monster_info(uint32_t en){
    uint32_t em=word(0x1a51fe0),actors[10];
    if(!en||!em||!guest(em+0x1c,actors,sizeof actors))return 0;
    for(int i=0;i<10;i++)if(actors[i]==en)return word(en+0x1428);
    return 0;
}
static int hunter_of(uint32_t attack,bool *shot,bool *burst){
    uint32_t gc=word(0x1a8ca48),sp=word(0x1a85b58),players[4],owner;
    uint8_t a[0x74];
    if(!gc||!sp||!attack||!guest(attack,a,sizeof a)||a[0x6d]!=1)return -1;
    *shot=a[0x10]!=0;
    if(*shot && a[0x6e])return -1;
    memcpy(&owner,a+(*shot?0x70:0xc),4);
    if(!owner||!guest(sp+0x1c,players,sizeof players))return -1;
    uint32_t shell;
    memcpy(&shell,a+0xc,4);
    *burst=*shot && a[0x3a]==2 && word(shell)==0x1960820;
    unsigned me=word(gc+0x30);
    for(unsigned i=0;me<4&&i<4;i++)if(players[i]==owner)return i==me?0:1;
    return -1;
}
static void focus(uint32_t en,uint32_t info,bool own){
    if(show_status && (word(info+0x1b6)&65535)<10000){
        if(own)InterlockedExchange(&focused,(LONG)en);
        else InterlockedCompareExchange(&focused,(LONG)en,0);
    }
}
static int delta(uint32_t status,int16_t before[8]){
    int16_t after[8];
    if(!guest(status+0x488,after,sizeof after))return 0;
    int d=0;
    for(int i=0;i<8;i++)d+=(int)after[i]-before[i];
    memcpy(before,after,sizeof after);
    return d;
}
static bool (*connected)(void),(*crossplay)(void);
static void (*transmit)(const void*,uint32_t),(*receive)(const void*,uint32_t);
static bool link_enabled;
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
/* Called under thicket_lock after the normal label queue. */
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

/* No gameplay writes or actor lookups from the auxiliary receive callback. */
static Receipt sending,latest_receipt;
static SRWLOCK receipt_lock=SRWLOCK_INIT;
static double receipt_at,owner_at,sent_at;
static uint32_t owner_actor,owner_info;
static ReceiptCursor cursor;
#include "birch_end.h"
static SRWLOCK birch_delivery_lock=SRWLOCK_INIT;
static BirchDelivered birch_delivered;

static Recap recap;
#include "thicket_events.h"
static SRWLOCK thicket_lock=SRWLOCK_INIT;
static ThicketLabels unseen;
static Recap resumed_recap;
static uint32_t resumed_epoch;
static bool thicket_visible;
static bool thicket_publication_allowed(void);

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
    if(!thicket_publication_allowed())return;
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


/* Trace metadata lives beside the number ring, never in a packet or Number.
   All kind strings passed to queue_number are string literals. */
typedef struct {
    uint64_t key;
    const char *kind;
    unsigned flags;
    bool remote;
} AlderLabel;
enum { ALDER_SUBMIT=1, ALDER_EXPIRE=2, ALDER_OUTSIDE=4, ALDER_PROJECTION=8, ALDER_CAMERA=16 };
static AlderLabel alder_slots[MAX_HITS];

static inline uint64_t alder_key(uint32_t epoch,uint32_t seq){
    return epoch && seq ? ((uint64_t)epoch<<32)|seq : 0;
}
static void alder_trace(AlderLabel a,const Number *n,const char *event,float age){
    if(!a.key)return;
    host->log("[alder-label] %s role %s epoch %u seq %u target %08x kind %s amount %d tone %d age %.6f submitted %u offscreen %u projection %u no_camera %u\n",
        event,a.remote?"guest":"owner",(unsigned)(a.key>>32),(unsigned)a.key,(unsigned)n->target,
        a.kind,n->amount,n->tone,age,!!(a.flags&ALDER_SUBMIT)?1u:0u,!!(a.flags&ALDER_OUTSIDE)?1u:0u,
        !!(a.flags&ALDER_PROJECTION)?1u:0u,!!(a.flags&ALDER_CAMERA)?1u:0u);
}
/* Claim one observation only while the same queue slot is still present.
   Never log while holding combat_lock. A replaced slot or game exit has no
   inferred expiry. A submit means a recorded draw command, not presentation. */
static void alder_observe(unsigned slot,AlderLabel seen,const Number *n,unsigned flag,float age){
    if(!seen.key || (seen.flags&(flag|ALDER_EXPIRE)))return;
    bool changed=false;
    AcquireSRWLockExclusive(&combat_lock);
    AlderLabel *live=&alder_slots[slot];
    if(live->key==seen.key && live->remote==seen.remote && !(live->flags&(flag|ALDER_EXPIRE)) &&
       numbers[slot].target==n->target && numbers[slot].start==n->start){
        live->flags|=flag;
        seen=*live;
        changed=true;
    }
    ReleaseSRWLockExclusive(&combat_lock);
    if(changed && (flag==ALDER_SUBMIT || flag==ALDER_EXPIRE))
        alder_trace(seen,n,flag==ALDER_SUBMIT?"submit":"expire",age);
}

static void queue_number(Number n,const char *kind,uint64_t key,bool remote);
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
static uint64_t send_number(Number n,uint16_t id,const char *kind,const float center[3]){
    if(!thicket_publication_allowed())return 0;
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
    return trace?alder_key(epoch,sequence):0;
}
/* The network callback never looks up actors or changes game state.
   Resolve the local actor on a game tick or on the next draw. */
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
            /* Record only a delivered number for the unique matched actor.
               This never enqueues, withholds or re-colors a hit. */
            AcquireSRWLockExclusive(&birch_delivery_lock);
            birch_delivered=(BirchDelivered){en,info,v->id,v->epoch,v->seq,
                                            v->amount,v->tone,batch[i].at};
            ReleaseSRWLockExclusive(&birch_delivery_lock);
            thicket_note(&unseen,v->epoch,v->amount,batch[i].at);
            const char *label_kind=v->tone==3?"unassigned":"confirmed";
            uint64_t key=trace?alder_key(v->epoch,v->seq):0;
            queue_number(n,label_kind,key,true);
            if(trace)host->log("[field-%s] received %u amount %u\n",v->tone==3?"loss":"hit",v->seq,v->amount);
            if(trace && key)alder_trace((AlderLabel){key,label_kind,0,true},&n,"queued",-1.f);
            break;
        }
    }
}

/* Reconcile one large target's observed HP with accepted damage events.
   Positive entries are losses waiting for a late hit. Negative entries are
   hits waiting for the game's HP update. Nothing here writes game state. */
enum { LOSS_SLOTS=32 };
/* A confirmed hit must survive until the next eligible HP sample.
   A frame stall previously aged out the credit before its matching drop. */
static const double loss_window=.50;
typedef struct { double at; int amount; } LossEvent;
typedef struct {
    uint32_t actor,info,id,hp;
    double sampled;
    unsigned count;
    LossEvent events[LOSS_SLOTS];
} LossLedger;

static void loss_add(LossLedger *l,int amount,double now){
    unsigned out=0;
    for(unsigned i=0;i<l->count;i++){
        LossEvent e=l->events[i];
        if(e.amount<0 && now-e.at>loss_window)continue;
        if((amount>0&&e.amount<0)||(amount<0&&e.amount>0)){
            int m=abs(amount)<abs(e.amount)?amount:-e.amount;
            e.amount+=m;
            amount-=m;
        }
        if(e.amount)l->events[out++]=e;
    }
    l->count=out;
    if(!amount)return;
    if(out==LOSS_SLOTS){*l=(LossLedger){0};return;}
    l->events[l->count++]=(LossEvent){now,amount};
}
static void loss_credit(LossLedger *l,uint32_t actor,uint32_t info,uint32_t id,int amount,double now){
    if(l->actor==actor && l->info==info && l->id==id && actor && amount>0 && amount<=99999 &&
       now>=l->sampled && now-l->sampled<=loss_window)loss_add(l,-amount,now);
}
static int loss_sample(LossLedger *l,uint32_t actor,uint32_t info,uint32_t id,uint32_t hp,double now){
    if(!actor || !info || id>=10000 || hp>99999){*l=(LossLedger){0};return 0;}
    if(l->actor!=actor || l->info!=info || l->id!=id || hp>l->hp ||
       now<l->sampled || now-l->sampled>loss_window){
        *l=(LossLedger){.actor=actor,.info=info,.id=id,.hp=hp,.sampled=now};
        return 0;
    }
    int drop=(int)(l->hp-hp);
    l->hp=hp;
    l->sampled=now;
    loss_add(l,drop,now);
    /* The owner's accepted hit may be recorded before or after the drop.
       Wait for a second observation and aggregate only settled residuals. */
    unsigned out=0;
    int amount=0;
    for(unsigned i=0;i<l->count;i++){
        LossEvent e=l->events[i];
        if(e.amount>0 && now-e.at>=.18)amount+=e.amount;
        else l->events[out++]=e;
    }
    l->count=out;
    return amount;
}

/* Keep unassigned HP changes separate from hunter damage and status buildup.
   Only the paired quest's owner emits them. No reading from a follower replica. */
/* Include after loss.h. Only the already validated, single-target owner
   observer may call this. Carry one *observed* loss through a short pause,
   never a hit credit or a drop inferred from a gap. The original timestamp
   distinguishes a carried positive from ordinary unsettled events, which
   loss_sample always drains at age .18 or later. No additional global state. */
static bool loss_awaiting_repeat(const LossLedger *l){
    return l->count==1 && l->events[0].amount>0 &&
           l->sampled-l->events[0].at>loss_window;
}

static void settled_loss_credit(LossLedger *l,uint32_t actor,uint32_t info,uint32_t id,
                                int amount,double now){
    /* An accepted hit during a blind interval makes attribution ambiguous.
       Invalidate the old loss. Normal credit age and matching rules still apply. */
    if(actor && actor==l->actor && info==l->info && id==l->id && amount>0 && amount<=99999 &&
       (now-l->sampled>loss_window || loss_awaiting_repeat(l)))l->count=0;
    loss_credit(l,actor,info,id,amount,now);
}

static int settled_loss_sample(LossLedger *l,uint32_t actor,uint32_t info,uint32_t id,
                               uint32_t hp,double now){
    double gap=now-l->sampled;
    bool same=actor && info && id<10000 && hp && hp<=99999 &&
              l->actor==actor && l->info==info && l->id==id && hp==l->hp;
    if(loss_awaiting_repeat(l)){
        /* A second distinct, fresh observation is required. Never bridge
           twice. Let loss_sample handle any new drop from the resumed HP. */
        if(same && gap==0.)return 0;
        if(!same || !(gap>0. && gap<=loss_window))l->count=0;
    }else if(same && gap>loss_window && gap<=2. && l->count==1){
        LossEvent e=l->events[0];
        double age=l->sampled-e.at;
        if(e.amount>0 && (unsigned)e.amount<=99999-hp && age>=0. && age<.18){
            l->sampled=now;
            return 0;
        }
    }
    return loss_sample(l,actor,info,id,hp,now);
}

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
    uint64_t key=send_number(n,(uint16_t)id,"unassigned",center);
    if(show_damage)queue_number(n,"unassigned",key,false);
}

/* One large target in the paired night quest. Track the owner on the map
   even when GU defers a guest's actor update. Never edit a remote actor. */
enum { FIELD_TRACK_TAG=0x054448cf };
typedef struct {
    uint32_t tag,seq,health;
    uint16_t id;
    uint8_t area,reserved;
    float pos[3];
} FieldTrack;
static SRWLOCK track_lock=SRWLOCK_INIT;
static FieldTrack latest_track;
static double latest_at;

static bool valid_track(const FieldTrack *p){
    if(p->tag!=FIELD_TRACK_TAG||!p->seq||p->id>=10000||p->area!=1||p->reserved||p->health>99999)return false;
    for(int i=0;i<3;i++)if(!(fabsf(p->pos[i])<150000.f))return false;
    return true;
}
static void receive_track(const void *data,uint32_t len){
    if(!pair_mode||!clock_rate||len!=sizeof(FieldTrack))return;
    FieldTrack p;
    memcpy(&p,data,sizeof p);
    if(!valid_track(&p))return;
    double now=seconds();
    AcquireSRWLockExclusive(&track_lock);
    if(now-latest_at>1. || latest_track.id!=p.id || (int32_t)(p.seq-latest_track.seq)>0){
        latest_track=p;latest_at=now;
    }
    ReleaseSRWLockExclusive(&track_lock);
}
static void share_track(uint32_t en,uint32_t info){
    if(!thicket_publication_allowed())return;
    static double last;
    static uint32_t sequence,hp;
    if(!clock_rate||!field_link()||word(en+0x1428)!=info||(word(en+0x1054)&255)!=1||
       !(word(en+0x7420)&255))return;
    double now=seconds();
    uint32_t health=word(info+0x370);
    if(now-last<.10 && health==hp)return;
    FieldTrack p={.tag=FIELD_TRACK_TAG,.seq=++sequence,.id=(uint16_t)word(info+0x1b6),.health=health,.area=1};
    if(!guest(en+0x40,p.pos,sizeof p.pos)||!valid_track(&p))return;
    last=now;hp=health;
    transmit(&p,sizeof p);
    if(trace)host->log("[field-track] sent %u hp %u pos %.0f %.0f %.0f\n",p.seq,hp,p.pos[0],p.pos[1],p.pos[2]);
}
static FieldTrack track_marker(uint32_t en,uint32_t info,float *marker){
    if(!clock_rate||!field_link()||(word(en+0x7420)&255))return (FieldTrack){0};
    AcquireSRWLockShared(&track_lock);
    FieldTrack p=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    double age=seconds()-at;
    if(age<0 || age>.60 || p.tag!=FIELD_TRACK_TAG || p.id!=(word(info+0x1b6)&65535))return (FieldTrack){0};
    if(trace){
        static uint32_t shown;
        if(shown!=p.seq){
            shown=p.seq;
            host->log("[field-track] used %u hp %u pos %.0f %.0f %.0f native %u %.0f %.0f %.0f\n",
               p.seq,p.health,p.pos[0],p.pos[1],p.pos[2],word(info+0x370),marker[0],marker[1],marker[2]);
        }
    }
    if(!p.health)marker[0]=-500000.f;
    else memcpy(marker,p.pos,sizeof p.pos);
    return p;
}

/* Pure policy shared by single-target map conversions. Units are GU world
   units and seconds. Only a live, already-matched follower may use it. */
typedef struct {
    uint32_t serial, health, id;
    float pos[3];
    double time;
} FieldSample;
typedef struct {
    FieldSample previous;
    double last;
    unsigned good;
    bool recovering;
    double matched_at,bridge_start;
    unsigned bridge;
    bool paused;
} FollowState;

enum { FOLLOW_NEAR=1400, FOLLOW_FAR=3600, FOLLOW_REST=12 };

/* Losing a frame is different from losing the actor. Retain only the
   verified identity and serial floor. Never move on an old reading. */
static void pause_follow(FollowState *s,double now){
    if(!s->matched_at || !(now>=s->matched_at && now-s->matched_at<=4.)){
        *s=(FollowState){0};
        return;
    }
    s->paused=true;
    s->bridge=s->good=0;
    s->recovering=false;
    s->last=s->bridge_start=0;
}

static float separation(const float a[3],const float b[3]){
    float x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
    return sqrtf(x*x+y*y+z*z);
}

static bool follow_sample(FollowState *s,FieldSample p,double now,uint32_t id,
                          float pos[3],uint32_t *health,bool corroborated,bool relocked){
    double age=now-p.time;
    float error=separation(pos,p.pos);
    if(!p.serial||p.id!=id||!p.health||!*health||p.health>99999||*health>99999||
       !(age>=0.) || !(error< FOLLOW_FAR) || fabsf(pos[1]-p.pos[1])>900.f){
        *s=(FollowState){0};
        return false;
    }
    if(age>.18){pause_follow(s,now);return false;}
    FieldSample last=s->previous;
    if(last.serial && (int32_t)(p.serial-last.serial)<=0)return false;
    if(last.serial && last.id!=id){*s=(FollowState){0};return false;}
    double delta=p.time-last.time;
    bool steady=last.id==id && delta>0 && delta<.25 &&
        separation(p.pos,last.pos)<300.f+6600.f*delta;
    s->previous=p;
    bool continuous=s->good && steady;
    /* A fast leap used to strand an already identified follower outside
       the initial acquisition radius. Require a fresh local history AND
       agreement with the independent party marker before closing the gap.
       The marker never supplies a position or an HP value to the actor. */
    if(error>=FOLLOW_NEAR){
        double previous=s->last;
        s->good=0;
        s->recovering=false;
        s->last=now;
        if(!corroborated || now<s->matched_at ||
           ((!s->matched_at || now-s->matched_at>4.) && !relocked) ||
           *health<p.health || *health-p.health>240){
            s->bridge=0;
            return false;
        }
        s->paused=true;
        if(!s->bridge || !steady){
            s->bridge=1;s->bridge_start=now;
            return false;
        }
        ++s->bridge;
        double step=now-previous;
        if(s->bridge<5 || now-s->bridge_start<.14 || !(step>0. && step<.25))return false;
        float cap=fminf(160.f,(float)(step*4800.));
        for(int k=0;k<3;k++)pos[k]+=(p.pos[k]-pos[k])*cap/error;
        /* No HP correction until ordinary close-range acquisition succeeds. */
        return true;
    }
    s->bridge=0;
    if(!continuous){
        /* Acquire close to the same living actor. A stream after a
           disconnect or a different quest must qualify again. */
        s->recovering=s->paused || *health!=p.health;
        bool can_resume=corroborated && *health>=p.health && *health-p.health<=240;
        s->good=(!s->recovering || can_resume) ? 1 : 0;
        s->last=now;
        return false;
    }
    /* The guest can return from a cart after more owner damage. Reacquire
       only while the independent party marker corroborates the local feed.
       Never use a packet as the source of a position or a health value. */
    if(s->recovering && (!corroborated || *health<p.health ||
                         *health-p.health>240)){
        pause_follow(s,now);
        return false;
    }
    if(s->good<3)++s->good;
    double elapsed=now-s->last;
    s->last=now;
    if(s->good<3 || !(elapsed>0. && elapsed<.25))return false;
    s->recovering=false;
    s->paused=false;
    s->matched_at=now;
    /* Two consecutive owner readings must agree the HP was lost.
       Healing, last-hit resolution and rewards stay entirely native. */
    uint32_t bound=p.health>last.health?p.health:last.health;
    if(*health>bound && *health-bound<=240)*health=bound;
    if(error>FOLLOW_REST){
        float cap=fminf(160.f,(float)(elapsed*4800.));
        float fraction=fminf(.9f,cap/error);
        for(int k=0;k<3;k++)pos[k]+=(p.pos[k]-pos[k])*fraction;
    }
    return true;
}

/* Jurassic Frontier 10106. The owner launches in 0x6402, crosses the
   joined field above the scenery and drops to a separate landing. Only
   same-PC samples may supply transforms. Never copy actions or HP. */
enum { TRAVEL_NONE, TRAVEL_AIR, TRAVEL_LAND, TRAVEL_REWIND, GU_TRAVEL=0x6402 };
typedef struct {
    FieldSample last,ground;
    double contact,first,landed,settling;
    unsigned armed,rising,high,stable;
    bool airborne,departed;
} Migration;

static int forget_trip(Migration *m){
    *m=(Migration){0};
    return TRAVEL_NONE;
}

/* Ridgeway's west Area 2 touchdown is reached from a small Area 5
   approach. No motion state or coordinates are written by these checks. */
static bool ridge_valley_origin(const float p[3]){
    return hypotf(p[0]-11515.f,p[2]-1910.f)<=100.f && fabsf(p[1]-78.f)<=55.f;
}

static bool ridge_origin(const float pos[3]){
    return hypotf(pos[0]-32790.f,pos[2]+12280.f)<=300.f && fabsf(pos[1]-830.f)<=105.f;
}

/* Supplement only the height predicate inside summit_step. The entire
   existing launch history, owner status, guest, state, timing and vertical
   step checks are still applied by summit_step and takeoff_step. */
static bool ridge_rise(const Migration *m,FieldSample p,const float native[3]){
    FieldSample a=m->last,g=m->ground;
    float dy=p.pos[1]-a.pos[1],dx=a.pos[0]-g.pos[0],dz=a.pos[2]-g.pos[2];
    bool valley=ridge_valley_origin(g.pos);
    float vx=(valley?0.f:8720.f)-g.pos[0],vz=(valley?2358.f:-400.f)-g.pos[2],length=hypotf(vx,vz);
    return dy>=380.f && dy<=390.f && (valley || ridge_origin(g.pos)) && m->armed>=20 &&
           p.time-g.time>=.65 && p.time-g.time<=1.60 &&
           p.time-a.time>=.020 && p.time-a.time<=.060 &&
           separation(native,a.pos)<=15.f && fabsf(a.pos[1]-g.pos[1])<=65.f &&
           vx*dx+vz*dz>=120.f*length && vx*dx+vz*dz<=240.f*length &&
           fabsf(vx*dz-vz*dx)<=12.f*length;
}

static bool ridge_tip(const float pos[3]){
    return hypotf(pos[0]-8720.f,pos[2]+400.f)<=180.f && fabsf(pos[1]+85.f)<=90.f;
}

/* An established descent may continue beyond the original projection
   only on the measured west track. The normal corridor, motion limits,
   landing continuity and three ground confirmations remain mandatory. */
static bool ridge_tail(const Migration *m,FieldSample prev,FieldSample p,
                       double now,unsigned action,bool agree){
    FieldSample g=m->ground;
    if(!m->airborne || m->landed || m->high<3 || !agree || action!=GU_TRAVEL ||
       !g.serial || !prev.serial || !ridge_origin(g.pos) || g.id!=p.id || prev.id!=p.id ||
       g.health!=p.health || prev.health!=p.health || p.serial-prev.serial>3 ||
       !(now>=p.time && now-p.time<=.090 && p.time>prev.time && p.time-prev.time<=.120))
        return false;
    if(m->settling)return ridge_tip(prev.pos) && ridge_tip(p.pos);
    float vx=8720.f-g.pos[0],vz=-400.f-g.pos[2],length=hypotf(vx,vz);
    float ax=prev.pos[0]-g.pos[0],az=prev.pos[2]-g.pos[2];
    float dx=p.pos[0]-prev.pos[0],dz=p.pos[2]-prev.pos[2];
    float advance=(vx*dx+vz*dz)/length,remaining=length-(vx*ax+vz*az)/length;
    if(!(remaining>=80.f && remaining<=5500.f && advance>=80.f &&
         advance<=remaining+180.f && fabsf(vx*az-vz*ax)<=160.f*length &&
         fabsf(vx*(az+dz)-vz*(ax+dx))<=160.f*length &&
         fabsf(vx*dz-vz*dx)<=70.f*length &&
         prev.pos[1]>=7500.f && prev.pos[1]<=10500.f))return false;
    float drop=prev.pos[1]-p.pos[1];
    if(ridge_tip(p.pos))return drop>=7500.f && remaining<=1250.f;
    return p.pos[1]>=7500.f && drop>0.f && drop<=750.f;
}

static int migration(Migration *m,FieldSample p,double now,unsigned action,
                     const float pos[3],bool matched,bool agree){
    double age=now-p.time;
    if(!p.health || p.health>99999 || !p.serial || p.id>=10000 ||
       !(age>=0. && age<=.18))return forget_trip(m);
    for(int j=0;j<3;j++)if(!(fabsf(p.pos[j])<150000.f && fabsf(pos[j])<150000.f))
        return forget_trip(m);
    FieldSample prev=m->last;
    if(prev.serial && (int32_t)(p.serial-prev.serial)<=0)return TRAVEL_NONE;
    double dt=p.time-prev.time;
    float gap=separation(p.pos,pos),dy=p.pos[1]-prev.pos[1];
    float distance=separation(p.pos,prev.pos);
    if(prev.serial && (prev.id!=p.id || !(dt>0. && dt<(m->landed?1.:.25))))return forget_trip(m);
    if(agree)m->contact=now;
    if(!m->contact || !(now>=m->contact && now-m->contact<=.24))return forget_trip(m);
    m->last=p;
    if(m->landed){
        /* Native playback can reapply the departure up to a minute later.
           Only undo discontinuities while the SAME owner's path remains
           continuous. A new departure has to qualify from the ground. */
        if(now-m->landed>105. || distance>300.f+6600.f*dt ||
           fabsf(p.pos[1]-m->ground.pos[1])>1700.f)return forget_trip(m);
        if(action!=GU_TRAVEL)m->departed=true;
        if(m->departed && action==GU_TRAVEL && matched && agree && gap<300.f){
            m->landed=0;m->departed=false;
        }else{
            if(agree && (gap>950.f || fabsf(pos[1]-p.pos[1])>600.f))return TRAVEL_REWIND;
            return TRAVEL_NONE;
        }
    }
    if(!m->airborne){
        if(action!=GU_TRAVEL)return forget_trip(m);
        if(!m->armed){
            /* Only the measured Jurassic Frontier 5 -> 2 route. New maps
               need their own observed action, corridor and landing. */
            if(!matched || !agree || gap>500.f ||
               hypotf(p.pos[0]-32100.f,p.pos[2]+13000.f)>4500.f ||
               fabsf(p.pos[1]-790.f)>600.f)return forget_trip(m);
            m->first=now;m->ground=p;m->armed=1;
            return TRAVEL_NONE;
        }
        if(now-m->first>3. || distance>500.f+23000.f*dt)return forget_trip(m);
        ++m->armed;
        if(dy>35.f)++m->rising;else m->rising=0;
        if(m->armed<4 || m->rising<2 || p.pos[1]-m->ground.pos[1]<380.f)return TRAVEL_NONE;
        m->airborne=true;
    }
    if(now-m->first>8.)return forget_trip(m);
    float rise=p.pos[1]-m->ground.pos[1];
    float dx=p.pos[0]-prev.pos[0],dz=p.pos[2]-prev.pos[2];
    if(hypotf(dx,dz)>500.f+21000.f*dt || rise>15000.f)return forget_trip(m);
    float vx=12750.f-m->ground.pos[0],vz=-3350.f-m->ground.pos[2];
    float ax=p.pos[0]-m->ground.pos[0],az=p.pos[2]-m->ground.pos[2];
    float length=hypotf(vx,vz);
    float along=(vx*ax+vz*az)/length;
    bool west=along>length+1200.f;
    float previous_along=(vx*(prev.pos[0]-m->ground.pos[0])+vz*(prev.pos[2]-m->ground.pos[2]))/length;
    if(along< -400.f || (!west && previous_along>length+1200.f) ||
       (west && !ridge_tail(m,prev,p,now,action,agree)) || fabsf(vx*az-vz*ax)>1300.f*length ||
       vx*dx+vz*dz< -400.f*length)return forget_trip(m);
    if(m->settling || (m->high>=3 && dy< -2000.f)){
        float x=p.pos[0]-m->ground.pos[0],z=p.pos[2]-m->ground.pos[2];
        if((west ? !ridge_tip(p.pos) :
            (fabsf(p.pos[1]+45.f)>240.f || hypotf(p.pos[0]-12750.f,p.pos[2]+3350.f)>1000.f)) ||
           fabsf(rise)>1600.f || hypotf(x,z)<4000.f || hypotf(x,z)>60000.f)
            return forget_trip(m);
        /* The initial drop is discontinuous. Wait at the end of the arc
           for several real, nearby ground readings. No line through the wall. */
        if(!m->settling){m->settling=now;m->stable=1;return TRAVEL_NONE;}
        if(now-m->settling>.6 || distance>350.f)return forget_trip(m);
        if(++m->stable<3 || now-m->settling<.065 || !agree)return TRAVEL_NONE;
        m->ground=p;m->landed=now;m->armed=m->rising=m->high=m->stable=0;
        m->settling=0.;m->airborne=false;
        return TRAVEL_LAND;
    }
    if(action!=GU_TRAVEL || distance>500.f+23000.f*dt || rise<0.)return forget_trip(m);
    if(rise>2600.f)++m->high;
    return TRAVEL_AIR;
}

/* Four observed Great Maccao routes from Area 2, quest 10106 only.
   All three boundary routes have discontinuous drops. The valley has a continuous
   descent. A flight cannot change its destination after leaving the ground. */
enum { ROUTE_NATIVE, ROUTE_BOUNDARY, ROUTE_VALLEY, ROUTE_PARALLEL, ROUTE_NORTH };

static bool near_gate(const float v[3],float x,float y,float z,float r,float h){
    return fabsf(v[1]-y)<=h && hypotf(v[0]-x,v[2]-z)<=r;
}

static int area_two_launch(const float v[3]){
    if(near_gate(v,16100,-90,-5000,280,110))return ROUTE_NORTH;
    if(near_gate(v,14980,-71,-3386,300,110))return ROUTE_BOUNDARY;
    if(near_gate(v,15131,-113,-2179,250,100))return ROUTE_PARALLEL;
    if(ridge_valley_origin(v) || near_gate(v,13520,-95,-3655,115,65) ||
       near_gate(v,13030,-46,-3142,450,140) ||
       near_gate(v,13205,506,-2492,450,150) ||
       near_gate(v,12862,372,-1431,300,110))return ROUTE_VALLEY;
    return ROUTE_NATIVE;
}

static int valley_travel(Migration *m,FieldSample p,double now,unsigned action,
                        const float pos[3],bool matched,bool agree,bool timing_proven){
    FieldSample prev=m->last;
    if(m->landed){
        /* Never let the preceding flight swallow a new departure. */
        if(m->departed && action==GU_TRAVEL && matched && agree &&
           separation(pos,p.pos)<300.f && area_two_launch(p.pos) &&
           prev.id==p.id && p.time>prev.time && p.time-prev.time<.25 &&
           (int32_t)(p.serial-prev.serial)>0 && separation(prev.pos,p.pos)<500.f)
            forget_trip(m);
        else return migration(m,p,now,action,pos,matched,agree);
    }
    int route=area_two_launch(m->armed?m->ground.pos:p.pos);
    if(!route)return migration(m,p,now,action,pos,matched,agree);
    if(!p.serial || !p.health || p.health>99999 || p.id>=10000 ||
       !(now>=p.time && now-p.time<=.180))return forget_trip(m);
    for(int j=0;j<3;j++)if(!(fabsf(p.pos[j])<150000.f && fabsf(pos[j])<150000.f))
        return forget_trip(m);
    if(now-p.time>.090)return TRAVEL_NONE;
    if(!m->armed){
        if(action!=GU_TRAVEL || !matched || !agree || separation(pos,p.pos)>300.f)
            return forget_trip(m);
        *m=(Migration){.last=p,.ground=p,.contact=now,.first=now,.armed=1};
        return TRAVEL_NONE;
    }
    double dt=p.time-prev.time;
    if(p.id!=prev.id || p.health!=prev.health || !(now>=m->first && now-m->first<=7.))
        return forget_trip(m);
    if((int32_t)(p.serial-prev.serial)<=0)return TRAVEL_NONE;
    if(!(dt>0 && now>=m->contact && ((dt<=.215 && now-m->contact<=.24) ||
           (timing_proven && dt<=.600 && now-m->contact<=.650))))
        return forget_trip(m);
    if(agree)m->contact=now;
    m->last=p;
    bool parallel=route==ROUTE_PARALLEL;
    bool north=route==ROUTE_NORTH;
    bool boundary=route==ROUTE_BOUNDARY || parallel || north;
    const float *base=m->ground.pos;
    float vx=(north?8054.f:parallel?7558.f:boundary?7476.f:0.f)-base[0];
    float vz=(north?-1335.f:parallel?61.f:boundary?-531.f:2358.f)-base[2];
    float ax=p.pos[0]-base[0],az=p.pos[2]-base[2],rise=p.pos[1]-base[1];
    float dx=p.pos[0]-prev.pos[0],dz=p.pos[2]-prev.pos[2],dy=p.pos[1]-prev.pos[1];
    float length=hypotf(vx,vz),along=(vx*ax+vz*az)/length;
    float span=separation(p.pos,prev.pos);
    if(hypotf(dx,dz)>250.f+8000.f*dt || rise>11500.f ||
       along< -180.f || along>length+850.f || vx*dx+vz*dz< -180.f*length ||
       fabsf(vx*az-vz*ax)>520.f*length)return forget_trip(m);
    if(!m->airborne){
        if(action!=GU_TRAVEL || now-m->first>2.5 || span>450.f+18000.f*dt)
            return forget_trip(m);
        ++m->armed;
        if(dy>35.f)++m->rising;else m->rising=0;
        if(m->armed<4 || m->rising<2 || rise<650.f || along<90.f)return TRAVEL_NONE;
        m->airborne=true;
    }
    bool ground=north?near_gate(p.pos,8054,-97,-1335,250,95):
                parallel?near_gate(p.pos,7558,-82,61,250,90):
                boundary?near_gate(p.pos,7476,-50,-531,300,110):
                         near_gate(p.pos,0,-318,2358,850,130);
    if(m->settling || ground){
        if(!ground || m->high<3 || !prev.serial)return forget_trip(m);
        if(!m->settling){
            if(boundary ? dy>=-6000.f : (dy>=0 || dy< -2200.f || span>450.f+18000.f*dt))
                return forget_trip(m);
            m->settling=now;m->stable=1;
            return TRAVEL_NONE;
        }
        if(now-m->settling>.6 || span>220.f)return forget_trip(m);
        if(++m->stable<3 || now-m->settling<.065 || !agree)return TRAVEL_NONE;
        *m=(Migration){.last=p,.ground=p,.contact=now,.landed=now};
        return TRAVEL_LAND;
    }
    if(action!=GU_TRAVEL || span>450.f+18000.f*dt ||
       (boundary && (dy< -150.f || rise<0.f)) ||
       (!boundary && p.pos[1]< -180.f))return forget_trip(m);
    if(rise>6000.f)++m->high;
    return agree?TRAVEL_AIR:TRAVEL_NONE;
}

static int field_travel(Migration *m,FieldSample p,double now,unsigned action,
                        const float pos[3],bool matched,bool agree){
    return valley_travel(m,p,now,action,pos,matched,agree,false);
}

/* A native replay just before takeoff can put an already matched guest
   briefly outside FOLLOW_FAR. Keep only the prior identity, never move at
   that range. The normal five-sample bridge must qualify from scratch. */
static bool ground_hold(FollowState *s,FieldSample p,double now,unsigned action,
                        const float pos[3],uint32_t hp,bool corroborated){
    FieldSample prev=s->previous;
    if(!corroborated || action==GU_TRAVEL || !p.serial || !prev.serial ||
       !hp || hp>99999 || p.health!=hp || prev.health!=hp ||
       p.id>=10000 || p.id!=prev.id || !s->matched_at ||
       !(now>=s->matched_at && now-s->matched_at<=.55 &&
         now>=p.time && now-p.time<=.09) ||
       !(s->good>=3 || (s->paused && !s->bridge)))return false;
    float distance=separation(pos,p.pos);
    if(!(distance>=FOLLOW_FAR && distance<4000.f &&
         fabsf(pos[1]-p.pos[1])<300.f &&
         fabsf(p.pos[1]-790.f)<=600.f &&
         hypotf(p.pos[0]-32100.f,p.pos[2]+13000.f)<4500.f &&
         hypotf(pos[0]-32100.f,pos[2]+13000.f)<4500.f))return false;
    if(p.serial==prev.serial)
        return s->paused && p.time==prev.time && separation(p.pos,prev.pos)<.01f;
    if((int32_t)(p.serial-prev.serial)<0 || !(p.time>prev.time &&
       p.time-prev.time<=.125 && separation(prev.pos,p.pos)<100.f))return false;
    pause_follow(s,now);
    s->previous=p;
    return true;
}

/* Detect a native replay of an earlier ground state. Never grant a
   distant initial match. The ring is evidence only, never a destination. */
enum { ROLLBACK_COUNT=192 };
typedef struct {
    FieldSample recent[ROLLBACK_COUNT],last,anchor;
    double near_time,started;
    unsigned cursor,count,confirm;
} Rollback;

static void rollback_clear(Rollback *s){
    s->cursor=s->count=s->confirm=0;
    s->last=(FieldSample){0};s->near_time=0.;
}

static bool rollback(Rollback *s,FieldSample p,double now,const float guest[3],
                     unsigned hp,bool matched,bool agree){
    double age=now-p.time;
    if(!(age>=0. && age<=.18) || !p.serial || !hp || !p.health ||
       p.health>99999 || hp>99999 || p.id>=10000){
        rollback_clear(s);return false;
    }
    for(int j=0;j<3;j++)if(!(fabsf(p.pos[j])<150000.f && fabsf(guest[j])<150000.f)){
        rollback_clear(s);return false;
    }
    FieldSample prev=s->last;
    if(prev.serial && prev.id!=p.id){rollback_clear(s);return false;}
    if(prev.serial && (int32_t)(p.serial-prev.serial)<=0)return false;
    double dt=p.time-prev.time;
    bool continuous=prev.serial && dt>0. && dt<.25 &&
        separation(prev.pos,p.pos)<300.f+6600.f*dt && p.health<=prev.health;
    s->last=p;
    if(!continuous){s->confirm=0;s->near_time=0.;}
    float gap=separation(p.pos,guest);
    if(agree && matched && gap<200.f && hp==p.health){
        s->near_time=now;s->confirm=0;
        unsigned last=(s->cursor+ROLLBACK_COUNT-1)%ROLLBACK_COUNT;
        if(!s->count || p.time-s->recent[last].time>=.07 || s->recent[last].health!=p.health){
            s->recent[s->cursor]=p;
            s->cursor=(s->cursor+1)%ROLLBACK_COUNT;
            if(s->count<ROLLBACK_COUNT)++s->count;
        }
        return false;
    }
    /* Only accept a simultaneous return to an older HP AND transform.
       The owner must have stayed on a continuous, corroborated path. */
    if(!continuous || !agree || hp<=p.health || hp-p.health>240 ||
       gap<FOLLOW_NEAR || gap>8000.f || fabsf(guest[1]-p.pos[1])>650.f){
        s->confirm=0;return false;
    }
    if(!s->confirm){
        if(!s->near_time || !(now>=s->near_time && now-s->near_time<.25))return false;
        for(unsigned i=0;i<s->count;i++){
            FieldSample h=s->recent[i];
            double ago=p.time-h.time;
            if(h.id==p.id && hp==h.health && ago>=.5 && ago<=12. &&
               separation(guest,h.pos)<200.f){
                s->anchor=h;s->confirm=1;s->started=now;break;
            }
        }
        return false;
    }
    if(!(now>=s->started && now-s->started<=.8) ||
       hp!=s->anchor.health || separation(guest,s->anchor.pos)>350.f){
        s->confirm=0;return false;
    }
    if(++s->confirm<5 || now-s->started<.14)return false;
    s->near_time=0.;s->confirm=0;
    return true;
}

/* A short native leap can move an actor about 300 units vertically in a
   single game update. Only follow a measured change on a matched local pair.
   Do not infer height from an action, a network marker or the floor. */
typedef struct {
    double edge;
    float rise;
    uint32_t id;
    unsigned repeats,action;
    float origin[3];
} HopWindow;

enum { HOP_NONE, HOP_EDGE, HOP_ECHO, HOP_REPLAY, HOP_CLIMB };

static int hop_height(HopWindow *w,FieldSample last,FieldSample p,double now,
                      const float native[3],uint32_t hp,bool ready,bool confirmed,
                      unsigned action,float *height){
    double dt=p.time-last.time,age=now-p.time;
    if(!ready||!confirmed||action==GU_TRAVEL||!last.serial||!p.serial||
       (uint32_t)(p.serial-last.serial)>2||p.serial==last.serial||
       p.id!=last.id||p.id>=10000||!hp||hp!=p.health||hp>99999||
       !last.health||p.health>last.health||last.health-p.health>240||
       !(dt>=.012 && dt<=.084 && age>=0. && age<=.05)){
        *w=(HopWindow){0};
        return HOP_NONE;
    }
    for(int k=0;k<3;k++)
        if(!(fabsf(p.pos[k])<150000.f && fabsf(native[k])<150000.f &&
             fabsf(last.pos[k])<150000.f)){
            *w=(HopWindow){0};
            return HOP_NONE;
        }
    float rise=p.pos[1]-last.pos[1],gap=p.pos[1]-native[1];
    /* Action 0x1e02 rises 206, then about 77, 69 and 57 units.
       Sometimes the guest animation keeps restoring the takeoff height
       on those rising ticks. Only follow a measured ascent with the
       same origin. Do not extrapolate the arc or infer an altitude. */
    bool climbing=action==0x1e02 && w->action==action && w->id==p.id &&
        w->edge && p.time>w->edge && p.time-w->edge<=.135 && w->repeats<3 &&
        p.serial==last.serial+1 && p.health==last.health &&
        fabsf(w->rise-206.f)<=6.f && rise>=45.f && rise<=85.f &&
        gap>0.f && gap<=445.f && fabsf(native[1]-w->origin[1])<=32.f &&
        p.pos[1]-w->origin[1]>w->rise && p.pos[1]-w->origin[1]<=425.f &&
        hypotf(p.pos[0]-w->origin[0],p.pos[2]-w->origin[2])<=240.f;
    if(hypotf(p.pos[0]-last.pos[0],p.pos[2]-last.pos[2])>235.f ||
       hypotf(p.pos[0]-native[0],p.pos[2]-native[2])>210.f ||
       (!climbing && fabsf(gap)>355.f) || fabsf(rise)>355.f){
        *w=(HopWindow){0};
        return HOP_NONE;
    }
    int kind=HOP_NONE;
    if(climbing){
        ++w->repeats;
        kind=HOP_CLIMB;
    }else if(fabsf(rise)>=110.f){
        *w=(HopWindow){.edge=p.time,.rise=rise,.id=p.id,.action=action,
                       .origin={last.pos[0],last.pos[1],last.pos[2]}};
        if(fabsf(gap)>=90.f && gap*rise>0.f && fabsf(gap-rise)<=85.f)kind=HOP_EDGE;
    }else if(w->edge && w->id==p.id && p.time>w->edge && p.time-w->edge<=.18 &&
             fabsf(rise)<45.f && fabsf(gap)>=95.f && gap*w->rise<0.f &&
             fabsf(gap+w->rise)<=72.f){
        /* The guest can perform the same jump a few ticks late. Only undo
           a second copy of the observed displacement, once per edge. */
        *w=(HopWindow){0};
        kind=HOP_ECHO;
    }
    if(!kind && w->edge && w->id==p.id && p.time>w->edge && p.time-w->edge<=.14 &&
       w->repeats<3 && fabsf(rise)<45.f && fabsf(gap)>=95.f &&
       gap*w->rise>0.f && fabsf(gap-w->rise)<=60.f){
        /* On landing, the guest animation may restore the pre-landing
           height on several successive updates. Require the same jump,
           a stable owner and a new confirmed sample on every update. */
        ++w->repeats;
        kind=HOP_REPLAY;
    }
    if(kind)*height=p.pos[1];
    return kind;
}

/* The map and the simulation advance on different threads. Hand off only
   a complete, already approved local observation. No rendering code may
   update an actor, consume a gameplay sample or wait for another client. */
typedef struct {
    FieldSample sample;
    uint32_t epoch,en,info;
    unsigned action;
} ChartPose;

static bool pose_current(ChartPose c,uint32_t en,uint32_t info,uint32_t epoch,
                         uint32_t id,uint32_t hp,double now,const float native[3]){
    FieldSample s=c.sample;
    if(!s.serial||!epoch||c.epoch!=epoch||c.en!=en||c.info!=info||
       s.id!=id||id>=10000||!hp||hp>99999||s.health!=hp||
       !(now>=s.time && now-s.time<=.090))return false;
    for(int j=0;j<3;j++)if(!(fabsf(s.pos[j])<150000.f && fabsf(native[j])<150000.f))return false;
    return separation(s.pos,native)<350.f;
}

/* A missed render tick can conceal the frame immediately before landing.
   The owner sends that frame under the same version as the new one. Only
   bridge one or two missed publications on a continuous, level approach.
   hop_height still applies all normal edge, freshness and health checks. */
static FieldSample hop_origin(FieldSample last,FieldSample middle,FieldSample p){
    uint32_t n=p.serial-last.serial;
    if(!last.serial||!middle.serial||n<2||n>3||middle.serial+1!=p.serial||
       last.id!=p.id||middle.id!=p.id||middle.health!=p.health||last.health!=p.health||
       !(middle.time>last.time && middle.time-last.time<=.085 &&
         p.time>middle.time && p.time-last.time<=.125)||
       !(fabsf(last.pos[1]-middle.pos[1])<35.f && fabsf(p.pos[1]-middle.pos[1])>=110.f &&
         hypotf(last.pos[0]-middle.pos[0],last.pos[2]-middle.pos[2])<=220.f))return last;
    return middle;
}

/* Travel can advance over 500 units in one update. Match the slower
   party point to the exact local path, never to a wider search radius.
   All entries share the publishing actor and receipt epoch. */
enum { FLIGHT_SAMPLES=8 };
typedef struct {
    FieldSample path[FLIGHT_SAMPLES];
    uint32_t epoch,actor,info;
} FlightHistory;

static void flight_note(FlightHistory *h,uint32_t epoch,uint32_t actor,uint32_t info,
                        FieldSample p,unsigned action){
    if(action!=GU_TRAVEL){
        if(h->epoch)*h=(FlightHistory){0};
        return;
    }
    if(h->epoch!=epoch || h->actor!=actor || h->info!=info)
        *h=(FlightHistory){.epoch=epoch,.actor=actor,.info=info};
    h->path[p.serial%FLIGHT_SAMPLES]=p;
}
static bool flight_seen(const FlightHistory *h,uint32_t epoch,FieldSample p,
                        double now,double marker_time,const float point[3]){
    if(!epoch||epoch!=h->epoch||!p.serial||!p.health||
       !(now>=marker_time && now-marker_time<=.165 && now>=p.time && now-p.time<=.09))
        return false;
    for(int i=0;i<FLIGHT_SAMPLES;i++){
        FieldSample q=h->path[i];
        if(q.serial && (uint32_t)(p.serial-q.serial)<FLIGHT_SAMPLES &&
           q.id==p.id && q.health==p.health && q.time<=p.time &&
           q.time<=marker_time+.005 && now-q.time<=.215 &&
           separation(q.pos,point)<=1.f)return true;
    }
    return false;
}
static bool flight_repeat(const Migration *trip,FieldSample p,unsigned action,
                          double now,uint32_t hp,bool confirmed,uint32_t held){
    return trip->airborne && !trip->settling && action==GU_TRAVEL && confirmed &&
        p.serial && held!=p.serial && p.serial==trip->last.serial &&
        p.id==trip->last.id && p.health==hp && hp && hp==trip->last.health &&
        p.time==trip->last.time && now>=p.time && now-p.time<=.060 &&
        separation(p.pos,trip->last.pos)<.01f;
}

/* The final travel step can drop almost 10,000 units at once. Mirror the
   verified collision pose on the first available tick, without granting
   a landing, a rewind window, or authority to change health or actions. */
static bool first_contact(const Migration *before,const Migration *after,
                          const FlightHistory *path,uint32_t epoch,FieldSample p,
                          double now,unsigned action,const float pos[3],uint32_t hp,
                          bool on_path,bool owner_agrees){
    if(!on_path || !owner_agrees || action!=GU_TRAVEL || !epoch || path->epoch!=epoch ||
       !path->actor || !path->info || !p.serial || p.id>=10000 || !hp || hp>99999 ||
       hp!=p.health || hp!=before->last.health || p.id!=before->last.id ||
       !before->airborne || before->settling || before->landed || before->high<3 ||
       !after->airborne || !after->settling || after->stable!=1 || after->landed ||
       after->last.serial!=p.serial || after->last.time!=p.time ||
       !(now>=p.time && now-p.time<=.050 && now==after->settling))return false;
    unsigned steps=p.serial-before->last.serial;
    if(!steps || steps>3 || !(p.time>before->last.time && p.time-before->last.time<=.14))
        return false;
    int route=area_two_launch(before->ground.pos);
    if(route==ROUTE_BOUNDARY){
        if(!near_gate(p.pos,7476,-50,-531,300,110))return false;
    }else if(route==ROUTE_PARALLEL){
        if(!near_gate(p.pos,7558,-82,61,250,90))return false;
    }else if(route==ROUTE_NORTH){
        if(!near_gate(p.pos,8054,-97,-1335,250,95))return false;
    }else if(route!=ROUTE_NATIVE ||
             !near_gate(before->ground.pos,32100,790,-13000,4500,600) ||
             !near_gate(p.pos,12750,-45,-3350,850,200))return false;
    /* Require contiguous, recent evidence of the steep drop on the same
       local path. A slow party point alone cannot establish touchdown. */
    FieldSample tip=path->path[p.serial%FLIGHT_SAMPLES];
    if(tip.serial!=p.serial || tip.id!=p.id || tip.health!=hp || tip.time!=p.time ||
       !(separation(tip.pos,p.pos)<.01f && separation(after->last.pos,p.pos)<.01f))return false;
    FieldSample high=path->path[(p.serial-1)%FLIGHT_SAMPLES];
    FieldSample prior=path->path[(p.serial-2)%FLIGHT_SAMPLES];
    if(high.serial+1!=p.serial || prior.serial+1!=high.serial || !prior.serial ||
       high.id!=p.id || prior.id!=p.id || high.health!=hp || prior.health!=hp ||
       !(prior.time<high.time && high.time<p.time && p.time-prior.time<=.14 &&
         p.time-high.time<=.085 && high.pos[1]-p.pos[1]>8000.f &&
         prior.pos[1]-p.pos[1]>8000.f && fabsf(high.pos[1]-prior.pos[1])<550.f &&
         separation(prior.pos,high.pos)<1150.f &&
         hypotf(high.pos[0]-p.pos[0],high.pos[2]-p.pos[2])<1100.f))return false;
    FieldSample last=path->path[before->last.serial%FLIGHT_SAMPLES];
    return last.serial==before->last.serial && last.id==p.id && last.health==hp &&
        last.time==before->last.time && separation(last.pos,before->last.pos)<.01f &&
        last.pos[1]-p.pos[1]>8000.f && pos[1]-p.pos[1]>6000.f &&
        fabsf(pos[1]-high.pos[1])<2600.f &&
        hypotf(pos[0]-p.pos[0],pos[2]-p.pos[2])<1350.f;
}

/* Between the first ground reading and TRAVEL_LAND, native travel can
   keep pushing the guest along the old flight vector. Only consume a new,
   independently observed pair of ground positions. This helper cannot
   advance a flight, authorize a rewind or change HP. */
static bool settle_site(int route,const float v[3]){
    switch(route){
    case ROUTE_NATIVE:   return near_gate(v,12750,-45,-3350,850,200);
    case ROUTE_BOUNDARY: return near_gate(v,7476,-50,-531,300,110);
    case ROUTE_PARALLEL: return near_gate(v,7558,-82,61,250,90);
    case ROUTE_NORTH:    return near_gate(v,8054,-97,-1335,250,95);
    default:             return false;
    }
}

static bool settle_history(const FlightHistory *path,FieldSample p,FieldSample prev,int route){
    unsigned delta=p.serial-prev.serial,hp=p.health;
    FieldSample tip=path->path[p.serial%FLIGHT_SAMPLES];
    FieldSample prior=path->path[prev.serial%FLIGHT_SAMPLES];
    if(tip.serial!=p.serial || tip.time!=p.time || tip.health!=hp || tip.id!=p.id ||
       prior.serial!=prev.serial || prior.time!=prev.time || prior.health!=hp || prior.id!=p.id ||
       !(separation(tip.pos,p.pos)<.01f && separation(prev.pos,prior.pos)<.01f))return false;
    if(delta==2){
        FieldSample mid=path->path[(p.serial-1)%FLIGHT_SAMPLES];
        if(mid.serial!=p.serial-1 || mid.id!=p.id || mid.health!=hp ||
           !(prev.time<mid.time && mid.time<p.time && settle_site(route,mid.pos) &&
             separation(prev.pos,mid.pos)<=65.f && separation(mid.pos,p.pos)<=65.f))return false;
    }
    return true;
}

static bool settle_ready(const Migration *before,const Migration *after,
                        const FlightHistory *path,uint32_t epoch,FieldSample p,
                        double now,unsigned action,uint32_t hp,
                        bool on_path,bool owner_agrees){
    FieldSample prev=before->last;
    unsigned delta=p.serial-prev.serial;
    if(!on_path || !owner_agrees || action!=GU_TRAVEL ||
       !epoch || path->epoch!=epoch || !path->actor || !path->info ||
       !hp || hp>99999 || p.id>=10000 || hp!=p.health || hp!=prev.health ||
       p.id!=prev.id || !prev.serial || !p.serial || !delta || delta>2 ||
       !before->airborne || !before->settling || before->landed || before->high<3 ||
       !after->airborne || after->landed || after->settling!=before->settling ||
       before->stable<1 || before->stable>2 || after->stable!=before->stable+1 ||
       !(now>=p.time && now-p.time<=.050 && now>=before->settling &&
         now-before->settling<=.120 && p.time>prev.time && p.time-prev.time<=.085))
        return false;
    int route=area_two_launch(before->ground.pos);
    if((route==ROUTE_NATIVE && !near_gate(before->ground.pos,32100,790,-13000,4500,600)) ||
       !settle_site(route,prev.pos) || !settle_site(route,p.pos) ||
       !(separation(prev.pos,p.pos)<=65.f && fabsf(prev.pos[1]-p.pos[1])<=35.f))return false;
    return after->last.serial==p.serial && after->last.time==p.time &&
           separation(p.pos,after->last.pos)<.01f && settle_history(path,p,prev,route);
}

static bool settle_step(const Migration *before,const Migration *after,
                        const FlightHistory *path,uint32_t epoch,FieldSample p,
                        double now,unsigned action,const float pos[3],uint32_t hp,
                        bool on_path,bool owner_agrees){
    if(!settle_ready(before,after,path,epoch,p,now,action,hp,on_path,owner_agrees))return false;
    float horizontal=hypotf(pos[0]-p.pos[0],pos[2]-p.pos[2]);
    return horizontal>32.f && horizontal<=450.f && fabsf(pos[1]-p.pos[1])<=100.f;
}

/* After contact the old travel motion can continue despite a steady host.
   Corrections use the latest host position, never a projected destination.
   A write cannot extend either deadline or confirm a landing. */
static bool parallel_residual(int route,const float pos[3],FieldSample p){
    if(route!=ROUTE_PARALLEL)return false;
    float x=pos[0]-p.pos[0],z=pos[2]-p.pos[2],y=pos[1]-p.pos[1];
    /* Parallel approach runs west and slightly south in field coordinates.
       Do not accept a high guest off this approach or below the landing. */
    return x< -30.f && z>0.f && fabsf(z+.296f*x)<30.f &&
           hypotf(x,z)>32.f && hypotf(x,z)<=240.f && y>100.f && y<=330.f;
}

static int landing_runout(const Migration *before,const Migration *after,
                          const FlightHistory *path,uint32_t epoch,FieldSample p,
                          double now,unsigned action,const float pos[3],uint32_t hp,
                          bool corroborated,bool on_path,bool owner_agrees,uint32_t repeated){
    if(before->settling){
        int route=area_two_launch(before->ground.pos);
        return parallel_residual(route,pos,p) &&
            settle_ready(before,after,path,epoch,p,now,action,hp,on_path,owner_agrees);
    }
    if(!before->landed || before->departed || after->landed!=before->landed ||
       after->departed || before->airborne || after->airborne || before->armed ||
       after->armed || !corroborated || !owner_agrees || action!=GU_TRAVEL ||
       !epoch || path->epoch!=epoch || !path->actor || !path->info ||
       !p.serial || p.id>=10000 || !hp || hp>99999 || hp!=p.health ||
       !(now>=p.time && now-p.time<=.060 && now>=before->landed))return 0;
    FieldSample land=before->ground,prev=before->last;
    if(!land.serial || !prev.serial || land.id!=p.id || prev.id!=p.id ||
       land.health!=hp || prev.health!=hp || land.time>prev.time ||
       (int32_t)(prev.serial-land.serial)<0 || after->last.serial!=p.serial ||
       after->last.time!=p.time || !(separation(p.pos,after->last.pos)<.01f))return 0;
    int route=ROUTE_NATIVE;
    while(route<=ROUTE_NORTH && !settle_site(route,land.pos))++route;
    if(route>ROUTE_NORTH || now-before->landed>(route==ROUTE_PARALLEL?1.25:.250) ||
       !settle_site(route,p.pos) || !settle_site(route,prev.pos) ||
       !(separation(p.pos,land.pos)<=140.f && separation(p.pos,prev.pos)<=65.f &&
         fabsf(p.pos[1]-prev.pos[1])<=35.f))return 0;
    unsigned delta=p.serial-prev.serial;
    if(!delta){
        if(repeated==p.serial || p.time!=prev.time || !(separation(prev.pos,p.pos)<.01f))return 0;
    }else if(delta>2 || !(p.time>prev.time && p.time-prev.time<=.100))return 0;
    if(!settle_history(path,p,prev,route))return 0;
    float xz=hypotf(pos[0]-p.pos[0],pos[2]-p.pos[2]);
    return ((xz>32.f && xz<=450.f && fabsf(pos[1]-p.pos[1])<=100.f) ||
            parallel_residual(route,pos,p)) ? 2 : 0;
}

/* Quest 10106. The two decks at the Area 2 lip can alternate at
   effectively the same XZ. Do not copy either transient height. Keep
   the confirmed arrival only while this very short excursion lasts. */
enum { LEDGE_IDLE, LEDGE_WAIT, LEDGE_RECOVER, LEDGE_REJECT };
typedef struct {
    FieldSample last;
    uint32_t epoch;
    unsigned stable,changes;
    double begin,upper,seen;
} LedgeHold;

static int ledge_step(LedgeHold *s,const Migration *m,uint32_t epoch,FieldSample p,
                      double now,unsigned action,const float pos[3],uint32_t hp,
                      bool corroborated,bool owner_agrees){
    FieldSample prev=s->epoch?s->last:m->last;
    bool top=near_gate(p.pos,13353,565,-2756,225,50);
    bool low=near_gate(p.pos,13353,-121,-2756,105,40);
    if(!s->epoch && !(m->landed && m->departed && top && action==2050 &&
        near_gate(prev.pos,13304,15,-2807,120,75) &&
        near_gate(m->ground.pos,12750,-45,-3350,850,200)))return LEDGE_IDLE;
    if(!epoch || !m->landed || !m->departed || m->airborne || m->armed ||
       !(now>=m->landed && now-m->landed<=10.) ||
       !p.serial || !prev.serial || !hp || hp>99999 || p.id>=10000 ||
       p.id!=prev.id || p.id!=m->ground.id || p.health!=hp || prev.health!=hp ||
       m->ground.health!=hp || !(now>=p.time && now-p.time<=.090) ||
       (!top && !low) || (action!=2050 && action!=15362 && action!=GU_TRAVEL) ||
       (s->epoch && (epoch!=s->epoch || !(now>=s->begin && now-s->begin<=2.6 &&
                                         now>=s->seen && now-s->seen<=.25))))
        goto reject;
    bool departure=near_gate(pos,32291,703,-12355,520,180);
    bool here=near_gate(pos,13353,290,-2756,500,600);
    if(!here && !departure)goto reject;
    if(!s->epoch){
        if(!here || !(now>=m->contact && now-m->contact<=.12))goto reject;
        *s=(LedgeHold){.epoch=epoch,.begin=now,.seen=m->contact};
    }else if(p.serial==prev.serial){
        if(p.time==prev.time && separation(p.pos,prev.pos)<.01f)return LEDGE_WAIT;
        goto reject;
    }
    if(!(p.serial-prev.serial<=3 && p.time>prev.time && p.time-prev.time<=.140 &&
         hypotf(p.pos[0]-prev.pos[0],p.pos[2]-prev.pos[2])<100.f))goto reject;
    if(corroborated)s->seen=now;
    if(fabsf(p.pos[1]-prev.pos[1])>500.f)++s->changes;
    s->last=p;
    if(!top || !owner_agrees || !corroborated || action!=GU_TRAVEL){
        s->stable=0;
        return LEDGE_WAIT;
    }
    if(!s->stable || separation(prev.pos,p.pos)>85.f){
        s->upper=p.time;
        s->stable=0;
    }
    if(++s->stable<3 || p.time-s->upper<.065)return LEDGE_WAIT;
    if(here && separation(p.pos,pos)<300.f){
        *s=(LedgeHold){0};
        return LEDGE_IDLE;
    }
    if(!departure || s->changes<3 || area_two_launch(p.pos)!=ROUTE_VALLEY)goto reject;
    *s=(LedgeHold){0};
    return LEDGE_RECOVER;
reject:
    *s=(LedgeHold){0};
    return LEDGE_REJECT;
}

/* The only permitted delay is an already established high valley arc.
   Keeping identity during a late tick does not refresh contact or write. */
static bool valley_high(const Migration *m,const FlightHistory *trail,uint32_t epoch,
                        FieldSample p,double now,unsigned action,bool owner){
    FieldSample a=m->last,g=m->ground;
    return owner && action==GU_TRAVEL && epoch && epoch==trail->epoch &&
        trail->actor && trail->info && m->airborne && !m->settling && !m->landed &&
        m->high>=3 && m->armed>=4 && a.serial && g.serial && p.serial &&
        p.health && p.id==a.id && p.id==g.id && p.health==a.health && p.health==g.health &&
        near_gate(g.pos,13520,-95,-3655,115,65) &&
        a.pos[1]>=7600.f && a.pos[1]<=10000.f && p.pos[1]>=7600.f && p.pos[1]<=10000.f &&
        now>=m->contact && now-m->contact<=.650 && now>=a.time && now-a.time<=.650 &&
        now>=p.time && now-p.time<=.320 && p.time>=a.time &&
        (uint32_t)(p.serial-a.serial)<FLIGHT_SAMPLES;
}

/* Require the entire high-altitude sequence, including a measured long
   publication interval. Current marker and local owner evidence are both
   mandatory. This exception affects only the two usual timing cutoffs.
   field_travel retains its speed, trajectory, action, HP and landing checks. */
static bool valley_resume(const Migration *m,const FlightHistory *trail,uint32_t epoch,
                          FieldSample p,double now,unsigned action,uint32_t hp,
                          bool direct,bool on_path,bool owner){
    FieldSample a=m->last;
    if(!direct || !on_path || hp!=p.health ||
       !valley_high(m,trail,epoch,p,now,action,owner) ||
       !(now-p.time<=.050 && p.time-a.time>.215 && p.time-a.time<=.600))return false;
    float vx=-m->ground.pos[0],vz=2358.f-m->ground.pos[2],length=hypotf(vx,vz);
    FieldSample b=a;
    unsigned pauses=0;
    for(uint32_t j=0;j<=p.serial-a.serial;j++){
        FieldSample s=trail->path[(a.serial+j)%FLIGHT_SAMPLES];
        if(s.serial!=a.serial+j || s.id!=p.id || s.health!=hp ||
           !(s.pos[1]>=7600.f && s.pos[1]<=10000.f))return false;
        if(!j){
            if(s.time!=a.time || !(separation(a.pos,s.pos)<.01f))return false;
            continue;
        }
        double dt=s.time-b.time;
        float dx=s.pos[0]-b.pos[0],dz=s.pos[2]-b.pos[2];
        if(!(dt>=.012 && dt<=.300 && fabsf(s.pos[1]-b.pos[1])<=450.f &&
             vx*dx+vz*dz>=1900.f*dt*length && hypotf(dx,dz)<=7000.f*dt &&
             fabsf(vx*dz-vz*dx)<=32.f*length))return false;
        if(dt>.215)pauses++;
        b=s;
    }
    return pauses==1 && b.time==p.time && separation(b.pos,p.pos)<.01f;
}

/* The guest can miss just the vertical step on the Area 5 departure.
   Validate both owner publications on a private copy of Migration. Only
   the current sample may reach the existing TRAVEL_AIR commit. */
static bool crest_departure(Migration *m,const FlightHistory *trail,uint32_t epoch,
                            FieldSample middle,FieldSample p,double now,unsigned action,
                            const float pos[3],uint32_t hp,bool matched,bool on_path,bool owner){
    FieldSample a=m->last,g=m->ground;
    if(!matched || !owner || !on_path || action!=GU_TRAVEL || !hp || hp!=p.health ||
       !epoch || epoch!=trail->epoch || !trail->actor || !trail->info ||
       m->armed<10 || m->rising || m->airborne || m->settling || m->landed ||
       !g.serial || g.id!=p.id || g.health!=hp || !near_gate(g.pos,32100,790,-13000,4500,600) ||
       !a.serial || !middle.serial || !p.serial || a.serial+1!=middle.serial ||
       middle.serial+1!=p.serial || a.id!=p.id || middle.id!=p.id ||
       a.health!=hp || middle.health!=hp)return false;
    if(!(now>=p.time && now-p.time<=.050 && now-middle.time<=.090 &&
         now>=m->contact && now-m->contact<=.12 && g.time<a.time &&
         middle.time-a.time>=.015 && middle.time-a.time<=.080 &&
         p.time-middle.time>=.015 && p.time-middle.time<=.080 &&
         p.time-a.time<=.120 && separation(a.pos,g.pos)<=320.f &&
         separation(a.pos,pos)<=65.f))return false;
    FieldSample samples[3]={a,middle,p};
    for(unsigned i=0;i<3;i++){
        FieldSample s=samples[i],h=trail->path[s.serial%FLIGHT_SAMPLES];
        if(h.serial!=s.serial || h.time!=s.time || h.health!=hp || h.id!=p.id ||
           !(separation(s.pos,h.pos)<.01f))return false;
    }
    float rise=middle.pos[1]-a.pos[1],dy=p.pos[1]-middle.pos[1];
    float vx=12750.f-a.pos[0],vz=-3350.f-a.pos[2],length=hypotf(vx,vz);
    float dx=p.pos[0]-middle.pos[0],dz=p.pos[2]-middle.pos[2];
    if(!(rise>=335.f && rise<=365.f && dy>=300.f && dy<=490.f &&
         hypotf(middle.pos[0]-a.pos[0],middle.pos[2]-a.pos[2])<=4.f &&
         vx*dx+vz*dz>=250.f*length && hypotf(dx,dz)<=500.f &&
         fabsf(vx*dz-vz*dx)<=45.f*length))return false;
    Migration trial=*m;
    /* No historical marker agreement is invented. Keep the existing last
       contact and require current live evidence for the actual second rise. */
    if(field_travel(&trial,middle,now,action,pos,false,false)!=TRAVEL_NONE ||
       trial.rising!=1 || trial.airborne || trial.last.serial!=middle.serial ||
       field_travel(&trial,p,now,action,pos,matched,on_path)!=TRAVEL_AIR ||
       !trial.airborne || trial.last.serial!=p.serial)return false;
    *m=trial;
    return true;
}

/* Supplement the ordinary ascent height gate only. All of takeoff_step's
   identity, live path, owner, action and first-rise checks still apply.
   A higher step needs observed ground motion toward a known exit followed
   by a vertical launch. This helper cannot arm a flight or move an actor. */
static bool summit_step(const Migration *prior,const Migration *next,
                        const FlightHistory *trail,FieldSample p,const float native[3]){
    FieldSample a=prior->last,g=prior->ground;
    float dy=p.pos[1]-a.pos[1];
    if(!(((dy>=368.f && dy<=375.f) || ridge_rise(prior,p,native)) && prior->armed>=12 &&
         g.serial && g.serial<a.serial && g.id==p.id && g.health==p.health &&
         g.time<a.time && p.time-g.time>=.35 && p.time-g.time<2.5 &&
         next->last.time==p.time && next->last.id==p.id && next->last.health==p.health &&
         separation(next->last.pos,p.pos)<.01f && separation(native,a.pos)<=24.f &&
         separation(a.pos,g.pos)<=320.f &&
         hypotf(p.pos[0]-a.pos[0],p.pos[2]-a.pos[2])<=.25f))return false;
    bool parallel=area_two_launch(g.pos)==ROUTE_PARALLEL;
    bool valley=ridge_valley_origin(g.pos);
    if(valley && !ridge_rise(prior,p,native))return false;
    if(!parallel && !valley && !near_gate(g.pos,32100.f,790.f,-13000.f,4500.f,600.f))return false;
    float vx=(valley?0.f:parallel?7558.f:12750.f)-g.pos[0],vz=(valley?2358.f:parallel?61.f:-3350.f)-g.pos[2];
    float length=hypotf(vx,vz);
    /* Require two consecutive low, forward ground steps before the rise.
       Never interpolate across a missing or sideways approach. */
    for(unsigned k=2;k<=3;k++){
        FieldSample b=trail->path[(p.serial-k)%FLIGHT_SAMPLES];
        float dx=a.pos[0]-b.pos[0],dz=a.pos[2]-b.pos[2];
        if(!(b.serial && b.serial+1==a.serial && b.id==p.id && b.health==p.health &&
             b.time>g.time && a.time-b.time>=.015 && a.time-b.time<=.080 &&
             fabsf(a.pos[1]-b.pos[1])<=12.f && separation(a.pos,b.pos)<=30.f &&
             vx*dx+vz*dz>=4.f*length && fabsf(vx*dz-vz*dx)<=4.f*length))return false;
        a=b;
    }
    return true;
}

/* Only the first vertical step of a verified departure. The normal
   direction, corridor and second-rise checks still own flight entry. */
static bool takeoff_step(const Migration *prior,const Migration *next,
                         const FlightHistory *trail,uint32_t epoch,FieldSample p,
                         double now,unsigned action,const float native[3],
                         uint32_t hp,bool on_path,bool owner_agrees){
    FieldSample a=prior->last;
    if(!epoch || trail->epoch!=epoch || !trail->actor || !trail->info ||
       !on_path || !owner_agrees || action!=GU_TRAVEL || !hp || hp!=p.health ||
       !p.serial || !a.serial || a.serial+1!=p.serial || a.id!=p.id || a.health!=hp ||
       prior->armed<3 || prior->airborne || prior->settling || prior->landed ||
       prior->rising || next->rising!=1 || next->armed!=prior->armed+1 ||
       next->airborne || next->settling || next->landed || next->last.serial!=p.serial ||
       !(now>=p.time && now-p.time<=.05 && p.time-a.time>=.015 && p.time-a.time<=.08))
        return false;
    FieldSample b=trail->path[a.serial%FLIGHT_SAMPLES];
    FieldSample c=trail->path[p.serial%FLIGHT_SAMPLES];
    float dy=p.pos[1]-a.pos[1];
    return b.serial==a.serial && c.serial==p.serial && b.id==a.id && c.id==p.id &&
        b.health==hp && c.health==hp && b.time==a.time && c.time==p.time &&
        separation(b.pos,a.pos)<.01f && separation(c.pos,p.pos)<.01f &&
        ((dy>=335.f && dy<=365.f) || summit_step(prior,next,trail,p,native)) && hypotf(p.pos[0]-a.pos[0],p.pos[2]-a.pos[2])<=4.f &&
        separation(native,a.pos)<=65.f;
}

/* One bounded retry at the 30 Hz publication boundary. Never predict a
   position, wait on the renderer or spin while holding any lock. */
static bool retry_flight(const Migration *m,FieldSample p,unsigned action,
                         uint32_t epoch,uint32_t previous_epoch,double now,uint32_t tried){
    return action==GU_TRAVEL && m->airborne && !m->settling && !m->landed &&
        epoch && previous_epoch==epoch && p.serial && p.serial!=tried &&
        p.serial==m->last.serial && p.time==m->last.time && p.id==m->last.id &&
        p.health && p.health==m->last.health && separation(p.pos,m->last.pos)<.01f &&
        now-p.time>=.029 && now-p.time<=.041;
}

/* Same-machine only. The existing network channel stays display-only.
   The host publishes a local observation. The guest reads it in the
   game thread, never in the receive callback or on the rendering thread. */
typedef struct {volatile LONG version; uint32_t epoch,action; FieldSample sample,previous; FlightHistory trail; uint32_t owner_agrees;} FieldPage;
static HANDLE page_handle;
static FieldPage *local_page;
static bool publisher;
static FollowState follower;
static HopWindow hops;
/* Quest 10106, Area 1. A guest can replay several seconds of an older
   action at unchanged HP. History is evidence only. The caller may commit
   the current owner position once, after two distinct observations. */
enum { ECHO_COUNT=128 };
typedef struct {
    FieldSample old[ECHO_COUNT],last,nearby,anchor;
    unsigned count,cursor,action;
    uint32_t epoch;
    double now,close,started;
} EchoHistory;

static void echo_clear(EchoHistory *s){
    s->count=s->cursor=s->action=s->epoch=0;
    s->now=s->close=s->started=0.;
    s->last=s->nearby=s->anchor=(FieldSample){0};
}

static bool echo_ground(const float p[3]){
    return p[0]>=-2200.f && p[0]<=2300.f && p[1]>=-425.f && p[1]<=-235.f &&
           p[2]>=-1000.f && p[2]<=1700.f;
}

/* Two independently matched positions on the same old patch of ground.
   Never extrapolate along the path between them. */
static bool echo_anchor(EchoHistory *s,FieldSample p,const float pos[3]){
    FieldSample newer={0};
    for(unsigned i=0;i<s->count;i++){
        FieldSample h=s->old[(s->cursor+ECHO_COUNT-1-i)%ECHO_COUNT];
        double age=p.time-h.time;
        if(age>6.)break;
        if(age<1.25 || h.id!=p.id || h.health!=p.health ||
           !(separation(pos,h.pos)<=32.f))continue;
        if(newer.serial && newer.serial!=h.serial &&
           newer.time-h.time>=.055 && newer.time-h.time<=.40 &&
           separation(h.pos,newer.pos)<=24.f){
            s->anchor=newer;
            return true;
        }
        newer=h;
    }
    return false;
}

static bool echo_step(EchoHistory *s,uint32_t epoch,FieldSample p,double now,
                      unsigned action,const float pos[3],uint32_t hp,
                      bool matched,bool corroborated,bool owner_agrees){
    if(!epoch || !p.serial || p.id>=10000 || !p.health || p.health>99999 ||
       action==GU_TRAVEL || !(now>=p.time && now-p.time<=.18)){
        echo_clear(s);return false;
    }
    if(epoch!=s->epoch || p.id!=s->last.id || p.health!=s->last.health)echo_clear(s);
    FieldSample prev=s->last;
    if(prev.serial && p.serial==prev.serial){
        if(p.time!=prev.time || !(separation(p.pos,prev.pos)<.01f))echo_clear(s);
        return false;
    }
    if(prev.serial && ((int32_t)(p.serial-prev.serial)<=0 ||
       !(p.time>prev.time && now>s->now && now-s->now<=.25 &&
         p.time-prev.time<=.25 && separation(p.pos,prev.pos)<300.f+6600.f*(p.time-prev.time)))){
        echo_clear(s);return false;
    }
    s->epoch=epoch;s->last=p;s->now=now;
    if(!corroborated || !owner_agrees || hp!=p.health || now-p.time>.05 ||
       !echo_ground(p.pos) || !echo_ground(pos)){
        s->close=s->started=0.;return false;
    }
    float gap=separation(pos,p.pos);
    if(matched && gap<200.f){
        s->nearby=p;s->close=now;s->started=0.;
        unsigned last=(s->cursor+ECHO_COUNT-1)%ECHO_COUNT;
        if(gap<60.f && (!s->count || p.time-s->old[last].time>=.060)){
            s->old[s->cursor]=p;
            s->cursor=(s->cursor+1)%ECHO_COUNT;
            if(s->count<ECHO_COUNT)++s->count;
        }
        return false;
    }
    bool waiting=s->started!=0.;
    double begin=s->started,close=s->close;
    s->started=s->close=0.;
    if((action!=22023 && action!=7687 && action!=23303) ||
       !(gap>=1400.f && gap<=2900.f && fabsf(pos[1]-p.pos[1])<=110.f) ||
       !prev.serial || separation(p.pos,prev.pos)>12.f)return false;
    if(waiting){
        return action==s->action && p.serial-prev.serial==1 &&
            now-begin>=.015 && now-begin<=.080 && p.time-prev.time<=.080 &&
            separation(p.pos,s->nearby.pos)<=16.f && separation(pos,s->anchor.pos)<=48.f;
    }
    if(!matched || !close || !(now>close && now-close<=.12) ||
       prev.serial!=s->nearby.serial || p.serial-prev.serial>3 ||
       p.time-prev.time>.12 || !echo_anchor(s,p,pos))return false;
    s->started=now;s->action=action;
    return false;
}

static EchoHistory echoes;
static Migration trip;
static LedgeHold ledge;
static Rollback history;
static uint32_t bound_actor,bound_info,bound_epoch;

#include "thicket_history.h"
static ThicketHistory thicket;
#include "thicket_flight.h"
static ThicketFlight departure;
#include "thicket_relock.h"
static ThicketRelock relock;
#include "alder_ground.h"
static AlderGuard alder;
#include "cedar_flight.h"
#include "elm_ground.h"
static ElmHistory elm_history;
static void elm_reset_history(void){rollback_clear(&history);elm_clear(&elm_history);}
#include "cedar_chart.h"
static LarchFlight larch;
#include "coppice.h"
static Coppice coppice;
static void birch_reset(void);
static void local_close(void){elm_clear(&elm_history);birch_reset();coppice_clear(&coppice);alder_clear(&alder);
    if(local_page)UnmapViewOfFile(local_page);
    if(page_handle)CloseHandle(page_handle);
    local_page=NULL;page_handle=NULL;
}
static void local_init(void){
    const char *name=getenv("MHGU_FIELD_LOCAL");
    if(!pair_mode||!name)return;
    publisher=!strcmp(name,"host")||!strcmp(name,"test-host");
    if(!publisher && strcmp(name,"guest") && strcmp(name,"test-guest"))return;
    const char *key=!strncmp(name,"test-",5)?"Local\\MHGU.Field.0222.Test.10106.v6":"Local\\MHGU.Field.0222.10106.v6";
    page_handle=CreateFileMappingA(INVALID_HANDLE_VALUE,NULL,PAGE_READWRITE,0,sizeof(FieldPage),key);
    if(!page_handle)return;
    local_page=MapViewOfFile(page_handle,publisher?FILE_MAP_WRITE:FILE_MAP_READ,0,0,sizeof(FieldPage));
    if(!local_page){local_close();return;}
    if(publisher)InterlockedExchange(&local_page->version,0);
    if(trace)host->log("[replica] %s ready\n",publisher?"publisher":"follower");
}
/* The connected map is also used by other hunts. Check the active
   quest independently on both seats before sharing or applying state. */
static bool local_quest(void){
    uint32_t quest=word(0x1a8ad90);
    if(!quest)return false;
    uint32_t data=word(quest+0xa4);
    return data && word(data+8)==10106;
}
#include "birch_floor.h"
static SRWLOCK pose_lock=SRWLOCK_INIT;
static ChartPose chart_pose;
/* Render-thread state. Both chart() and draw_effects() run in present().
   A draw after the chart stops enumerating dead actors can still observe a
   real native zero. Failed guest reads never stand in for zero. */
typedef struct {
    uint32_t actor,info,seq;
    uint64_t frame;
    bool hidden;
} BirchEndChart;
static BirchEndChart birch_end_chart;
static BirchEnd birch_end;
static BirchReading birch_pass;
static LONG birch_version;
static void birch_forget(void){
    birch_end=(BirchEnd){0};birch_pass=(BirchReading){0};birch_end_chart=(BirchEndChart){0};
}
static bool birch_native(uint32_t en,uint32_t info,uint32_t id,uint32_t *hp){
    uint8_t owner,area;
    uint16_t target;
    return en && info && id<10000 && word(en+0x1428)==info &&
           guest(en+0x7420,&owner,sizeof owner) && !owner &&
           guest(en+0x1054,&area,sizeof area) && area==1 &&
           guest(info+0x1b6,&target,sizeof target) && target==id &&
           guest(info+0x370,hp,sizeof *hp) && word(en+0x1428)==info;
}
static bool birch_single(uint32_t en,uint32_t info){
    uint32_t manager=word(0x1a51fe0),actors[10];
    if(!manager || !guest(manager+0x1c,actors,sizeof actors))return false;
    unsigned count=0;
    for(unsigned i=0;i<10;i++){
        uint32_t a=actors[i],ref;
        uint16_t id;
        if(!a)continue;
        if(!guest(a+0x1428,&ref,sizeof ref))return false;
        if(!ref)continue;
        if(!guest(ref+0x1b6,&id,sizeof id))return false;
        if(id>=10000)continue;
        if(a!=en || ref!=info || ++count>1)return false;
    }
    return count==1;
}
static void birch_observe(void){
    birch_pass=(BirchReading){0};
    BirchEndChart c=birch_end_chart;
    birch_end_chart=(BirchEndChart){0};
    BirchReading a=birch_end.prior;
    if(!c.actor && !a.actor)return;
    if(!local_page || publisher || !clock_rate || !frame || !field_link() || !local_quest()){
        birch_forget();return;
    }
    LONG version=local_page->version;
    if(!version || (version&1))return;
    MemoryBarrier();
    uint32_t epoch=local_page->epoch;
    FieldSample p=local_page->sample;
    bool explicit_zero=(local_page->owner_agrees&0x10000u)!=0;
    MemoryBarrier();
    if(version!=local_page->version)return;
    uint32_t en=c.actor?c.actor:a.actor,info=c.actor?c.info:a.info,hp;
    if(!birch_native(en,info,p.id,&hp) || !birch_single(en,info)){
        if(trace && a.actor)host->log("[birch-end] unbound %llu epoch %u\n",
                                     (unsigned long long)*frame,epoch);
        birch_forget();return;
    }
    AcquireSRWLockShared(&track_lock);
    FieldTrack m=latest_track;
    double marked=latest_at;
    ReleaseSRWLockShared(&track_lock);
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double rat=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&birch_delivery_lock);
    BirchDelivered delivery=birch_delivered;
    ReleaseSRWLockShared(&birch_delivery_lock);
    bool chart=c.frame==*frame && c.actor==en && c.info==info && c.seq==m.seq;
    /* The local owner page and the independently received marker must
       agree now. Keep the observed guest value separate from both. */
    BirchReading v={
        .actor=en,.info=info,.id=p.id,.epoch=epoch,.serial=p.serial,.marker=m.seq,
        .receipt=r.seq,.local_hp=hp,.owner_hp=p.health,.marker_hp=m.health,.newest=r.amount[0],
        .now=seconds(),.published=p.time,.marked=marked,.received=rat,
        .frame=*frame,.chart=chart,.hidden=chart && c.hidden,.unique=true,
        .matched=receipt_valid(&r) && epoch && r.epoch==epoch && r.id==p.id &&
                 valid_track(&m) && m.id==p.id && separation(m.pos,p.pos)<=32.f &&
                 version==local_page->version,
        .explicit_zero=explicit_zero,.hit=delivery
    };
    unsigned decision=birch_end_step(&birch_end,v);
    if(decision&BIRCH_GAUGE){birch_pass=v;birch_version=version;}
    if(trace && (decision || (!a.actor && birch_end.prior.actor)))
        host->log("[birch-end] %s frame %llu now %.6f epoch %u actor %u info %u id %u owner %u hp %u at %.6f marker %u hp %u at %.6f receipt %u at %.6f hit %u amount %u at %.6f native %u chart %d hidden %d matched %d explicit %d eligible %d\n",
            (decision&BIRCH_NATIVE)?"native-zero":(decision&BIRCH_LOST)?"lost":
            (decision&BIRCH_WAIT)?"pending":"watch",
            (unsigned long long)v.frame,v.now,v.epoch,en,info,v.id,v.serial,v.owner_hp,
            v.published,v.marker,v.marker_hp,v.marked,v.receipt,v.received,v.hit.seq,
            v.hit.amount,v.hit.at,v.local_hp,v.chart,v.hidden,v.matched,
            explicit_zero,!!(decision&BIRCH_GAUGE));
}
static bool birch_stale_gauge(uint32_t en,uint32_t info,uint32_t id){
    BirchReading v=birch_pass;
    if(!v.frame || v.frame!=*frame || en!=v.actor || info!=v.info || id!=v.id ||
       !local_page || publisher || !field_link() || !local_quest())return false;
    uint32_t hp;
    if(!birch_native(en,info,id,&hp) || hp!=1 || !birch_single(en,info))return false;
    AcquireSRWLockShared(&track_lock);
    bool same=latest_track.seq==v.marker && latest_track.id==id && latest_at==v.marked &&
              !latest_track.health && valid_track(&latest_track);
    ReleaseSRWLockShared(&track_lock);
    AcquireSRWLockShared(&receipt_lock);
    same=same && latest_receipt.epoch==v.epoch && latest_receipt.id==id &&
         latest_receipt.seq==v.receipt && receipt_at==v.received;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&birch_delivery_lock);
    same=same && birch_delivered.epoch==v.hit.epoch && birch_delivered.seq==v.hit.seq &&
         birch_delivered.at==v.hit.at;
    ReleaseSRWLockShared(&birch_delivery_lock);
    double draw=seconds();
    if(!(same && draw>=v.now && draw-v.now<=.016 && draw-v.published<=.100 &&
         draw-v.marked<=.160 && draw-v.received<=.350 && draw-v.hit.at<=.180))return false;
    MemoryBarrier();
    return local_page->version==birch_version;
}


static void commit_pose(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,unsigned action){
    AcquireSRWLockExclusive(&pose_lock);
    chart_pose=(ChartPose){p,epoch,en,info,action};
    ReleaseSRWLockExclusive(&pose_lock);
}
#include "birch_chart.h"
#include "hazel_hp.h"
static bool night_marker(uint32_t en,uint32_t info,float *marker){
    float native[3]={marker[0],marker[1],marker[2]};
    FieldTrack packet=track_marker(en,info,marker);
    if(!local_page || !clock_rate || !field_link() || !local_quest())return false;
    if(publisher && !trace)return true;
    double now=seconds();
    AcquireSRWLockShared(&pose_lock);
    ChartPose c=chart_pose;
    ReleaseSRWLockShared(&pose_lock);
    uint32_t hp=word(info+0x370);
    bool use=false;
    if(!publisher && packet.health && hp==packet.health && !(word(en+0x7420)&255)){
        AcquireSRWLockShared(&receipt_lock);
        uint32_t epoch=latest_receipt.id==packet.id && now>=receipt_at &&
                       now-receipt_at<=.9 ? latest_receipt.epoch:0;
        ReleaseSRWLockShared(&receipt_lock);
        if(pose_current(c,en,info,epoch,packet.id,hp,now,native)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }
    if(!publisher && hp && packet.health){
        if(trace)birch_watch("chart",en,info,hp);
        if(birch_display(c,packet,en,info,hp,now,native,use)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }
    if(!publisher && frame && hp && hp<=BIRCH_WATCH_HP && packet.seq)
        birch_end_chart=(BirchEndChart){en,info,packet.seq,*frame,marker[0]<-100000.f};
    if(trace){
        static uint64_t shown;
        if(shown!=*frame){
            shown=*frame;
            host->log("[glide] %llu %.6f %u %u %.6f %u %u %u %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f\n",
               (unsigned long long)shown,now,c.epoch,c.sample.serial,c.sample.time,
               hp,packet.seq,use,native[0],native[1],native[2],packet.pos[0],packet.pos[1],
               packet.pos[2],marker[0],marker[1],marker[2]);
        }
    }
    return true;
}
static void local_publish(uint32_t en,uint32_t info){
    static uint32_t sequence;
    if(!local_page||!publisher||!clock_rate||!field_link()||!local_quest()||word(en+0x1428)!=info||
        (word(en+0x1054)&255)!=1||!(word(en+0x7420)&255))return;
    FieldSample p={.serial=++sequence,.id=word(info+0x1b6)&65535,
                   .health=word(info+0x370),.time=seconds()};
    if(p.id>=10000||!guest(en+0x40,p.pos,sizeof p.pos))return;
    AcquireSRWLockShared(&receipt_lock);
    uint32_t epoch=(owner_actor==en && owner_info==info && sending.id==p.id)?sending.epoch:0;
    ReleaseSRWLockShared(&receipt_lock);
    if(!epoch)return;
    InterlockedIncrement(&local_page->version);
    local_page->previous=local_page->epoch==epoch && local_page->action!=GU_TRAVEL ?
                         local_page->sample:(FieldSample){0};
    local_page->epoch=epoch;
    local_page->action=word(en+0x73e0)&65535;
    local_page->sample=p;
    float status_pos[3];
    /* The Area 1 history needs corroboration on the ground too. */
    local_page->owner_agrees=(local_page->action==GU_TRAVEL || echo_ground(p.pos)) &&
        guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f;
    if(local_page->action!=GU_TRAVEL && thicket_ground(p.pos) &&
       guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f)
        local_page->owner_agrees|=2u;
    if((larch_gate(p.pos) || larch_end(p.pos)) &&
       guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f)
        local_page->owner_agrees|=4u;
    /* Isolated corroboration bit, not an expansion of the other ground
       or flight checks. Older publishers leave the bit clear. */
    if(elm_deck(p.pos) && local_page->action!=GU_TRAVEL){
        uint16_t elm_action;
        if(guest(en+0x73e0,&elm_action,sizeof elm_action) &&
           elm_action==local_page->action && guest(info+0x40,status_pos,sizeof status_pos) &&
           separation(status_pos,p.pos)<=16.f)
            local_page->owner_agrees|=ELM_OWNER_STATUS;
    }
    /* word() uses zero as a read-failure fallback. Only a separately
       successful native read can certify a zero for gauge rendering.
       This bit is local shared-page metadata, never an auxiliary packet. */
    if(!p.health){
        uint32_t native_hp;
        uint16_t native_id;
        uint8_t owns,area;
        if(word(en+0x1428)==info && guest(en+0x7420,&owns,sizeof owns) && owns &&
           guest(en+0x1054,&area,sizeof area) && area==1 &&
           guest(info+0x1b6,&native_id,sizeof native_id) && native_id==p.id &&
           guest(info+0x370,&native_hp,sizeof native_hp) && !native_hp &&
           word(en+0x1428)==info)local_page->owner_agrees|=0x10000u;
    }
    flight_note(&local_page->trail,epoch,en,info,p,local_page->action);
    InterlockedIncrement(&local_page->version);
    if(trace){
        commit_pose(en,info,epoch,p,local_page->action);
        static FieldSample previous;
        if(previous.serial && fabsf(p.pos[1]-previous.pos[1])>=90.f)
            host->log("[hop-source] %u action %u from %.2f to %.2f pos %.2f %.2f hp %u\n",
                 p.serial,local_page->action,previous.pos[1],p.pos[1],p.pos[0],p.pos[2],p.health);
        previous=p;
    }
}
/* Use the final pose for both publications. During flight the early
   damage callback still has the preceding frame's transform. Publishing
   them at different phases also makes the guest outrun its own marker. */
static void local_after_collision(uint32_t actors[10]){
    if(!local_page||!publisher)return;
    uint32_t en=0,info=0;
    for(int k=0;k<10;k++){
        uint32_t a=actors[k],b=a?word(a+0x1428):0;
        if(!b||(word(b+0x1b6)&65535)>=10000)continue;
        if(en)return;
        en=a;info=b;
    }
    if(en){
        birch_resolve(en,info);
        local_publish(en,info);
        share_track(en,info);
    }
}

static bool alder_readback(uint32_t en,uint32_t info,FieldSample p,const float target[3]){
    float a[3],b[3];
    return word(en+0x1428)==info && !(word(en+0x7420)&255) &&
           (word(en+0x1054)&255)==1 && (word(info+0x1b6)&65535u)==p.id &&
           word(info+0x370)==p.health && guest(en+0x40,a,sizeof a) &&
           guest(info+0x40,b,sizeof b) && separation(a,target)<.05f &&
           separation(b,target)<.05f;
}
/* The transport may change concurrently. Recheck both live channels and
   the publication version independently, even in observation-only builds. */
static bool alder_recheck(AlderProof v,FieldSample p,LONG version,const float native[3]){
    if(!local_page || publisher || !field_link() || !local_quest() ||
       !alder_readback(v.actor,v.info,p,native))return false;
    AcquireSRWLockShared(&receipt_lock);
    bool bound=latest_receipt.epoch==v.epoch && latest_receipt.id==p.id;
    double receipt=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack marker=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    if(!bound || !valid_track(&marker) || marker.id!=p.id || marker.health!=p.health ||
       (int32_t)(marker.seq-v.marker)<0 || !(separation(marker.pos,p.pos)<320.f))return false;
    double now=seconds();
    if(!(now>=v.now && now>=p.time && now-p.time<=.060 &&
         now>=receipt && now-receipt<=.55 && now>=at && now-at<.25))return false;
    MemoryBarrier();
    return !(version&1) && version==local_page->version;
}

static CoppiceCheck coppice_read(uint32_t en,uint32_t info,uint32_t epoch,
                     FieldSample p,FieldSample m,unsigned action,LONG version,
                     uint32_t marker,uint32_t before,uint32_t after,bool ground){
    CoppiceCheck c={.p=p,.prior=m,.actor=en,.info=info,.epoch=epoch,.before=before,.after=after,
        .good=follower.good,.bridge=follower.bridge,.paused=follower.paused,.recovering=follower.recovering};
    float other[3];
    if(!ground || !local_page || publisher || !field_link() || !local_quest() ||
       action==GU_TRAVEL || (word(en+0x73e0)&65535u)==GU_TRAVEL ||
       trip.armed || trip.airborne || trip.landed || trip.settling || ledge.epoch ||
       departure.pause || larch.epoch || bound_actor!=en || bound_info!=info || epoch!=bound_epoch ||
       word(en+0x1428)!=info || (word(en+0x7420)&255) || (word(en+0x1054)&255)!=1 ||
       (word(info+0x1b6)&65535u)!=p.id || word(info+0x370)!=after ||
       !guest(en+0x40,c.pos,sizeof c.pos) || !guest(info+0x40,other,sizeof other) ||
       !(separation(c.pos,other)<16.f))return c;
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double rat=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack t=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    c.now=seconds();c.marker_age=c.now-at;c.receipt_age=c.now-rat;
    c.seq=r.seq;c.total=r.total;c.amount=r.amount[0];c.marker=t.seq;
    MemoryBarrier();
    c.verified=receipt_valid(&r) && r.epoch==epoch && r.id==p.id &&
        valid_track(&t) && t.seq==marker && t.id==p.id && t.health==p.health &&
        separation(t.pos,p.pos)<=80.f && !(version&1) && version==local_page->version;
    return c;
}
/* Never create a new follower qualification. Let the unmodified
   ordinary follower consume the exact observation on a scratch state.
   A declined, bridged or HP-changing step cannot receive a full pose. */
static bool cedar_handoff(FollowState *out,const FollowState *current,
                          FieldSample p,double now,uint32_t id,const float pos[3],
                          uint32_t before,bool corroborated){
    if(current->good<3 || current->paused || current->recovering || current->bridge ||
       !larch_fresh(current->previous,p) || current->previous.id!=id ||
       !before || before!=p.health || !(now>=current->matched_at &&
       now-current->matched_at<=.18))return false;
    FollowState trial=*current;
    uint32_t hp=before;
    float native[3]={pos[0],pos[1],pos[2]};
    if(!follow_sample(&trial,p,now,id,native,&hp,corroborated,false) ||
       hp!=before || trial.good<3 || trial.paused || trial.recovering || trial.bridge ||
       trial.matched_at!=now || !larch_equal(trial.previous,p))return false;
    *out=trial;
    return true;
}
/* Same-process guest only. The sampled page, party point, receipt,
   status block and actor must all still match at the ordinary commit. */
static ElmReading elm_read(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,
                           unsigned action,LONG version,uint32_t marker,
                           const float expected[3],uint32_t hp){
    uint32_t quest,read;
    uint16_t move;
    float root[3],status[3];
    if(!local_page || publisher || !field_link() || !local_quest() ||
       en!=bound_actor || info!=bound_info || epoch!=bound_epoch ||
       !guest(0x1a8ad90,&quest,sizeof quest) || !quest ||
       !version || (version&1) || version!=local_page->version ||
       !(local_page->owner_agrees&ELM_OWNER_STATUS) || local_page->epoch!=epoch ||
       local_page->action!=action || !larch_equal(local_page->sample,p) ||
       !birch_single(en,info) || !birch_native(en,info,p.id,&read) || read!=hp ||
       !guest(en+0x73e0,&move,sizeof move) || move==GU_TRAVEL ||
       !guest(en+0x40,root,sizeof root) || !guest(info+0x40,status,sizeof status) ||
       !(separation(expected,root)<.05f && separation(root,status)<=16.f))
        return (ElmReading){0};
    AcquireSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    Receipt r=latest_receipt;
    FieldTrack t=latest_track;
    double at=latest_at,delivered=receipt_at;
    ReleaseSRWLockShared(&track_lock);
    ReleaseSRWLockShared(&receipt_lock);
    double now=seconds();
    MemoryBarrier();
    if(version!=local_page->version || !receipt_valid(&r) || r.id!=p.id ||
       r.epoch!=epoch || !valid_track(&t) || t.id!=p.id || t.seq!=marker ||
       t.health!=p.health || !elm_deck(p.pos))return (ElmReading){0};
    return (ElmReading){.point=p,.actor=en,.info=info,.quest=quest,.epoch=epoch,
        .marker=t.seq,.seq=r.seq,.total=r.total,.amount=r.amount[0],
        .action=action,.local_action=move,.now=now,.marker_age=now-at,
        .receipt_age=now-delivered,.party={t.pos[0],t.pos[1],t.pos[2]},
        .bound=true,.status=true,.matched=true};
}

static void local_follow(uint32_t actors[10]){
    hazel.ready=(HazelMark){0};
    if(!local_page||publisher)return;
    uint32_t en=0,info=0,context=word(0x1a8ca48);
    if(!clock_rate||!context||word(context+0x30)!=1||!field_link()||!local_quest())goto reset;
    for(int k=0;k<10;k++){
        uint32_t a=actors[k],b=a?word(a+0x1428):0;
        if(!b||(word(b+0x1b6)&65535)>=10000)continue;
        if(en)goto reset;
        en=a;info=b;
    }
    if(!en||(word(en+0x1054)&255)!=1||(word(en+0x7420)&255))goto reset;
    if(bound_actor!=en||bound_info!=info){coppice_clear(&coppice);alder_clear(&alder);larch_clear(&larch);tf_clear(&departure);
        bound_actor=en;bound_info=info;relock_clear(&relock);thicket_clear(&thicket);ledge=(LedgeHold){0};hops=(HopWindow){0};follower=(FollowState){0};echo_clear(&echoes);forget_trip(&trip);elm_reset_history();
    }
    static uint32_t tried;
    bool retried=false;
read_page:
    ;
    LONG version=local_page->version;
    if(!version)goto reset;
    if(version&1){coppice_clear(&coppice);return;}
    MemoryBarrier();
    uint32_t epoch=local_page->epoch;
    unsigned action=local_page->action;
    bool owner_agrees=(local_page->owner_agrees&1u)!=0;
    bool ground_agrees=(local_page->owner_agrees&2u)!=0;
    bool larch_status=owner_agrees || (local_page->owner_agrees&4u)!=0;
    FieldSample p=local_page->sample,middle=local_page->previous;
    FlightHistory trail={0};
    if(action==GU_TRAVEL)trail=local_page->trail;
    MemoryBarrier();
    if(version!=local_page->version){coppice_clear(&coppice);return;}
    double now=seconds();
    if(!retried && retry_flight(&trip,p,action,epoch,bound_epoch,now,tried)){
        tried=p.serial;
        retried=true;
        double end=now+.0015;
        LONG published;
        do{
            YieldProcessor();
            published=local_page->version;
        }while((published==version || (published&1)) && seconds()<end);
        now=seconds();
        if(trace)host->log("[flight-retry] %u wait %.6f changed %d\n",p.serial,
            now-(end-.0015),published!=version && !(published&1));
        if(published!=version)goto read_page;
    }
    uint32_t id=word(info+0x1b6)&65535;
    if(!epoch||p.id!=id||!p.health)goto reset;
    if(epoch!=bound_epoch){coppice_clear(&coppice);alder_clear(&alder);larch_clear(&larch);tf_clear(&departure);relock_clear(&relock);thicket_clear(&thicket);ledge=(LedgeHold){0};hops=(HopWindow){0};follower=(FollowState){0};echo_clear(&echoes);forget_trip(&trip);elm_reset_history();bound_epoch=epoch;}
    AcquireSRWLockShared(&receipt_lock);
    bool same_hunt=latest_receipt.epoch==epoch && latest_receipt.id==id;
    double receipt_age=now-receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    if(!same_hunt || receipt_age<0.)goto reset;
    /* Require a fresh marker from the actual party as well. Its values
       are never copied into game state. */
    AcquireSRWLockShared(&track_lock);
    bool identified=latest_track.tag==FIELD_TRACK_TAG && latest_track.id==id && latest_track.health;
    FieldTrack departure_marker=latest_track; /* under track_lock */
    double marker_age=now-latest_at;
    bool live=identified && marker_age>=0 && marker_age<.45;
    bool corroborated=live && now-latest_at<.25 && latest_track.health==p.health &&
        separation(latest_track.pos,p.pos)<320.f;
    bool hop_match=live && marker_age<=.16 && latest_track.health==p.health &&
        (corroborated || (follower.previous.serial && follower.previous.id==id &&
         separation(latest_track.pos,follower.previous.pos)<320.f) ||
         (hops.edge && hops.id==id && latest_at<=hops.edge && now>=hops.edge &&
          now-hops.edge<.14 && separation(latest_track.pos,hops.origin)<200.f));
    bool on_path=action==GU_TRAVEL && live && latest_track.health==p.health &&
        (trip.armed || trip.airborne) && flight_seen(&trail,epoch,p,now,latest_at,latest_track.pos);
    bool flight_match=corroborated || on_path || (action==GU_TRAVEL && live && marker_age<.15 &&
        latest_track.health==p.health && trip.last.serial && now-trip.last.time<.1 &&
        separation(latest_track.pos,trip.last.pos)<320.f);
    ReleaseSRWLockShared(&track_lock);
    if(!identified || marker_age<0.)goto reset;
    if(coppice.high.p.serial && (action==GU_TRAVEL || !ground_agrees ||
       trip.armed || trip.airborne || trip.landed || trip.settling || ledge.epoch ||
       departure.pause || larch.epoch || (word(en+0x73e0)&65535u)==GU_TRAVEL ||
       (word(en+0x7420)&255) || (word(en+0x1054)&255)!=1 ||
       !p.health || !word(info+0x370)))coppice_clear(&coppice);
    if(coppice.cut.p.serial && (coppice.cut.p.health!=p.health ||
       now-coppice.cut.now>2.50 || action==GU_TRAVEL || !live || receipt_age>.50 ||
       departure_marker.health!=p.health))coppice_clear(&coppice);
    if(!live || receipt_age>.9 || now-p.time>.18){
        if(coppice.cut.p.serial){
            CoppiceCheck paused=coppice_read(en,info,epoch,p,middle,action,version,
                    departure_marker.seq,p.health,p.health,ground_agrees);
            if(coppice_pause(&coppice,paused) && trace)
                host->log("[coppice] pause %u low %u marker %u receipt %u\n",p.serial,p.health,paused.marker,paused.seq);
        }
        if(trace && thicket.count && thicket_ground(p.pos))
            host->log("[larch-ground] pause %u epoch %u last %u samples %u age %.6f live %d marker %.6f receipt %.6f status %d confirmed %d near %d\n",
                p.serial,epoch,thicket.last.serial,thicket.count,now-p.time,live,marker_age,
                receipt_age,ground_agrees,thicket.confirmed==thicket.checked,thicket.nearby==thicket.checked);
        if(alder.tip.serial){
            AlderProof av={epoch,en,info,departure_marker.seq,action,now,marker_age,
                           receipt_age,corroborated,ground_agrees};
            bool eligible=!trip.armed && !trip.airborne && !trip.landed && !trip.settling &&
                !ledge.epoch && !departure.pause && !larch.epoch &&
                word(info+0x370)==p.health && word(en+0x1428)==info &&
                !(word(en+0x7420)&255) && version==local_page->version;
            bool kept=eligible && alder_pause(&alder,&thicket,av,p,live,
                follower.good>=3 && !follower.paused && !follower.bridge &&
                !follower.recovering && follower.matched_at==alder.bind.now);
            if(!eligible)alder_clear(&alder);
            if(trace && kept)
                host->log("[alder] sealed %u count %u epoch %u actor %u info %u id %u hp %u marker %u age %.6f endpoint %.2f %.2f %.2f\n",
                    p.serial,alder.count,epoch,en,info,p.id,p.health,av.marker,now-p.time,
                    alder.endpoint[0],alder.endpoint[1],alder.endpoint[2]);
        }
        larch_pause(&larch,p,now,live && receipt_age<=.9);
        bool had_departure=departure.pause>0.;
        if(tf_interrupt(&departure,epoch,en,info,p,action,now,
                live && receipt_age<=.9 && marker_age<.30 &&
                departure_marker.health==p.health && tf_origin(departure_marker.pos),owner_agrees)
           && !had_departure && trace)
            host->log("[thicket] interrupted-lift %u epoch %u age %.4f\n",p.serial,epoch,now-p.time);
        thicket_clear(&thicket);
        if(trip.armed || trip.airborne || trip.landed || trip.settling || ledge.epoch)
            relock_clear(&relock);
        else relock_pause(&relock,en,info,epoch,p,now,action,live && receipt_age<=.9);
        echo_clear(&echoes);
        ledge=(LedgeHold){0};
        if(trace && follower.good)host->log("[replica] pause %u local %.4f marker %.4f receipt %.4f\n",
            p.serial,now-p.time,marker_age,receipt_age);
        hops=(HopWindow){0};
        pause_follow(&follower,now);
        bool keep=live && receipt_age<=.9 && now-p.time>.18 &&
            valley_high(&trip,&trail,epoch,p,now,action,owner_agrees);
        if(!keep && (!trip.landed || now-trip.last.time>=1.))forget_trip(&trip);
        if(trace && keep)host->log("[valley-hold] %u last %u age %.5f\n",
                                  p.serial,trip.last.serial,now-p.time);
        elm_reset_history();
        return;
    }
    float pos[3],status[3];
    if(!guest(en+0x40,pos,sizeof pos)||!guest(info+0x40,status,sizeof status)||
       !(separation(pos,status)<32.f)){coppice_clear(&coppice);larch_clear(&larch);alder_clear(&alder);relock_clear(&relock);return;}
    uint32_t hp=word(info+0x370),before=hp;
    if(!hp||hp>99999||p.health>99999)goto reset;
    float initial=separation(pos,p.pos);
    static uint32_t held,runout_repeat;
    bool repeat=flight_repeat(&trip,p,action,now,before,on_path,held);
    bool was_held=ledge.epoch!=0;
    int deck=ledge_step(&ledge,&trip,epoch,p,now,action,pos,before,corroborated,owner_agrees);
    if(deck==LEDGE_REJECT){echo_clear(&echoes);forget_trip(&trip);elm_reset_history();}
    if(deck==LEDGE_WAIT){coppice_clear(&coppice);alder_clear(&alder);relock_clear(&relock);
        echo_clear(&echoes);
        hops=(HopWindow){0};elm_reset_history();
        if(trace)host->log("[ledge] hold %u changes %u stable %u y %.1f\n",
                           p.serial,ledge.changes,ledge.stable,p.pos[1]);
        return;
    }
    bool resumed=was_held && deck==LEDGE_IDLE;
    if(resumed)forget_trip(&trip);
    Migration approach=trip;
    /* The ordinary previous slot deliberately excludes travel. */
    FieldSample prior_lift=trail.path[(p.serial-1)%FLIGHT_SAMPLES];
    bool crest=deck==LEDGE_IDLE && !resumed && !follower.bridge &&
        crest_departure(&trip,&trail,epoch,prior_lift,p,now,action,pos,before,
            follower.good>=3 && now>=follower.matched_at && now-follower.matched_at<.12,
            on_path,owner_agrees);
    if(trace && crest)host->log("[crest-air] %u previous %u middle %u path %d owner %d age %.5f\n",
        p.serial,approach.last.serial,prior_lift.serial,on_path,owner_agrees,now-p.time);
    bool valley=deck==LEDGE_IDLE && !resumed && !crest &&
        valley_resume(&trip,&trail,epoch,p,now,action,before,corroborated,on_path,owner_agrees);
    int move=crest ? TRAVEL_AIR : deck==LEDGE_RECOVER ? TRAVEL_REWIND : valley_travel(&trip,p,now,action,pos,resumed || (follower.good>=3 &&
        now-follower.matched_at<.25),flight_match,valley);
    if(trace && valley)host->log("[valley-resume] %u last %u dt %.5f age %.5f move %d\n",
        p.serial,approach.last.serial,p.time-approach.last.time,now-p.time,move);
    bool contact=move==TRAVEL_NONE && first_contact(&approach,&trip,&trail,epoch,p,
        now,action,pos,before,on_path,owner_agrees);
    bool align=move==TRAVEL_NONE && approach.settling &&
        settle_step(&approach,&trip,&trail,epoch,p,now,action,pos,before,on_path,owner_agrees);
    int runout=move==TRAVEL_NONE && !contact && !align ?
        landing_runout(&approach,&trip,&trail,epoch,p,now,action,pos,before,
                       corroborated,on_path,owner_agrees,runout_repeat) : 0;
    bool recovered_departure=false;
    if(move!=TRAVEL_NONE || contact || align || runout || trip.airborne || trip.landed ||
       trip.settling || deck!=LEDGE_IDLE)tf_clear(&departure);
    else if(tf_step(&departure,epoch,en,info,p,action,now,pos,before,departure_marker,marker_age,
                    owner_agrees,trip.armed && follower.good>=3 && !follower.paused &&
                    !follower.bridge && !follower.recovering && now>=follower.matched_at &&
                    now-follower.matched_at<.25)){
        /* Route proof is consumed. Use the unmodified current-pose commit
           and its final actor/ownership/HP checks. No replay HP path. */
        recovered_departure=true;
        move=TRAVEL_LAND;
        forget_trip(&trip);
    }
    int larch_move=LARCH_IDLE;
    bool cedar_commit=false;
    FollowState cedar_accepted={0};
    uint32_t larch_hp=before;
    bool larch_active=larch.last.serial!=0;
    if(move!=TRAVEL_NONE || contact || align || runout || deck!=LEDGE_IDLE || resumed ||
       trip.armed || trip.airborne || trip.landed || trip.settling || departure.pause)
        larch_clear(&larch);
    else if(larch.epoch || larch_gate(p.pos)){
        LarchCheck proof={
            .epoch=epoch,.actor=en,.info=info,.action=action,.now=now,
            .marker_age=marker_age,.receipt_age=receipt_age,.marker=departure_marker,
            .status=larch_status,.matched=follower.good>=3 && !follower.paused &&
                !follower.recovering && !follower.bridge && now>=follower.matched_at &&
                now-follower.matched_at<=.18,
            .seen=action==GU_TRAVEL && flight_seen(&trail,epoch,p,now,
                      now-marker_age,departure_marker.pos)
        };
        larch_move=larch_step(&larch,proof,&trail,p,pos,before,&larch_hp);
        if(larch.cedar && larch_move==LARCH_AIR){
            cedar_commit=owner_agrees && larch_hp==before &&
                cedar_handoff(&cedar_accepted,&follower,p,now,id,pos,before,corroborated);
            if(!cedar_commit)larch_move=larch_clear(&larch);
        }
        if(trace && larch_active && !larch.last.serial)
            host->log("[larch] release %u action %u age %.4f marker %.4f hp %u owner %u\n",
                       p.serial,action,now-p.time,marker_age,before,p.health);
        if(larch_move==LARCH_HOLD){alder_clear(&alder);return;}
        if(larch_move>=LARCH_AIR){
            move=larch_move==LARCH_AIR?TRAVEL_AIR:TRAVEL_LAND;
            forget_trip(&trip);
        }
    }
    if(trace && (runout || (approach.landed && !approach.departed &&
        action==GU_TRAVEL && now-approach.landed<=1.25)))
        host->log("[runout-check] %u prev %u age %.5f direct %d path %d owner %d native %.2f %.2f %.2f target %.2f %.2f %.2f kind %d\n",
            p.serial,approach.last.serial,now-p.time,corroborated,on_path,owner_agrees,
            pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2],runout);
    if(trace && approach.settling && trip.settling && approach.last.serial!=p.serial)
        host->log("[settle-check] %u prev %u stable %u age %.5f path %d owner %d native %.2f %.2f %.2f target %.2f %.2f %.2f align %d\n",
            p.serial,approach.last.serial,trip.stable,now-p.time,on_path,owner_agrees,
            pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2],align);
    if(trace && trip.settling && !approach.settling)
        host->log("[touch-check] %u age %.5f owner %d path %d high %u previous %u native %.2f %.2f %.2f target %.2f %.2f %.2f contact %d\n",
            p.serial,now-p.time,owner_agrees,on_path,approach.high,approach.last.serial,
            pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2],contact);
    if(repeat && move==TRAVEL_NONE && trip.airborne && !trip.settling){
        /* At most one extra guest tick on the same confirmed airborne
           sample, only if native playback replaced the position. */
        if(initial<=FOLLOW_REST)return;
        held=p.serial;
        move=TRAVEL_AIR;
    }else repeat=false;
    if(trace && action==GU_TRAVEL && (trip.armed || trip.airborne || move!=TRAVEL_NONE))
        host->log("[glide-flight] %u age %.4f seen %d match %d repeat %d move %d\n",
                  p.serial,now-p.time,on_path,flight_match,repeat,move);
    if(move==TRAVEL_NONE && !contact && !align && !runout && !repeat &&
       deck==LEDGE_IDLE && !resumed && trip.settling &&
       cedar_touch(&trip,&trail,epoch,p,departure_marker,now,marker_age,receipt_age,
                   action,pos,status,before,on_path,owner_agrees) &&
       word(en+0x1428)==info && !(word(en+0x7420)&255) &&
       (word(en+0x1054)&255)==1 && word(info+0x370)==before &&
       (word(info+0x1b6)&65535u)==p.id && seconds()-p.time<=.050 &&
       version==local_page->version){
        commit_pose(en,info,epoch,p,action);
        if(trace)host->log("[cedar] touchdown map %u stable %u marker %u hp %u gap %.2f\n",
            p.serial,trip.stable,departure_marker.seq,before,separation(pos,p.pos));
    }
    bool restore=false;
    if(move!=TRAVEL_NONE || trip.airborne || trip.landed || action==GU_TRAVEL)
        elm_reset_history();
    else
        restore=rollback(&history,p,now,pos,before,follower.good>=3 &&
            now-follower.matched_at<.25,corroborated);
    /* Native playback can overwrite both HP and position with an old
       ground snapshot. Only the fresh, independently corroborated local
       sample is ever committed. The old tuple is evidence, not a target. */
    bool replay=false;
    if(move!=TRAVEL_NONE || contact || align || runout || action==GU_TRAVEL ||
       trip.armed || trip.airborne || trip.landed || trip.settling || resumed)
        thicket_clear(&thicket);
    else replay=thicket_replay(&thicket,epoch,p,now,action,pos,before,
        follower.good>=3 && !follower.bridge && !follower.paused &&
        now>=follower.matched_at && now-follower.matched_at<.20,corroborated,ground_agrees);
    if(trace && action!=GU_TRAVEL && thicket_ground(p.pos) && p.pos[2]<=-11500.f &&
       (thicket.checked==now || initial>=1400.f))
        host->log("[larch-ground] sample %u epoch %u actor %u info %u id %u action %u time %.6f age %.6f marker %.6f receipt %.6f party %d status %d history %u confirmed %d near %d bridge %u replay %d old %.2f %.2f %.2f hp %u current %.2f %.2f %.2f owner %u\n",
            p.serial,epoch,en,info,p.id,action,p.time,now-p.time,marker_age,receipt_age,
            corroborated,ground_agrees,thicket.count,thicket.confirmed==now,thicket.nearby==now,
            follower.bridge,replay,pos[0],pos[1],pos[2],before,p.pos[0],p.pos[1],p.pos[2],p.health);
    if(replay)restore=true;
    if(move==TRAVEL_LAND)runout_repeat=0;
    bool echo=false;
    if(move!=TRAVEL_NONE || restore || contact || align || runout || action==GU_TRAVEL ||
       trip.armed || trip.airborne || trip.landed || trip.settling || resumed)
        echo_clear(&echoes);
    else {
        bool close_match=follower.good>=3 && !follower.paused && !follower.recovering &&
            !follower.bridge && now>=follower.matched_at && now-follower.matched_at<=.12;
        echo=echo_step(&echoes,epoch,p,now,action,pos,before,close_match,corroborated,owner_agrees);
        if(trace && echoes.started)host->log("[echo-start] %u gap %.2f hp %u age %.5f\n",p.serial,initial,before,now-p.time);
        if(echo)elm_reset_history();
    }
    if(move!=TRAVEL_NONE || restore || contact || align || runout || echo){coppice_clear(&coppice);alder_clear(&alder);relock_clear(&relock);
        if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before)goto reset;
        if(larch_move>=LARCH_AIR &&
           (version!=local_page->version || (word(info+0x1b6)&65535u)!=p.id ||
            (word(en+0x1054)&255)!=1 || seconds()-p.time>.090)){
            larch_clear(&larch);return;
        }
        /* Only the current host position. Historical coordinates and HP
           establish identity and are never used as replacement values. */
        memcpy((void*)(0x10000000000ull+info+0x40),p.pos,sizeof p.pos);
        memcpy((void*)(0x10000000000ull+en+0x40),p.pos,sizeof p.pos);
        hops=(HopWindow){0};
        follower=cedar_commit?cedar_accepted:(FollowState){.previous=p,.paused=true};
        commit_pose(en,info,epoch,p,action);
        if(cedar_commit && trace)
            host->log("[cedar] ascent %u route %u index %u gap %.2f marker %u hp %u age %.6f\n",
                p.serial,larch.cedar,p.serial-larch.gate.serial-1u,initial,departure_marker.seq,before,now-p.time);
        if(larch_move>=LARCH_AIR){
            /* Only a proved rewind to a previously observed higher HP
               can lower the guest ceiling. Use the current publication. */
            if(larch_hp<before && larch_hp==p.health && larch_hp &&
               word(en+0x1428)==info && !(word(en+0x7420)&255) && word(info+0x370)==before)
                memcpy((void*)(0x10000000000ull+info+0x370),&larch_hp,sizeof larch_hp);
            if(trace)host->log("[larch] flight %u phase %d gap %.2f marker %u age %.4f hp %u to %u owner %u\n",
                p.serial,larch_move,initial,departure_marker.seq,now-p.time,before,word(info+0x370),p.health);
        }
        if(trace && recovered_departure)
            host->log("[thicket] interrupted-land %u epoch %u marker %u at %.2f %.2f %.2f hp %u\n",
                      p.serial,epoch,departure_marker.seq,p.pos[0],p.pos[1],p.pos[2],before);
        if(replay){
            /* Require two successive live owner observations, including
               the previous slot in this same versioned publication. */
            uint32_t safe=before;
            if(middle.serial && middle.serial+1u==p.serial && middle.id==p.id &&
               middle.health>=p.health && middle.health<=before &&
               before-p.health<=240 && p.time>middle.time && p.time-middle.time<.15 &&
               separation(middle.pos,p.pos)<300.f+6600.f*(p.time-middle.time))
                safe=middle.health;
            if(safe<before && word(info+0x370)==before && word(en+0x1428)==info &&
               !(word(en+0x7420)&255))
                memcpy((void*)(0x10000000000ull+info+0x370),&safe,sizeof safe);
            if(trace && (pos[2]>-11500.f || p.pos[2]>-11500.f))
                host->log("[thicket] approach %u old %.1f %.1f %.1f current %.1f %.1f %.1f\n",
                          p.serial,pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2]);
            if(trace)host->log("[thicket] replay %u gap %.1f hp %u limit %u owner %u age %.4f\n",
                               p.serial,initial,before,safe,p.health,now-p.time);
        }
        if(deck==LEDGE_RECOVER){
            /* Reacquire from the position actually committed, then require
               the ordinary departure, ascent and corridor checks anew. */
            float check[3];
            forget_trip(&trip);
            if(guest(en+0x40,check,sizeof check) && separation(check,p.pos)<.01f)
                field_travel(&trip,p,now,action,check,true,corroborated);
            if(trace)host->log("[ledge] recovered %u armed %u\n",p.serial,trip.armed);
        }
        if(runout && p.serial==approach.last.serial)runout_repeat=p.serial;
        if(trace && runout)host->log("[runout-ground] %u hp %u elapsed %.5f at %.2f %.2f %.2f kind %d\n",
            p.serial,before,seconds()-p.time,p.pos[0],p.pos[1],p.pos[2],runout);
        else if(trace && align)host->log("[settle-ground] %u hp %u gap %.2f elapsed %.5f at %.2f %.2f %.2f\n",
            p.serial,before,initial,seconds()-p.time,p.pos[0],p.pos[1],p.pos[2]);
        else if(trace && contact)host->log("[touch-ground] %u hp %u elapsed %.5f at %.2f %.2f %.2f\n",
            p.serial,before,seconds()-p.time,p.pos[0],p.pos[1],p.pos[2]);
        else if(trace && repeat)host->log("[glide-hold] %u age %.4f gap %.1f\n",p.serial,now-p.time,initial);
        else if(trace && echo)host->log("[ground-echo] %u gap %.2f hp %u age %.5f at %.2f %.2f %.2f\n",
            p.serial,initial,before,now-p.time,p.pos[0],p.pos[1],p.pos[2]);
        else if(trace && restore)host->log("[rollback] %u gap %.1f old hp %u owner %u\n",
            p.serial,initial,before,p.health);
        else if(trace)host->log("[migration] %s %u action %u gap %.1f at %.1f %.1f %.1f hp %u owner %u\n",
            move==TRAVEL_AIR?"air":move==TRAVEL_LAND?"landing":"rewind",
            p.serial,action,initial,p.pos[0],p.pos[1],p.pos[2],before,p.health);
        return;
    }
    bool resuming=follower.recovering,distinct=follower.previous.serial!=p.serial;
    FieldSample prev=follower.previous;
    bool ready=follower.good>=3 && !follower.paused && !follower.recovering &&
        !follower.bridge && now>=follower.matched_at && now-follower.matched_at<=.09 &&
        !trip.airborne && !trip.armed;
    float native[3]={pos[0],pos[1],pos[2]};
    bool holding=!trip.armed && !trip.airborne && !trip.landed &&
        ground_hold(&follower,p,now,action,pos,before,corroborated);
    if(holding && trace)host->log("[glide-ground] %u age %.4f gap %.1f prior %.4f hp %u owner %u action %u match %d\n",
        p.serial,now-p.time,initial,now-follower.matched_at,before,p.health,action,corroborated);
    bool plain=!holding && deck==LEDGE_IDLE && !resumed && !trip.armed &&
        !trip.airborne && !trip.landed && !trip.settling && action!=GU_TRAVEL;
    if(!plain)relock_clear(&relock);
    bool strong=plain && ground_agrees && corroborated && marker_age<.25 && receipt_age<=.55;
    AlderProof av={epoch,en,info,departure_marker.seq,action,now,marker_age,
                   receipt_age,corroborated,ground_agrees};
    bool alder_plain=plain && !departure.pause && !larch.epoch && !relock.actor &&
        before==p.health && relock_patch(native) && relock_patch(p.pos);
    if(!alder_plain)alder_clear(&alder);
    else if(alder.sealed){
        unsigned prior=alder.first.serial,tip=alder.tip.serial;
        bool decision=alder_step(&alder,av,p,native,before,&follower);
        if(trace && prior!=alder.first.serial && alder.first.serial)
            host->log("[alder] witness %u tip %u old %u oldtime %.6f gap %.2f near %u age %.6f\n",
                      p.serial,tip,alder.first.serial,alder.first.time,initial,alder.near_count,now-p.time);
        if(trace && !alder.sealed)
            host->log("[alder] expired %u tip %u hp %u status %d party %d gap %.2f age %.6f\n",
                      p.serial,tip,before,ground_agrees,corroborated,initial,now-p.time);
        if(decision){
            unsigned first=alder.first.serial,second=alder.second.serial,n=alder.near_count;
            double close=alder.close;
            alder_clear(&alder); /* consume before any live attempt, including a veto */
            bool checked=alder_recheck(av,p,version,native);
            if(!checked){
                if(trace)host->log("[alder] veto %u tip %u old %u %u age %.6f\n",
                                   p.serial,tip,first,second,seconds()-p.time);
            }else{
                /* One distinct proved rewind. No historical target, HP or action writes. */
                memcpy((void*)(0x10000000000ull+info+0x40),p.pos,sizeof p.pos);
                memcpy((void*)(0x10000000000ull+en+0x40),p.pos,sizeof p.pos);
                bool applied=alder_readback(en,info,p,p.pos);
                if(trace)host->log("[alder] position %u tip %u old %u %u near %u since %.6f gap %.2f hp %u age %.6f verified %d at %.2f %.2f %.2f\n",
                    p.serial,tip,first,second,n,now-close,initial,before,seconds()-p.time,
                    applied,p.pos[0],p.pos[1],p.pos[2]);
                if(!applied)goto reset;
                relock_clear(&relock);elm_reset_history();echo_clear(&echoes);
                thicket_clear(&thicket);hops=(HopWindow){0};
                follower=(FollowState){.previous=p,.paused=true};
                commit_pose(en,info,epoch,p,action);
                return;
            }
        }
    }
    bool permission=plain && relock_step(&relock,&follower,en,info,epoch,p,now,action,native,before,strong);
    /* Decide before ordinary HP reconciliation consumes the stale value.
       A planned repair cannot override an ordinary rejection or a bridge. */
    bool elm_candidate=ready && plain && distinct && !permission && !relock.actor &&
        !departure.pause && !larch.epoch && !follower.bridge && !follower.paused &&
        !follower.recovering && corroborated && elm_deck(p.pos) && p.health>1 &&
        (local_page->owner_agrees&ELM_OWNER_STATUS) && version==local_page->version;
    ElmReading elm_before={0};
    uint32_t elm_witness=0;
    if(elm_candidate && before>p.health && elm_strip(p.pos) && elm_shelf(native)){
        elm_before=elm_read(en,info,epoch,p,action,version,departure_marker.seq,native,before);
        elm_witness=elm_proof(&elm_history,&elm_before,middle,prev,native,before);
    }
    bool accepted=!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated,permission);
    if(permission && (!accepted || !follower.bridge || hp!=before)){coppice_clear(&coppice);alder_clear(&alder);
        relock_clear(&relock);return;
    }
    if(trace && distinct && (p.serial%3==0 || initial>350.f)){
        host->log("[replica-check] %u age %.4f before %.1f after %.1f agree %d valid %d bridge %u hp %u owner %u\n",
            p.serial,now-p.time,initial,separation(pos,p.pos),corroborated,accepted,follower.bridge,before,p.health);
    }
    if(!accepted){
        if(coppice.pause && distinct){
            CoppiceCheck proof=coppice_read(en,info,epoch,p,middle,action,version,
                    departure_marker.seq,before,before,strong && plain && !permission &&
                    separation(native,pos)<.05f);
            if(!(separation(proof.pos,native)<.05f))proof.verified=false;
            if(coppice_step(&coppice,proof)){
            if(trace)host->log("[coppice] would-restore %u high %u low %u marker %u receipt %u gap %.2f\n",
                    p.serial,before,p.health,proof.marker,proof.seq,initial);
            }
        }
        if(distinct || follower.paused || !follower.good)hops=(HopWindow){0};
        return;
    }
    float regular=pos[1];
    FieldSample origin=hop_origin(prev,middle,p);
    int hop=hop_height(&hops,origin,p,now,native,before,ready && !follower.bridge,
                       hop_match,action,&pos[1]);
    bool lift=!follower.bridge && takeoff_step(&approach,&trip,&trail,epoch,p,now,
        action,native,before,on_path,owner_agrees);
    if(lift)pos[1]=p.pos[1];
    if(trace && action==GU_TRAVEL && !trip.airborne && trip.armed &&
       p.pos[1]-approach.last.pos[1]>=250.f)
        host->log("[flight-lift] %u prev %u armed %u path %d owner %d use %d y %.2f regular %.2f final %.2f target %.2f\n",
            p.serial,approach.last.serial,approach.armed,on_path,owner_agrees,lift,
            native[1],regular,pos[1],p.pos[1]);
    if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before){relock_clear(&relock);coppice_clear(&coppice);alder_clear(&alder);return;}
    bool elm_ordinary=elm_candidate && !hop && !lift && !follower.bridge &&
        !follower.paused && !follower.recovering && follower.good>=3 &&
        follower.matched_at==now && hp==p.health;
    bool elm_commit=false;
    if(elm_witness && elm_ordinary && hp<before && separation(pos,p.pos)>20.f){
        ElmReading verify=elm_read(en,info,epoch,p,action,version,departure_marker.seq,native,before);
        elm_commit=elm_identity(&elm_before,&verify) &&
            elm_before.local_action==verify.local_action && elm_before.marker==verify.marker &&
            elm_before.seq==verify.seq && elm_before.total==verify.total &&
            elm_before.amount==verify.amount && verify.now>=elm_before.now &&
            verify.now-elm_before.now<.010 &&
            elm_proof(&elm_history,&verify,middle,prev,native,before)==elm_witness;
    }
    if(hp!=before)memcpy((void*)(0x10000000000ull+info+0x370),&hp,sizeof hp);
    if(elm_commit && word(info+0x370)==hp && version==local_page->version &&
       word(en+0x1428)==info && !(word(en+0x7420)&255)){
        /* Only replace the ordinary interpolated XYZ with this very sample.
           No new HP write, action change, actor write site or credit path. */
        for(unsigned j=0;j<3;j++)pos[j]=p.pos[j];
        elm_history.consumed=p.serial;
        elm_history.low=(ElmReading){0};
    }else elm_commit=false;
    if(initial>FOLLOW_REST){
        memcpy((void*)(0x10000000000ull+info+0x40),pos,sizeof pos);
        memcpy((void*)(0x10000000000ull+en+0x40),pos,sizeof pos);
    }
    if(elm_commit){
        if(trace){
            float a[3],b[3];
            bool applied=guest(en+0x40,a,sizeof a) && guest(info+0x40,b,sizeof b) &&
                separation(a,p.pos)<.05f && separation(b,p.pos)<.05f;
            host->log("[elm] sample %u epoch %u witness %u marker %u receipt %u old %.2f %.2f %.2f hp %u current %.2f %.2f %.2f hp %u age %.5f gap %.2f verified %d\n",
                p.serial,epoch,elm_witness,elm_before.marker,elm_before.seq,
                native[0],native[1],native[2],before,p.pos[0],p.pos[1],p.pos[2],hp,
                elm_before.now-p.time,initial,applied);
        }
    }else if(elm_ordinary && hp==before && initial<=120.f){
        const float *committed=initial>FOLLOW_REST?pos:native;
        ElmReading record=elm_read(en,info,epoch,p,action,version,departure_marker.seq,committed,hp);
        elm_record(&elm_history,record,committed);
    }
    if(permission || (!follower.bridge && plain && (relock.actor || before>hp))){
        float checked[3],other[3];
        bool ok=strong && word(en+0x1428)==info && !(word(en+0x7420)&255) &&
                word(info+0x370)==hp && guest(en+0x40,checked,sizeof checked) &&
                guest(info+0x40,other,sizeof other) && separation(checked,other)<32.f &&
                separation(checked,pos)<.05f;
        if(!ok)relock_clear(&relock);
        else if(permission){
            for(unsigned k=0;k<3;k++)relock.output[k]=checked[k];
            if(trace)host->log("[thicket] relock %u gap %.1f to %.1f hp %u owner %u proofs %u age %.4f\n",
                    p.serial,initial,separation(checked,p.pos),before,p.health,relock.run,now-p.time);
        }else relock_record(&relock,en,info,epoch,p,now,action,native,before,checked,hp,true);
    }
    if(alder_plain && !follower.bridge && !permission && distinct){
        bool still=initial<=FOLLOW_REST && strong && before==hp && hp==p.health &&
             !hop && !lift && follower.good>=3 && !follower.paused && !follower.recovering &&
             follower.matched_at==now && alder_readback(en,info,p,native) &&
             version==local_page->version && seconds()-p.time<=.060;
        bool recorded=alder_record(&alder,&thicket,av,p,native,native,hp,still);
        if(trace && recorded)
            host->log("[alder] verified %u marker %u age %.6f hp %u sealed %u near %u at %.2f %.2f %.2f\n",
                      p.serial,av.marker,now-p.time,hp,alder.tip.serial,alder.near_count,
                      native[0],native[1],native[2]);
    }
    if(trace && plain && thicket.checked==now && thicket_ground(p.pos) && p.pos[2]<=-11500.f)
        host->log("[larch-ground] accepted %u strong %d bridge %u wrote %d gap %.3f end %.2f %.2f %.2f hp %u\n",
            p.serial,strong,follower.bridge,initial>FOLLOW_REST,initial,
            initial>FOLLOW_REST?pos[0]:native[0],initial>FOLLOW_REST?pos[1]:native[1],
            initial>FOLLOW_REST?pos[2]:native[2],hp);
    if(coppice.pause)coppice_clear(&coppice);
    if(trace && distinct && plain && strong && !permission && !follower.bridge && !hop && !lift &&
       hp==p.health && initial<=100.f){
        CoppiceCheck mark=coppice_read(en,info,epoch,p,middle,action,version,departure_marker.seq,before,hp,true);
        coppice_record(&coppice,mark);
        if(trace && coppice.cut.p.serial==p.serial)
            host->log("[coppice] cut %u high %u low %u marker %u receipt %u\n",p.serial,before,hp,mark.marker,mark.seq);
    }
    if(!follower.bridge)commit_pose(en,info,epoch,p,action);
    if(ready && strong && distinct && !permission && !hop && !lift && !follower.bridge &&
       before==hp && hp==p.health && !departure.pause && !larch.epoch && !relock.actor &&
       initial<=100.f && !follower.paused && !follower.recovering)
        hazel_note(en,info,epoch,p,version);
    if(trace && (hop || fabsf(native[1]-p.pos[1])>=90.f || fabsf(prev.pos[1]-p.pos[1])>=90.f))
        host->log("[glide-edge] %u prev %u dt %.4f origin %u dt %.4f path %.2f ready %d bridge %u\n",
            p.serial,prev.serial,p.time-prev.time,origin.serial,p.time-origin.time,
            hypotf(p.pos[0]-origin.pos[0],p.pos[2]-origin.pos[2]),ready,follower.bridge);
    if(trace && (hop || fabsf(native[1]-p.pos[1])>=90.f || fabsf(prev.pos[1]-p.pos[1])>=90.f))
        host->log("[hop-check] %u action %u kind %d age %.4f step %.2f y %.2f regular %.2f final %.2f owner %.2f xz %.2f match %d hp %u owner %u\n",
            p.serial,action,hop,now-p.time,p.pos[1]-origin.pos[1],native[1],regular,pos[1],p.pos[1],
            hypotf(native[0]-p.pos[0],native[2]-p.pos[2]),hop_match,before,p.health);
    if(trace && follower.bridge)host->log("[replica] bridge %u gap %.1f to %.1f hp %u\n",
        p.serial,initial,separation(pos,p.pos),hp);
    if(trace && resuming && !follower.bridge)host->log("[replica] reacquired %u hp %u owner %u\n",p.serial,before,p.health);
    if(trace && (p.serial%15==0||hp!=before)){
        host->log("[replica] %u age %.4f gap %.1f to %.1f hp %u to %u owner %u\n",
            p.serial,now-p.time,initial,separation(pos,p.pos),before,hp,p.health);
    }
    return;
reset:
    ledge=(LedgeHold){0};coppice_clear(&coppice);larch_clear(&larch);alder_clear(&alder);tf_clear(&departure);relock_clear(&relock);thicket_clear(&thicket);
    hops=(HopWindow){0};
    echo_clear(&echoes);forget_trip(&trip);elm_reset_history();
    if(trace && follower.matched_at)host->log("[replica] released identity\n");
    follower=(FollowState){0};
}

static void emit_hit(uint32_t en,uint32_t status,int amount,int tone,const char *kind,BirchTicket before){
    if(amount<=0||amount>99999)return;
    unsigned id=word(status+0x1b6)&65535;
    bool confirmed=id<10000 && (word(en+0x1054)&255)==1 && field_link();
    if(confirmed && (!thicket_publication_allowed() || !(word(en+0x7420)&255)))return;
    if(!confirmed&&!show_damage)return;
    Number n={.tone=tone,.amount=amount,.target=en,.start=seconds()};
    float center[3];
    if(!guest(en+0x40,center,12)||!guest(status+0x4f0,n.pos,12))return;
    float distance=0;
    for(int j=0;j<3;j++){float d=n.pos[j]-center[j];distance+=d*d;}
    if(!(distance<4000.f*4000.f)||(!n.pos[0]&&!n.pos[1]&&!n.pos[2])){
        memcpy(n.pos,center,12);n.pos[1]+=110;
    }
    uint64_t key=0;
    if(confirmed && birch_stage(before,n,status,id,kind,center))return;
    if(confirmed){record_number(n,status,id);key=send_number(n,(uint16_t)id,kind,center);}
    if(show_damage)queue_number(n,kind,key,false);
}
static void queue_number(Number n,const char *kind,uint64_t key,bool remote){
    uint32_t en=n.target;
    int amount=n.amount,tone=n.tone;
    AcquireSRWLockExclusive(&combat_lock);
    unsigned used=0;
    for(int i=0;i<MAX_HITS;i++)if(numbers[i].target==en && n.start-numbers[i].start<.65)
        used|=1u<<numbers[i].lane;
    while(n.lane<11 && (used&(1u<<n.lane)))n.lane++;
    unsigned slot=next_hit++%MAX_HITS;
    numbers[slot]=n;
    if(trace)alder_slots[slot]=(AlderLabel){key,kind,0,remote};
    Lens cam=lens;
    ReleaseSRWLockExclusive(&combat_lock);
    if(trace){
        float sx=-1,sy=-1;
        on_screen(&cam,n.pos,&sx,&sy);
        host->log("[damage] %s %d target %08x world %.0f %.0f %.0f screen %.3f %.3f camera %08x tone %d\n",
          kind,amount,en,n.pos[0],n.pos[1],n.pos[2],sx,sy,cam.camera,tone);
        if(key && !remote)alder_trace((AlderLabel){key,kind,0,false},&n,"queued",-1.f);
    }
}

/* Gate only the Expedition HUD. A valid zero must precede the native
   callback. A killing hit is still eligible even when it leaves zero HP.
   Late reports start inside hitsync, before its first aggro notification. */
static bool terminal_before(uint32_t en,uint32_t info){
    uint32_t hp;
    uint16_t id;
    return pair_mode && en && info && guest(info+0x370,&hp,sizeof hp) && hp==0 &&
        (word(en+0x1054)&255)==1 && guest(info+0x1b6,&id,sizeof id) && id<10000 &&
        local_quest() && field_link();
}
static void observe_hit(GuestCpu *cpu){
    uint32_t en=cpu->r[2],info=monster_info(en);
    bool shot=false,burst=false;
    int who=info?hunter_of(cpu->r[1],&shot,&burst):-1;
    int16_t before[8];
    if(who<0||!guest(info+0x488,before,sizeof before)){call_next(cpu,HIT);return;}
    bool dead=terminal_before(en,info);
    BirchTicket ticket=birch_before(en,info);
    call_next(cpu,HIT);
    if(word(en+0x1428)!=info)return;
    int amount=delta(info,before);
    /* On the owner, hitsync has already restored an ignored peer copy here. */
    if(amount>0||who==0)focus(en,info,who==0);
    if(!dead)emit_hit(en,info,amount,who?1:burst?2:0,who?"peer":burst?"explosion":shot?"projectile":"melee",ticket);
}
/* hitsync applies a remote report before entering the monster update. Its
   call to the normal aggro routine follows the addition of the part damage.
   Observe only this interval. A zero delta never produces a second number. */
typedef struct {uint32_t en,info;int16_t parts[8];bool dead; BirchTicket ticket;} Pending;
static __thread Pending *pending_report;
static GuestHandler native_apply;
static void share_effects(uint32_t en,uint32_t info);
#include "alder_hp.h"
#include "alder_hook.h"
static void observe_apply(GuestCpu *cpu){
    Pending p={.en=cpu->r[0]};
    Pending *prev=pending_report;
    p.info=word(p.en+0x1428);
    pending_report=p.info&&(word(p.en+0x7420)&255)&&
        (word(p.info+0x1b6)&65535)<10000&&guest(p.info+0x488,p.parts,sizeof p.parts)?&p:NULL;
    if(pending_report)p.dead=terminal_before(p.en,p.info);
    if(pending_report)p.ticket=birch_before(p.en,p.info);
    if(trace)birch_watch("update-in",p.en,p.info,0);
    hazel_update(p.en,p.info);
    AlderEntry alder_hp_start=trace ? alder_hp_enter(p.en,p.info) : (AlderEntry){0};
    if(trace)birch_watch("apply-in",p.en,p.info,0);
    native_apply(cpu);
    if(trace)birch_watch("apply-out",p.en,p.info,0);
    if(trace)alder_hp_leave(alder_hp_start);
    birch_resolve(p.en,p.info);
    observe_loss(p.en,p.info,pending_report!=NULL);
    if(pending_report){if(!local_page||!publisher)share_track(p.en,p.info);share_receipt(p.en,p.info);}
    if(pending_report&&show_status)share_effects(p.en,p.info);
    pending_report=prev;
}
static void observe_aggro(GuestCpu *cpu){
    Pending *p=pending_report;
    if(p&&cpu->r[0]==p->en&&!cpu->r[1]&&cpu->r[2]<4&&word(p->en+0x1428)==p->info){
        int amount=delta(p->info,p->parts);
        if(amount>0){
            focus(p->en,p->info,false);
            if(!p->dead)emit_hit(p->en,p->info,amount,1,"report",p->ticket);
        }
    }
    call_next(cpu,AGGRO);
}
/* Blast is released inside the monster update, outside the weapon callback. */
static void observe_blast(GuestCpu *cpu){
    uint32_t en=cpu->r[0],info=monster_info(en);
    int16_t before[8];
    bool valid=info&&guest(info+0x488,before,sizeof before);
    bool dead=valid&&terminal_before(en,info);
    BirchTicket ticket=valid?birch_before(en,info):(BirchTicket){0};
    call_next(cpu,BLAST);
    if(valid&&word(en+0x1428)==info){
        int amount=delta(info,before);
        if(!dead)emit_hit(en,info,amount,2,"blast",ticket);
        if(pending_report&&pending_report->en==en)memcpy(pending_report->parts,before,sizeof before);
    }
}
/* partsync owns the outer APPLY layer. Wrap only the named hit handler
   underneath it so normal part-break synchronization continues to run. */
static uint32_t (*native_register)(const char*,GuestHandler);

#include "thicket_pump.h"
static GuestHandler native_collision;
static void protect_camp(GuestCpu *cpu){
    if(connected_hunt()){
        record_hunters();
        uint32_t se=word(0x1a51fe0),actors[10];
        if(se && guest(se+0x1c,actors,sizeof actors))
            for(unsigned i=0;i<10;i++){
                uint32_t en=actors[i],info=en?word(en+0x1428):0;
                if(info){camp_limit(en,info);guide_turn(en,info);}
            }
    }else memset(steps,0,sizeof steps);
    if(trace)birch_watch("collision-in",0,0,0);
    native_collision(cpu);
    if(trace)birch_watch("collision-out",0,0,0);
    thicket_pump(false);
    if(local_page){
        uint32_t se=word(0x1a51fe0),actors[10];
        if(connected_hunt() && se && guest(se+0x1c,actors,sizeof actors)){
            if(publisher)local_after_collision(actors);
            else {
                if(trace)birch_watch("follow-in",0,0,0);
                local_follow(actors);
                if(trace)birch_watch("follow-out",0,0,0);
            }
        }
        else {hops=(HopWindow){0};follower=(FollowState){0};coppice_clear(&coppice);larch_clear(&larch);alder_clear(&alder);tf_clear(&departure);relock_clear(&relock);thicket_clear(&thicket);echo_clear(&echoes);forget_trip(&trip);elm_reset_history();}
    }
}
static uint32_t wrap_register(const char *name,GuestHandler handler){
    if(!strcmp(name,"partsync:collision")){
        native_collision=handler;
        handler=protect_camp;
        host->log("[field] camp boundary attached\n");
    }
    if(!strcmp(name,"hitsync:apply")){
        native_apply=handler;handler=observe_apply;
    }
    return native_register(name,handler);
}
static void init_numbers(void){
    pair_mode=getenv("MHGU_FIELD_PAIR")!=NULL;
    local_init();
    if(trace)host->log("[thicket] collision receipts and ground history active\n");
    if(trace)host->log("[larch] routes 4 to 1 and 2 to 1 armed for observation\n");
    if(trace)host->log("[alder] bounded Area 5 ground recovery active\n");
    if(trace)host->log("[birch] paired damage settlement active\n");
    if(trace)host->log("[hazel] stationary HP and third departure active\n");
    if(trace)host->log("[cedar] flight and touchdown tracking active\n");
    if(trace)host->log("[elm] paired slope recovery active\n");
    native_hits_init();
    LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);clock_rate=(double)hz.QuadPart;
    bool ok=install_outer(VIEW,register_callback("circle:view",observe_view)) &&
        install_outer(PROJECTION,register_callback("circle:projection",observe_projection)) &&
        install_outer(HIT,register_callback("circle:hit",observe_hit));
    bool reports=native_apply &&
        install_outer(AGGRO,register_callback("circle:aggro",observe_aggro));
    bool blast=install_outer(BLAST,register_callback("circle:blast",observe_blast));
    host->log("[circle] contacts %d reports %d blast %d damage %d meters %d\n",ok,reports,blast,show_damage,show_status);
}
static void draw_numbers(VkCommandBuffer cmd,float w,float h,float scale){
    birch_observe();
    if(!clock_rate||!show_damage)return;
    thicket_pump(true);
    Number list[MAX_HITS];
    AlderLabel seen[MAX_HITS];
    const bool inspect=trace;
    AcquireSRWLockShared(&combat_lock);
    Lens cam=lens;
    memcpy(list,numbers,sizeof list);
    if(inspect)memcpy(seen,alder_slots,sizeof seen);
    ReleaseSRWLockShared(&combat_lock);
    double now=seconds();
    for(int i=0;i<MAX_HITS;i++){
        Number *n=&list[i];
        float t=(float)(now-n->start),x,y;
        if(!n->amount||t<0)continue;
        if(inspect)x=y=.5f;
        if(t>.93f||!on_screen(&cam,n->pos,&x,&y)){
            if(inspect){
                unsigned why=t>.93f?ALDER_EXPIRE:!cam.camera?ALDER_CAMERA:
                    (x<0.f||x>1.f||y<0.f||y>1.f)?ALDER_OUTSIDE:ALDER_PROJECTION;
                alder_observe((unsigned)i,seen[i],n,why,t);
            }
            continue;
        }
        int digits=1;for(int q=n->amount;q>=10;q/=10)digits++;
        float spread=(float[]){0,-1,1}[n->lane%3];
        float size=scale*(1.f+.24f*fmaxf(0,1-t*6));
        float radius=digits*9.f+4;
        x+=spread*scale*(48+12*t)/w;
        y-=(18+55*sqrtf(t)+37*(n->lane/3))*scale/h;
        if(y<.027f)y=.027f;
        Params p={.rect={x,y,radius*size/w,18*size/h},
            .meter={radius,fminf(1.f,(.93f-t)*4.8f),0,size},.icon=n->amount,.eye=digits,.pad={n->tone,1}};
        fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof p,&p);
        fnCmdDraw(cmd,6,1,0,0);
        if(inspect)alder_observe((unsigned)i,seen[i],n,ALDER_SUBMIT,t);
    }
}

/* These pairs are the native running totals and current resistances, not
   per-shot values or a database of first-proc thresholds. */
typedef struct {const char *name; uint16_t value,limit; uint8_t mask;} Effect;
static const Effect effects[]={
    {"Poison",0x5c94,0x5ca0,2},{"Para",0x5cae,0x5cac,4},
    {"Sleep",0x5c98,0x5c96,1},{"Stun",0x5d76,0x5d78,16},
    {"Blast",0x5daa,0x5da8,0},{"Exhaust",0x5d82,0x5d84,0},
    {"Jump",0x5d8e,0x5d90,0},{"Mount",0x5d9a,0x5d9c,0},
    {"Tranq",0x5d6e,0x5d6c,8}
};
enum { N_EFFECTS=sizeof effects/sizeof effects[0] };
typedef struct {int value,limit,on;float prev;double updated;} MeterHistory;
/* The client's local status counters aren't advanced by GU. Send only the
   nine totals and thresholds through the existing native auxiliary channel.
   The payload is display-only, bounded and never applied to game memory. */
typedef struct {
    uint32_t tag;uint16_t id;uint8_t area,flags;
    uint16_t values[N_EFFECTS],limits[N_EFFECTS];
} GaugePacket;
enum { GAUGE_TAG=0x014448cf };
typedef struct {GaugePacket data;double at;} Snapshot;
static Snapshot recent[10],sent[10];
static SRWLOCK state_lock=SRWLOCK_INIT;
static void on_aux(const void *buf,uint32_t len){
    receive(buf,len);
    accept_number(buf,len);
    receive_receipt(buf,len);
    receive_track(buf,len);
    if(!link_enabled||len!=sizeof(GaugePacket)||!clock_rate)return;
    GaugePacket p;memcpy(&p,buf,sizeof p);
    if(p.tag!=GAUGE_TAG||p.id>=10000||!p.area||p.area==255)return;
    for(int i=0;i<N_EFFECTS;i++)if(p.limits[i]>32000||p.values[i]>p.limits[i]*2)return;
    AcquireSRWLockExclusive(&state_lock);
    int k=0;
    for(int j=0;j<10;j++){
        if(recent[j].data.tag&&recent[j].data.id==p.id){k=j;break;}
        if(recent[j].at<recent[k].at)k=j;
    }
    recent[k]=(Snapshot){p,seconds()};
    ReleaseSRWLockExclusive(&state_lock);
}
static bool snapshot(uint32_t en,uint32_t info,GaugePacket *out){
    uint16_t data[0xc0];
    if(!guest(info+0x5c90,data,sizeof data)||word(en+0x1428)!=info)return false;
    GaugePacket p={.tag=GAUGE_TAG,.id=(uint16_t)word(info+0x1b6),
        .area=(uint8_t)word(en+0x1054),.flags=(uint8_t)data[(0x5e08-0x5c90)/2]};
    for(int i=0;i<N_EFFECTS;i++){
        int v=(int16_t)data[(effects[i].value-0x5c90)/2],m=data[(effects[i].limit-0x5c90)/2];
        if(m>0&&m<=32000){p.limits[i]=m;p.values[i]=(v>0&&v<=m*2)?v:0;}
    }
    *out=p;return true;
}
static void share_effects(uint32_t en,uint32_t info){
    if(!thicket_publication_allowed())return;
    if(!link_enabled||!connected()||crossplay())return;
    uint32_t id=word(info+0x1b6)&65535;
    if(id>=10000)return;
    Snapshot *last=&sent[id%10];double now=seconds();
    if(last->data.id==id&&now-last->at<.20)return;
    GaugePacket p;
    if(!snapshot(en,info,&p)||!p.area||p.area==255)return;
    if(now-last->at<1.0&&!memcmp(&p,&last->data,sizeof p))return;
    *last=(Snapshot){p,now};
    transmit(&p,sizeof p);
}
static bool remote_gauge(uint32_t id,uint8_t area,GaugePacket *out){
    if(!link_enabled||!connected()||crossplay())return false;
    double now=seconds();bool found=false;
    AcquireSRWLockShared(&state_lock);
    for(int j=0;j<10;j++)if(recent[j].data.tag&&recent[j].data.id==id&&
        recent[j].data.area==area&&now-recent[j].at<2.5){
        *out=recent[j].data;found=true;break;
    }
    ReleaseSRWLockShared(&state_lock);
    return found;
}
static void draw_effects(VkCommandBuffer cmd,float w,float h,float scale,float margin,int rows){
    static uint32_t previous;
    static MeterHistory history[N_EFFECTS];
    if(!show_status||!clock_rate)return;
    uint32_t en=(uint32_t)InterlockedCompareExchange(&focused,0,0);
    if(!en)return;
    uint32_t info=monster_info(en);
    GaugePacket sample;
    uint32_t gc=word(0x1a8ca48);
    uint8_t area=(uint8_t)word(en+0x1054);
    if(!info||(word(info+0x1b6)&65535)>=10000||(int32_t)word(info+0x370)<=0||
       !gc||!area||area==255||!snapshot(en,info,&sample)){
        InterlockedCompareExchange(&focused,0,(LONG)en);previous=0;return;
    }
    bool owner=!!(word(en+0x7420)&255);
    if(!owner&&!remote_gauge(sample.id,area,&sample))return;
    if(info!=previous){memset(history,0,sizeof history);previous=info;}
    double now=seconds();
    int row=0;
    for(int i=0;i<N_EFFECTS;i++){
        const Effect *e=&effects[i];MeterHistory *m=&history[i];
        int val=sample.values[i],cap=sample.limits[i];
        int on=(sample.flags&e->mask)!=0;
        if(!cap||cap>32000||val<0||val>cap*2)continue;
        float pct=fminf(1,val/(float)cap);
        if(val!=m->value||cap!=m->limit||on!=m->on){
            if(trace&&(val||m->value||on||m->on))host->log("[meter] %s %d/%d active %d target %08x owner %u\n",
                e->name,val,cap,on,en,word(en+0x7420)&255);
            m->prev=m->limit==cap?m->value/(float)cap:0;
            m->value=val;m->limit=cap;m->on=on;m->updated=now;
        }
        float flash=fmaxf(0,1-(float)(now-m->updated)/1.3f);
        if(!val&&!on&&!(m->prev>0&&flash>0))continue;
        if(!owner && birch_stale_gauge(en,info,sample.id)){
            if(trace)host->log("[birch-end] skipped-gauge frame %llu id %u effect %d hit %u marker %u\n",
                (unsigned long long)*frame,sample.id,i,birch_pass.hit.seq,birch_pass.marker);
            continue;
        }
        if(trace && !owner && birch_end.first_zero)
            host->log("[birch-end] submitted-gauge frame %llu id %u effect %d\n",
                      (unsigned long long)*frame,sample.id,i);
        Params p={.rect={(margin+140*scale)/w,(202+80*rows+25*row++)*scale/h,128*scale/w,12*scale/h},
            .meter={pct,m->prev,flash,scale},.icon=i,.eye=on,.pad={0,2}};
        fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof p,&p);
        fnCmdDraw(cmd,6,1,0,0);
    }
}
