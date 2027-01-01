// SPDX-License-Identifier: GPL-3.0-or-later
#include "greatbow.h"
#include "greatbow_balance.h"
#include <stdint.h>
extern uintptr_t ff_main_base;
#define FIELD(t,p,o) (*(t *)((uintptr_t)(p)+(o)))

typedef struct {
    uintptr_t hunter;
    GBHunter cycle;
    float remainder, anchor[3], rotation[4];
    unsigned pending_release, grip_set;
    float grip[3], ground_height, contact[3];
    unsigned landing_draw, shot_index, vault_after_shot, arrow_launched;
    float rebound_window;
    GBRelease release;
    struct { uintptr_t shell; GBRelease release; } shots[4];
    unsigned dust_pending, string_driven, wake_tick;
    float vault_armor;
    unsigned landing_yaw; /* yaw + 1, zero means no stick input this vault */
    unsigned melee, braced, step, plant_yaw;
    float brace_left;
    unsigned loaded;
    struct GBAmmo { unsigned coating,spent; float x,z; unsigned effect; } ammo[4];
    float opportunity;
    unsigned technique, brewed, riposte, air_strike;
    unsigned art, stake, serial;
    uint16_t meter_before_hit[3], art_hit;
    uintptr_t victim, record, sky;
    float delay, flight, rise, impact[3];
    float link_left;
    /* Keep the existing four-byte slot and network/feedback offsets. */
    uint8_t follow_move, perfect_brace, replant, draw_guard_used;
    unsigned sounded_slots; /* One impact sound per live shell slot. */
} BowState;
enum { NONE, STEADY, VALOR_STANCE, SUPPORT, COUNTER, ART_CHARGE };
static BowState hunters[4];
static const float arrow_scale=1.f;
/* Counters are available to the isolated hunt recorder. */
volatile uintptr_t gb_dust_effect;
volatile unsigned gb_draws, gb_releases, gb_aborts, gb_contacts, gb_poison;
volatile unsigned gb_armored_hits;
/* Isolated recorder: perfect count, extra blocks, last timing in 60 Hz
   frames, stamina before/after credit in GU units, first reaction ID. */
volatile unsigned gb_perfect[6];
__attribute__((section(".gb_record"))) volatile unsigned gb_last_attack, gb_last_power, gb_last_motion;

/* Starts 0..2, contacts 3..5, brace, resisted reaction, recoil,
   stick heading, melee link, shot link, refund, roar, wind, late pressure. */
__attribute__((section(".gb_record"))) volatile unsigned gb_moves[16];
__attribute__((section(".gb_record"))) volatile unsigned gb_ammo[12];

/* Steady, Art credit, recoil start/hit, manual vault, air start/hit,
   perfect dodge, counter, stance, Valor primed/fired, brew, load, burst, recipients. */
__attribute__((section(".gb_record"))) volatile unsigned gb_style[16];
/* Activations, launches, contacts, detonations and flight telemetry. */
__attribute__((section(".gb_record"))) volatile unsigned gb_arts[20];
enum { HEAVENFALL=71, SIEGEBREAKER=74, DRAGONSTAKE=77, ART_END=80 };

/* GU packs the zero-based level into bits 5..9. Named evolutions
   start a new equipment row at level zero. No extra save flags. */
int ff_gb_art_allowed(uintptr_t info,unsigned art) {
    if (!info) return 0;
    unsigned bits=FIELD(uint16_t,info,28);
    if ((bits&31)!=26) return 0;
    if (art==191) return 1; /* Ironroot */
    unsigned id=FIELD(uint16_t,info,30);
    if (id-1>=GB_LAST || art-HEAVENFALL>=ART_END-HEAVENFALL) return 0;
    unsigned tier=(bits>>5)&31;
    if (!gb_three_ranks(id)) {
        if (tier) return 0;
        tier=id==GB_CHITINWEAVE ? 0 : id==GB_RAZORWEAVE ? 1 : 2;
    }
    return tier<3 && (art-HEAVENFALL)%3<=tier;
}

static unsigned style_of(uintptr_t h) {
    return FIELD(uint8_t,FIELD(uintptr_t,h,0x13c4),0x4d9);
}

static BowState *equipped(uintptr_t hunter) {
    uintptr_t mgr=FIELD(uintptr_t,ff_main_base,0x1885b58);
    if (!mgr || !hunter) return 0;
    for (unsigned i=0;i<4;i++) {
        if (FIELD(uintptr_t,mgr,28+4*i)!=hunter) continue;
        BowState *s=hunters+i;
        uintptr_t info=FIELD(uintptr_t,hunter,0x13c4);
        if (!info || (FIELD(uint16_t,info,28)&31)!=26 || (unsigned)(FIELD(uint16_t,info,30)-1)>=GB_LAST) {
            s->hunter=0;
            return 0;
        }
        if (s->hunter!=hunter) {
            volatile unsigned char *bytes=(volatile unsigned char *)s;
            for (unsigned j=0;j<sizeof(*s);j++) bytes[j]=0;
            s->hunter=hunter;
        }
        return s;
    }
    return 0;
}

/* Queried at the movement commit, before GU adds the displacement both
 * to the actor and to every posed joint. Forced reactions end the lock. */
int ff_greatbow_root_locked(uintptr_t hunter) {
    BowState *s=equipped(hunter);
    return s && s->cycle.phase>=GB_PLANT && s->cycle.phase<=GB_READY &&
        FIELD(uint16_t,hunter,0x2506)==16 && FIELD(uint16_t,hunter,0x250a)==2;
}

static void ground_effect(uintptr_t hunter,unsigned id,const float *pos) {
    uintptr_t pel=FIELD(uintptr_t,hunter,0x3304);
    if (pel) {
        uint8_t request[256] __attribute__((aligned(16)));
        typedef void (*RequestOp)(void *);
        typedef void *(*Post)(uintptr_t,uintptr_t,unsigned,unsigned,void *,void *);
        ((RequestOp)(ff_main_base+0x40b10))(request);
        FIELD(unsigned,request,0x1c)|=1;
        FIELD(unsigned,request,0x14)|=0x80000;
        FIELD(unsigned,request,0x6c)=3; /* GU's ordinary soil particles. */
        FIELD(uintptr_t,request,4)=hunter;
        FIELD(uint8_t,request,12)=FIELD(uint8_t,hunter,0x255c);
        for (unsigned k=0;k<3;k++) FIELD(float,request,0xc0+4*k)=pos[k];
        FIELD(float,request,0xcc)=0;
        uintptr_t effect=(uintptr_t)((Post)(ff_main_base+0x282548))(hunter,pel,1,id,request,0);
        if (id==2800) gb_dust_effect=effect;
        ((RequestOp)(ff_main_base+0x40b50))(request);
    }
}

/* Positional class-bank request, following the pinned GU sound queue used by
   the GPL Magnet Spike port (sound.c). Request 62 is the stock Bow charge cue. */
enum BowCue { CUE_STAKE, CUE_DRAW, CUE_FULL, CUE_OVER, CUE_BRACE, CUE_LOOSE, CUE_HIT, CUE_COUNT };
/* Existing GU w10_000 source requests for PTS events 523, 500..502,
   525, 526 and 549. Leave the regular Bow's bank and motion slots alone. */
volatile unsigned gb_cues[CUE_COUNT];
static void bow_sound(uintptr_t hunter,enum BowCue cue,const float *where) {
    static const unsigned char request[CUE_COUNT]={58,61,62,63,79,77,90};
    uintptr_t mgr=FIELD(uintptr_t,ff_main_base,0x1896f5c);
    uintptr_t bank=FIELD(uintptr_t,hunter,0x111c+0x170+4*4);
    if (!mgr || !bank) return;
    typedef int (*AreaLoaded)(uintptr_t,unsigned);
    if (((AreaLoaded)(ff_main_base+0x4df890))(mgr,FIELD(uint8_t,hunter,0x1054))!=1) return;
    for (unsigned i=0;i<64;i++) {
        uintptr_t q=mgr+0xec+i*0x24;
        if (FIELD(uint8_t,q,0)) continue;
        FIELD(uint32_t,q,0)=0x01080001;
        for (unsigned j=0;j<3;j++) FIELD(float,q,4+j*4)=where ? where[j] : FIELD(float,hunter,0x40+j*4);
        FIELD(uint32_t,q,0x10)=request[cue];
        FIELD(uintptr_t,q,0x14)=hunter;
        FIELD(uint32_t,q,0x18)=0;
        FIELD(uintptr_t,q,0x1c)=hunter;
        FIELD(uintptr_t,q,0x20)=bank;
        ((void (*)(uintptr_t))(ff_main_base+0x887648))(bank);
        ++gb_cues[cue];
        return;
    }
}

static void ready_sound(uintptr_t hunter) {
    bow_sound(hunter,CUE_FULL,0);
}

/* GU resolves the movement stick against the active gameplay camera. Commit
   the same yaw to the actor and its pose before capturing the planted root. */
static void face_stick(BowState *s, uintptr_t hunter, int landing) {
    if (!landing) s->landing_yaw=0;
    unsigned strength=FIELD(uint16_t,hunter,0x1410);
    if (strength>=(landing ? 50 : 40)) {
        unsigned yaw=((unsigned (*)(uintptr_t))(ff_main_base+0x27f5d0))(hunter);
        /* Feathering the stick in the forward cone trims the existing
           heading. Blend back to direct aim at the edge of either band. */
        if (!landing && strength<80) {
            unsigned facing=FIELD(uint16_t,hunter,0xfec);
            int delta=(int16_t)(yaw-facing);
            int angle=delta<0 ? -delta : delta;
            if (angle<8192) {
                int weight=(80-(int)strength)*(8192-angle);
                yaw=facing+delta-(int)((float)delta*weight*(.75f/(40.f*8192.f)));
            }
        }
        s->landing_yaw=(uint16_t)yaw+1u;
    }
    if (!s->landing_yaw) return;
    unsigned yaw=s->landing_yaw-1;
    if (!landing) { s->landing_yaw=0; ++gb_moves[9]; }
    FIELD(uint16_t,hunter,0xfec)=(uint16_t)yaw;
    FIELD(unsigned,hunter,0x14a0)=(uint16_t)yaw;
    float half_angle=(uint16_t)yaw*(3.14159265359f/65536.f);
    FIELD(float,hunter,0x50)=0.f;
    FIELD(float,hunter,0x54)=((float (*)(float))(ff_main_base+0x13efde8))(half_angle);
    FIELD(float,hunter,0x58)=0.f;
    FIELD(float,hunter,0x5c)=((float (*)(float))(ff_main_base+0x13efdf4))(half_angle);
}

