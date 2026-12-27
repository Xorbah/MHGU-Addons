// SPDX-License-Identifier: GPL-3.0-or-later
// The native damage stream remains authoritative. A guest requests a fresh
// reading of a specific living monster, never a damage delta or death event.
#pragma once
enum { HP_MAGIC=0x31485047, HP_PERIOD=450, HP_LIMIT=1600, HP_SLOTS=10 };
typedef struct {
    uint32_t magic,quest,session,serial,authority,hp;
    uint16_t species,target;
    uint8_t index,slot,reply,reserved;
} HpMessage;
_Static_assert(sizeof(HpMessage)==32,"health wire layout");
typedef struct { uint32_t enemy,info,hp; uint16_t species,target; } HpMonster;
typedef struct { HpMessage request; HpMonster monster; uint64_t sent; } HpQuery;
typedef struct {
    HpMonster local;
    uint32_t highest,confirmed;
    uint64_t until;
} HpReplica;
static bool (*hosting)(void);
static struct {
    uint32_t session,serial,authority;
    uint64_t due;
    HpQuery pending[HP_SLOTS][4];
    uint32_t accepted[HP_SLOTS];
    HpReplica replica[HP_SLOTS];
} health;
// One mailbox per requester and monster. Never let health traffic evict shots.
typedef struct { HpMessage m; uint64_t at; } HpMail;
static HpMail hp_mail[4][HP_SLOTS];
static bool hp_waiting;
static bool hp_valid(const HpMessage *m){
    return m->magic==HP_MAGIC && m->quest && m->session && m->serial &&
        m->slot>0 && m->slot<4 && m->index<HP_SLOTS && !m->reserved &&
        m->species && m->species<10000 && m->target<10000 &&
        ((!m->reply && !m->authority && !m->hp) ||
         (m->reply==1 && m->authority && m->hp && m->hp<=1000000));
}
static bool hp_receive(const void *p,uint32_t n){
    if(!p || n!=sizeof(HpMessage))return false;
    HpMessage m;memcpy(&m,p,n);
    if(m.magic!=HP_MAGIC)return false;
    if(hp_valid(&m)){
        AcquireSRWLockExclusive(&inbox_lock);
        hp_mail[m.slot][m.index]=(HpMail){m,GetTickCount64()};
        hp_waiting=true;
        ReleaseSRWLockExclusive(&inbox_lock);
    }
    return true;
}
static bool hp_read(unsigned index,HpMonster *out){
    uint32_t mgr=word(0x1a51fe0);
    if(!mgr || index>=HP_SLOTS)return false;
    uint32_t e=word(mgr+28+4*index);
    if(!e || (word(e+0xb5f7)&255))return false;
    uint32_t info=word(e+0x1428);
    if(info<0x200000 || info>=0xeffff000 || (info&3))return false;
    HpMonster v={e,info,word(info+0x370),word(e+0xb5f4)&65535,word(info+0x1b6)&65535};
    if(!v.species || v.species>=10000 || v.target>=10000 || !v.hp || v.hp>1000000)return false;
    *out=v;return true;
}
static bool hp_matches(const HpMessage *m,const HpQuery *q,const HpMonster *v,
                       uint32_t last,uint32_t authority,uint64_t now){
    const HpMessage *r=&q->request;
    return hp_valid(m) && m->reply && m->serial>last && m->serial==r->serial &&
        m->session==r->session && m->slot==r->slot && m->quest==r->quest &&
        m->index==r->index && m->target==v->target && m->species==v->species &&
        v->target==r->target && v->species==r->species &&
        v->enemy==q->monster.enemy && v->info==q->monster.info &&
        (!authority || m->authority==authority) && now>=q->sent && now-q->sent<HP_LIMIT;
}
static bool hp_same(const HpMonster *a,const HpMonster *b){
    return a->enemy==b->enemy && a->info==b->info && a->target==b->target && a->species==b->species;
}
static void hp_apply(const HpMonster *v,uint32_t hp,uint64_t now,uint64_t rtt){
    if(!hp || !v->hp || hp==v->hp)return;
    volatile LONG *local=(volatile LONG*)(uintptr_t)(0x10000000000ull+v->info+0x370);
    if(InterlockedCompareExchange(local,(LONG)hp,(LONG)v->hp)==(LONG)v->hp && trace)
        host->log("[gb-hp] target=%u species=%u old=%u host=%u rtt=%llu at=%llu\n",
                  v->target,v->species,v->hp,hp,rtt,now);
}
static void hp_tick(uint64_t now){
    if(!hosting || !game.session)return;
    if(health.session!=game.session){
        memset(&health,0,sizeof health);health.session=game.session;
    }
    bool server=game.me==0;
    if(server!=hosting())return;
    // Even a stock-weapon guest needs to receive the Greatbow guest's
    // movements through the host. Keep normal parties entirely out of this.
    bool greatbow=false;
    for(unsigned i=0;i<4;i++)if(family_of(i)){greatbow=true;break;}
    HpMail mail[4*HP_SLOTS];unsigned count=0;
    AcquireSRWLockExclusive(&inbox_lock);
    if(hp_waiting){
        for(unsigned i=1;i<4;i++)for(unsigned k=0;k<HP_SLOTS;k++){
            HpMail *a=&hp_mail[i][k];
            if(a->m.magic && now>=a->at && now-a->at<HP_LIMIT)mail[count++]=*a;
        }
        memset(hp_mail,0,sizeof hp_mail);hp_waiting=false;
    }
    ReleaseSRWLockExclusive(&inbox_lock);
    for(unsigned j=0;j<count;j++){
        HpMessage m=mail[j].m;
        if(m.quest!=game.quest || m.reply==server || (!server && m.slot!=game.me) ||
           !greatbow || !actor_at(m.slot) || !actor_at(0))continue;
        HpMonster v;
        if(!hp_read(m.index,&v) || v.target!=m.target || v.species!=m.species)continue;
        if(server){
            transit.aux[m.slot]=mail[j].at;
            m.authority=game.session;m.hp=v.hp;m.reply=1;
            send_aux(&m,sizeof m);
            continue;
        }
        HpQuery *q=&health.pending[m.index][m.serial%4];
        if(!hp_matches(&m,q,&v,health.accepted[m.index],health.authority,now))continue;
        if(recent(&sources[0],now) && sources[0].session!=m.authority)continue;
        transit.aux[0]=mail[j].at;
        health.accepted[m.index]=m.serial;health.authority=m.authority;
        HpReplica *r=&health.replica[m.index];
        if(!hp_same(&r->local,&v) || m.hp>r->highest)continue;
        // Allow native regeneration within the observed spawn HP. A reply
        // predating a new local hit must not undo it.
        if(m.hp>v.hp && (v.hp<q->monster.hp || !r->confirmed))continue;
        r->confirmed=m.hp;r->until=now+HP_PERIOD;
        hp_apply(&v,m.hp,now,now-q->sent);
    }
    if(server)return;
    if(!actor_at(0) || !greatbow)return;
    bool query=now>=health.due;
    if(query){health.due=now+HP_PERIOD;++health.serial;}
    for(unsigned k=0;k<HP_SLOTS;k++){
        HpReplica *r=&health.replica[k];
        if(!query && now>=r->until)continue;
        HpMonster v;
        if(!hp_read(k,&v)){*r=(HpReplica){0};continue;}
        if(!hp_same(&r->local,&v))*r=(HpReplica){.local=v,.highest=v.hp};
        // Old native packets can arrive between consecutive replies. Keep
        // the correction for at most one poll, never over a newer local hit.
        if(now<r->until && v.hp>r->confirmed){
            hp_apply(&v,r->confirmed,now,0);
            v.hp=r->confirmed;
        }
        if(!query)continue;
        HpMessage m={.magic=HP_MAGIC,.quest=game.quest,.session=game.session,
            .serial=health.serial,.slot=game.me,.index=k,.target=v.target,.species=v.species};
        health.pending[k][m.serial%4]=(HpQuery){m,v,now};
        send_aux(&m,sizeof m);
    }
}
