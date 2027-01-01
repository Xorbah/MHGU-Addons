// SPDX-License-Identifier: GPL-3.0-or-later
#include "../module/greatbow_balance.h"
#include <assert.h>

static GBRelease fire(unsigned family, unsigned hold, int queued, int tired) {
    GBRelease shot = gb_timed_release(family,GB_GUILD,hold,queued,0,0,tired);
#ifdef GB_TEST_POWER
    return gb_power_release(shot,hold,queued);
#else
    return gb_trial_release(shot,hold,queued);
#endif
}

int main(void) {
    unsigned standard = 165, precision = 175, recovery = 32;
    unsigned bonus = 0;
    float velocity = 1.f;
#ifdef GB_TEST_POWER
    standard = 190;
    precision = 195;
    bonus = 10;
    for (unsigned hold=0; hold<=GB_LIMIT_TICKS; ++hold) {
        GBRelease shot = gb_timed_release(GB_PETRIFIED,GB_GUILD,hold,0,0,0,0);
        GBRelease control = gb_trial_release(shot,hold,0);
        GBRelease power = fire(GB_PETRIFIED,hold,0,0);
        unsigned extra = hold <= 60 ? 10 : (90-hold)/3;
        assert(power.motion == control.motion + extra);
        assert(power.recovery == control.recovery && power.distill == control.distill);
        assert(fire(GB_PETRIFIED,hold,0,1).motion == GB_EXHAUSTED_MOTION);
    }
#elif defined(GB_TEST_DAMAGE)
    standard = 180;
    precision = 195;
#elif defined(GB_TEST_PRECISION)
    standard = 180;
    precision = 185;
    assert(precision < fire(GB_PETRIFIED,24,0,0).motion);
    assert(precision < fire(GB_SEREGIOS,0,0,0).motion);
#elif defined(GB_TEST_RECOVERY)
    recovery = 26;
#elif defined(GB_TEST_VELOCITY)
    velocity = 1.15f;
#endif
    GBRelease buffered = fire(GB_PETRIFIED,0,1,0);
    assert(buffered.motion == standard && buffered.recovery == recovery);
    assert(fire(GB_PETRIFIED,6,0,0).motion == precision);
    assert(fire(GB_PETRIFIED,7,0,0).motion == standard);
    assert(fire(GB_PETRIFIED,23,0,0).motion == standard);
    assert(fire(GB_PETRIFIED,24,0,0).motion == 190 + bonus);
    assert(fire(GB_LAO,24,0,0).motion == 225 + bonus);
    assert(fire(GB_SEREGIOS,0,0,0).motion == 190 + bonus);
    assert(fire(GB_PETRIFIED,76,0,0).motion == 160 + (bonus ? 4 : 0));
    assert(fire(GB_PETRIFIED,0,0,1).motion == 132);
    assert(fire(GB_PETRIFIED,0,0,1).recovery == 32);
    assert(fire(GB_VELOCIDROME,0,1,0).recovery == 20);
    assert(fire(GB_CEANATAUR,0,1,0).recovery == 24);
    assert(gb_trial_velocity(1.f) == velocity);
    assert(gb_trial_velocity(1.25f) == 1.25f);
    assert(gb_trial_velocity(1.5f) == 1.5f);
    assert(gb_trial_velocity(2.f) == 2.f);
    assert(GB_PLANT_TICKS == 24 && GB_DRAW_TICKS == 120 && GB_RECOVER_TICKS == 32);
    return 0;
}
