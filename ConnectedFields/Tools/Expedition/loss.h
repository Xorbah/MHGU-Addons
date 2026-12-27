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
