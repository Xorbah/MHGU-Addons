// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef GREATBOW_BALANCE_H
#define GREATBOW_BALANCE_H
#include "greatbow.h"

/* v0.9.0 retains the complete 90-tick draw, armor and emergency path. */
#ifdef GB_TEST_FINAL90
#define GB_TEST_EMERGENCY90 1
#define GB_STRAFE_SPEED 24.f
#else
#define GB_STRAFE_SPEED 16.f
#endif

#ifdef GB_TEST_EMERGENCY90
#define GB_TEST_ARMOR90 1
#endif

/* Final-second protection inherits the 90-tick draw and lateral recovery. */
#ifdef GB_TEST_ARMOR90
#define GB_TEST_STRAFE90 1
#endif

/* The shorter draw trial inherits Power without changing shot or recovery values. */
#if defined(GB_TEST_DRAW108) || defined(GB_TEST_STRAFE90)
#define GB_TEST_POWER 1
#endif

/* Compare handling against the precision profile without changing its damage. */
#ifdef GB_TEST_FORCE
#define GB_TEST_HANDLING 1
#endif
/* The pivot trial selects only a faster rate in Greatbow Feedback.
   Give it a distinct, pinned image using the same compact routes as recovery. */
#if defined(GB_TEST_HANDLING) || defined(GB_TEST_PIVOT) || defined(GB_TEST_RECOVERY25) || \
    defined(GB_TEST_GUARD185) || defined(GB_TEST_STEADFAST) || defined(GB_TEST_POWER)
#define GB_TEST_PRECISION 1
#endif

/* Single-variable field trials. Leave normal builds on the original code path. */
#if defined(GB_TEST_DAMAGE) + defined(GB_TEST_VELOCITY) + defined(GB_TEST_RECOVERY) + \
    defined(GB_TEST_GUARD) + defined(GB_TEST_PRECISION) > 1
#error Select only one Greatbow trial
#endif

/* The original guard experiment used different shot power. The Diablos
   follow-up uses the same single reaction veto at 180/185 as its control. */
#ifdef GB_TEST_GUARD185
#define GB_TEST_GUARD 1
#endif

/* The second stage keeps the handling trial and increases only Guild
   greatarrow power. Preserve the existing family premiums, the 10 MV
   overdraw advantage scaled to 12, and the falloff to exhaustion. */
#ifdef GB_TEST_FORCE
static inline GBRelease gb_force_release(GBRelease shot, unsigned hold, int queued) {
    if (queued || hold < GB_OVERDRAW_TICKS) {
        if (!queued && hold < GB_PRECISION_TICKS)
            shot.motion += 228 - (GB_MOTION_VALUE + 10);
        else
            shot.motion = 207;
    } else if (hold < GB_LIMIT_TICKS) {
        unsigned credit = 219 - 190;
        if (hold > GB_STRAIN_TICKS)
            credit = credit * (GB_LIMIT_TICKS - hold) / (GB_LIMIT_TICKS - GB_STRAIN_TICKS);
        shot.motion += credit;
    }
    return shot;
}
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

/* Same Guild precision timing, plus ten motion on completed draws. The
   normal and queued shots have already gone through the full plant and
   draw. Fade the extra credit alongside strain. No extra credit at fatigue. */
#ifdef GB_TEST_POWER
static inline GBRelease gb_power_release(GBRelease shot, unsigned hold, int queued) {
    if (hold >= GB_LIMIT_TICKS || shot.motion == GB_EXHAUSTED_MOTION) return shot;
    shot = gb_trial_release(shot, hold, queued);
    unsigned credit = 10;
    if (!queued && hold > GB_STRAIN_TICKS)
        credit = credit * (GB_LIMIT_TICKS - hold) / (GB_LIMIT_TICKS - GB_STRAIN_TICKS);
    shot.motion += credit;
    return shot;
}
#endif

static inline float gb_trial_velocity(float speed) {
#ifdef GB_TEST_VELOCITY
    if (speed == 1.f) return 1.15f;
#endif
    return speed;
}
#endif
