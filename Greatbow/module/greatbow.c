// SPDX-License-Identifier: GPL-3.0-or-later
#include "greatbow.h"

int gb_step(GBHunter *h, int held, int grounded, int interrupted) {
    int pressed = held && !h->was_held;
    h->was_held = !!held;
    if (!grounded || interrupted) {
        h->phase = GB_FREE;
        h->ticks = 0;
        return 0;
    }
    switch (h->phase) {
    case GB_FREE:
        if (pressed) {
            h->phase = GB_PLANT;
            h->ticks = 0;
        }
        break;
    case GB_PLANT:
    case GB_DRAW:
        if (!held) {
            h->phase = GB_RECOVER;
            h->ticks = 0;
        } else if (++h->ticks >= (h->phase == GB_PLANT ? GB_PLANT_TICKS : GB_DRAW_TICKS)) {
            h->phase = h->phase == GB_PLANT ? GB_DRAW : GB_READY;
            h->ticks = 0;
        }
        break;
    case GB_READY:
        if (held) {
            if (h->ticks < GB_LIMIT_TICKS) ++h->ticks;
        } else {
            h->phase = GB_RECOVER;
            h->ticks = 0;
            return 1;
        }
        break;
    case GB_RECOVER:
        if (++h->ticks >= (h->recovery_ticks ? h->recovery_ticks : GB_RECOVER_TICKS)) {
            h->phase = GB_FREE;
            h->ticks = 0;
        }
        break;
    }
    return 0;
}

GBRelease gb_release(unsigned style, unsigned hold, int queued, int rebound, int valor) {
    GBRelease shot = {GB_MOTION_VALUE, GB_RECOVER_TICKS, 0};
    switch (style) {
    case GB_GUILD:   if (!queued && hold >= GB_OVERDRAW_TICKS) shot.motion = 190; break;
    case GB_STRIKER: if (queued) shot.recovery = 16; break;
    case GB_AERIAL:  if (rebound) shot.motion = 200; break;
    case GB_ADEPT:   if (!queued && hold < GB_PRECISION_TICKS) shot.motion = 195; break;
    case GB_ALCHEMY: if (hold >= 15) shot.distill = 1; break;
    case GB_VALOR:   if (valor) { shot.motion = 180; shot.recovery = 22; } break;
    }
    return shot;
}

int gb_exhausted(unsigned hold, float stamina, float capacity) {
    return hold >= GB_LIMIT_TICKS || (capacity > 0 && stamina <= 0);
}

GBRelease gb_timed_release(unsigned family, unsigned style, unsigned hold,
                           int queued, int rebound, int valor, int exhausted) {
    if (exhausted || hold >= GB_LIMIT_TICKS)
        return (GBRelease){GB_EXHAUSTED_MOTION, GB_RECOVER_TICKS, 0};
    GBRelease shot = gb_release(style,hold,queued,rebound,valor);
    if (!queued) {
        if (style == GB_ADEPT && family == GB_NIGHTSPIKE && hold < 12)
            shot.motion = 195;
        if (hold < GB_PRECISION_TICKS) {
            /* Keep the dedicated precision styles and bladescale perk. */
            if (family == GB_SEREGIOS) shot.motion += 25;
            else if (style != GB_ADEPT) shot.motion += 10;
        } else if (hold >= GB_OVERDRAW_TICKS) {
            if (family == GB_LAO) shot.motion += 35;
            else if (family == GB_BRACHYDIOS) shot.motion += 20;
            else if (style != GB_GUILD) shot.motion += 10;
        }
        /* Holding past two seconds steadily gives back the bonus. */
        if (hold > GB_STRAIN_TICKS)
            shot.motion -= ((shot.motion - GB_EXHAUSTED_MOTION) *
                            (hold - GB_STRAIN_TICKS)) / (GB_LIMIT_TICKS - GB_STRAIN_TICKS);
    }
    if ((family == GB_VELOCIDROME || family == GB_MELYNX) && shot.recovery > 20)
        shot.recovery = 20;
    if (family == GB_CEANATAUR && shot.recovery > 24) shot.recovery = 24;
    return shot;
}

unsigned gb_contact_power(unsigned family, unsigned motion, int attack) {
    if (attack <= 0) return 0;
#ifdef GB_TEST_FINAL90
    /* 125% of the original motion budget, rounded once before Pierce
       distribution and Power Coating. Never rescale a prior contact. */
    unsigned power = (motion * (unsigned)attack + 40) / 80;
#else
    unsigned power = (motion * (unsigned)attack + 50) / 100;
#endif
    /* Pierce distributes one arrow's raw budget over three contacts. */
    return gb_pierces(family) ? (power + 1) / 3 : power;
}

GBHit gb_hit(int coated, unsigned crit_roll, unsigned status_roll) {
    return (GBHit){GB_MOTION_VALUE, crit_roll < GB_AFFINITY,
                   coated && status_roll < GB_STATUS_CHANCE ? GB_BUILDUP : 0};
}

/* Status budget per greatarrow, before the monster's resistance and decay.
   Keep the existing poison roll and leave exhaust/KO on native channels. */
unsigned gb_coating_amount(unsigned family,unsigned coating) {
    switch (coating) {
    case GB_PARA:
        return family==GB_ZINOGRE || family==GB_GENDROME ||
               family==GB_MELYNX || family==GB_VESPERSTING ? 40 : 32;
    case GB_SLEEP:
        return family==GB_NIGHTWATCH || family==GB_FELYNE ? 35 : 25;
    case GB_BLAST:
        return family==GB_GLAVENUS || family==GB_BRACHYDIOS ? 32 : 24;
    case GB_EXHAUST:
        return family==GB_KUTKU || family==GB_HERMITAUR ||
               family==GB_QUEENS_AEGIS ? 12 : 8;
    default: return 0;
    }
}