/* GU's Castle Walls timer is set by the Art animation, after the meter
   is spent. Use that timer for expiry and cart cleanup. Both Arts have
   the same effect family, so the native menu permits only one at a time. */
static __attribute__((noinline)) int ironroot_active(uintptr_t hunter) {
    if (!(FIELD(float,hunter,0x27d0)>0)) return 0;
    uintptr_t info=FIELD(uintptr_t,hunter,0x13c4);
    for (unsigned i=0;i<3;i++)
        if (FIELD(uint16_t,info,0x240+2*i)==191) return 1;
    return 0;
}

static __attribute__((noinline)) unsigned weapon_family(uintptr_t hunter) {
    return gb_family(FIELD(uint16_t,FIELD(uintptr_t,hunter,0x13c4),30));
}

static __attribute__((noinline)) int exhausted(const BowState *s) {
    return gb_exhausted(s->cycle.ticks,FIELD(float,s->hunter,0x13e0),
                        FIELD(float,s->hunter,0x13e4));
}

enum { BASH, THRUST, STAKE, RECOIL_BASH };
/* Use GU's own timed, joint-relative hunter attacks. The additional HDP
   records and animation slots are paired in build_greatbow_moves.py. */
static int close_attack(uintptr_t h,unsigned move) {
    if (!FIELD(uintptr_t,h,0x3198) || !FIELD(uintptr_t,h,0x319c)) return 0;
    unsigned index=4+move;
    unsigned animation=move==RECOIL_BASH ? BASH : move;
    uintptr_t row=((uintptr_t (*)(uintptr_t,unsigned))(ff_main_base+0x2a8a88))(h,index);
    if (!row || FIELD(uint8_t,row,32)!=animation+2 ||
        FIELD(uint16_t,row,4)!=(move==RECOIL_BASH ? 40 : move==BASH ? 22 : move==THRUST ? 32 : 12)) return 0;
    unsigned slot=move==STAKE;
    uintptr_t at=h+0x3020+slot*0xb8;
    if (slot && FIELD(uint8_t,at,5)) return 0;
    if (!slot)
        ((void (*)(uintptr_t,unsigned,float,float))(ff_main_base+0x281998))(h,5250+animation,3.f,0.f);
    ((void (*)(uintptr_t,unsigned,unsigned,unsigned))(ff_main_base+0x2b7240))(h,slot,index,3);
    ++gb_moves[animation];
    return 1;
}

/* The engine can request an impact before this frame's weapon tick.
   Both paths consume the same button edge and the same once-per-plant flag. */
enum { BRACE_UNUSED, BRACE_ARMED, BRACE_FOLLOW, BRACE_SPENT };
/* Positive opportunity values count down in 60 Hz frames. This marker
   lasts for the accepted plant only and cannot collide with dt <= 8. */
#define GB_ROLL_PLANT (-16.f)
enum { BRACE_FRAMES=120, PERFECT_FRAMES=15,
#ifdef GB_TEST_HANDLING
       FOLLOW_FRAMES=54,
#else
       FOLLOW_FRAMES=36,
#endif
       REPLANT_TICKS=12, PERFECT_CREDIT=8, MIN_RECOVERY=12 };
static void start_brace(BowState *s,uintptr_t h) {
    if (s->braced || s->cycle.phase<GB_PLANT || s->cycle.phase>GB_READY ||
        FIELD(uint8_t,h,0x2505)==2 || !FIELD(uint16_t,h,0x13d6) ||
        !(FIELD(uint16_t,h,0x13f8)&0x80) || FIELD(float,h,0x13e0)<120.f) return;
    FIELD(float,h,0x13e0)-=120.f;
    s->braced=BRACE_ARMED;
    s->brace_left=BRACE_FRAMES; /* one reaction in two seconds */
    ++gb_moves[6];
    ground_effect(h,2801,s->anchor);
}

/* Shared by melee cancels and shot recovery. A, B and coating inputs
   must always take priority over buffered R. */
static int can_replant(uintptr_t h) {
    return FIELD(uint16_t,h,0x13d6) && FIELD(uint8_t,h,0x2505)!=2 &&
        FIELD(unsigned,h,0x114c) && !((FIELD(uint16_t,h,0x13f4)|FIELD(uint16_t,h,0x13f8))&0x1a0);
}

static int close_moves(BowState *s,uintptr_t h,unsigned group,unsigned action,float dt) {
    if (group==16 && action==8 && s->cycle.phase==GB_FREE &&
        FIELD(uint8_t,h,0x2505)!=2) {
        if (!s->melee && FIELD(uint16_t,h,0x4b4)==1393 && FIELD(uint8_t,h,0x3025)) {
            unsigned move=!s->riposte && FIELD(uint16_t,h,0x1410)>=40 ? THRUST : BASH;
            if (s->follow_move) move=s->follow_move-1;
            s->follow_move=0;
            if (s->riposte && move==BASH) move=RECOIL_BASH;
            s->melee=1+move;
            if (close_attack(h,move) && move==RECOIL_BASH) ++gb_style[2];
        }
        /* Buffer R during the swing. Never cut off the hit or start a draw
           during a reaction. The normal draw path still captures the root. */
        if (s->melee && (FIELD(uint16_t,h,0x13f8)&0x40) &&
            !(FIELD(uint16_t,h,0x13f4)&0x1a0)) s->link_left=45.f;
    } else {
        s->melee=s->riposte=s->follow_move=0;
        if (s->link_left>0 && s->cycle.phase==GB_FREE &&
            ((group==16 && action==12) || ((group==1 || group==2) && action==0)) &&
            can_replant(h)) {
            s->link_left=0;
            ++gb_moves[10];
            ((void (*)(uintptr_t,unsigned,unsigned,unsigned))(ff_main_base+0x2831e0))(h,16,2,0);
            return 1;
        }
        s->link_left=0;
    }
    if (s->link_left>0 && dt>0) s->link_left-=dt;
    if (s->brace_left>0 && dt>0) s->brace_left-=dt;
    if (!(FIELD(uint16_t,h,0x13f8)&0x80) || group!=16 ||
        FIELD(uint8_t,h,0x2505)==2 || !FIELD(uint16_t,h,0x13d6)) return 0;
    float *stamina=(float *)(h+0x13e0);
    if (action==2) start_brace(s,h);
    else if (action<=1 && s->cycle.phase==GB_RECOVER && s->arrow_launched &&
               !s->step && !s->vault_after_shot && s->cycle.ticks<18 && *stamina>=150.f) {
        s->step=1;
    }
    return 0;
}

/* A is a commitment during draw or follow-through. Never steal X+A
   from coating management, or let a style action release the root lock. */
static void style_tick(BowState *s,uintptr_t h,unsigned group,unsigned action,float dt) {
    unsigned style=style_of(h);
    if (!FIELD(uint16_t,h,0x13d6)) {
        s->opportunity=0;
        s->brewed=0;
        return;
    }
#ifdef GB_TEST_HANDLING
    /* Guild has no style counter. Reuse its timer without growing the network
       state. Observe the committed roll, not B presses (which can be Brace). */
    if (style==GB_GUILD && group==1 && action==6)
        s->opportunity=45.f;
#endif
    if (s->opportunity>0 && dt>0) s->opportunity-=dt;
    if (style==GB_AERIAL && group==1 && action==236 && !s->air_strike &&
        FIELD(uintptr_t,h,0x3198) && FIELD(uintptr_t,h,0x319c) && !FIELD(uint8_t,h,0x30dd)) {
        /* Native Bow jumping melee row. GU owns contact and mounting. */
        ((void (*)(uintptr_t,unsigned,unsigned,unsigned))(ff_main_base+0x2b7240))(h,1,2,3);
        s->air_strike=1;
        ++gb_style[5];
    }
    if (group!=16 || !(FIELD(uint16_t,h,0x13f8)&0x100) ||
        (FIELD(uint16_t,h,0x13f4)&0x20) || FIELD(uint8_t,h,0x2505)==2) return;
    if (action<=1 && s->cycle.phase==GB_RECOVER && s->arrow_launched &&
        s->cycle.ticks<18 && !s->step && s->release.motion!=GB_EXHAUSTED_MOTION) {
        if (style==GB_STRIKER) s->step=2;
        else if (style!=GB_AERIAL)
            s->step=FIELD(uint16_t,h,0x1410)>=40 ? 4 : 3;
        if (style==GB_AERIAL && !s->vault_after_shot) {
            s->vault_after_shot=1;
            ++gb_style[4];
        }
    }
    if (action!=2 || s->technique) return;
    if (style==GB_GUILD && s->cycle.phase==GB_READY &&
        s->cycle.ticks>=GB_OVERDRAW_TICKS && s->cycle.ticks<=GB_STRAIN_TICKS) {
        s->technique=STEADY;
        ++gb_style[0];
    } else if (s->cycle.phase==GB_DRAW && style==GB_VALOR && FIELD(float,h,0x13e0)>=90.f) {
        FIELD(float,h,0x13e0)-=90.f;
        s->technique=VALOR_STANCE;
        ++gb_style[9];
    } else if (s->cycle.phase==GB_DRAW && style==GB_ALCHEMY && s->brewed) {
        s->technique=SUPPORT;
        ++gb_style[13];
    } else return;
    ready_sound(h);
}

