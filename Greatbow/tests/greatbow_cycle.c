// SPDX-License-Identifier: GPL-3.0-or-later
#include "../module/greatbow.h"
#include <assert.h>
int main(void) {
    for(unsigned i=1;i<=GB_LAST;i++) {
        unsigned f=gb_family(i);
        assert(gb_coating_amount(f,GB_PARA)==((f==7||f==19||f==52||f==53)?40u:32u));
        assert(gb_coating_amount(f,GB_SLEEP)==((f==3||f==51)?35u:25u));
        assert(gb_coating_amount(f,GB_BLAST)==((f==6||f==48)?32u:24u));
        assert(gb_coating_amount(f,GB_EXHAUST)==((f==16||f==50||f==55)?12u:8u));
        assert(gb_coating_amount(f,GB_PLAIN)==0);
    }
    assert(gb_release(GB_GUILD,23,0,0,0).motion == 165);
    assert(gb_release(GB_GUILD,24,0,0,0).motion == 190);
    assert(gb_release(GB_STRIKER,0,1,0,0).recovery == 16);
    assert(gb_release(GB_STRIKER,0,0,0,0).recovery == 32);
    assert(gb_release(GB_AERIAL,0,0,1,0).motion == 200);
    assert(gb_release(GB_AERIAL,0,0,0,0).motion == 165);
    assert(gb_release(GB_ADEPT,6,0,0,0).motion == 195);
    assert(gb_release(GB_ADEPT,7,0,0,0).motion == 165);
    assert(gb_release(GB_ADEPT,0,1,0,0).motion == 165);
    assert(gb_release(GB_ALCHEMY,15,0,0,0).distill == 1);
    assert(!gb_release(GB_ALCHEMY,14,0,0,0).distill);
    assert(gb_release(GB_VALOR,0,0,0,1).recovery == 22);
    assert(gb_release(GB_VALOR,0,0,0,1).motion == 180);
    assert(gb_release(GB_VALOR,0,0,0,0).motion == 165);
    assert(gb_contact_power(GB_PETRIFIED,165,91)==150);
    assert(gb_contact_power(GB_HORNSTAKE,165,130)==215);
    assert(gb_contact_power(GB_NIGHTWATCH,165,81)==134);
    assert(gb_contact_power(GB_NIGHTSPIKE,165,83)==137);
    assert(gb_contact_power(GB_FROSTTUSK,165,101)==167);
    assert(!gb_contact_power(GB_HORNSTAKE,165,0));
    assert(!gb_contact_power(GB_HORNSTAKE,165,-1));
    for (unsigned id=1;id<=GB_LAST;++id) {
        unsigned family=gb_family(id);
        unsigned div=(family==11 || family==21 || family==49) ? 3 : 1;
        for (int raw=1;raw<=500;++raw) {
            unsigned expected=(165*raw+50)/100;
            assert(gb_contact_power(family,165,raw)==(expected+div/2)/div);
        }
    }
    assert(!gb_exhausted(89,1,600) && gb_exhausted(90,500,600));
    assert(gb_exhausted(0,0,600) && !gb_exhausted(0,0,0));
    for (unsigned style=0;style<=GB_VALOR;++style) {
        GBRelease early=gb_timed_release(GB_HORNSTAKE,style,0,1,0,0,0);
        assert(early.motion==165);
        assert(gb_timed_release(GB_HORNSTAKE,style,6,0,0,0,0).motion==(style==GB_ADEPT ? 195 : 175));
        assert(gb_timed_release(GB_HORNSTAKE,style,7,0,0,0,0).motion==165);
        assert(gb_timed_release(GB_HORNSTAKE,style,24,0,0,0,0).motion==(style==GB_GUILD ? 190 : 175));
        for (unsigned id=1;id<=GB_LAST;++id) {
            unsigned prev=999;
            for (unsigned tick=60;tick<=90;++tick) {
                GBRelease hit=gb_timed_release(gb_family(id),style,tick,0,1,1,0);
                assert(hit.motion<=prev && hit.motion>=132);
                prev=hit.motion;
            }
            assert(prev==132);
            GBRelease empty=gb_timed_release(gb_family(id),style,0,0,1,1,1);
            assert(empty.motion==132 && !empty.distill && empty.recovery==32);
        }
    }
    GBHunter h = {0};
    assert(!gb_step(&h, 1, 0, 0));
    assert(!gb_step(&h, 1, 1, 0) && h.phase == GB_FREE);
    gb_step(&h, 0, 1, 0);
    gb_step(&h, 1, 1, 0);
    gb_step(&h, 0, 1, 0);
    assert(h.phase == GB_RECOVER);
    for (int i=0; i<GB_RECOVER_TICKS; i++) gb_step(&h, 0, 1, 0);
    assert(h.phase == GB_FREE);
    gb_step(&h, 1, 1, 0);
    for (int i=0; i<GB_PLANT_TICKS; i++) {
        assert(h.phase == GB_PLANT && !gb_step(&h, 1, 1, 0));
    }
    for (int i=0; i<GB_DRAW_TICKS; i++) {
        assert(h.phase == GB_DRAW && !gb_step(&h, 1, 1, 0));
    }
    assert(h.phase == GB_READY && !gb_step(&h, 1, 1, 0));
    assert(gb_step(&h, 0, 1, 0) && h.phase == GB_RECOVER);
    assert(!gb_step(&h, 0, 1, 0));
    h.phase = GB_READY;
    assert(!gb_step(&h, 0, 1, 1) && h.phase == GB_FREE);
    assert(gb_hit(1,79,89).buildup == 40 && gb_hit(1,79,89).critical);
    assert(!gb_hit(1,80,90).buildup && !gb_hit(1,80,90).critical);
    assert(!gb_hit(0,0,0).buildup && gb_hit(0,0,0).motion_value == 165);
}
