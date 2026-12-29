/* Great Maccao, 10106, one measured ground replay lane. No native access.
   Older samples and receipt amounts are witnesses only. The caller can
   select only the current live owner pose and never a different HP. */
#ifndef MHGU_ELM_GROUND_H
#define MHGU_ELM_GROUND_H

enum { ELM_SAMPLES=96, ELM_OWNER_STATUS=8 };
typedef struct {
    FieldSample point;
    uint32_t actor,info,quest,epoch,marker,seq,total,amount,action,local_action;
    double now,marker_age,receipt_age;
    float party[3];
    bool bound,status,matched;
} ElmReading;

typedef struct {
    ElmReading high[ELM_SAMPLES],low;
    unsigned count,next;
    uint32_t consumed;
} ElmHistory;

static void elm_clear(ElmHistory *s){
    s->count=s->next=s->consumed=0;
    s->low=(ElmReading){0};
}

/* The small upper shelf is evidence for an old pose. It cannot be a
   destination. The lower strip is the only permitted current destination. */
static bool elm_shelf(const float v[3]){
    return v[2]>=8728.f && v[2]<=8850.f && fabsf(v[1]+164.63f)<=6.f &&
           fabsf(v[0]-18399.42f-.256f*(v[2]-8759.17f))<=12.f;
}
static bool elm_strip(const float v[3]){
    return v[2]>=7798.f && v[2]<=8260.f &&
           fabsf(v[0]-17692.49f-.770f*(v[2]-7816.23f))<=16.f &&
           fabsf(v[1]+116.65f+.097f*(v[2]-7816.23f))<=6.f;
}
static bool elm_deck(const float v[3]){return elm_shelf(v) || elm_strip(v);}
static bool elm_identity(const ElmReading *a,const ElmReading *b){
    return a->actor==b->actor && a->info==b->info && a->epoch==b->epoch &&
           a->quest==b->quest && a->point.id==b->point.id;
}
static bool elm_valid(const ElmReading *a){
    const FieldSample p=a->point;
    return a->bound && a->status && a->matched && a->actor && a->info &&
           a->quest && a->epoch && a->marker && a->seq && a->total>=a->seq &&
           a->total<=100000000 && a->seq<=1000000 && p.serial && p.id<10000 &&
           p.health>1 && p.health<=99999 && a->action!=GU_TRAVEL &&
           a->local_action!=GU_TRAVEL && elm_deck(p.pos) &&
           p.time>0. && a->now>=p.time && a->now-p.time<=.060 &&
           a->marker_age>=0. && a->marker_age<=.165 &&
           a->receipt_age>=0. && a->receipt_age<=.35 &&
           separation(a->party,p.pos)<=180.f;
}

/* Record only an ordinary, independently accepted and close step on
   unchanged HP. Repeated serials cannot earn additional support. */
static void elm_record(ElmHistory *s,ElmReading a,const float committed[3]){
    FieldSample p=a.point;
    if(!elm_valid(&a) || !(separation(committed,p.pos)<=12.f))return;
    if(s->count){
        ElmReading *last=&s->high[(s->next+ELM_SAMPLES-1u)%ELM_SAMPLES];
        if(!elm_identity(last,&a) || p.serial<last->point.serial ||
           p.time<last->point.time || p.health>last->point.health ||
           a.marker<last->marker || a.seq<last->seq || a.total<last->total)
            elm_clear(s);
        else if(p.serial==last->point.serial || p.time==last->point.time)return;
    }
    if(elm_shelf(p.pos)){
        if(!(separation(p.pos,a.party)<=64.f))return;
        s->high[s->next]=a;
        s->next=(s->next+1u)%ELM_SAMPLES;
        if(s->count<ELM_SAMPLES)++s->count;
    }else if(s->count && p.serial>s->low.point.serial && p.time>s->low.point.time)
        s->low=a;
}

/* A newer publication must follow the exact already-accepted low point.
   One step across the old location and a single missing receipt are both
   necessary. The ordinary follower must still accept this update. */
static uint32_t elm_proof(const ElmHistory *s,const ElmReading *a,FieldSample middle,
                          FieldSample prev,const float native[3],uint32_t before){
    const ElmReading *old=&s->low;
    FieldSample p=a->point,q=old->point;
    if(!elm_valid(a) || !elm_valid(old) || !elm_identity(old,a) ||
       s->count<2 || s->count>ELM_SAMPLES || s->next>=ELM_SAMPLES ||
       s->consumed>=p.serial || !elm_strip(p.pos) || !elm_strip(q.pos) ||
       !elm_shelf(native) || before<=p.health || before>99999 ||
       before-p.health>8u || a->amount!=before-p.health ||
       q.health!=p.health || !larch_fresh(q,p) || !larch_equal(q,middle) ||
       !larch_equal(q,prev) || old->seq!=a->seq || old->total!=a->total ||
       old->amount!=a->amount || old->marker>a->marker ||
       !(p.time-q.time<=.090 && a->now>old->now && a->now-old->now<=.095 &&
         separation(p.pos,q.pos)<=95.f && separation(p.pos,a->party)<=64.f))return 0;
    float gap=separation(native,p.pos);
    if(!(gap>=720.f && gap<=1230.f))return 0;
    uint32_t nearest=0;
    const ElmReading *witness=NULL;
    for(unsigned j=0;j<s->count;j++){
        const ElmReading *h=&s->high[(s->next+ELM_SAMPLES-1u-j)%ELM_SAMPLES];
        double ago=p.time-h->point.time;
        if(ago>2.5)break;
        if(!elm_valid(h) || !elm_identity(h,a) || !(ago>=.50) ||
           !elm_shelf(h->point.pos) || h->point.serial>=q.serial ||
           h->point.health!=before || h->marker>=old->marker ||
           h->seq+1u!=a->seq || h->total+a->amount!=a->total ||
           !(separation(h->point.pos,native)<=30.f))continue;
        if(!witness){witness=h;continue;}
        if(!(h->point.serial<witness->point.serial &&
             witness->point.time-h->point.time>=.015 &&
             witness->point.time-h->point.time<=.14 &&
             separation(h->point.pos,witness->point.pos)<=30.f)){
            witness=h;continue;
        }
        if(separation(witness->point.pos,native)<=10.f)nearest=witness->point.serial;
        else if(separation(h->point.pos,native)<=10.f)nearest=h->point.serial;
        if(nearest)return nearest;
        witness=h;
    }
    return 0;
}
#endif

