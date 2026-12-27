// SPDX-License-Identifier: GPL-3.0-or-later
#include "../module/greatbow.h"
static GBHunter hunter;
int step(int held) { return gb_step(&hunter, held, 1, 0); }
int phase(void) { return hunter.phase; }
int progress(void) {
    switch (hunter.phase) {
    case GB_PLANT: return 100*hunter.ticks/GB_PLANT_TICKS;
    case GB_DRAW: return 100*hunter.ticks/GB_DRAW_TICKS;
    case GB_READY: return 100;
    case GB_RECOVER: return 100*hunter.ticks/GB_RECOVER_TICKS;
    default: return 0;
    }
}
void interrupt(void) { gb_step(&hunter, 0, 1, 1); }
unsigned impact(int coated, unsigned crit, unsigned status) {
    GBHit hit = gb_hit(coated, crit, status);
    return hit.motion_value | hit.critical << 8 | hit.buildup << 16;
}