/* Only follow a confirmed target while the encounter, record and spawn
 * serial all match. Never redirect an old stake to a replacement monster. */
static void art_tick(BowState *s,uintptr_t h,float dt) {
    if (!(dt>0)) return;
    if (s->sky) {
        uintptr_t arrow=s->sky;
        s->flight+=dt;
        if (s->flight>=7.f) {
            s->sky=0;
            if (FIELD(uintptr_t,arrow,0)==ff_main_base+0x1761870 &&
                FIELD(uintptr_t,arrow,0x136c) &&
                FIELD(uintptr_t,FIELD(uintptr_t,arrow,0x136c),12)==h) {
                /* A steep lift clears the front of a large monster. Carry
                   the shot forward along the original bearing as it falls. */
                FIELD(float,arrow,0x1014)=-s->rise;
                FIELD(float,arrow,0x1010)*=8.f;
                FIELD(float,arrow,0x1018)*=8.f;
                ++gb_arts[10];
            }
        }
    }
    if (!s->victim) return;
    uintptr_t mgr=FIELD(uintptr_t,ff_main_base,0x1851fe0),v=s->victim,r=s->record;
    s->victim=0;
    if (!mgr) return;
    for (unsigned i=0;i<10;i++) {
        if (FIELD(uintptr_t,mgr,28+4*i)!=v) continue;
        if (FIELD(uintptr_t,v,0x1428)!=r || FIELD(uint16_t,r,0x1b6)!=s->serial ||
            FIELD(uint8_t,v,0xb5f7) ||
            FIELD(int,r,0x370)<=0 || FIELD(uint8_t,v,0x1054)!=FIELD(uint8_t,h,0x1054)) return;
        s->delay-=dt;
        if (s->delay>0) {
            s->victim=v;
            if (s->delay>20 || s->delay+dt<=20) return;
        }
        float where[4]={0};
        for (unsigned k=0;k<3;k++) where[k]=s->impact[k]+FIELD(float,v,0x40+k*4);
        if (s->delay>0) { ground_effect(h,2801,where); return; }
        ground_effect(h,2800,where);
        ground_effect(h,2801,where);
        int before=FIELD(int,r,0x370);
        ((void (*)(uintptr_t,int))(ff_main_base+0x9a7b8))(v,-(int)s->stake);
        gb_arts[13]=before-FIELD(int,r,0x370);
        ++gb_arts[9];
        gb_arts[11]=s->stake;
        return;
    }
}

void ff_greatbow_tick(uintptr_t hunter) {
    BowState *s=equipped(hunter);
    if (!s) return;
    unsigned group=FIELD(uint16_t,hunter,0x2506);
    unsigned action=FIELD(uint16_t,hunter,0x250a);
    float dt=FIELD(float,hunter,0x1c);
    if (s->art_hit) {
        for (unsigned i=0;i<3;i++) {
            uint16_t *gauge=(uint16_t *)(hunter+0x2758+2*i);
            if (*gauge>s->meter_before_hit[i]) *gauge=s->meter_before_hit[i];
        }
        s->art_hit=0;
    }
    art_tick(s,hunter,dt);
    if (close_moves(s,hunter,group,action,dt)) return;
    style_tick(s,hunter,group,action,dt);
    if (FIELD(float,hunter,0x27d0)>900.f && ironroot_active(hunter))
        FIELD(float,hunter,0x27d0)=900.f;
    if (s->vault_armor>0) {
        int landing=(group==1 && (action==236 || action==266)) ||
            ((group==1 || group==2) && action==0 && s->rebound_window>0);
        int replant=group==16 && action==2 && s->landing_draw && s->cycle.phase==GB_PLANT;
        if ((!landing && !replant) || !FIELD(uint16_t,hunter,0x13d6))
            s->vault_armor=0;
        else if (dt>0) s->vault_armor-=dt;
    }
    /* Bow evade 166 enters 236 on monster contact and 170 on a miss. Count the
       follow-up window on the ground, in 60 Hz animation frames. */
    if (s->cycle.phase==GB_FREE) {
        if (group==1 && action==236) {
            s->landing_yaw=0;
            s->rebound_window=90;
        }
        else if (s->rebound_window>0 && FIELD(uint8_t,hunter,0x2505)!=2)
        {
            if (((group==1 && action==266) || ((group==1 || group==2) && action==0)) &&
                FIELD(uint8_t,FIELD(uintptr_t,hunter,0x13c4),0x4d9)==GB_AERIAL)
                face_stick(s,hunter,1);
            else s->landing_yaw=0;
            s->rebound_window-=FIELD(float,hunter,0x1c);
        }
        return;
    }
    if ((group!=16 && !(group==1 && action==0)) ||
        (s->cycle.phase!=GB_RECOVER && (group!=16 || action!=2))) {
        /* Clear queued player actions on a committed reaction. Let GU own
           the full reaction, then accept a fresh plant without a stale step. */
        s->step=s->follow_move=s->vault_after_shot=s->pending_release=0;
        s->link_left=0;
        s->brace_left=0;
        s->replant=s->perfect_brace=0;
        gb_step(&s->cycle,0,1,1);
        return;
    }
    if (s->cycle.phase != GB_RECOVER) {
        /* A hit can set GU's actor heading even if its reaction is vetoed.
           Match the aim and movement heading to the captured root pose. */
        FIELD(uint16_t,hunter,0xfec)=s->plant_yaw;
        FIELD(unsigned,hunter,0x14a0)=s->plant_yaw;
        for (unsigned i=0;i<3;i++) FIELD(float,hunter,0x40+4*i)=s->anchor[i];
        for (unsigned i=0;i<4;i++) FIELD(float,hunter,0x50+4*i)=s->rotation[i];
        /* GU packs the bank in the high byte of the active motion. */
#if defined(GB_TEST_DRAW108) || defined(GB_TEST_STRAFE90)
        int fast_draw=s->cycle.phase==GB_DRAW;
#else
        int fast_draw=(s->landing_draw || gb_fast_draw(weapon_family(hunter))) && s->cycle.phase==GB_DRAW;
#endif
#ifdef GB_TEST_HANDLING
        /* Replay the normal pose timeline at the same pace as the stake. */
        if (s->cycle.phase==GB_PLANT && s->opportunity==GB_ROLL_PLANT) fast_draw=1;
#endif
        unsigned motion=s->art ? 247+(s->art-HEAVENFALL)/3 : 254;
        if (fast_draw || FIELD(uint16_t,hunter,0x4b4) != ((5u<<8)|motion)) {
            typedef void (*SetMotion)(uintptr_t,unsigned,float,float);
            SetMotion play=(SetMotion)(ff_main_base+0x281998);
            unsigned frame = s->cycle.phase==GB_PLANT ? 2*s->cycle.ticks :
                s->cycle.phase==GB_DRAW ? 2*(GB_PLANT_TICKS+s->cycle.ticks) : 2*(GB_PLANT_TICKS+GB_DRAW_TICKS);
            play(hunter,5000+motion,fast_draw ? 0.0f : 4.0f,(float)frame);
        }
    }
    /* Buffer a fresh R press late in a fired shot. Allow the native R transition (16:5) into aimed idle.
       A/B, coating controls, sheathing, reactions and vaults win priority. */
    if (s->cycle.phase==GB_RECOVER) {
        unsigned edge=FIELD(uint16_t,hunter,0x13f8);
        int ready=(group==16 && (action<=1 || action==5 || action==12)) || (group==1 && action==0);
        if (!ready || !s->arrow_launched || s->step || s->vault_after_shot || s->art ||
            s->release.motion==GB_EXHAUSTED_MOTION || !can_replant(hunter)) s->replant=0;
        else if ((edge&0x40) && s->cycle.ticks+REPLANT_TICKS>=s->cycle.recovery_ticks)
            s->replant=1;
    }
    if (!(dt>0 && dt<=8)) return;
    s->remainder+=dt;
    while (s->remainder>=2 && s->cycle.phase!=GB_FREE) {
        s->remainder-=2;
        /* Two low pulses travel back along the firing line. */
        if (s->wake_tick && s->cycle.phase==GB_RECOVER) {
            const unsigned tick=s->wake_tick++;
            if (tick==2 || tick==5) {
                const float *q=s->rotation;
                float distance=tick==2 ? 38.f : 82.f;
                float pos[3]={s->contact[0]-distance*2*(q[0]*q[2]+q[3]*q[1]),
                              s->contact[1]+4,
                              s->contact[2]-distance*(1-2*(q[0]*q[0]+q[1]*q[1]))};
                ground_effect(hunter,2801,pos);
                if (tick==5) s->wake_tick=0;
            }
        }
#ifdef GB_TEST_STRAFE90
        /* After arrow spawn, hold left/right for a short grounded shuffle.
           Use the final firing orientation, never the moving camera. The
           signed lateral axis in GU is left at 0x8000 and right at zero.
           Integrate per simulation tick so low FPS cannot extend the window. */
        if (s->cycle.phase==GB_RECOVER && s->arrow_launched && group==16 && action<=1 &&
            !s->step && !s->vault_after_shot && !s->replant && s->cycle.ticks>=3 &&
            s->cycle.ticks<19 && FIELD(uint16_t,hunter,0x1410)>=50 &&
            FIELD(uint8_t,hunter,0x2505)!=2 && FIELD(uint16_t,hunter,0x13d6)) {
            unsigned dir=FIELD(uint16_t,hunter,0x140c);
            if (((dir+8192)&32767)<16384) {
                const float *q=s->rotation;
                float side=(dir>=16384 && dir<49152) ? GB_STRAFE_SPEED : -GB_STRAFE_SPEED;
                FIELD(float,hunter,0x40)+=side*(1-2*(q[1]*q[1]+q[2]*q[2]));
                FIELD(float,hunter,0x48)+=side*2*(q[0]*q[2]-q[3]*q[1]);
            }
        }
#endif
        enum GBPhase before=s->cycle.phase;
#ifdef GB_TEST_HANDLING
        /* 0,1,3,5,7,8,...,22,24. Reach ground in 14 ticks, then pull all 120. */
        if (before==GB_PLANT && s->opportunity==GB_ROLL_PLANT && s->cycle.ticks%7)
            ++s->cycle.ticks;
#endif
        /* Advance the same motion timeline three ticks per landing-draw tick. */
        if (before==GB_DRAW) {
            if (s->cycle.ticks==GB_DRAW_TICKS/2) bow_sound(hunter,CUE_DRAW,0);
            if (s->landing_draw) s->cycle.ticks+=2;
#ifdef GB_TEST_STRAFE90
            /* Six 20-marker groups, each taking 11 ticks (7 for fast bows).
               Both paths visit the midpoint and stop exactly at 120. */
            else if (s->cycle.ticks%20<18)
                s->cycle.ticks+=1+gb_fast_draw(weapon_family(hunter));
            else if (gb_fast_draw(weapon_family(hunter))) ++s->cycle.ticks;
#elif defined(GB_TEST_DRAW108)
            /* Sample the original pull at 0,2,4,6,7,8,9 per ten motion ticks.
               12 groups take 84 ticks. Keep the 24-tick fast-family advantage
               and the separate 40-tick landing draw. All paths reach tick 60. */
            else if (gb_fast_draw(weapon_family(hunter)) || s->cycle.ticks%10<6)
                ++s->cycle.ticks;
#else
            else if (gb_fast_draw(weapon_family(hunter)) &&
                     s->cycle.ticks%5==3) ++s->cycle.ticks; /* 120 frames in 96 ticks */
#endif
        }
        gb_step(&s->cycle,s->cycle.phase!=GB_RECOVER,1,0);
        /* Once per real launch, before any optional follow-through. An
           interrupted draw or an exhausted release never grants stamina. */
        if (before==GB_RECOVER && s->cycle.ticks==3 && s->arrow_launched &&
            s->release.motion!=GB_EXHAUSTED_MOTION && FIELD(uint16_t,hunter,0x13d6)) {
            float *st=(float *)(hunter+0x13e0),cap=FIELD(float,hunter,0x13e4);
            if (*st>=0 && *st<cap) {
                *st=cap-*st>60.f ? *st+60.f : cap;
                ++gb_moves[12];
            }
        }
        if (before==GB_PLANT && s->cycle.phase==GB_DRAW) {
            s->vault_armor=0;
            close_attack(hunter,STAKE);
            bow_sound(hunter,CUE_STAKE,s->grip_set ? s->contact : s->anchor);
            ground_effect(hunter,2801,s->grip_set ? s->contact : s->anchor);
        }
        if (s->cycle.phase==GB_READY) {
            if (s->pending_release || exhausted(s)) break;
            if (before==GB_DRAW || s->cycle.ticks==GB_OVERDRAW_TICKS)
                bow_sound(hunter,before==GB_DRAW ? CUE_FULL : CUE_OVER,0);
        }
    }
    if (s->replant && s->cycle.phase==GB_FREE) {
        s->replant=0;
        /* Use the same native action as a manual plant. New footing, full draw. */
        ((void (*)(uintptr_t,unsigned,unsigned,unsigned))(ff_main_base+0x2831e0))(hunter,16,2,0);
        return;
    }
    /* Commit follow-through only after the projectile has left the hunter. */
    if (s->arrow_launched && group==16 && action<=1) {
        typedef void (*SetAction)(uintptr_t,unsigned,unsigned,unsigned);
        SetAction change=(SetAction)(ff_main_base+0x2831e0);
        if (s->step && s->cycle.phase==GB_RECOVER && s->cycle.ticks>=(s->step==1 ? 3u : 5u)) {
            if (s->step>=2) {
                unsigned selected=s->step;
                s->step=0;
                s->riposte=selected==2;
                if (!s->riposte) { s->follow_move=selected-2; ++gb_moves[11]; }
                gb_step(&s->cycle,0,1,1);
                change(hunter,16,8,0);
                return;
            }
            s->step=0;
            if (FIELD(float,hunter,0x13e0)>=150.f) {
                ++gb_moves[8];
                change(hunter,1,56,0);
                return;
            }
        }
        if (s->vault_after_shot && s->cycle.phase==GB_RECOVER && s->cycle.ticks>=5) {
            s->vault_after_shot=0;
            change(hunter,1,166,0);
            return;
        }
        if (s->cycle.phase==GB_FREE && s->release.recovery<GB_RECOVER_TICKS) {
            change(hunter,16,12,0);
            return;
        }
    }
    if (s->cycle.phase==GB_READY && (s->pending_release || exhausted(s))) {
        typedef void (*SetAction)(uintptr_t,unsigned,unsigned,unsigned);
        ((SetAction)(ff_main_base+0x2831e0))(hunter,16,0,0);
    }
}

