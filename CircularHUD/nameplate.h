#ifndef CIRCULAR_HUD_NAMEPLATE_H
#define CIRCULAR_HUD_NAMEPLATE_H

#include <stdbool.h>
#include <math.h>

typedef struct {
    float shift;
    bool hide;
} NameplateEdit;

/* Native FIELD coordinates before aspect correction. Party y is relative
   to the first native row, even if a companion changes the displayed order. */
static inline NameplateEdit hunter_nameplate(float x, float y, bool local, bool has_ring) {
    if (!has_ring) return (NameplateEdit){0};
    if (fabsf(x - (local ? 19.f : 17.f)) < .6f &&
        fabsf(y - (local ? 118.f : 162.f)) < .6f)
        return (NameplateEdit){.hide = true};

    /* Both text passes use the same origin. Leave a ten-unit inset from
       the left of the original backplate and preserve native status slots. */
    if (fabsf(x - 51.f) < .6f && fabsf(y - (local ? 119.f : 175.f)) < .6f)
        return (NameplateEdit){.shift = local ? -23.f : -25.f};
    return (NameplateEdit){0};
}

#endif
