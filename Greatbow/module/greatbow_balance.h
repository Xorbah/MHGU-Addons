// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef GREATBOW_BALANCE_H
#define GREATBOW_BALANCE_H
#include "greatbow.h"

/* Single-variable field trials. Leave normal builds on the original code path. */
#if defined(GB_TEST_DAMAGE) + defined(GB_TEST_VELOCITY) + defined(GB_TEST_RECOVERY) + \
    defined(GB_TEST_GUARD) + defined(GB_TEST_PRECISION) > 1
#error Select only one Greatbow trial
#endif

/* Only adjust standard releases. Preserve custom style timing, family perks,
   exhausted shots, overdraw and strain. A queued shot has no precision bonus. */
static inline GBRelease gb_trial_release(GBRelease shot, unsigned hold, int queued) {
    if (!queued && hold >= GB_OVERDRAW_TICKS) return shot;
    if (shot.motion != GB_MOTION_VALUE &&
        (queued || hold >= GB_PRECISION_TICKS || shot.motion != GB_MOTION_VALUE+10))
        return shot;
#if defined(GB_TEST_DAMAGE)
    shot.motion = shot.motion == GB_MOTION_VALUE ? 180 : 195;
#elif defined(GB_TEST_PRECISION)
    /* Leave headroom for Guild overdraw and the dedicated Seregios perk. */
    shot.motion = shot.motion == GB_MOTION_VALUE ? 180 : 185;
#elif defined(GB_TEST_RECOVERY)
    if (shot.recovery == GB_RECOVER_TICKS) shot.recovery = 26;
#endif
    return shot;
}

static inline float gb_trial_velocity(float speed) {
#ifdef GB_TEST_VELOCITY
    if (speed == 1.f) return 1.15f;
#endif
    return speed;
}
#endif
