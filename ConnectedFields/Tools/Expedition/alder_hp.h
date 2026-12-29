/* An HP-only witness for the connected guest. The caller supplies two
   consecutive owner publications, the party packet and a separate receipt.
   Never calculate damage or manufacture a destination HP value. */
#ifndef ALDER_HP_H
#define ALDER_HP_H
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
typedef struct {
    uint32_t actor,info,id,epoch,serial,hp,seq,total;
    double time;
    float pos[3];
} AlderRecord;

typedef struct {
    AlderRecord owner;
    uint32_t before,after,previous_hp,previous_serial,marker_hp;
    double now,previous_time,marker_age,receipt_age;
    float prior[3],native[3],status[3],marker[3],start[3];
    bool guest,room,quest,stable,alive,ground,bound,receipt,party,matched;
} AlderCheck;

enum { ALDER_SLOTS=160 };
typedef struct {
    AlderRecord trail[ALDER_SLOTS],last;
    uint32_t cursor,used,granted;
} AlderHP;

static void alder_hp_clear(AlderHP *s){
    s->cursor=s->used=s->granted=0;
    s->last=(AlderRecord){0};
}
static bool alder_hp_close(const float *a,const float *b,float margin){
    float x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
    return x*x+y*y+z*z<=margin*margin;
}
static bool alder_hp_patch(const float *a){
    return a[0]>=30000 && a[0]<=36000 && a[1]>=590 && a[1]<=875 &&
           a[2]>=-18800 && a[2]<=-11500;
}
static bool alder_hp_same(AlderRecord a,AlderRecord b){
    return a.actor==b.actor && a.info==b.info && a.id==b.id && a.epoch==b.epoch;
}
static bool alder_hp_ok(const AlderCheck *c){
    const AlderRecord *p=&c->owner;
    return c->guest && c->room && c->quest && c->stable && c->alive &&
        c->ground && c->bound && c->receipt && c->party && c->matched &&
        p->actor && p->info && p->id<10000 && p->epoch && p->serial>1 &&
        p->hp && p->hp<=99999 && p->seq && p->total>=p->seq &&
        p->time>0 && c->now>=p->time && c->now-p->time<=.090 &&
        c->previous_serial==p->serial-1 && c->previous_hp==p->hp &&
        c->previous_time>0 && p->time>c->previous_time && p->time-c->previous_time<=.120 &&
        c->marker_age>=0 && c->marker_age<=.165 && c->marker_hp==p->hp &&
        c->receipt_age>=0 && c->receipt_age<=.350 && c->before==p->hp &&
        c->after>=p->hp && c->after<=99999 && alder_hp_patch(p->pos) &&
        alder_hp_patch(c->prior) && alder_hp_patch(c->native) && alder_hp_patch(c->start) &&
        alder_hp_close(c->start,c->native,16) && alder_hp_close(p->pos,c->native,32) &&
        alder_hp_close(p->pos,c->prior,32) && alder_hp_close(p->pos,c->marker,32) &&
        alder_hp_close(c->native,c->status,16);
}

/* Return zero for no authority. A grant references only the still-live,
   already observed pre-callback value independently confirmed by the host. */
static uint32_t alder_hp_step(AlderHP *s,const AlderCheck *c){
    AlderRecord p=c->owner,a=s->last;
    if(!c->bound || !c->guest || !c->room || !c->quest || !c->alive || !c->ground ||
       !c->before || !c->after || !p.hp || !p.epoch ||
       (a.serial && (!alder_hp_same(p,a) || p.serial<a.serial || p.time<a.time ||
          p.time-a.time>.55 || p.hp>a.hp || p.seq<a.seq || p.total<a.total))){
        alder_hp_clear(s);return 0;
    }
    if(!alder_hp_ok(c))return 0;
    if(c->after==p.hp){
        if(!a.serial || p.serial>a.serial){
            s->trail[s->cursor++%ALDER_SLOTS]=p;
            if(s->used<ALDER_SLOTS)++s->used;
            s->last=p;
        }
        return 0;
    }
    if(!a.serial || a.hp!=p.hp || !alder_hp_same(a,p) || a.serial>=p.serial ||
       p.serial-a.serial>3 || !(p.time>a.time && c->now-a.time<=.150) ||
       a.seq!=p.seq || a.total!=p.total || s->granted==p.serial ||
       !alder_hp_close(a.pos,p.pos,32) || c->after-c->before>32)return 0;
    for(unsigned i=0;i<s->used;i++){
        AlderRecord old=s->trail[i];
        if(alder_hp_same(old,p) && old.hp==c->after && old.serial<a.serial &&
           old.time<a.time && c->now-old.time<=4. && old.seq<p.seq &&
           old.total<p.total && p.total-old.total==old.hp-p.hp &&
           alder_hp_close(old.pos,c->native,32) && alder_hp_close(old.pos,p.pos,32)){
            s->granted=p.serial;
            return p.hp;
        }
    }
    return 0;
}
#endif
