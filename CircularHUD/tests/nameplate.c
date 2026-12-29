/* Replay native draw origins from 0.22.2, without a game or GPU. */
#include <assert.h>
#include "../nameplate.h"

static void untouched(float x, float y, bool local, bool enabled) {
    NameplateEdit e = hunter_nameplate(x, y, local, enabled);
    assert(!e.hide && e.shift == 0);
}

int main(void) {
    assert(hunter_nameplate(19,118,true,true).hide);
    assert(hunter_nameplate(51,119,true,true).shift == -23);
    untouched(18,114,true,true); /* background */
    untouched(21,116,true,true); /* alert */
    untouched(19,118,true,false);
    untouched(51,119,true,false);

    for (int i = 0; i < 3; ++i) {
        float base = 48.f*i;
        float badge = (162.f+base)-base;
        float label = (175.f+base)-base;
        assert(hunter_nameplate(17,badge,false,true).hide);
        assert(hunter_nameplate(51,label,false,true).shift == -25);
        untouched(16,158,false,true);
        untouched(19,160,false,true);
        untouched(100,190,false,true);
        untouched(17,badge,false,false); /* companion or missing ring */
        untouched(51,label,false,false);
        untouched(17,badge+1,false,true);
    }
    return 0;
}