/* Receives the native action request before commit. 16:2 is ground draw,
   16:0 is release and 16:12 returns to the aimed idle. */
unsigned ff_greatbow_action(uintptr_t hunter,unsigned group,unsigned action) {
    BowState *s=equipped(hunter);
    if (!s) return action;
    int planted=s->cycle.phase>=GB_PLANT && s->cycle.phase<=GB_READY;
    unsigned art=0;
    /* GU dispatches the loaded Bow Art bank through weapon action 29.
       Only redirect this action for an equipped Greatbow Art. GU checks
       readiness and spends the corresponding meter on activation. */
    if (group==16 && action==29) {
        uintptr_t info=FIELD(uintptr_t,hunter,0x13c4);
        unsigned edge=FIELD(uint16_t,hunter,0x13f8)|FIELD(uint16_t,hunter,0x13f4);
        unsigned slot=edge&1 ? 0 : edge&8 ? 1 : 2;
        unsigned id=FIELD(uint16_t,info,0x240+slot*2);
        if (id-HEAVENFALL<9) {
            if (!ff_gb_art_allowed(info,id) || s->cycle.phase!=GB_FREE ||
                FIELD(uint8_t,hunter,0x2505)==2 ||
                !FIELD(uint16_t,hunter,0x13d6) || (id>=DRAGONSTAKE && s->victim)) return ~0u;
            art=id;
            FIELD(uint16_t,hunter,0x2758+slot*2)=0;
            ++gb_arts[(id-HEAVENFALL)/3];
            gb_arts[12]=id;
            action=2;
        }
    }
    /* Suppress voluntary ground actions (walk, roll, sheath and aim exit)
       before GU commits them. Monster reactions can still break the stance. */
    if (planted && group<64 && (group!=16 || action>2)) return ~0u;
    int impact=group==64 && ((action>=1 && action<=5) || action==17);
    if (planted && impact && FIELD(uint16_t,hunter,0x13d6) && ironroot_active(hunter))
        return ~0u;
    /* Contact vault only. GU applies damage separately from the action
       commit. Veto ordinary hit reactions, never pins, statuses or carts. */
    unsigned style=style_of(hunter);
    int aerial=style==GB_AERIAL;
    /* GU common 171 starts the perfect evade, 174 is its run-out. */
    if (style==GB_ADEPT && group==1 && action==171) {
        s->opportunity=240.f;
        ++gb_style[7];
    }
    if (aerial && group==1 && action==236) {
        s->landing_yaw=0;
        s->air_strike=0;
        s->vault_armor=240.f; /* absolute cap in 60 Hz animation frames */
        s->rebound_window=90.f;
    } else if (s->vault_armor>0) {
        /* Rathian's wing pressure (64:17) can stagger a hunter at zero damage. */
        if (aerial && impact &&
            FIELD(uint16_t,hunter,0x13d6) &&
            (s->rebound_window>0 || (s->landing_draw && s->cycle.phase==GB_PLANT))) {
            ++gb_armored_hits;
            return ~0u;
        }
        if (!aerial || !((group==1 && (action==266 || action==0)) ||
                          (group==2 && action==0) ||
                          (group==16 && action<=2)))
            s->vault_armor=0;
    }
    /* A fresh B edge can arrive in the action hook before the hunter tick.
       Only the first reaction can earn a refund. The extra block covers
       one ordinary impact or gust, with no pressure extension or re-arm. */
    int pressure=group==64 && (action==12 || action==17);
    if (planted && (impact || pressure)) start_brace(s,hunter);
    int first=s->braced==BRACE_ARMED && (impact || pressure) &&
        (s->brace_left>0 || (pressure && s->cycle.phase!=GB_READY));
#ifdef GB_TEST_STEADFAST
    /* Only a paid Guild Perfect Brace during the pull can resist reaction 25.
       Keep the passive, follow-up and armor masks unchanged. */
    if (style==GB_GUILD && !s->art && s->cycle.phase==GB_DRAW &&
        group==64 && action==25) {
        start_brace(s,hunter);
        first=s->braced==BRACE_ARMED && s->brace_left>BRACE_FRAMES-PERFECT_FRAMES;
    }
#endif
    int follow=s->braced==BRACE_FOLLOW && s->brace_left>0 && impact;
#ifdef GB_TEST_GUARD
    /* Guild trial. The paid Brace resolves first. Only veto the action,
       never alter damage, stamina, charge timing or a lethal reaction.
       A perfect Brace already supplies its own follow-up protection. */
    if (!first && !follow && style==GB_GUILD && s->cycle.phase==GB_DRAW && impact && !s->art &&
        !s->draw_guard_used && !s->perfect_brace && FIELD(uint16_t,hunter,0x13d6)) {
        s->draw_guard_used=1;
        ++gb_armored_hits;
        goto resist;
    }
#endif
#ifdef GB_TEST_ARMOR90
    /* Last 30 simulation ticks only. The standard, fast-family and vault
       timelines reach markers 66, 35 and 30 with exactly one second left.
       Keep paid Brace priority and leave damage and major reactions to GU. */
    if (!first && !follow && impact && s->cycle.phase==GB_DRAW &&
        s->cycle.ticks >= (s->landing_draw ? 30u : gb_fast_draw(weapon_family(hunter)) ? 35u : 66u) &&
        FIELD(uint16_t,hunter,0x13d6)) {
        ++gb_armored_hits;
        goto resist;
    }
#endif
    if (planted && (first || follow) && FIELD(uint16_t,hunter,0x13d6)) {
        if (pressure) {
            ++gb_moves[action==12 ? 13 : 14];
            if (s->brace_left<=0) ++gb_moves[15];
        }
        if (first && s->brace_left>BRACE_FRAMES-PERFECT_FRAMES) {
            float *st=(float *)(hunter+0x13e0), cap=FIELD(float,hunter,0x13e4);
            gb_perfect[2]=(unsigned)(BRACE_FRAMES-s->brace_left);
            gb_perfect[3]=*st>0 ? (unsigned)*st : 0;
            if (*st>=0 && *st<cap) *st=cap-*st>60.f ? *st+60.f : cap;
            gb_perfect[4]=*st>0 ? (unsigned)*st : 0;
            gb_perfect[5]=action;
            ++gb_perfect[0];
            s->perfect_brace=1; /* survives spending the bonus block */
            s->braced=BRACE_FOLLOW;
            s->brace_left=FOLLOW_FRAMES;
            const float *tip=s->grip_set ? s->contact : s->anchor;
            ground_effect(hunter,2800,tip);
            bow_sound(hunter,CUE_BRACE,tip);
        } else {
            if (follow) ++gb_perfect[1];
            s->braced=BRACE_SPENT;
            s->brace_left=0;
        }
#if defined(GB_TEST_GUARD) || defined(GB_TEST_ARMOR90)
        ++gb_moves[7];
resist:
#endif
        FIELD(uint16_t,hunter,0xfec)=s->plant_yaw;
        FIELD(unsigned,hunter,0x14a0)=s->plant_yaw;
#if !defined(GB_TEST_GUARD) && !defined(GB_TEST_ARMOR90)
        ++gb_moves[7];
#endif
        return ~0u;
    }
    if (group>=64) s->rebound_window=s->opportunity=0;
    if (group!=16) return action;
    /* GU commits 16:6 on an R cancel out of the melee swing, before the
       next actor tick can observe the edge. Use that native cancel window
       for a standard plant, including taps released before the next tick. */
    if (action==6 && s->melee && s->cycle.phase==GB_FREE &&
        (s->link_left>0 || (FIELD(uint16_t,hunter,0x13f8)&0x40)) &&
        can_replant(hunter)) {
        action=2;
        ++gb_moves[10];
    }
    if (action==2) {
        if (s->cycle.phase==GB_RECOVER) return 12;
        if (s->cycle.phase==GB_FREE) {
            if (FIELD(uint8_t,hunter,0x2505)==2) return ~0u;
            s->art=art;
            s->braced=BRACE_UNUSED; s->step=0;
            s->replant=s->perfect_brace=0;
#ifdef GB_TEST_GUARD
            s->draw_guard_used=0;
#endif
            s->brace_left=0;
            s->vault_after_shot=s->arrow_launched=0;
            s->landing_draw=s->rebound_window>0 &&
                FIELD(uint8_t,FIELD(uintptr_t,hunter,0x13c4),0x4d9)==GB_AERIAL;
            if (!art) face_stick(s,hunter,s->landing_draw);
            s->link_left=0;
            s->follow_move=0;
            s->technique=style==GB_STRIKER ? ART_CHARGE : NONE;
            if ((style==GB_ADEPT || style==GB_VALOR) && s->opportunity>0) {
                s->opportunity=0;
                s->technique=COUNTER;
                s->landing_draw=1; /* share accelerated timeline, never the armor */
            }
#ifdef GB_TEST_HANDLING
            if (style==GB_GUILD)
                s->opportunity=!art && s->opportunity>0 ? GB_ROLL_PLANT : 0.f;
#endif
            s->rebound_window=0;
            s->plant_yaw=FIELD(uint16_t,hunter,0xfec);
            s->cycle.recovery_ticks=0;
            for (unsigned i=0;i<3;i++) s->anchor[i]=FIELD(float,hunter,0x40+4*i);
            for (unsigned i=0;i<4;i++) s->rotation[i]=FIELD(float,hunter,0x50+4*i);
            s->pending_release=!!art; s->grip_set=0; s->dust_pending=0; s->wake_tick=0;
            s->remainder=0; gb_step(&s->cycle,1,1,0); ++gb_draws;
        }
    }
    if (action==0 || action==1) {
#ifdef GB_TEST_EMERGENCY90
        /* A fresh release after the plant and 21 pull ticks (45 total).
           The three animation timelines sample different markers. An
           earlier tap already committed to a queued full shot. */
        if (s->cycle.phase==GB_DRAW && !s->pending_release && !s->art &&
            s->cycle.ticks >= (s->landing_draw ? 63u : gb_fast_draw(weapon_family(hunter)) ? 60u : 39u) &&
            FIELD(uint16_t,hunter,0x13d6) &&
            !gb_exhausted(0,FIELD(float,hunter,0x13e0),FIELD(float,hunter,0x13e4))) {
            s->release=(GBRelease){95,GB_RECOVER_TICKS,0};
            s->technique=NONE;
            s->loaded=FIELD(unsigned,hunter,0x2b78);
            s->cycle.recovery_ticks=GB_RECOVER_TICKS;
            /* Enter the normal single-shot transition without awarding
               a full-charge cue, precision bonus or style follow-up. */
            s->cycle.phase=GB_READY;
            goto launch_arrow;
        }
#endif
        if (planted && s->cycle.phase!=GB_READY) {
            s->pending_release=1;
            return ~0u;
        }
        if (s->cycle.phase==GB_READY) {
            typedef int (*FlagTest)(uintptr_t,uint64_t);
            int valor=style==GB_VALOR &&
                ((FlagTest *)FIELD(uintptr_t,hunter,0))[0x1b0/4](hunter,UINT64_C(0x40000)<<32);
            unsigned family=weapon_family(hunter);
            int tired=exhausted(s);
            unsigned hold=s->cycle.ticks;
            if (s->technique==STEADY && hold>GB_STRAIN_TICKS) hold=GB_STRAIN_TICKS;
            s->release=gb_timed_release(family,style,hold,s->pending_release,
                                        aerial && s->landing_draw,valor,tired);
#ifdef GB_TEST_POWER
            if (style==GB_GUILD && !tired && !s->art && s->technique==NONE)
                s->release=gb_power_release(s->release,hold,s->pending_release);
#elif defined(GB_TEST_FORCE)
            if (style==GB_GUILD && !tired && !s->art)
                s->release=gb_force_release(s->release,hold,s->pending_release);
#elif defined(GB_TEST_DAMAGE) || defined(GB_TEST_RECOVERY) || defined(GB_TEST_PRECISION)
            if (style==GB_GUILD && !tired && !s->art && s->technique==NONE)
                s->release=gb_trial_release(s->release,hold,s->pending_release);
#endif
            if (tired) s->technique=NONE;
            if (s->technique==COUNTER) {
                if (hold<=GB_STRAIN_TICKS) s->release.motion+=15;
                ++gb_style[style==GB_VALOR ? 11 : 8];
            }
            /* Capture before GU removes the last coating from the pouch. */
            s->loaded=FIELD(unsigned,hunter,0x2b78);
            if (s->art && !tired) {
                unsigned rank=(s->art-HEAVENFALL)%3;
                s->release.motion=s->art<SIEGEBREAKER ? 245+35*rank :
                    s->art<DRAGONSTAKE ? 100+15*rank : 145+15*rank;
                s->technique=s->art;
            }
            /* Apply once to the shot that earned it. Preserve faster styles,
               and keep the full penalty on a forced exhausted release. */
            if (s->perfect_brace && !tired && !s->art) {
                unsigned ticks=s->release.recovery;
                s->release.recovery=ticks>MIN_RECOVERY+PERFECT_CREDIT ?
                    ticks-PERFECT_CREDIT : MIN_RECOVERY;
            }
#if defined(GB_TEST_HANDLING) || defined(GB_TEST_RECOVERY25)
            if (style==GB_GUILD && !tired && !s->art && s->technique==NONE &&
                (s->release.recovery==GB_RECOVER_TICKS ||
                 (s->perfect_brace && s->release.recovery==GB_RECOVER_TICKS-PERFECT_CREDIT)))
                s->release.recovery=s->release.recovery*3/4;
#endif
            s->cycle.recovery_ticks=s->release.recovery;
            s->vault_after_shot=!tired && !s->art && style==GB_AERIAL && s->pending_release;
        }
#ifdef GB_TEST_EMERGENCY90
launch_arrow:
#endif
        if (gb_step(&s->cycle,0,1,0)) { ++gb_releases; s->dust_pending=s->grip_set; return action; }
        ++gb_aborts;
        return 12;
    }
    return action;
}

