// SPDX-License-Identifier: GPL-3.0-or-later
// The reliable LDN auxiliary channel carries presentation and release data.
// No address, damage, HP, monster action or player input is a shot field.
// Living HP requests have a separate message and queue in health_link.h.
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <math.h>

enum { LINK_STATE=1, LINK_CONTACT=2, LINK_POINT=3, LINK_ORIGIN=4, LINK_AIM=5, LINK_WORLD=6, LINK_TTL=3500, LINK_RING=4 };
// A release can carry an optional description of its existing plant key.
// This is used only for comparison. It never positions an actor or a shell.
typedef struct { float x,z; uint16_t yaw; uint8_t area,version; } PlantOrigin;
// Optional cosmetic companion to a contact. Same wire size, no guest pointers.
// Quarter-unit offsets from the monster origin, in world axes.
typedef struct {
    int16_t delta[3];
    uint16_t species;
    uint8_t area,index;
    uint16_t version;
} ImpactPoint;
typedef struct { ImpactPoint point; uint64_t received; float world[3]; bool exact; } Placement;
// The observer can be several releases behind even while heartbeats arrive.
// Never index a future release into the game's four live projectile slots.
enum { LINK_AHEAD=12, LINK_WAIT=75000, LINK_NATIVE_WAIT=150000 };
typedef struct { uint32_t motion,recovery,distill; } ShotPower;
typedef struct {
    uint32_t magic, quest, session, sequence, shot;
    uint8_t slot, family, kind, idle;
    ShotPower power;
    uint32_t target;
} ShotMessage;
_Static_assert(sizeof(ShotMessage)==40,"wire layout");
_Static_assert(sizeof(ImpactPoint)==sizeof(ShotPower),"point payload");
_Static_assert(sizeof(PlantOrigin)==sizeof(ShotPower),"plant payload");
#define SHOT_MAGIC UINT32_C(0x014247ed)
typedef struct {
    uint32_t number;
    uint32_t plant, owner;
    ShotPower power;
    bool applied, confirmed, consumed, predicted;
    uint8_t contact_area, predicted_area;
    uint32_t target, predicted_target;
    uint64_t prediction_time;
    float point[3];
    Placement placement;
    PlantOrigin origin;
    uint64_t launched_at;
    uint32_t before_draw;
} RemoteShot;
typedef struct {
    uint32_t number, target, plant;
    ShotPower power;
    uint64_t queued;
    bool confirmed;
    uint8_t contact_area;
    Placement placement;
    PlantOrigin origin;
} PendingShot;
typedef struct {
    uint32_t actor, session, sequence, latest, idle, reset, count, quest, family, slot;
    uint64_t seen, stale_since;
    RemoteShot ring[LINK_RING];
    PendingShot pending[LINK_AHEAD];
    // Presentation for a single upcoming shot. Never enters the confirmation queue.
    struct {
        PlantOrigin origin;
        uint32_t shot;
        int16_t turn;
        bool final;
        uint64_t received;
    } aim;
    // Cover every number in the accepted window, including a release
    // that eventually enters the live ring after its deadline.
    uint32_t expired[LINK_AHEAD+LINK_RING];
    // In keyed mode the native counter can diverge from the shooter's.
    // Never change the engine's counter or borrow a different shell.
    bool keyed;
    uint32_t cursor, bound;
    // Observed locally, never populated by a packet. Discarded on source reset.
    uint32_t drawing, before_draw, released;
    // A queued release can precede the previous native shell. Only attempt
    // recovery once per owner ID, even if a reaction interrupts the retry.
    uint32_t retried_plant, replayed;
    // A native ground draw rejected while finishing a jumping shot.
    uint64_t landing_request;
    uint32_t landing_count, landing_area;
} Source;

// A state packet's unused target field identifies the plant. Use the fixed
// anchor and locked yaw, never post-release recoil or a shell address.
static uint32_t plant_key(float x,float z,unsigned yaw,unsigned area){
    if(!(fabsf(x)<1000000.f && fabsf(z)<1000000.f) || area>=255)return 0;
    uint32_t h=2166136261u;
    h=(h^(uint32_t)(int32_t)roundf(x*4.f))*16777619u;
    h=(h^(uint32_t)(int32_t)roundf(z*4.f))*16777619u;
    h=(h^(yaw&65535u))*16777619u;
    h=(h^area)*16777619u;
    return h?h:1;
}

