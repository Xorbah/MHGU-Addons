/* C11. Only accepted, deduplicated guest labels enter this accumulator.
   Keep their actual arrival times. A late draw can show a single recap for
   expired labels without bringing old world-space numbers back to life. */
enum { THICKET_PENDING = 128 };
typedef struct {
    uint32_t epoch,first,count;
    double at[THICKET_PENDING];
    unsigned amount[THICKET_PENDING];
    Recap old;
    bool incomplete_detail;
} ThicketLabels;

static void thicket_expire(ThicketLabels *q,double now){
    while(q->count){
        unsigned k=q->first;
        if(now-q->at[k]<=.93)break;
        if(q->old.count<9999 && q->amount[k]<=99999-q->old.total){
            if(q->old.count<4)q->old.values[q->old.count]=q->amount[k];
            q->old.count++;
            q->old.total+=q->amount[k];
        }else q->old.total=100000;
        q->first=(k+1)%THICKET_PENDING;
        q->count--;
    }
}
static void thicket_note(ThicketLabels *q,uint32_t epoch,unsigned amount,double now){
    if(!epoch || !amount || amount>99999)return;
    if(epoch!=q->epoch)*q=(ThicketLabels){.epoch=epoch};
    thicket_expire(q,now);
    if(q->count==THICKET_PENDING){
        /* More than 128 live labels. Suppress the uncertain recap only. */
        q->old.total=100000;
        return;
    }
    unsigned i=(q->first+q->count++)%THICKET_PENDING;
    q->at[i]=now;
    q->amount[i]=amount;
}
/* A settled receipt gap is disjoint from direct labels by construction.
   The caller consumes the source recap once, under the same lock as settle. */
static inline bool thicket_fold(ThicketLabels *q,uint32_t epoch,double now,const Recap *gap){
    if(!epoch || (q->epoch && q->epoch!=epoch) || !gap->count || gap->count>9999 ||
       gap->total<gap->count || gap->total>99999 || gap->start!=now)return false;
    q->epoch=epoch;
    thicket_expire(q,now);
    Recap *r=&q->old;
    if(r->count>9999-gap->count || r->total>99999-gap->total){
        r->total=100000;
        return false;
    }
    if(gap->detail!=gap->count || gap->detail>4)q->incomplete_detail=true;
    else if(r->count+gap->count<=4)
        for(unsigned i=0;i<gap->count;i++)r->values[r->count+i]=gap->values[i];
    r->count+=gap->count;
    r->total+=gap->total;
    return true;
}
static bool thicket_presented(ThicketLabels *q,uint32_t epoch,double now,Recap *out){
    thicket_expire(q,now);
    Recap r=q->old;
    bool ok=epoch && q->epoch==epoch && r.count && r.total<=99999;
    bool detailed=!q->incomplete_detail && r.count<=4;
    *q=(ThicketLabels){0};
    if(ok){
        r.start=now;
        r.detail=detailed?r.count:0;
        *out=r;
    }
    return ok;
}