/* Consume on the first collision only, even on piercing greatarrows. */
static void style_contact(BowState *s,struct GBAmmo *ammo) {
    unsigned effect=ammo->effect;
    ammo->effect=NONE;
    uintptr_t h=s->hunter;
    if (!FIELD(uint16_t,h,0x13d6)) return;
    if (effect==ART_CHARGE) {
        for (unsigned i=0;i<3;i++) {
            unsigned cap=FIELD(uint16_t,h,0x275e + 2*i);
            uint16_t *meter=(uint16_t *)(h+0x2758+2*i);
            if (*meter<cap) *meter=*meter+30u<cap ? *meter+30u : cap;
        }
        ++gb_style[1];
    } else if (effect==VALOR_STANCE) {
        s->opportunity=180.f;
        ++gb_style[10];
        ready_sound(h);
    } else if (effect==SUPPORT) {
        ++gb_style[14];
        uintptr_t mgr=FIELD(uintptr_t,ff_main_base,0x1885b58);
        for (unsigned i=0;i<4;i++) {
            uintptr_t ally=FIELD(uintptr_t,mgr,28+4*i);
            if (!ally || !FIELD(uint16_t,ally,0x13d6) ||
                FIELD(uint8_t,ally,0x1054)!=FIELD(uint8_t,h,0x1054)) continue;
            float d=0;
            for (unsigned j=0;j<3;j++) {
                float v=FIELD(float,ally,0x40+4*j)-FIELD(float,h,0x40+4*j);
                d+=v*v;
            }
            float *stamina=(float *)(ally+0x13e0),cap=FIELD(float,ally,0x13e4);
            if (d>1200.f*1200.f || *stamina>=cap) continue;
            *stamina=*stamina+150.f<cap ? *stamina+150.f : cap;
            ++gb_style[15];
        }
        ready_sound(h);
    }
}