static bool power_ok(ShotPower p){
    // Emergency Release uses the ordinary recovery and never distills.
    // Keep the existing bounds for every other shot.
    if(p.motion==95)return p.recovery==32 && p.distill==0;
    return p.motion>=100 && p.motion<=315 && p.distill<=1 &&
        (p.recovery==16||p.recovery==20||p.recovery==22||p.recovery==24||p.recovery==32);
}
static bool origin_ok(PlantOrigin p,uint32_t key){
    return p.version==1 && p.area && key && plant_key(p.x,p.z,p.yaw,p.area)==key;
}
static bool close_plant(PlantOrigin a,PlantOrigin b){
    float dx=a.x-b.x,dz=a.z-b.z;
    return a.version==1 && b.version==1 && a.area==b.area && a.yaw==b.yaw &&
           dx*dx+dz*dz<=12.f*12.f;
}
static bool message_ok(const ShotMessage *m){
    if(m->magic!=SHOT_MAGIC || !m->quest || !m->session || !m->sequence ||
       m->slot>=4 || !m->family || m->family>55)return false;
    if(m->kind==LINK_WORLD){
        // The three full-precision coordinates occupy the power field. The
        // target word holds target[14], species[14], monster slot[4].
        float xyz[3];
        memcpy(xyz,&m->power,sizeof xyz);
        for(int k=0;k<3;k++)if(!(fabsf(xyz[k])<1000000.f))return false;
        unsigned species=(m->target>>14)&16383;
        return m->shot && (m->target&16383)<10000 && species && species<10000 &&
               (m->target>>28)<10 && m->idle && m->idle<255;
    }
    if(m->idle>1)return false;
    if(m->kind==LINK_AIM){
        PlantOrigin p;
        memcpy(&p,&m->power,sizeof p);
        // target is a biased turn in GU yaw units. +/-35 degrees rounds to 6372.
        return m->shot && p.version==1 && p.area!=255 && m->target<=12744 &&
               fabsf(p.x)<1000000.f && fabsf(p.z)<1000000.f;
    }
    if(m->kind==LINK_ORIGIN){
        PlantOrigin origin;
        memcpy(&origin,&m->power,sizeof origin);
        return m->shot && origin_ok(origin,m->target);
    }
    if(m->kind==LINK_POINT){
        ImpactPoint p;
        memcpy(&p,&m->power,sizeof p);
        for(int k=0;k<3;k++)if(p.delta[k]<-4096 || p.delta[k]>4096)return false;
        return m->shot && m->target<10000 && p.version==1 && p.index<10 &&
               p.area && p.area<255 && p.species && p.species<10000;
    }
    return (m->kind==LINK_STATE || (m->kind==LINK_CONTACT && m->shot && m->target<10000)) &&
        (m->shot ? power_ok(m->power) : !m->power.motion && !m->power.recovery && !m->power.distill);
}
static bool recent(const Source *s,uint64_t now){
    return s->session && now>=s->seen && now-s->seen<LINK_TTL;
}
static RemoteShot *shot_entry(Source *s,uint32_t shot){
    RemoteShot *a=&s->ring[(shot-1)&3];
    if(a->number!=shot)*a=(RemoteShot){.number=shot};
    return a;
}
static RemoteShot *by_owner(Source *s,uint32_t owner){
    for(unsigned j=0;j<LINK_RING;j++){
        RemoteShot *a=&s->ring[j];
        if(a->number && a->owner==owner && a->number<=s->count &&
           s->count-a->number<LINK_RING)return a;
    }
    return NULL;
}
// The ordered channel sends contact first. A point cannot establish a source,
// confirm a hit, bind a shot, extend its lifetime or replace an earlier point.
static bool attach_point(Source *s,const ShotMessage *m,uint64_t received){
    if(!s->keyed || m->sequence<=s->sequence || m->session!=s->session)return false;
    RemoteShot *a=by_owner(s,m->shot);
    Placement *dst;
    unsigned target=m->kind==LINK_WORLD ? m->target&16383 : m->target;
    if(a){
        if(!a->confirmed || a->consumed || a->target!=target)return false;
        dst=&a->placement;
    }else{
        PendingShot *p=&s->pending[m->shot%LINK_AHEAD];
        if(p->number!=m->shot || !p->confirmed || p->target!=target)return false;
        dst=&p->placement;
    }
    if(dst->point.version)return false;
    if(m->kind==LINK_WORLD){
        dst->point=(ImpactPoint){.version=2,.area=m->idle,.index=m->target>>28,
                                 .species=(m->target>>14)&16383};
        memcpy(dst->world,&m->power,sizeof dst->world);
        dst->exact=true;
    }else memcpy(&dst->point,&m->power,sizeof dst->point);
    dst->received=received;
    s->sequence=m->sequence;
    return true;
}
static bool keyed_message(Source *s,const ShotMessage *m,uint64_t now){
    if(!m->shot || (m->kind==LINK_STATE && !m->target))return false;
    RemoteShot *a=by_owner(s,m->shot);
    if(a){
        if(memcmp(&a->power,&m->power,sizeof a->power) ||
           (m->kind==LINK_STATE && a->plant!=m->target))return false;
        if(m->kind==LINK_CONTACT && !a->confirmed){a->confirmed=true;a->target=m->target;}
        return true;
    }
    if(m->shot<=s->cursor || m->shot-s->cursor>LINK_AHEAD)return false;
    PendingShot *p=&s->pending[m->shot%LINK_AHEAD];
    if(!p->number){
        if(m->kind!=LINK_STATE)return false;
        *p=(PendingShot){.number=m->shot,.plant=m->target,.power=m->power,.queued=now};
    }
    if(p->number!=m->shot || memcmp(&p->power,&m->power,sizeof p->power) ||
       (m->kind==LINK_STATE && p->plant!=m->target))return false;
    if(m->kind==LINK_CONTACT && !p->confirmed){p->confirmed=true;p->target=m->target;}
    return true;
}
// After the draw deadline retain only keyed metadata for the game's own
// launch. A heartbeat cannot extend either deadline or supply a missing pose.
static bool pending_live(const Source *s,const PendingShot *p,uint64_t now){
    if(now<p->queued)return false;
    uint64_t age=now-p->queued;
    return age<LINK_WAIT || (s->keyed && age<LINK_NATIVE_WAIT &&
           origin_ok(p->origin,p->plant));
}
static bool matches_launch(const Source *s,const PendingShot *p,const RemoteShot *a,uint64_t now){
    if(p->plant!=a->plant || !pending_live(s,p,now))return false;
    if(now-p->queued<LINK_WAIT)return true;
    return p->number==s->cursor+1 && a->number==s->bound+1 &&
           now>=a->launched_at && now-a->launched_at<1200 &&
           origin_ok(a->origin,a->plant) && close_plant(a->origin,p->origin) &&
           a->origin.x==p->origin.x && a->origin.z==p->origin.z;
}
// Bind in native launch order. A match beyond a hole retires all preceding
// unbound messages. Delayed confirmations for them cannot slide onto this shot.
static RemoteShot *bind_plant(Source *s,uint64_t now){
    if(!s->keyed || !recent(s,now))return NULL;
    unsigned n=s->count-s->bound>LINK_RING?s->count-LINK_RING:s->bound;
    for(;n<s->count;n++){
        RemoteShot *a=&s->ring[n%LINK_RING];
        if(a->number!=n+1 || !a->plant || a->owner)continue;
        PendingShot *best=NULL;
        for(unsigned j=0;j<LINK_AHEAD;j++){
            PendingShot *p=&s->pending[j];
            if(p->number>s->cursor && matches_launch(s,p,a,now) &&
               (!best || p->number<best->number))best=p;
        }
        // An observer can start a plant one movement sample away from its
        // owner. Only correlate a fresh, consecutive release from this draw.
        // Older pending shots and holes still require the exact key.
        if(!best && a->origin.version && a->before_draw==s->cursor &&
           s->latest==s->cursor+1 && now>=a->launched_at && now-a->launched_at<1200){
            PendingShot *p=&s->pending[s->latest%LINK_AHEAD];
            if(p->number==s->latest && now>=p->queued && now-p->queued<1200 &&
               close_plant(a->origin,p->origin)){
                best=p;
                a->plant=p->plant;
            }
        }
        if(!best)continue;
        a->owner=s->cursor=best->number;s->bound=a->number;
        a->power=best->power;a->confirmed=best->confirmed;a->target=best->target;
        a->placement=best->placement;a->contact_area=best->contact_area;
        for(unsigned j=0;j<LINK_AHEAD;j++)
            if(s->pending[j].number<=s->cursor)s->pending[j]=(PendingShot){0};
        return a;
    }
    return NULL;
}
static void observe_source(Source *s,uint32_t slot,uint32_t quest,uint32_t actor,
                           uint32_t family,uint32_t count,uint64_t now){
    if(!actor || !family || actor!=s->actor || quest!=s->quest || slot!=s->slot ||
       family!=s->family || count<s->count){
        *s=(Source){.actor=actor,.slot=slot,.quest=quest,.family=family};
    }
    s->count=count;
    if(!recent(s,now)){
        memset(s->pending,0,sizeof s->pending);
        s->idle=0;s->stale_since=0;
    }
}
// Only the game thread promotes a validated release. A later heartbeat must
// neither extend the original deadline nor clear an earlier contact.
static RemoteShot *promote_shot(Source *s,PendingShot *p,uint64_t now){
    if(!p->number)return NULL;
    if(!recent(s,now) || !pending_live(s,p,now) ||
       (!s->keyed && s->count>=p->number && s->count-p->number>=LINK_RING)){
        if(s->keyed && p->number>s->cursor)s->cursor=p->number;
        s->expired[p->number%(LINK_AHEAD+LINK_RING)]=p->number;
        *p=(PendingShot){0};
        return NULL;
    }
    if(s->keyed || p->number>s->count)return NULL;
    RemoteShot *a=shot_entry(s,p->number);
    a->power=p->power;
    if(p->confirmed && !a->confirmed){
        a->confirmed=true;a->target=p->target;a->contact_area=p->contact_area;
    }
    *p=(PendingShot){0};
    return a;
}
static bool accept_message(Source *s,const ShotMessage *m,uint32_t me,uint32_t quest,
                           uint32_t actor,uint32_t family,uint32_t count,uint64_t now){
    if(!message_ok(m)||!actor||m->slot==me||me>=4||m->quest!=quest||m->family!=family)return false;
    bool tagged=m->kind==LINK_STATE && m->shot && m->target;
    if(!s->keyed && !tagged && ((m->shot>count && m->shot-count>LINK_AHEAD)||
       (count>m->shot && count-m->shot>=LINK_RING)))return false;
    observe_source(s,m->slot,quest,actor,family,count,now);
    if(s->session!=m->session){
        if(recent(s,now)||m->kind!=LINK_STATE)return false;
        *s=(Source){.actor=actor,.session=m->session,.slot=m->slot,.quest=quest,.family=family,.count=count};
    }
    if(m->sequence<=s->sequence||(!recent(s,now)&&m->kind!=LINK_STATE))return false;
    if(m->kind==LINK_AIM){
        // Only a heartbeat can establish the session. Do not refresh its age,
        // advance the release cursor, or let late aim change an existing shell.
        if(m->shot!=s->latest+1 || (s->aim.shot==m->shot && s->aim.final))return false;
        memcpy(&s->aim.origin,&m->power,sizeof s->aim.origin);
        s->aim.shot=m->shot;
        s->aim.turn=(int)m->target-6372;
        s->aim.final=m->idle;
        s->aim.received=now;
        s->sequence=m->sequence;
        return true;
    }
    if(m->kind==LINK_ORIGIN){
        PendingShot *p=&s->pending[m->shot%LINK_AHEAD];
        if(!s->keyed || m->shot!=s->latest || p->number!=m->shot || p->origin.version ||
           p->plant!=m->target || now<p->queued || now-p->queued>=1200)return false;
        memcpy(&p->origin,&m->power,sizeof p->origin);
        s->sequence=m->sequence;
        return true;
    }
    if(m->kind==LINK_POINT || m->kind==LINK_WORLD)return attach_point(s,m,now);
    if(m->shot && s->expired[m->shot%(LINK_AHEAD+LINK_RING)]==m->shot){
        // A fresh heartbeat keeps the peer alive, never the expired shot.
        if(m->kind==LINK_STATE){s->seen=now;s->sequence=m->sequence;}
        return false;
    }
    if(tagged && !s->keyed){
        if(s->latest || (m->shot>count && m->shot-count>LINK_AHEAD))return false;
        s->keyed=true;s->cursor=m->shot-1;
    }
    if(s->keyed){
        if(!keyed_message(s,m,now))return false;
    }else if(m->shot>count){
        PendingShot *p=&s->pending[m->shot%LINK_AHEAD];
        if(p->number!=m->shot)*p=(PendingShot){.number=m->shot,.queued=now,.power=m->power};
        if(memcmp(&p->power,&m->power,sizeof p->power))return false;
        if(m->kind==LINK_CONTACT && !p->confirmed){p->confirmed=true;p->target=m->target;}
    }else if(m->shot){
        RemoteShot *a=shot_entry(s,m->shot);
        if(a->power.motion && memcmp(&a->power,&m->power,sizeof a->power))return false;
        a->power=m->power;
        if(m->kind==LINK_CONTACT){
            if(!a->confirmed){a->confirmed=true;a->target=m->target;}
        }
    }
    if(m->kind==LINK_STATE && m->shot>=s->latest){
        s->latest=m->shot;
        s->idle=m->idle ? m->shot : 0;
        if(!s->idle)s->stale_since=0;
    }
    s->sequence=m->sequence;
    s->seen=now;
    return true;
}
static bool needs_idle(Source *s,uint32_t count,uint32_t phase,uint32_t group,uint32_t action,uint64_t now){
    uint32_t owner=s->keyed?s->ring[(count-1)&3].owner:count;
    if(!recent(s,now)||!count||!owner||s->idle!=owner||s->reset==count||phase||group!=16||action!=12){
        s->stale_since=0;
        return false;
    }
    if(!s->stale_since)s->stale_since=now;
    if(now-s->stale_since<300)return false;
    s->reset=count;
    return true;
}
static bool admit_flash(RemoteShot *s,uint32_t target){
    if(!s->confirmed||s->target!=target||s->consumed)return false;
    s->consumed=true;
    return true;
}
