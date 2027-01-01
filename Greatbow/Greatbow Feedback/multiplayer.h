// SPDX-License-Identifier: GPL-3.0-or-later
// GU 1.4.0 and verified Greatbow builds only. Invoked on game callbacks.
// All hit tests still go through the original hit and reconciliation handlers.
#include "shot_link.h"
enum { GB_BASE=0x02fd5000, GB_STATES=GB_BASE+172984, GB_STRIDE=396,
       UPDATE=0x488954, HIT_TEST=0x370968, SPARK=0x3798cc,
       SET_ACTION=0x4831e0, COMMIT_ACTION=0x4ab670 };
// The supported images share the state layout but have different code maps.
typedef struct { size_t size; const char *sha; uint32_t dirt, sound; } NativeMap;
static const NativeMap images[]={
    {135360,"f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2",0x5264,0x5368},
    {135728,"797c1f80990c32934b7c651d9214bcd4518f6b0addfac58ffb57107e3569075f",0x53d4,0x54d8},
    {135988,"624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be",0x54ec,0x55f0},
    {135904,"53b7d6a5edd2ae8e6f5b264babe0a19e16e3f8abd47494bd3a80788520901d80",0x5118,0x5488},
#ifdef GB_GUILD_TRIALS
    // Pinned Guild damage, velocity and recovery images, in that order.
    {136008,"090b4e4e77f9adadfd0323c05277d93e45f385acce98c2577c3a06add26195ba",0x5118,0x5460},
    {136012,"be8a0037d7308d85a998df04330885969fd6054487474474aae165c20649f594",0x5118,0x5460},
    {135980,"36d92efeb0053aa3a692bf623fcf6ffa3d398d6f266f16b1cac3187d0f648036",0x5118,0x5460},
    // One extra draw guard and revised precision, each tested separately.
    {136024,"b13ca41c9fa01261a70a2a65634b721aa7e965e78ae665abf3ac2be5f54df6e5",0x5118,0x5460},
    {136008,"d846e8954ad65b274c177f221f7a39a030897b0e4dbf63fddd73d2b38b75ae92",0x5118,0x5460}
#endif
};
#ifdef GB_GUILD_TRIALS
// Matched Guild comparison. Both handling variants use the faster pivot.
static const NativeMap strafe90_image={134816,"1e5e2aadc939b6dc4ce7b4da84fd8a2720b454153b5f6f84fc85fcc249d5f328",0x4bf8,0x4f68};
static const NativeMap armor90_image={135096,"cb107fe98de5ad05225f744dd04089deced933e5bec5365e527f8b3a55031a6d",0x4bf8,0x4f68};
static const NativeMap emergency90_image={135260,"d9477d3cd3a8fa973389a6090bfd0adb5e32529ba50bc1e773f491809838835f",0x4bf8,0x4f68};
static const NativeMap final90_image={135256,"0ed9539259e97083e4bf3bb8dfdbb0b9f098c9b5d894869a5da7e4b4457f3d0d",0x4bfc,0x4f6c};
static const NativeMap polish95_image={135892,"08740a8fc803454c0e41d748f5e4bc13dd5656bcdd36461c6189e01856f1a04d",0x4bfc,0x4f6c};
static const NativeMap draw108_image={134560,"c7d883d6ab3995432d451318e556c579ef139ea0af2a6e040bddef8ab45a3d7d",0x4af8,0x4e68};
static const NativeMap power_image={134616,"428048fafe7d1f76b95f6b5660a12db279543da3f913159ee56fc98f38b84284",0x4b30,0x4ea0};
static const NativeMap precision_image={136028,"390f0096ae65093c29bd706a8b31124846bade208214712b5005dc9c12ace03c",0x5118,0x5488};
static const NativeMap steadfast_image={134676,"6c4c63ce60f1c74b40fe149e7679dd61c3f39e9e3b40f167411045777fdd9e15",0x4b30,0x4ea0};
static const NativeMap guard185_image={134648,"ab533b3416bc70022bb901c9686362ee22c389f53099825e178f58c24e19d4c7",0x4b30,0x4ea0};
static const NativeMap pivot_image={134516,"d66d9a38e2860514628196fbf8781f9d0dc2aa61ee09b8b23dd75b2e12c84de6",0x4b30,0x4ea0};
static const NativeMap recovery25_image={134652,"aac21349068e713211ee9a47860026bbc28f8cecfd1faa516a6831b25ab4dfa8",0x4b30,0x4ea0};
static const NativeMap force_image={134948,"051d64a4d8363918d7b87da6e45b40648a2a2033fbbdfb7f5b0354b20b3bf2cd",0x4bf0,0x4f60};
static const NativeMap handling_image={134904,"84f068cd77d2261335e67e41708a876961c685c7e51aa00704dda179a46f301b",0x4bf0,0x4f60};
#endif
static const NativeMap *native_map;
static const NativeMap *map_for(size_t size,const char *sha){
#ifdef GB_GUILD_TRIALS
    if(size==strafe90_image.size && !strcmp(sha,strafe90_image.sha))return &strafe90_image;
    if(size==armor90_image.size && !strcmp(sha,armor90_image.sha))return &armor90_image;
    if(size==emergency90_image.size && !strcmp(sha,emergency90_image.sha))return &emergency90_image;
    if(size==final90_image.size && !strcmp(sha,final90_image.sha))return &final90_image;
    if(size==polish95_image.size && !strcmp(sha,polish95_image.sha))return &polish95_image;
    if(size==draw108_image.size && !strcmp(sha,draw108_image.sha))return &draw108_image;
    if(size==power_image.size && !strcmp(sha,power_image.sha))return &power_image;
    if(size==precision_image.size && !strcmp(sha,precision_image.sha))return &precision_image;
    if(size==steadfast_image.size && !strcmp(sha,steadfast_image.sha))return &steadfast_image;
    if(size==guard185_image.size && !strcmp(sha,guard185_image.sha))return &guard185_image;
    if(size==pivot_image.size && !strcmp(sha,pivot_image.sha))return &pivot_image;
    if(size==recovery25_image.size && !strcmp(sha,recovery25_image.sha))return &recovery25_image;
    if(size==force_image.size && !strcmp(sha,force_image.sha))return &force_image;
    if(size==handling_image.size && !strcmp(sha,handling_image.sha))return &handling_image;
#endif
    for(size_t i=0;i<sizeof images/sizeof images[0];i++)
        if(size==images[i].size && !strcmp(sha,images[i].sha))return &images[i];
    return NULL;
}
typedef struct __attribute__((aligned(16))) { uint32_t r[16]; uint8_t rest[448]; } Cpu;
typedef void (*Handler)(Cpu *);
static uint32_t (*add_handler)(const char*,Handler);
static bool (*outer)(uint32_t,uint32_t);
static void (*next_handler)(Cpu*,uint32_t),(*invoke)(Cpu*,uint32_t);
static void (*init_next)(void),(*aux_next)(const void*,uint32_t),(*send_aux)(const void*,uint32_t);
static bool (*up)(void),(*cross)(void),(*compensated)(void);
static bool linked;
static SRWLOCK inbox_lock=SRWLOCK_INIT;
typedef struct {ShotMessage m; uint64_t at;} Arrival;
static Arrival inbox[64];
static unsigned used;
static Source sources[4];
static struct {
    uint32_t quest,mgr,me,session,seq,actor,shot,idle,plant;
    uint64_t last;
} game;
typedef struct {uint32_t shell;ShotPower power;} Record;
typedef struct {
    uint32_t actor,phase,tick,held,recovery;
    float remainder,anchor[3];
    float rotation[4];
    uint32_t queued_release,grip_set;
    float grip[3],ground_height,contact[3];
    uint32_t landing_draw,count,vault,launched;
    float rebound;
    ShotPower release;
    Record records[4];
    uint32_t other[8],plant_yaw,brace_left,loaded;
    struct {uint32_t coating,spent;float x,z;uint32_t effect;} ammo[4];
    uint32_t tail[21],sounded;
} Bow;
_Static_assert(offsetof(Bow,anchor)==24 && offsetof(Bow,queued_release)==52 &&
               offsetof(Bow,grip_set)==56 && offsetof(Bow,contact)==76 && offsetof(Bow,plant_yaw)==216 &&
               offsetof(Bow,count)==92 && offsetof(Bow,records)==120 &&
               offsetof(Bow,ammo)==228 && offsetof(Bow,ammo[0].effect)==244 &&
               offsetof(Bow,sounded)==392 && sizeof(Bow)==396,"Greatbow state");
