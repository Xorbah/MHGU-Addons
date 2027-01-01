// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef MHGU_GREATBOW_H
#define MHGU_GREATBOW_H
#include <stdint.h>
enum GBFamily { GB_PETRIFIED=1, GB_HORNSTAKE, GB_NIGHTWATCH, GB_NIGHTSPIKE, GB_FROSTTUSK, GB_GLAVENUS, GB_ZINOGRE, GB_DIABLOS,
    GB_MIZUTSUNE, GB_GORE, GB_VALSTRAX, GB_FATALIS, GB_RATHALOS, GB_SEREGIOS,
    GB_LAO, GB_KUTKU, GB_GARUGA, GB_VELOCIDROME, GB_GENDROME, GB_KIRIN,
    GB_LAGIACRUS, GB_CHITINWEAVE, GB_RAZORWEAVE, GB_BASTIONWING, GB_VOLTWING,
    GB_FINAL_END=GB_VOLTWING+GB_LAGIACRUS,
    GB_RATHIAN, GB_BRACHYDIOS, GB_CEANATAUR, GB_HERMITAUR, GB_FELYNE, GB_MELYNX,
    GB_VESPERSTING, GB_NEW_FORGE_END=GB_VESPERSTING,
    GB_GILDED_STING, GB_QUEENS_AEGIS, GB_LAST=GB_QUEENS_AEGIS };
/* Keep save IDs and the first 88 level rows stable. Extra three-rank
   lines follow the single-rank insect forms and original evolutions. */
enum { GB_DIRECT=GB_LAGIACRUS, GB_EXTRA=GB_NEW_FORGE_END-GB_FINAL_END,
       GB_FORGES=GB_CHITINWEAVE+GB_EXTRA, GB_MULTI=GB_DIRECT+GB_EXTRA,
       GB_OLD_LEVELS=GB_FINAL_END+2*GB_DIRECT, GB_RANK_END=GB_OLD_LEVELS+3*GB_EXTRA,
       GB_LEVELS=GB_RANK_END+(GB_LAST-GB_NEW_FORGE_END) };
static inline unsigned gb_first(unsigned id) {
    if (id>GB_NEW_FORGE_END) return GB_RANK_END+(id-GB_NEW_FORGE_END);
    if (id>GB_FINAL_END) return GB_OLD_LEVELS+3*(id-GB_FINAL_END)-2;
    return id<=GB_DIRECT ? 3*id-2 : id+2*GB_DIRECT;
}
static inline unsigned gb_owner(unsigned level) {
    if (level>GB_RANK_END) return GB_NEW_FORGE_END+(level-GB_RANK_END);
    if (level>GB_OLD_LEVELS) return GB_FINAL_END+(level-GB_OLD_LEVELS+2)/3;
    return level<=3*GB_DIRECT ? (level+2)/3 : level-2*GB_DIRECT;
}
static inline unsigned gb_family(unsigned id) {
    if (id==GB_GILDED_STING) return GB_VESPERSTING;
    return id>GB_VOLTWING && id<=GB_FINAL_END ? id-GB_VOLTWING : id;
}
static inline int gb_three_ranks(unsigned id) {
    return id<=GB_DIRECT || (id>GB_FINAL_END && id<=GB_NEW_FORGE_END);
}
static inline int gb_upgrade_only(unsigned id) {
    return (id>GB_CHITINWEAVE && id<=GB_FINAL_END) || id>GB_NEW_FORGE_END;
}
/* Upgrades are level-major for original bows and paired for new ones. */
static inline unsigned gb_upgrade_index(unsigned id,unsigned lv) {
    return id>GB_FINAL_END ? 2*GB_DIRECT+2*(id-GB_RATHIAN)+lv-2 :
                             (lv-2)*GB_DIRECT+id-1;
}
static inline int gb_pierces(unsigned family) {
    return family==GB_VALSTRAX || family==GB_LAGIACRUS || family==GB_CEANATAUR;
}
static inline int gb_fast_draw(unsigned family) {
    return family==GB_MIZUTSUNE || family==GB_FELYNE;
}
enum GBPhase { GB_FREE, GB_PLANT, GB_DRAW, GB_READY, GB_RECOVER };
enum { GB_PLANT_TICKS=24, GB_DRAW_TICKS=120, GB_RECOVER_TICKS=32,
       GB_PRECISION_TICKS=7, GB_OVERDRAW_TICKS=24, GB_STRAIN_TICKS=60,
       GB_LIMIT_TICKS=90, GB_EXHAUSTED_MOTION=132,
       GB_MOTION_VALUE=165,
#ifdef GB_TEST_FINAL90
       GB_AFFINITY_BONUS=10,
#else
       GB_AFFINITY_BONUS=0,
#endif
       GB_AFFINITY=80+GB_AFFINITY_BONUS, GB_STATUS_CHANCE=90, GB_BUILDUP=40 };
typedef struct {
    enum GBPhase phase;
    unsigned ticks;
    int was_held;
    unsigned recovery_ticks;
} GBHunter;
/* Zero-initialize per hunter. Advance once per 1/30 simulation second.
   A return of 1 requests one greatarrow. Lock translation outside GB_FREE.
   Feed the held button continuously, including while interrupted. */
int gb_step(GBHunter *hunter, int held, int grounded, int interrupted);
enum GBStyle { GB_GUILD, GB_STRIKER, GB_AERIAL, GB_ADEPT, GB_ALCHEMY, GB_VALOR };
typedef struct { unsigned motion, recovery, distill; } GBRelease;
GBRelease gb_release(unsigned style, unsigned hold, int queued, int rebound, int valor);
/* The native Bow actor owns stamina drain, including Dash and Runner.
   A tired hunter must still complete the draw before releasing. */
int gb_exhausted(unsigned hold, float stamina, float capacity);
GBRelease gb_timed_release(unsigned family, unsigned style, unsigned hold,
                           int queued, int rebound, int valor, int exhausted);
/* GU supplies effective attack, including equipment and active raw buffs.
   Return zero for a missing stat, so the hook can retain GU's original hit. */
unsigned gb_contact_power(unsigned family, unsigned motion, int attack);
/* Supply two independent uniform integers in [0,99] on confirmed contact.
   Buildup goes to the selected coating's native ailment threshold. */
typedef struct { unsigned motion_value, critical, buildup; } GBHit;
/* GU's equipped coating index. 74 means no coating. */
enum { GB_POWER=0, GB_ELEMENT=2, GB_CLOSE=4, GB_POISON=5, GB_PARA=6,
       GB_SLEEP=7, GB_EXHAUST=8, GB_BLAST=9, GB_PLAIN=74 };
unsigned gb_coating_amount(unsigned family,unsigned coating);
GBHit gb_hit(int coated, unsigned crit_roll, unsigned status_roll);
#endif