/* The game has already assigned a shooter and its coating to the arrow
   attack by collision dispatch. Leave critical rolls to GU's affinity code. */
void ff_greatbow_contact(uintptr_t at,uintptr_t enemy) {
    if (at) {
        uintptr_t h=FIELD(uintptr_t,at,0xc);
        BowState *s=(at==h+0x3020 || at==h+0x30d8) ? equipped(h) : 0;
        if (s) {
            unsigned mv=FIELD(uint16_t,at,0x38);
            if (at==h+0x3020 && s->melee==1+RECOIL_BASH && s->riposte) ++gb_style[3];
            if (mv==24 && at==h+0x30d8 && style_of(h)==GB_AERIAL) ++gb_style[6];
            if (mv==22 || mv==32 || mv==12)
                ++gb_moves[mv==22 ? 3 : mv==32 ? 4 : 5];
            return;
        }
    }
    if (!at || !FIELD(uint8_t,at,0x10) || FIELD(uint8_t,at,0x6d)!=1 ||
        FIELD(uint8_t,at,0x6e)) return;
    uintptr_t shell=FIELD(uintptr_t,at,0xc);
    if (!shell || FIELD(uintptr_t,shell,0)!=ff_main_base+0x1761870) return;
    BowState *s=equipped(FIELD(uintptr_t,at,0x70));
    if (!s) return;
    GBRelease release={GB_MOTION_VALUE,GB_RECOVER_TICKS,0};
    struct GBAmmo *ammo=0;
    for (unsigned i=0;i<4;i++) {
        unsigned slot=(s->shot_index-1-i)&3;
        if (s->shots[slot].shell==shell) { release=s->shots[slot].release; ammo=s->ammo+slot; break; }
    }
    /* Both collision paths consume the same pre-critical attack. Never
       multiply the shell's already scaled power or reapply a level bonus. */
    uintptr_t info=FIELD(uintptr_t,s->hunter,0x13c4);
    unsigned family=gb_family(FIELD(uint16_t,info,30));
    int raw=FIELD(int16_t,info,0x320);
    unsigned power=gb_contact_power(family,release.motion,raw);
    if (ammo) {
        unsigned bit=1u<<(unsigned)(ammo-s->ammo);
        if (!(s->sounded_slots & bit)) {
            s->sounded_slots|=bit;
            bow_sound(s->hunter,CUE_HIT,(const float *)(shell+0x40));
        }
    }
    unsigned art=ammo ? ammo->effect : 0;
    int siege=art>=SIEGEBREAKER && art<DRAGONSTAKE;
    if (art>=HEAVENFALL && art<ART_END) {
        /* Native Bow collisions normally award charge after this hook.
           Snapshot once per update, including overlapping hit zones. */
        if (!s->art_hit) {
            s->art_hit=1;
            for (unsigned i=0;i<3;i++)
                s->meter_before_hit[i]=FIELD(uint16_t,s->hunter,0x2758+2*i);
        }
        ++gb_arts[6+(art-HEAVENFALL)/3];
        /* Preserve a glancing hit. Later Pierce contacts get a smaller
           fixed motion value, never a fraction of the last contact. */
        if (siege && ammo->spent) release.motion=50+10*(art-SIEGEBREAKER);
        power=gb_contact_power(GB_PETRIFIED,release.motion,raw);
        if (art>=DRAGONSTAKE && !s->victim && enemy && FIELD(uintptr_t,enemy,0x1428)) {
            s->record=FIELD(uintptr_t,enemy,0x1428);
            s->serial=FIELD(uint16_t,s->record,0x1b6);
            s->victim=enemy;
            s->delay=90.f;
            s->stake=80+35*(art-DRAGONSTAKE);
            for (unsigned k=0;k<3;k++) s->impact[k]=FIELD(float,shell,0x40+4*k)-FIELD(float,enemy,0x40+4*k);
            ammo->effect=NONE;
        }
    } else if (art) style_contact(s,ammo);
    unsigned coating=ammo ? ammo->coating : GB_PLAIN;
    unsigned flags=FIELD(uint32_t,at,0x48);
    gb_ammo[2]=coating;
    gb_ammo[3]=flags;
    gb_ammo[4]=FIELD(uint16_t,at,0x50);
    gb_ammo[5]=FIELD(uint8_t,at,0x59);
    gb_ammo[6]=FIELD(uint8_t,at,0x56);
    if (coating==GB_POWER) power=(power*112+50)/100;
    if (power) {
        FIELD(uint16_t,at,0x38)=power;
        FIELD(uint16_t,at,0x9c)=power;
    }
    /* C.Range's part damage is tied to the planted origin, not the
       hunter's position after a recoil step or vault. */
    if (coating==GB_CLOSE && power) {
        float x=FIELD(float,shell,0x40)-ammo->x,z=FIELD(float,shell,0x48)-ammo->z;
        if (x*x+z*z<=600.f*600.f) {
            FIELD(uint16_t,at,0x9c)=(power*135+50)/100;
            ++gb_ammo[9];
        }
    }
    if (art>=HEAVENFALL && art<SIEGEBREAKER) {
        s->sky=0;
        FIELD(uint16_t,at,0x9c)=power*2;
        ground_effect(s->hunter,2800,(const float *)(shell+0x40));
    }
    gb_last_attack=raw>0 ? (unsigned)raw : 0;
    gb_last_power=power;
    gb_last_motion=release.motion;
    ++gb_contacts;
    /* GU dispatches each Pierce contact. Spend the ailment once per
       projectile, preserving raw and ordinary elemental damage throughout. */
    unsigned status=flags & (1u|2u|4u|0x20000u|0x800000u);
    if (ammo && (siege || gb_pierces(family)) && ammo->spent) {
        if (status) {
            FIELD(uint32_t,at,0x48)=flags & ~status;
            FIELD(uint16_t,at,0x50)=0;
            FIELD(uint8_t,at,0x56)=FIELD(uint8_t,at,0x59)=0;
        }
        ++gb_ammo[10];
    } else if (status) {
        if (ammo) ammo->spent=1;
        if (flags&0x00800000u) {
            unsigned amount=gb_coating_amount(family,GB_EXHAUST);
            unsigned drain=FIELD(uint8_t,at,0x59);
            if (drain && drain<amount) FIELD(uint8_t,at,0x59)=amount;
        } else if (flags&2) {
            static uint32_t rng=0xa0f2154d;
            rng^=rng<<13; rng^=rng>>17; rng^=rng<<5;
            unsigned buildup=gb_hit(1,0,(release.distill || family==GB_RATHIAN) ? 0 : rng%100).buildup;
            /* The Greatbow poison roll replaces GU's coating amount. Restore
             * Garuga's specialty only on a successful poison roll. */
            if (family==GB_GARUGA && buildup) buildup+=10;
            FIELD(uint16_t,at,0x50)=buildup;
            if (!buildup) FIELD(uint32_t,at,0x48)&=~2u;
            else ++gb_poison;
        } else {
            unsigned kind=flags&4 ? GB_PARA : flags&1 ? GB_SLEEP : GB_BLAST;
            FIELD(uint16_t,at,0x50)=gb_coating_amount(family,kind);
        }
    }
    /* A plain arrow also consumes its full-power first contact. */
    if (siege) ammo->spent=1;
    gb_ammo[7]=FIELD(uint16_t,at,0x50);
    gb_ammo[8]=FIELD(uint8_t,at,0x59);
    gb_ammo[11]=FIELD(uint16_t,at,0x9c);
}

/* Select the pattern before GU expands the launch packet into projectiles.
   Never edit the shared equipment row, even transiently. */
void ff_gb_pattern(uintptr_t shot) {
    if (!shot || !FIELD(uint8_t,shot,0x21)) return;
    BowState *s=equipped(FIELD(uintptr_t,shot,12));
    if (!s || s->cycle.phase!=GB_RECOVER || s->arrow_launched ||
        s->technique<HEAVENFALL || s->technique>=ART_END) return;
    FIELD(uint8_t,shot,0x22)=s->art>=SIEGEBREAKER && s->art<DRAGONSTAKE ? 15 : 1;
}