static Bow *bow(unsigned i){return (Bow*)(uintptr_t)(0x10000000000ull+GB_STATES+i*GB_STRIDE);}
static bool active(void){return linked && up() && !cross() && compensated();}
static uint32_t actor_at(unsigned i){return word(game.mgr+28+4*i);}
static unsigned area_of(uint32_t actor){return actor ? word(actor+0x1054)&255 : 0;}
#include "pivot.h"
static uint32_t release_key(const Bow *b){
    return plant_key(b->anchor[0],b->anchor[2],stance_yaw(b),word(b->actor+0x1054)&255);
}
static PlantOrigin bow_origin(const Bow *b){
    return (PlantOrigin){b->anchor[0],b->anchor[2],(uint16_t)stance_yaw(b),
                         (uint8_t)word(b->actor+0x1054),1};
}
static unsigned family_of(unsigned i){
    uint32_t h=actor_at(i);
    if(!h || bow(i)->actor!=h)return 0;
    uint32_t info=word(h+0x13c4),gear=word(info+28);
    return (gear&31)==26 ? gear>>16 : 0;
}
static uint32_t quest_number(void){
    uint32_t quest=word(0x1a8ad90),data=word(quest+0xa4);
    return word(data+8);
}
#include "transit.h"
#include "health_link.h"
// The network thread only validates and queues fixed-length scalar messages.
static void receive_aux(const void *p,uint32_t n){
    if(hp_receive(p,n))return;
    ShotMessage m;
    if(n==sizeof m && p){
        memcpy(&m,p,n);
        if(message_ok(&m)){
            AcquireSRWLockExclusive(&inbox_lock);
            if(used<64){inbox[used].m=m;inbox[used++].at=GetTickCount64();}
            ReleaseSRWLockExclusive(&inbox_lock);
            return;
        }
    }
    aux_next(p,n);
}
static void drain(uint64_t now){
    Arrival queue[64];unsigned n=0;
    AcquireSRWLockExclusive(&inbox_lock);
    unsigned keep=0;
    for(unsigned k=0;k<used;k++){
        if(inbox[k].at>now)inbox[keep++]=inbox[k];
        else if(now-inbox[k].at<LINK_TTL)queue[n++]=inbox[k];
    }
    used=keep;
    ReleaseSRWLockExclusive(&inbox_lock);
    // Run before processing newer heartbeats or contacts, including on a hit
    // callback that sees the new projectile before the next bow update.
    for(unsigned i=0;i<4;i++){
        Source *s=sources+i;
        if(i==game.me || !s->session)continue;
        observe_source(s,i,game.quest,actor_at(i),family_of(i),bow(i)->count,now);
        for(unsigned k=0;k<LINK_AHEAD;k++){
            PendingShot *p=s->pending+k;
            if(!p->number)continue;
            unsigned number=p->number;
            uint64_t queued=p->queued;
            RemoteShot *a=promote_shot(s,p,now);
            if(trace && !p->number){
                host->log("[gb-link] %s slot=%u shot=%u count=%u at=%llu waited=%llu\n",
                          a?"promoted":"expired",i,number,s->count,now,now-queued);
                if(a && a->confirmed)
                    host->log("[gb-link] confirmed slot=%u shot=%u target=%u at=%llu\n",i,number,a->target,now);
            }
        }
    }
    for(unsigned j=0;j<n;j++){
        ShotMessage *m=&queue[j].m;
        unsigned i=m->slot;
        if(i==game.me)continue;
        unsigned count=bow(i)->count;
        Source *s=sources+i;
        bool keyed=s->keyed || (m->kind==LINK_STATE && m->shot && m->target);
        RemoteShot *mapped=keyed?by_owner(s,m->shot):NULL;
        bool ahead=keyed?!mapped:m->shot>count;
        PendingShot *p=&s->pending[m->shot%LINK_AHEAD];
        RemoteShot *a=mapped?mapped:&s->ring[(m->shot-1)&3];
        bool known=ahead ? p->number==m->shot : mapped || a->number==m->shot;
        bool confirmed=known && (ahead ? p->confirmed : a->confirmed);
        if((m->kind==LINK_POINT || m->kind==LINK_WORLD || m->kind==LINK_ORIGIN) && now-queue[j].at>=1200)continue;
        if(m->kind==LINK_ORIGIN && mapped)continue;
        if(!accept_message(s,m,game.me,game.quest,actor_at(i),family_of(i),count,now)){
            if(trace)host->log("[gb-link] rejected slot=%u shot=%u count=%u kind=%u at=%llu\n",
                               i,m->shot,count,m->kind,queue[j].at);
            continue;
        }
        if(m->kind==LINK_ORIGIN || m->kind==LINK_AIM)continue;
        // Store the observer's area on the first valid contact. A duplicate
        // after returning to the shooter must not authorize a missed flash.
        if(m->kind==LINK_CONTACT && !confirmed){
            unsigned area=area_of(game.actor);
            // A precise contact must wait for its coordinates, even if the
            // native collision runs between the two reliable messages.
            if(m->idle)(ahead?&p->placement:&a->placement)->exact=true;
            if(ahead)p->contact_area=area;
            else a->contact_area=area;
            if(trace)host->log("[gb-fx] contact slot=%u shot=%u observer=%u shooter=%u at=%llu\n",
                i,m->shot,area,area_of(actor_at(i)),now);
        }
        if(m->kind==LINK_POINT || m->kind==LINK_WORLD){
            Placement *dst=mapped?&mapped->placement:&p->placement;
            dst->received=queue[j].at;
            continue;
        }
        if(trace && ahead && (!known || (m->kind==LINK_CONTACT && !confirmed)))
            host->log("[gb-link] queued slot=%u shot=%u count=%u kind=%u at=%llu\n",i,m->shot,count,m->kind,queue[j].at);
        if(trace && !ahead && m->kind==LINK_CONTACT && !confirmed)
            host->log("[gb-link] confirmed slot=%u shot=%u target=%u at=%llu\n",i,m->shot,m->target,queue[j].at);
    }
    for(unsigned i=0;i<4;i++){
        Source *s=sources+i;
        if(i==game.me || !recent(s,now) || !s->count)continue;
        Bow *b=bow(i);
        if(!b->records[(s->count-1)&3].shell)continue;
        RemoteShot *a=shot_entry(s,s->count);
        if(!a->plant){
            if(!a->launched_at)a->launched_at=now;
            a->plant=release_key(b);
            if(a->plant && a->plant==s->drawing){
                a->origin=bow_origin(b);a->before_draw=s->before_draw;
            }
        }
        if(!s->keyed)continue;
        uint32_t before=s->cursor;
        while((a=bind_plant(s,now))){
            if(trace){
                if(a->origin.version && !origin_ok(a->origin,a->plant))
                    host->log("[gb-link] aligned slot=%u shot=%u native=%u\n",i,a->owner,a->number);
                host->log("[gb-link] bound slot=%u shot=%u native=%u skipped=%u key=%u at=%llu\n",
                          i,a->owner,a->number,a->owner-before-1,a->plant,now);
                if(a->confirmed)
                    host->log("[gb-link] confirmed slot=%u shot=%u target=%u at=%llu\n",i,a->owner,a->target,now);
            }
            before=s->cursor;
        }
    }
}
static bool session(uint64_t now){
    uint32_t mgr=word(0x1a85b58),gc=word(0x1a8ca48),me=word(gc+48),q=quest_number();
    if(!mgr||!gc||me>=4||!q||!word(mgr+28+4*me)){game.session=0;return false;}
    uint32_t actor=word(mgr+28+4*me);
    if(!game.session||game.mgr!=mgr||game.quest!=q||game.me!=me||game.actor!=actor){
        memset(sources,0,sizeof sources);
        memset(aims,0,sizeof aims);
        memset(&game,0,sizeof game);
        game.mgr=mgr;game.quest=q;game.me=me;game.actor=actor;
        game.session=((uint32_t)now^GetCurrentProcessId()^actor)|1;
        if(trace)host->log("[gb-link] quest=%u slot=%u\n",q,me);
    }
    drain(now);return true;
}
static void publish(unsigned kind,unsigned shot,unsigned target,uint64_t now){
    unsigned i=game.me,f=family_of(i);
    if(!f)return;
    Bow *s=bow(i);
    bool idle=!s->phase && (word(s->actor+0x2506)&65535)==1 && !(word(s->actor+0x250a)&65535);
    if(kind==LINK_STATE && game.last && game.shot==shot && game.idle==idle && now-game.last<650)return;
    ShotMessage m={.magic=SHOT_MAGIC,.quest=game.quest,.session=game.session,.sequence=++game.seq,
        .shot=shot,.slot=i,.family=f,.kind=kind,.idle=kind==LINK_CONTACT ? 1 : idle,.target=target};
    if(shot)m.power=s->records[(shot-1)&3].power;
    if(!message_ok(&m))return;
    bool new_release=kind==LINK_STATE && shot && shot!=game.shot;
    if(kind==LINK_STATE){
        if(shot!=game.shot)game.plant=shot?release_key(s):0;
        m.target=game.plant;
        if(trace && shot!=game.shot)host->log("[gb-link] plant slot=%u shot=%u key=%u\n",i,shot,game.plant);
        if(trace && shot!=game.shot)host->log("[gb-link] sent slot=%u shot=%u motion=%u\n",i,shot,m.power.motion);
        game.last=now;game.shot=shot;game.idle=idle;
    }
    send_aux(&m,sizeof m);
    if(new_release){
        PlantOrigin origin=bow_origin(s);
        if(!origin_ok(origin,m.target))return;
        memcpy(&m.power,&origin,sizeof origin);
        m.kind=LINK_ORIGIN;m.sequence=++game.seq;
        send_aux(&m,sizeof m);
    }
}
static bool shared_impact(const RemoteShot *a,uint32_t actor,unsigned area){
    return area && area<255 && area_of(game.actor)==area && area_of(actor)==area &&
           (!a->confirmed || a->contact_area==area) &&
           (!a->placement.point.version || a->placement.point.area==area);
}
static bool target_here(unsigned target,unsigned area){
    uint32_t mgr=word(0x1a51fe0);
    if(!mgr)return false;
    for(unsigned k=0;k<10;k++){
        uint32_t e=word(mgr+28+4*k);
        if(!e || area_of(e)!=area || (word(e+0xb5f7)&255))continue;
        uint32_t info=word(e+0x1428);
        if(info && (word(info+0x1b6)&65535)==target)return true;
    }
    return false;
}
static void trace_flash(const char *kind,unsigned i,const RemoteShot *a,unsigned area,uint64_t now){
    if(trace)host->log("[gb-fx] %s slot=%u shot=%u contact=%u observer=%u shooter=%u target_area=%u at=%llu\n",
        kind,i,a->owner?a->owner:a->number,a->contact_area,area_of(game.actor),area_of(actor_at(i)),area,now);
}
// Confirm identity and proximity against the live local monster. Current
// peers display the actual contact in world space, even if the monster moved.
static bool monster_origin(uint32_t enemy,unsigned target,float pos[3]){
    if(!enemy || (word(enemy+0xb5f7)&255))return false;
    uint32_t info=word(enemy+0x1428);
    if(!info || (word(info+0x1b6)&65535)!=target || !guest(enemy+64,pos,12))return false;
    for(int k=0;k<3;k++)if(!(fabsf(pos[k])<1000000.f))return false;
    return true;
}
static void publish_point(unsigned shot,unsigned target,uint32_t enemy,uint32_t spark){
    uint32_t mgr=word(0x1a51fe0);
    float origin[3],hit[3];
    if(!mgr || !monster_origin(enemy,target,origin) || !guest(spark,hit,12))return;
    ImpactPoint point={.version=1,.area=area_of(enemy),.species=word(enemy+0xb5f4)&65535};
    while(point.index<10 && word(mgr+28+4*point.index)!=enemy)point.index++;
    if(point.index==10 || area_of(game.actor)!=point.area)return;
    for(int k=0;k<3;k++){
        float delta=hit[k]-origin[k];
        if(!(fabsf(delta)<=1024.f))return;
        point.delta[k]=(int16_t)roundf(delta*4.f);
    }
    ShotMessage m={.magic=SHOT_MAGIC,.quest=game.quest,.session=game.session,.sequence=++game.seq,
        .shot=shot,.slot=game.me,.family=family_of(game.me),.kind=LINK_WORLD,.idle=point.area,
        .target=target|((uint32_t)point.species<<14)|((uint32_t)point.index<<28)};
    memcpy(&m.power,hit,sizeof hit);
    if(!message_ok(&m))return;
    send_aux(&m,sizeof m);
    if(trace)host->log("[gb-coordinate] local slot=%u shot=%u target=%u area=%u xyz=%.9g,%.9g,%.9g\n",
        game.me,shot,target,point.area,hit[0],hit[1],hit[2]);
    if(trace)host->log("[gb-link] point slot=%u shot=%u area=%u index=%u species=%u offset=%d,%d,%d\n",
        game.me,shot,point.area,point.index,point.species,point.delta[0],point.delta[1],point.delta[2]);
}
static bool place_impact(const RemoteShot *a,uint32_t actor,uint64_t now,float pos[3]){
    const ImpactPoint *p=&a->placement.point;
    // Ordered contact data can arrive before the observer's native projectile.
    // A pending point is usable only once both exist. Repeated state messages
    // must never move this deadline. Binding still enforces the queue lifetime.
    uint64_t ready=a->placement.received;
    if(a->launched_at>ready)ready=a->launched_at;
    if(!a->owner || !a->confirmed || a->consumed || !p->version ||
       now<ready || now-ready>=1200 ||
       !shared_impact(a,actor,p->area))return false;
    uint32_t mgr=word(0x1a51fe0);
    if(!mgr)return false;
    uint32_t enemy=word(mgr+28+4*p->index);
    if(!monster_origin(enemy,a->target,pos) || area_of(enemy)!=p->area ||
       (word(enemy+0xb5f4)&65535)!=p->species)return false;
    if(p->version==2){
        for(int k=0;k<3;k++)
            if(!(fabsf(pos[k]-a->placement.world[k])<=1024.f))return false;
        memcpy(pos,a->placement.world,12);
    }else for(int k=0;k<3;k++)pos[k]+=p->delta[k]*.25f;
    return true;
}
static void reconcile(unsigned i,uint64_t now){
    Bow *s=bow(i);Source *from=sources+i;
    if(i==game.me || !recent(from,now) || from->actor!=s->actor || !family_of(i))return;
    for(unsigned j=0;j<4;j++){
        RemoteShot *a=from->ring+j;
        if(!a->power.motion || a->applied || !a->number || a->number>s->count || s->count-a->number>=4)continue;
        Record *row=s->records+j;
        if(!row->shell)continue;
        if(trace)host->log("[gb-link] apply slot=%u shot=%u predicted=%u shooter=%u at=%llu\n",
                           i,a->owner?a->owner:a->number,row->power.motion,a->power.motion,now);
        row->power=a->power;
        if(a->number==s->count && s->phase==4 && s->launched){
            s->release=a->power;s->recovery=a->power.recovery;
        }
        a->applied=true;
    }
}
// The engine's guest-call convention clobbers volatile registers. Preserve the
// complete guest context, including VFP registers, across presentation calls.
static void show_late(Cpu *c,uint32_t actor,const float point[3]){
    Cpu saved=*c;
    uint32_t scratch=(c->r[13]-32)&~15u;
    if(scratch<0x200000||scratch>=0xefffffe0)return;
    memcpy((void*)(uintptr_t)(0x10000000000ull+scratch),point,12);
    c->r[13]=scratch;c->r[0]=actor;c->r[1]=2801;c->r[2]=scratch;invoke(c,GB_BASE+native_map->dirt);
    *c=saved;
    c->r[13]=scratch;c->r[0]=actor;c->r[1]=6;c->r[2]=scratch;invoke(c,GB_BASE+native_map->sound);
    *c=saved;
}
// A release can overtake the preceding arrow or just its own draw. Always
// require the next owner ID and a different, independently observed plant.
static PendingShot *backlogged(Bow *b,Source *s,uint64_t now){
    if(!s->keyed || !s->cursor || !b->count || s->bound!=b->count ||
       s->count!=b->count || !recent(s,now) || s->actor!=b->actor ||
       s->latest<=s->cursor || s->replayed>s->cursor)return NULL;
    RemoteShot *last=by_owner(s,s->cursor);
    PendingShot *p=&s->pending[(s->cursor+1)%LINK_AHEAD];
    if(!last || last->number!=b->count || !last->plant || !last->launched_at ||
       p->number!=s->cursor+1 || p->plant==last->plant || !origin_ok(p->origin,p->plant) ||
       now<last->launched_at || now<p->queued || now-p->queued>=LINK_WAIT)return NULL;
    if(p->queued>last->launched_at){
        // Only the current native draw can consume a release that arrived
        // between plants. Never start/retry a pose from this message. The
        // previous launch can be arbitrarily old after a long knockback.
        if(b->phase!=2 || s->drawing!=p->plant || s->before_draw<p->number ||
           s->released==p->number)return NULL;
    }else if(now-last->launched_at>=12000)return NULL;
    return p;
}
static bool same_pose(PlantOrigin a,PlantOrigin b){
    return close_plant(a,b) && a.x==b.x && a.z==b.z;
}
// A compressed replant can leave just a transition from the previous
// recovery to aimed idle at the next known position. Retry the native draw
// only at that pose. No packet writes a position, heading, shell or hit.
static void retry_replant(Cpu *c,unsigned i,Bow *b,Source *s,uint64_t now){
    if(i==game.me || b->phase || !b->actor || s->landing_request ||
       s->retried_plant>s->cursor)return;
    PendingShot *p=backlogged(b,s,now);
    if(!p || now-by_owner(s,s->cursor)->launched_at>=3000 ||
       !b->records[(b->count-1)&3].shell)return;
    uint32_t h=b->actor;
    if((word(h+0x2506)&65535)!=16 || (word(h+0x250a)&65535)!=12 ||
       !(word(h+0x13d6)&65535) || (word(h+0x2505)&255)==2 || !word(h+0x114c) ||
       (word(h+0x1410)&65535)>=40 || area_of(h)!=area_of(game.actor))return;
    float pos[3];
    if(!guest(h+64,pos,sizeof pos))return;
    PlantOrigin pose={pos[0],pos[2],(uint16_t)word(h+0xfec),(uint8_t)area_of(h),1};
    if(!same_pose(pose,p->origin) || release_key(b)!=by_owner(s,s->cursor)->plant)return;
    s->retried_plant=p->number;
    Cpu saved=*c;
    c->r[0]=h;c->r[1]=16;c->r[2]=2;c->r[3]=0;
    invoke(c,SET_ACTION);*c=saved;
    if(trace)host->log("[gb-link] replant slot=%u shot=%u phase=%u\n",i,s->retried_plant,b->phase);
}
// A replicated monster reaction can overtake the last frames of a remote draw.
// Let the native tick complete an existing plant on its owner's actual release.
static void sync_draw(unsigned i,Bow *b,Source *s,uint64_t now){
    if(i==game.me || !b->actor || b->actor!=s->actor || !recent(s,now))return;
    if(!b->phase || b->phase>3 || b->launched ||
       (word(b->actor+0x2506)&65535)!=16 || (word(b->actor+0x250a)&65535)!=2){
        s->drawing=0;return;
    }
    uint32_t key=release_key(b);
    PendingShot *early=backlogged(b,s,now);
    if(early && early->plant==key && same_pose(bow_origin(b),early->origin) &&
       (b->phase>=2 || s->retried_plant==early->number) &&
       (word(b->actor+0x13d6)&65535) && (word(b->actor+0x2505)&255)!=2){
        s->drawing=key;s->before_draw=s->cursor;
        s->replayed=s->released=early->number;
        b->phase=3;b->tick=0;b->queued_release=1;
        if(trace)host->log("[gb-link] backlog slot=%u shot=%u waited=%llu\n",
                           i,early->number,now-early->queued);
        return;
    }
    if(!key || s->drawing!=key){
        s->drawing=key;s->before_draw=s->latest;s->released=0;
        return;
    }
    if(!s->keyed || !s->latest || s->latest<=s->before_draw || s->latest<=s->cursor ||
       s->released==s->latest || b->phase==1)return;
    PendingShot *p=&s->pending[s->latest%LINK_AHEAD];
    if(p->number!=s->latest || now<p->queued || now-p->queued>=1200 ||
       !(word(b->actor+0x13d6)&65535) || (word(b->actor+0x2505)&255)==2)return;
    // Local ticks can lag behind real time. Once the owner has released,
    // an observed, matching draw need not reach tick 60 on a slow observer.
    // Retain the old guard for peers that only supply a hash.
    bool close=p->origin.version && close_plant(bow_origin(b),p->origin);
    if(p->plant!=key && !(close && s->before_draw==s->cursor && p->number==s->cursor+1))return;
    if(b->phase==2 && b->tick<60 && !close)return;
    if(trace)host->log("[gb-link] catchup slot=%u shot=%u tick=%u key=%u\n",
                       i,p->number,b->tick,key);
    s->released=p->number;
    if(b->phase==2){b->phase=3;b->tick=0;}
    b->queued_release=1;
}
// A remote 16:2 can arrive during 16:22, when the ground draw is still
// forbidden. Retry that specific native input once on the first grounded
// idle. Neither a state packet nor a confirmation can arm this path.
static void retry_landing(Cpu *c,unsigned i,Bow *b,Source *s,uint64_t now){
    if(!s->landing_request)return;
    uint32_t h=b->actor,group=word(h+0x2506)&65535,action=word(h+0x250a)&65535;
    bool valid=i!=game.me && recent(s,now) && s->actor==h && s->quest==game.quest &&
        s->family==family_of(i) && now>=s->landing_request && now-s->landing_request<1200 &&
        !b->phase && b->count==s->landing_count && s->latest==s->cursor &&
        s->landing_area==area_of(h) && (word(h+0x13d6)&65535);
    if(valid && group==16 && action==22)return;
    s->landing_request=0;
    if(!valid || group!=1 || action || (word(h+0x2505)&255)==2)return;
    Cpu saved=*c;
    c->r[0]=h;c->r[1]=16;c->r[2]=2;c->r[3]=0;
    invoke(c,SET_ACTION);*c=saved;
    if(trace)host->log("[gb-link] landing retry slot=%u after=%u phase=%u\n",i,b->count,b->phase);
}
static void update_bow(Cpu *c){
    uint32_t h=c->r[0];
    if(h && game.session && active() && h!=game.actor){
        uint64_t at=GetTickCount64();
        if(session(at)){
            for(unsigned i=0;i<4;i++)
                if(i!=game.me && actor_at(i)==h && family_of(i)){
                    retry_landing(c,i,bow(i),sources+i,at);
                    retry_replant(c,i,bow(i),sources+i,at);
                    sync_draw(i,bow(i),sources+i,at);
                    pivot_update(h,i,false,at);
                }
        }
    }
    uint32_t gc=word(0x1a8ca48),mgr=word(0x1a85b58);
    unsigned self=gc ? word(gc+48) : 4;
    if(h && mgr && self<4 && word(mgr+28+4*self)==h)pivot_update(h,self,true,0);
    next_handler(c,UPDATE);
    if(!active()){game.session=0;transit_clear();return;}
    uint64_t now=GetTickCount64();
    if(!session(now)){transit_clear();return;}
    if(h==game.actor){hp_tick(now);transit_tick(now);}
    for(unsigned i=0;i<4;i++){
        if(!h||actor_at(i)!=h||!family_of(i))continue;
        Bow *s=bow(i);
        if(i==game.me){
            // The final turn precedes the release on the same ordered channel.
            publish_aim(i,s,now);
            publish(LINK_STATE,s->count,0,now);
            return;
        }
        Source *from=sources+i;
        if(!recent(from,now)||from->actor!=h)return;
        reconcile(i,now);
        for(unsigned k=0;k<4;k++){
            RemoteShot *a=from->ring+k;
            if(!a->number || s->count-a->number>=4 || a->consumed || !a->confirmed)continue;
            float point[3];
            if(place_impact(a,h,now,point) && admit_flash(a,a->target)){
                trace_flash("anchored",i,a,a->placement.point.area,now);
                s->sounded|=1u<<k;
                show_late(c,h,point);
                if(trace)host->log("[gb-coordinate] remote slot=%u shot=%u target=%u area=%u xyz=%.9g,%.9g,%.9g\n",
                    i,a->owner,a->target,a->placement.point.area,point[0],point[1],point[2]);
                if(trace)host->log("[gb-link] anchored impact slot=%u shot=%u target=%u at=%llu\n",
                                    i,a->owner,a->target,now);
            }else if(!a->placement.exact && !a->placement.point.version && a->predicted && now-a->prediction_time<1200 &&
               shared_impact(a,h,a->predicted_area) && target_here(a->predicted_target,a->predicted_area) &&
               admit_flash(a,a->predicted_target)){
                trace_flash("late",i,a,a->predicted_area,now);
                if(trace)host->log("[gb-link] late impact slot=%u shot=%u\n",i,a->owner?a->owner:a->number);
                show_late(c,h,a->point);
            }
        }
        if(needs_idle(from,s->count,s->phase,word(h+0x2506)&65535,word(h+0x250a)&65535,now)){
            Cpu saved=*c;
            c->r[0]=h;c->r[1]=1;c->r[2]=0;c->r[3]=0;
            invoke(c,SET_ACTION);*c=saved;
            if(trace)host->log("[gb-link] restore idle slot=%u shot=%u\n",i,s->count);
        }
        return;
    }
}
typedef struct { unsigned slot,number,target;uint32_t at,enemy; } Contact;
static __thread Contact *current;
static bool identify(Cpu *c,Contact *hit,uint64_t now){
    uint32_t at=c->r[1],enemy=c->r[2];
    if(!at || !enemy || !(word(at+16)&255) || (word(at+0x6d)&65535)!=1 ||
       word(word(at+12))!=0x1961870)return false;
    uint32_t info=word(enemy+0x1428),shooter=word(at+0x70);
    if(!info || !shooter || (word(info+0x1b6)&65535)>=10000 || !session(now))return false;
    for(unsigned i=0;i<4;i++){
        if(actor_at(i)!=shooter||!family_of(i))continue;
        Bow *s=bow(i);
        for(unsigned j=0;j<4 && j<s->count;j++){
            unsigned number=s->count-j,k=(number-1)&3;
            if(s->records[k].shell!=word(at+12))continue;
            if(i==game.me)publish(LINK_STATE,s->count,0,now);
            else{
                if(!recent(sources+i,now)||sources[i].actor!=shooter)return false;
                reconcile(i,now);
                RemoteShot *a=shot_entry(sources+i,number);
                if(a->placement.exact||a->consumed||!a->confirmed||a->target!=(word(info+0x1b6)&65535))s->sounded|=1u<<k;
            }
            *hit=(Contact){i,number,word(info+0x1b6)&65535,at,enemy};
            return true;
        }
    }
    return false;
}
static void on_hit(Cpu *c){
    Contact hit,*prior=current;
    current=active() && identify(c,&hit,GetTickCount64()) ? &hit : NULL;
    next_handler(c,HIT_TEST);
    current=prior;
}
// Only the cosmetic spark routine at the large-monster call site is gated.
// The surrounding function still computes damage and the port still reconciles it.
static void on_spark(Cpu *c){
    Contact *h=current;
    // GU dispatches hunter attacks through several call sites. Match the
    // scoped Greatarrow attack across all of them.
    if(h && c->r[1]==h->at){
        uint64_t now=GetTickCount64();
        if(h->slot==game.me){
            publish(LINK_CONTACT,h->number,h->target,now);
            publish_point(h->number,h->target,h->enemy,c->r[2]);
            if(trace)host->log("[gb-link] local impact slot=%u shot=%u target=%u\n",h->slot,h->number,h->target);
        }else{
            RemoteShot *a=shot_entry(sources+h->slot,h->number);
            unsigned area=area_of(h->enemy);
            if(!shared_impact(a,actor_at(h->slot),area)){
                trace_flash("outside",h->slot,a,area,now);
                return;
            }
            // Defer to the same verified effect path for both early and
            // late confirmations. Never consume a locally predicted point.
            if(a->placement.exact || !admit_flash(a,h->target)){
                if(!a->consumed && guest(c->r[2],a->point,12)){
                    a->predicted_area=area;
                    a->predicted=true;a->predicted_target=h->target;a->prediction_time=now;
                }
                if(trace)host->log("[gb-link] withheld impact slot=%u shot=%u target=%u\n",h->slot,h->number,h->target);
                return;
            }
            trace_flash("native",h->slot,a,area,now);
            if(trace)host->log("[gb-link] matched impact slot=%u shot=%u\n",h->slot,a->owner?a->owner:h->number);
        }
    }
    next_handler(c,SPARK);
}
// GU can deliver the next 16:2 while an observer is still recovering.
// The native Greatbow handler translates that request to aimed idle (16:12)
// and never creates the arrow. Finish only the observer's old recovery at
// the existing action boundary. Only a native action can arm a landing retry.
static void commit_action(Cpu *c){
    uint32_t h=c->r[0];
    if(c->r[1]==16 && c->r[2]==2 && h && game.session && active() &&
       word(0x1a85b58)==game.mgr && word(word(0x1a8ca48)+48)==game.me &&
       actor_at(game.me)==game.actor && quest_number()==game.quest){
        for(unsigned i=0;i<4;i++){
            if(i==game.me || actor_at(i)!=h)continue;
            Bow *b=bow(i);
            Source *s=sources+i;
            if(!b->phase && b->count && b->records[(b->count-1)&3].shell &&
               (word(h+0x2506)&65535)==16 && (word(h+0x250a)&65535)==22 &&
               (word(h+0x2505)&255)==2 && (word(h+0x13d6)&65535) &&
               s->actor==h && s->quest==game.quest && s->family && s->family==family_of(i) &&
               recent(s,GetTickCount64()) && s->keyed && s->latest==s->cursor && s->bound==b->count){
                uint32_t count=b->count,area=area_of(h);
                next_handler(c,COMMIT_ACTION);
                if(!b->phase && b->count==count && !s->landing_request && area && area<255){
                    s->landing_count=count;s->landing_area=area;s->landing_request=GetTickCount64();
                }
                return;
            }
            if(b->phase!=4 || !b->launched || !b->count || !b->records[(b->count-1)&3].shell ||
               !recent(s,GetTickCount64()) || s->actor!=h || s->quest!=game.quest ||
               !s->family || s->family!=family_of(i) || !(word(h+0x13d6)&65535) ||
               (word(h+0x2505)&255)==2 || (word(h+0x2506)&65535)>=64)break;
            uint32_t tick=b->tick;
            b->phase=b->tick=0;
            next_handler(c,COMMIT_ACTION);
            if(!b->phase && b->actor==h){b->phase=4;b->tick=tick;}
            if(trace)host->log("[gb-link] overlap slot=%u after=%u tick=%u phase=%u\n",
                               i,b->count,tick,b->phase);
            return;
        }
    }
    next_handler(c,COMMIT_ACTION);
}
// GU's Bow projectile adds a random lateral impulse and random drag in
// flight. The seed belongs to a local shell, not to the replicated release.
// Select the central sample for these two rolls only. Don't change the
// game's seed, global RNG, time step, speed bonuses or hit routine.
enum { FLIGHT_ROLL=0x67c738 };
// Match gb_family() and ff_greatbow_arrow() in the supported native build.
// An observer can spawn a lower-charge Bow shell at 30 Hz. Never infer
// the Greatarrow tier from that local roll. Use the equipment and the
// effect saved in this exact release slot, even across rapid replants.
static float nominal_speed(unsigned gear,unsigned effect){
    if(!gear || gear>55 || (effect>=71 && effect<74))return 0; // Heavenfall
    if(effect>=74 && effect<77)return 48.f; // Siegebreaker
    if(gear>=26 && gear<=46)gear-=25; // final evolutions
    switch(gear){
        case 11:return 120.f; // Valstrax
        case 20:return 90.f;  // Kirin
        case 53:case 54:return 75.f; // Vespersting and Gilded Sting
        default:return 60.f;
    }
}
static bool central_speed(float v[3],unsigned gear,unsigned effect){
    float nominal=nominal_speed(gear,effect);
    float speed=sqrtf(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]);
    if(!nominal || !isfinite(speed) || fabsf(v[1])>=.95f*speed ||
       speed<.70f*nominal || speed>1.15f*nominal)return false;
    float factor=nominal/speed;
    for(unsigned axis=0;axis<3;axis++)v[axis]*=factor;
    return true;
}
// Sample the 60 Hz trajectory by horizontal range. GU normally applies
// gravity to the entire frame crossing the threshold. A variable frame
// length then changes every subsequent height. The initial speed roll also
// affects GU's per-shell gravity, even after launch speed is normalized.
typedef struct {
    uint32_t session,actor,number,shell,slot;
    float start[3],launch[3];
    bool valid;
} FlightId;
static FlightId initialized[4][4];
static __thread FlightId *integrating;
enum { MOVE_STRAIGHT=0x739efc, MOVE_FALLING=0x739f4c };

static bool height_at(const FlightId *id,const float xyz[3],float *height,float *vy){
    const double vx=id->launch[0], vz=id->launch[2], up=id->launch[1];
    double horizontal=hypot(vx,vz);
    if(!(horizontal>=1.))return false;
    double dx=(double)xyz[0]-id->start[0],dz=(double)xyz[2]-id->start[2];
    double range=(dx*vx+dz*vz)/horizontal;
    if(!(range>=0 && range<50000) || !(fabs(dx*vz-dz*vx)<horizontal*2.))return false;
    // The central drag roll removes 0.0001523 of horizontal speed per
    // reference tick. Invert the geometric distance sum, then integrate
    // the matching lift. Keep the four-tick flat interval and the nominal
    // 0.48 downward acceleration of the standard Greatarrow.
    const double drag=.0001523, retain=1.-drag;
    double fraction=range*drag/(horizontal*retain);
    if(!(fraction<1.))return false;
    double t=log1p(-fraction)/log1p(-drag),fall=fmax(0.,t-4.);
    double lift=.0017367*hypot(horizontal,up);
    double y=id->start[1]+up*t+lift*(t-retain*fraction/drag)/drag-.24*fall*fall;
    double speed=up+lift*fraction/drag-.48*fall;
    if(!(fabs(y)<1000000. && fabs(speed)<1000.))return false;
    *height=(float)y; *vy=(float)speed;
    return true;
}
static void start_flight(unsigned i,unsigned n,uint32_t h,uint32_t shell,unsigned bucket){
    FlightId *id=&initialized[i][(n-1)&3];
    if(id->session!=game.session || id->actor!=h || id->number!=n || id->shell!=shell){
        *id=(FlightId){.session=game.session,.actor=h,.number=n,.shell=shell,.slot=i};
        if(bucket<=4 && guest(shell+0x1010,id->launch,12) &&
           guest(shell+64,id->start,12) && central_speed(id->launch,family_of(i),bow(i)->ammo[(n-1)&3].effect)){
            memcpy((void*)(uintptr_t)(0x10000000000ull+shell+0x1010),id->launch,12);
            id->valid=true;
        }
    }
    if(id->valid)integrating=id;
}
// Only the verified Greatarrow drag callback arms the next integration.
// Let GU advance X/Z and its simulation clock. Finalize Y before GU
// computes the arrow orientation and passes the segment to collision.
static void move_arrow(Cpu *c,uint32_t address){
    FlightId *id=integrating;
    uint32_t shell=c->r[0];
    if(!id || id->shell!=shell){next_handler(c,address);return;}
    integrating=NULL;
    next_handler(c,address);
    float p[3],y,vy;
    if(!id->valid || id->session!=game.session || !active() ||
       !guest(shell+64,p,12) || !height_at(id,p,&y,&vy)){
        id->valid=false;
        return;
    }
    memcpy((void*)(uintptr_t)(0x10000000000ull+shell+0x44),&y,4);
    memcpy((void*)(uintptr_t)(0x10000000000ull+shell+0x1014),&vy,4);
    if(trace)host->log("[gb-height] slot=%u native=%u xyz=%.9g,%.9g,%.9g dy=%.9g\n",
        id->slot,id->number,p[0],y,p[2],y-p[1]);
}
static void straight_step(Cpu *c){move_arrow(c,MOVE_STRAIGHT);}
static void falling_step(Cpu *c){move_arrow(c,MOVE_FALLING);}
static void flight_roll(Cpu *c){
    uint32_t shell=c->r[0],factor=c->r[3],bucket=c->r[2];
    integrating=NULL;
    next_handler(c,FLIGHT_ROLL);
    if((factor!=0x3045 && factor!=0x147f) || !game.session || !shell ||
       !active() || word(shell)!=0x1961870)return;
    uint32_t info=word(shell+0x136c);
    if(!info)return;
    uint32_t h=word(info+12);
    for(unsigned i=0;i<4 && h;i++){
        if(actor_at(i)!=h || !family_of(i))continue;
        Bow *b=bow(i);
        for(unsigned j=0;j<4 && j<b->count;j++){
            unsigned n=b->count-j;
            if(b->records[(n-1)&3].shell!=shell)continue;
            // A nonzero high bit skips lateral deflection. The low 14 bits
            // of the drag sample are scaled by 4/64000 by the native routine.
            c->r[0]=factor==0x3045 ? 0x8000 : 8000;
            if(factor==0x147f)start_flight(i,n,h,shell,bucket);
            if(trace && factor==0x147f){
                float xyz[3],v[3];
                if(guest(shell+64,xyz,12) && guest(shell+0x1010,v,12))
                    host->log("[gb-flight] slot=%u native=%u step=%u xyz=%.9g,%.9g,%.9g v=%.9g,%.9g,%.9g\n",
                        i,n,bucket,xyz[0],xyz[1],xyz[2],v[0],v[1],v[2]);
            }
            return;
        }
        return;
    }
}
static void init_link(void){
    init_next();
    linked=outer(MOVE_STRAIGHT,add_handler("greatbow:straight",straight_step)) &&
           outer(MOVE_FALLING,add_handler("greatbow:falling",falling_step)) &&
           outer(FLIGHT_ROLL,add_handler("greatbow:flight",flight_roll)) &&
           outer(UPDATE,add_handler("greatbow:update",update_bow)) &&
           outer(HIT_TEST,add_handler("greatbow:hit",on_hit)) &&
           outer(SPARK,add_handler("greatbow:spark",on_spark)) &&
           outer(COMMIT_ACTION,add_handler("greatbow:commit",commit_action));
    bool aim=outer(ATTACH_PART,add_handler("greatbow:attach",pivot_attachment));
    host->log("[gb-pivot] attach=%d\n",aim);
    host->log("[gb-link] callbacks=%d\n",linked);
}
static bool file_matches(const char *path,const char *expected){
    FILE *file=fopen(path,"rb");
    if(!file)return false;
    BCRYPT_ALG_HANDLE alg=NULL;
    BCRYPT_HASH_HANDLE hash=NULL;
    uint8_t buffer[32768],digest[32];
    char hex[65];
    bool ok=!BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,NULL,0) &&
            !BCryptCreateHash(alg,&hash,NULL,0,NULL,0,0);
    size_t n;
    while(ok && (n=fread(buffer,1,sizeof buffer,file)))
        ok=!BCryptHashData(hash,buffer,(ULONG)n,0);
    ok=ok && !ferror(file) && !BCryptFinishHash(hash,digest,32,0);
    fclose(file);
    if(hash)BCryptDestroyHash(hash);
    if(alg)BCryptCloseAlgorithmProvider(alg,0);
    if(!ok)return false;
    for(int k=0;k<32;k++)snprintf(hex+2*k,3,"%02x",digest[k]);
    return !strcmp(hex,expected);
}
static bool link_build(HMODULE exe){
    char path[2048];const char *data=getenv("MHGU_DATA_DIR");
    DWORD n=GetModuleFileNameA(exe,path,sizeof path);
    if(!data||!n||n>=sizeof path-20||!file_matches(path,"4870d49c44e13779618207fd67993d04ce104b30b813cea3758a57a1f6e00941"))return false;
    char *leaf=strrchr(path,'\\');
    if(!leaf)return false;
    strcpy(leaf+1,"mhgugame.dll");
    if(!file_matches(path,"44ccf0dfea931f9e24eb76b77e6c44a88593ea157b84e2202488812c70b9bfef"))return false;
    return snprintf(path,sizeof path,"%s/exefs/main",data)<(int)sizeof path &&
        file_matches(path,"b3935415499549adaf4c0e89822831daa175cfd456a7990791c79be3997645ef");
}
static bool prepare_link(HMODULE exe){
    if(!link_build(exe)){
        host->log("[gb-link] unsupported game files, keeping local HUD only\n");
        return true;
    }
#define GET(dst,sym) if(!(dst=(void*)GetProcAddress(exe,#sym)))return false
    GET(add_handler,hle_register);GET(outer,fnhook_set_outer);GET(next_handler,fnhook_call_next);
    GET(invoke,guest_call);GET(up,ldn_net_up);GET(cross,ldn_crossplay);
    GET(compensated,config_live_lag_compensation);GET(send_aux,ldn_send_aux);
    GET(hosting,ldn_hosting);
#undef GET
    return prepare_transit(exe) &&
           MH_CreateHook((void*)GetProcAddress(exe,"hpscale_aux_received"),(void*)receive_aux,(void**)&aux_next)==MH_OK &&
           MH_CreateHook((void*)GetProcAddress(exe,"emsync_init"),(void*)init_link,(void**)&init_next)==MH_OK;
}