void ff_greatbow_arrow(uintptr_t shell) {
    uintptr_t shot=FIELD(uintptr_t,shell,0x136c);
    if (!shot) return;
    uintptr_t hunter=FIELD(uintptr_t,shot,0xc);
    BowState *s=equipped(hunter);
    if (!s) return;
    unsigned family=weapon_family(hunter);
    float speed=family==GB_VALSTRAX ? 2.f : family==GB_KIRIN ? 1.5f :
                family==GB_VESPERSTING ? 1.25f : 1.f;
#ifdef GB_TEST_VELOCITY
    if (s->cycle.phase==GB_RECOVER && !s->arrow_launched && !s->art &&
        style_of(hunter)==GB_GUILD && s->technique==NONE && s->release.motion!=GB_EXHAUSTED_MOTION)
        speed=gb_trial_velocity(speed);
#endif
    if (speed!=1.f)
        for (unsigned k=0;k<3;k++) FIELD(float,shell,0x1010+4*k)*=speed;
    unsigned slot=s->shot_index++ & 3;
    s->sounded_slots&=~(1u<<slot);
    s->shots[slot].shell=shell;
    s->ammo[slot]=(struct GBAmmo){s->loaded,0,s->anchor[0],s->anchor[2],NONE};
    gb_ammo[0]=s->loaded;
    ++gb_ammo[1];
    if (s->cycle.phase==GB_RECOVER && !s->arrow_launched) {
        s->shots[slot].release=s->release;
        s->arrow_launched=1;
        bow_sound(hunter,CUE_LOOSE,0);
        s->ammo[slot].effect=s->technique;
        if (s->technique>=HEAVENFALL) {
            unsigned kind=(s->art-HEAVENFALL)/3;
            ++gb_arts[3+kind];
            gb_arts[14+kind]=FIELD(uint8_t,shot,0x22);
            if (kind==1)
                for (unsigned k=0;k<3;k++) FIELD(float,shell,0x1010+4*k)*=.8f/speed;
            if (kind==0) {
                s->sky=shell;
                s->flight=0;
                s->rise=85.f;
                FIELD(float,shell,0x1014)=s->rise;
                FIELD(float,shell,0x1010)*=.1f/speed;
                FIELD(float,shell,0x1018)*=.1f/speed;
            }
        }
        if (s->technique==SUPPORT) s->brewed=0;
        else if (s->release.distill && !s->brewed) {
            s->brewed=1;
            ++gb_style[12];
            ready_sound(hunter);
        }
    } else {
        s->shots[slot].release=(GBRelease){GB_MOTION_VALUE,GB_RECOVER_TICKS,0};
    }
    if (s->dust_pending) {
        s->dust_pending=0;
        float origin[4]={s->contact[0],s->contact[1],s->contact[2],0};
        typedef void (*Shake)(uintptr_t,unsigned,const float *,unsigned);
        if (FIELD(uint8_t,hunter,0x1054)==((unsigned (*)(void))(ff_main_base+0x4971c))())
            ((Shake)(ff_main_base+0x49eac))(hunter,1,origin,0);
        ground_effect(hunter,2800,origin);
        s->wake_tick=1;
    }
    /* Set launch size before GU initializes the first render transform. */
    for (unsigned k=0;k<3;k++) FIELD(float,shell,0x60+4*k)=arrow_scale;
}

/* GU commits a fresh part scale after resolving the carry or draw joint.
   Reuse the ordinary native scale on all unrelated attachments. */
uint32_t ff_greatbow_part_scale(uintptr_t part,uint32_t original) {
    uintptr_t mgr=FIELD(uintptr_t,ff_main_base,0x1885b58);
    if (!mgr || !part) return original;
    for (unsigned i=0;i<4;i++) {
        uintptr_t p=FIELD(uintptr_t,mgr,28+4*i);
        if (!p) continue;
        int bow=FIELD(uintptr_t,p,0x23a0)==part;
        if (!bow && FIELD(uintptr_t,p,0x23a4)!=part) continue;
        if (equipped(p)) {
            union {float scale; uint32_t bits;} v={.bits=original};
            v.scale*=bow ? 1.65f : 0.82f;
            return v.bits;
        }
    }
    return original;
}

/* Convert a desired orthonormal attachment basis into a unit quaternion.
 * Rows are hand-local coordinates, columns are the bow's three axes. */
static float rootf(float value) {
    float result;
    __asm__("vsqrt.f32 %0,%1":"=t"(result):"t"(value));
    return result;
}

static void basis_quaternion(const float m[3][3],float q[4]) {
    float trace=m[0][0]+m[1][1]+m[2][2];
    if (trace>0) {
        float n=2*rootf(1+trace);
        q[3]=n/4; q[0]=(m[2][1]-m[1][2])/n;
        q[1]=(m[0][2]-m[2][0])/n; q[2]=(m[1][0]-m[0][1])/n;
    } else {
        unsigned i=m[1][1]>m[0][0]?1:0;
        if (m[2][2]>m[i][i]) i=2;
        unsigned j=(i+1)%3,k=(i+2)%3;
        float n=2*rootf(1+m[i][i]-m[j][j]-m[k][k]);
        q[i]=n/4; q[j]=(m[i][j]+m[j][i])/n; q[k]=(m[i][k]+m[k][i])/n;
        q[3]=(m[k][j]-m[j][k])/n;
    }
}

/* Same stage-floor query as the hunter's landing solver. Give it private
 * hit records: a weapon support point must never change the hunter's floor. */
static int tip_ground(uintptr_t hunter,float x,float z,float feet,float *height) {
    typedef int (*Floor)(uintptr_t,uintptr_t,const float *,const float *,
                         unsigned,float *,void *,void *,unsigned,unsigned);
    uintptr_t cell=FIELD(uintptr_t,ff_main_base,0x1839320);
    if (!cell || !FIELD(uintptr_t,cell,0)) return 0;
    float probe[4] __attribute__((aligned(16)))={x,feet+55,z,0};
    float previous[4] __attribute__((aligned(16)))={x,feet+55,z,0};
    uint8_t hit[0x60] __attribute__((aligned(16)));
    uint8_t surface[0x60] __attribute__((aligned(16)));
    for (unsigned i=0;i<sizeof(hit);i++) {
        ((volatile uint8_t *)hit)[i]=0; ((volatile uint8_t *)surface)[i]=0;
    }
    float y=feet;
    int found=((Floor)(ff_main_base+0x18192c))(FIELD(uintptr_t,cell,0),hunter,
        probe,previous,FIELD(uint8_t,hunter,0x1054),&y,hit,surface,0,0);
    if (!found || !(y>=feet-55 && y<=feet+55)) return 0;
    *height=y;
    return 1;
}

/* The hand seats the arrow after the plant. The same feathered cm100_900
   model and cm_001 part selection are used by GU effects 620 and 600. */
static int arrow_seated(const BowState *s) {
    return (s->cycle.phase==GB_DRAW) ||
        s->cycle.phase==GB_READY || (s->cycle.phase==GB_RECOVER && s->dust_pending);
}

static const float nock_distance=123.903f;

/* Each PEL instance carries its resource and a typed owner interface.
   Qualify the numeric IDs by the resource before changing a presentation. */
static uintptr_t bow_effect_owner(uintptr_t effect) {
    uintptr_t pel=FIELD(uintptr_t,effect,0x34),bind=FIELD(uintptr_t,effect,0x140);
    if (!pel || !bind) return 0;
    const char *name=(const char *)(pel+8),*bow="effect\\pel\\pl\\w10_000";
    while (*bow && *name==*bow) { ++name; ++bow; }
    if (*name || *bow) return 0;
    typedef uintptr_t (*Owner)(uintptr_t);
    return ((Owner)FIELD(uintptr_t,FIELD(uintptr_t,bind,0),4))(bind);
}

void ff_greatbow_aim_streak(uintptr_t effect) {
    unsigned id=FIELD(uint16_t,effect,0xc0);
    if (id<510 || id>513) return;
    uintptr_t owner=bow_effect_owner(effect),mgr=FIELD(uintptr_t,ff_main_base,0x1885b58);
    if (!owner || !mgr) return;
    for (unsigned i=0;i<4;i++) {
        uintptr_t h=FIELD(uintptr_t,mgr,28+4*i);
        if (!h || (owner!=h && owner!=FIELD(uintptr_t,h,0x2634))) continue;
        if (equipped(h)) {
            /* Retire the retail luminous shaft through GU's lifetime check. */
            FIELD(float,effect,0x1a8)=0;
            FIELD(unsigned,effect,0x1a0)|=4;
        }
        return;
    }
}
void ff_greatbow_arrow_model(uintptr_t model) {
    uintptr_t e=FIELD(uintptr_t,model,0xfd0);
    if (!e) return;
    unsigned id=FIELD(uint16_t,e,0xc0);
    if (id!=620 && id!=621 && id!=630 && id!=631 && id!=640 && id!=650 && id!=600) return;
    uintptr_t owner=bow_effect_owner(e);
    if (!owner) return;
    if (id==600) {
        if (FIELD(uintptr_t,owner,0)!=ff_main_base+0x1761870) return;
        uintptr_t shot=FIELD(uintptr_t,owner,0x136c);
        if (!shot || !equipped(FIELD(uintptr_t,shot,0xc))) return;
        for(unsigned i=0;i<4;i++) FIELD(float,model,0x50+4*i)=FIELD(float,owner,0x50+4*i);
        for(unsigned i=0;i<3;i++) FIELD(float,model,0x60+4*i)=arrow_scale;
        return;
    }
    BowState *s=equipped(owner);
    if (!s) return;
    if (s->melee==1+THRUST && id==620 && FIELD(uint16_t,owner,0x4b4)==((5u<<8)|251u))
        return; /* Keep the melee arrow on its native hand attachment. */
    uintptr_t part=FIELD(uintptr_t,owner,0x23a0);
    uintptr_t joints=part ? FIELD(uintptr_t,part,0x494) : 0;
    int visible=id==620 && arrow_seated(s) && joints && FIELD(unsigned,part,0x490)==6;
    unsigned flags=FIELD(unsigned,model,12);
    FIELD(unsigned,model,12)=visible ? flags|0x800 : flags&~0x800;
    for(unsigned i=0;i<3;i++) FIELD(float,model,0x60+4*i)=visible ? arrow_scale : 0.f;
    if (!visible) return;
    const float *q=s->rotation;
    const float forward[3]={2*(q[0]*q[2]+q[1]*q[3]),2*(q[1]*q[2]-q[0]*q[3]),
                            1-2*(q[0]*q[0]+q[1]*q[1])};
    for(unsigned i=0;i<4;i++) FIELD(float,model,0x50+4*i)=q[i];
    for(unsigned i=0;i<3;i++)
        FIELD(float,model,0x40+4*i)=FIELD(float,joints+3*160,64+4*i)+forward[i]*nock_distance*arrow_scale;
}

#ifdef GB_TEST_POLISH95
/* The wake counts simulation ticks from actual shell spawn. Leave the
   string free immediately, but ease the grip into GU's moving hand pose. */
static float grip_weight(const BowState *s) {
    if (s->cycle.phase!=GB_RECOVER) return s->cycle.phase!=GB_FREE;
    if (!s->grip_set || !s->arrow_launched) return s->dust_pending!=0;
    if (!s->wake_tick) return 0;
    float t=(6.f-s->wake_tick)*.2f;
    return t*t*(3.f-2.f*t);
}

#endif

static void draw_string(uintptr_t part,uintptr_t hunter,BowState *s) {
    uintptr_t joints=FIELD(uintptr_t,part,0x494);
    if (!joints || FIELD(unsigned,part,0x490)!=6) return;
    int planted=(s->cycle.phase>=GB_PLANT && s->cycle.phase<=GB_READY) ||
        (s->cycle.phase==GB_RECOVER && s->dust_pending);
    int nocked=arrow_seated(s);
    int reset_grip=s->string_driven;
    if (!planted && !s->string_driven && FIELD(uint32_t,part,0x13cc)!=8) return;
#ifndef GB_TEST_POLISH95
    s->string_driven=planted;
#endif
    uintptr_t ids=FIELD(uintptr_t,hunter,0x498),body=FIELD(uintptr_t,hunter,0x494);
    if (!ids || !body) return;
    const float *root=(float *)(joints+16);
    float scale2=root[0]*root[0]+root[1]*root[1]+root[2]*root[2];
    if (scale2<0.01f) return;
#ifdef GB_TEST_POLISH95
    float weight=grip_weight(s);
    /* A missing hand matrix must not consume the pending grip reset. */
    if (FIELD(uint8_t,ids,8)!=255) s->string_driven=weight>0;
#endif
    /* The upper string seat folds with joint 1. Resolve the middle of
       the line between the two seats in root space on every loose frame. */
    const float *upper=(const float *)(joints+160+16);
    const float lower_seat[3]={-.96f,-85.56f,7.5f};
    float midpoint[3];
    for (unsigned axis=0;axis<3;axis++) {
        float offset=0;
        for (unsigned j=0;j<3;j++) {
            float tip=upper[12+j]-.96f*upper[j]-71.83f*upper[4+j]+upper[8+j];
            offset+=root[4*axis+j]*(tip-root[12+j]);
        }
        midpoint[axis]=(lower_seat[axis]+offset/scale2)*.5f;
    }
    for (unsigned joint=2;joint<=4;joint+=2) {
        if (joint==4 && !planted && !reset_grip) continue;
        unsigned id=FIELD(uint8_t,ids,joint==2 ? 12 : 8);
        if (id==255) continue;
        const float *hand=(float *)(body+160*id+64);
        const float center[3]={-.65f,-1.9f,-23.2f};
        float *local=(float *)(joints+160*joint+80);
        for (unsigned axis=0;axis<3;axis++) {
            float v=0;
            for (unsigned j=0;j<3;j++) v+=root[4*axis+j]*(hand[j]-root[12+j]);
            v/=scale2;
            if (joint==2) {
                /* Extend the exposed nock behind the draw fingers. */
                float hand_seat=v-(axis ? 4.5f : 0.f);
                float seat=nocked ? hand_seat : midpoint[axis];
                if (s->cycle.phase==GB_PLANT) {
                    float t=(float)s->cycle.ticks/GB_PLANT_TICKS;
                    seat+=(hand_seat-seat)*t*t*(3.f-2.f*t);
                }
                local[axis]=(axis==2 ? 100.f : 0.f)+seat-center[axis];
            } else {
                const float rest[3]={-17.f,-18.f,-30.f};
#ifdef GB_TEST_POLISH95
                float held=v+(axis ? 2.f : 0.f);
                local[axis]=weight==1 ? held : rest[axis]+(held-rest[axis])*weight;
#else
                local[axis]=planted ? v+(axis ? 2.f : 0.f) : rest[axis];
#endif
            }
        }
    }
}
void ff_greatbow_plant_grip(uintptr_t part,uintptr_t hunter) {
    if (FIELD(uintptr_t,hunter,0x23a0)!=part) return;
    BowState *s=equipped(hunter);
    if (s) draw_string(part,hunter,s);
#ifdef GB_TEST_POLISH95
    if (!s) return;
#else
    if (!s || s->cycle.phase<GB_PLANT || (s->cycle.phase==GB_RECOVER && (!s->grip_set || s->cycle.ticks>5))) return;
#endif
    if (FIELD(unsigned,part,0x13cc)!=8) return;
    uintptr_t joints=FIELD(uintptr_t,hunter,0x494),ids=FIELD(uintptr_t,hunter,0x498);
    if (!ids || !joints || FIELD(uint8_t,ids,8)==255) return;
    const float *hand=(const float *)(joints+160*FIELD(uint8_t,ids,8)+16);
#ifdef GB_TEST_POLISH95
    unsigned group=FIELD(uint16_t,hunter,0x2506);
    /* GU briefly enters 16:12 before grounded idle, even on a held strafe. */
    unsigned action=FIELD(uint16_t,hunter,0x250a);
    int carry=FIELD(unsigned,hunter,0x114c) && FIELD(uint8_t,hunter,0x2505)!=2 &&
        (group<=3 || (group==16 && (action<=2 || action==5 || action==12)));
    if (!grip_weight(s) && !carry) return;
#endif
    float t=s->cycle.phase==GB_PLANT ? (float)s->cycle.ticks/GB_PLANT_TICKS : 1;
    t=t*t*(3-2*t);
    const float *r=s->rotation;
#ifdef GB_TEST_POLISH95
    if (s->cycle.phase!=GB_PLANT) t=grip_weight(s);
    if (!t && s->cycle.phase==GB_FREE) r=(const float *)(hunter+0x50);
#endif
    float fx=2*(r[0]*r[2]+r[3]*r[1]),fz=1-2*(r[0]*r[0]+r[1]*r[1]);
    float length=rootf(fx*fx+fz*fz);
    if (length<0.01f) return;
    fx/=length; fz/=length;
    /* Rest the straight brace at 45 degrees, with the grip above and
       forward of the midpoint of the hunter's stance. */
    const float diagonal=0.70710678f;
    float sine=diagonal,cosine=diagonal,turn=t;
#ifdef GB_TEST_POLISH95
    /* Ease from the planted angle into a shallower carry angle about the
       hand. Allow for the tip's 8-unit offset along the second axis. */
    if (carry && t<1) {
        float scale=FIELD(float,part,0x60);
        if (!(scale>.01f)) return;
        float height=hand[13]-FIELD(float,hunter,0x44)-4;
        for (unsigned j=0;j<3;j++) height+=hand[4*j+1]*FIELD(float,part,0x40+4*j);
        float slope=(height/scale-8.f)/108.38641f;
        if (slope<0) slope=0;
        if (slope<diagonal) sine+=(slope-diagonal)*(1-t);
        cosine=rootf(1-sine*sine);
        turn=1;
    }
#endif
    const float axes[3][3]={{fz,0,-fx},
                            {cosine*fx,sine,cosine*fz},
                            {sine*fx,-cosine,sine*fz}};
    float basis[3][3],q[4],dot=0,norm=0;
    for (unsigned i=0;i<3;i++) for (unsigned j=0;j<3;j++)
        basis[i][j]=hand[4*i]*axes[j][0]+hand[4*i+1]*axes[j][1]+hand[4*i+2]*axes[j][2];
    basis_quaternion(basis,q);
    float *orientation=(float *)(part+0x50),*pos=(float *)(part+0x40);
    for (unsigned i=0;i<4;i++) dot+=orientation[i]*q[i];
    for (unsigned i=0;i<4;i++) {
        q[i]=orientation[i]*(1-turn)+q[i]*(dot<0?-turn:turn);
        norm+=q[i]*q[i];
    }
    norm=rootf(norm);
    for (unsigned i=0;i<4;i++) orientation[i]=q[i]/norm;
#ifdef GB_TEST_POLISH95
    if (!t) {
        FIELD(uintptr_t,part,0x1408)=0;
        return;
    }
#endif
    if (!s->grip_set) {
        float scale=FIELD(float,part,0x60);
        s->contact[0]=s->anchor[0];
        s->contact[2]=s->anchor[2];
        /* End joints of the two leg chains in the authored draw motion. */
        unsigned left=FIELD(uint8_t,ids,16),right=FIELD(uint8_t,ids,19);
        if (left!=255 && right!=255) {
            const float *a=(const float *)(joints+160*left+16);
            const float *b=(const float *)(joints+160*right+16);
            s->contact[0]=(a[12]+b[12])*0.5f;
            s->contact[2]=(a[14]+b[14])*0.5f;
        }
        s->ground_height=s->anchor[1];
        if (!tip_ground(hunter,s->contact[0],s->contact[2],s->anchor[1],&s->ground_height)) {
            s->contact[0]=s->anchor[0]; s->contact[2]=s->anchor[2];
        }
        s->contact[1]=s->ground_height;
        for (unsigned i=0;i<3;i++)
            s->grip[i]=s->contact[i]-scale*(-108.38641f*axes[1][i]+8.0f*axes[2][i]);
        if (s->cycle.phase!=GB_PLANT) s->grip_set=1;
    }
    for (unsigned i=0;i<3;i++) {
        float local=0;
        for (unsigned j=0;j<3;j++) {
            float target=s->grip[j];
#ifdef GB_TEST_POLISH95
            /* Follow the first strafe without translating the dust origin. */
            if (s->cycle.phase==GB_RECOVER && s->arrow_launched)
                target+=FIELD(float,hunter,0x40+4*j)-s->anchor[j];
#endif
            local+=hand[4*i+j]*(target-hand[12+j]);
        }
        pos[i]+=(local-pos[i])*t;
    }
    /* Request a fresh retail attachment before the next sample, including
       the first update after interruption or a shot. */
    FIELD(uintptr_t,part,0x1408)=0;
}







