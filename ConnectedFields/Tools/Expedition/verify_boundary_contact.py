"""Offline first-contact checks for the two steep Area 2 to 1 crossings."""
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

from glide_draws import read_draws
from verify_arrivals import BASE, HERE, ROOT, _samples, _sha, _sources


HARNESS = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"
#include "glide.h"
#include "touchdown.h"

int main(void){
    (void)follow_sample;(void)pose_current;(void)hop_origin;(void)flight_repeat;(void)flight_seen;
    FlightHistory history={0};
    Migration trip={0};
    unsigned epoch,drop,serial,hp,air=0,contacts=0,landings=0;
    float other[3],guest[3],x,y,z;
    double published,now;
    assert(scanf("%u %u %f %f %f",&epoch,&drop,other,other+1,other+2)==5);
    while(scanf("%u %u %lf %lf %f %f %f %f %f %f",&serial,&hp,&published,&now,
                &x,&y,&z,guest,guest+1,guest+2)==10){
        FieldSample p={.serial=serial,.health=hp,.id=7,.time=published,.pos={x,y,z}};
        flight_note(&history,epoch,11,12,p,GU_TRAVEL);
        Migration before=trip;
        int decision=field_travel(&trip,p,now,GU_TRAVEL,guest,true,true);
        air+=decision==TRAVEL_AIR;
        landings+=decision==TRAVEL_LAND;
        const float *held=before.last.pos;
        bool ok=first_contact(&before,&trip,&history,epoch,p,now,GU_TRAVEL,held,hp,true,true);
        assert(ok==(serial==drop));
        if(!ok)continue;
        contacts++;
        assert(air>=3 && before.airborne && before.last.serial+1==serial);
        assert(decision==TRAVEL_NONE && trip.stable==1 && trip.settling==now && !trip.landed);
        bool observed=first_contact(&before,&trip,&history,epoch,p,now,GU_TRAVEL,guest,hp,true,true);
        /* Keep publication, history and post-transition pose consistent.
           Only the destination is exchanged with the other real landing. */
        FieldSample wrong=p;
        for(int j=0;j<3;j++)wrong.pos[j]=other[j];
        assert(hypotf(held[0]-other[0],held[2]-other[2])<1100.f);
        FlightHistory swapped=history;
        swapped.path[serial%FLIGHT_SAMPLES]=wrong;
        Migration bad=trip;
        bad.last=wrong;
        assert(!first_contact(&before,&bad,&swapped,epoch,wrong,now,GU_TRAVEL,held,hp,true,true));
        for(unsigned k=1;k<=2;k++){
            FlightHistory missing=history;
            missing.path[(serial-k)%FLIGHT_SAMPLES]=(FieldSample){0};
            assert(!first_contact(&before,&trip,&missing,epoch,p,now,GU_TRAVEL,held,hp,true,true));
        }
        printf("%u %u ",serial,(unsigned)observed);
    }
    assert(!ferror(stdin) && contacts==1 && landings==1);
    printf("%u %u %u\n",air,contacts,landings);
    return 0;
}
'''


def replay():
    if not __debug__:
        raise RuntimeError('Boundary contact checks require Python assertions')
    cases = []
    for label, variant, start, end in [('Detour','boundary',9390,9431), ('Late','parallel',11331,11376)]:
        folder = BASE/label
        host, guest = [read_draws(folder/(name+'.txt')) for name in ('HunterA','HunterB')]
        rows, _, index = _samples(host, guest, _sources(folder), start, end)
        assert rows[index]['serial'] == end
        epoch = next(h.epoch for h in host if h.serial == end)
        cases.append((label, variant, rows, epoch, index, rows[index]['host']))
    reports = []
    env = os.environ.copy()
    env.setdefault('ZIG_GLOBAL_CACHE_DIR', str(ROOT.parent/'zig-global-cache'))
    env.setdefault('ZIG_LOCAL_CACHE_DIR', str(ROOT.parent/'zig-local-cache'))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        source, exe = Path(tmp)/'edge.c', Path(tmp)/'edge.exe'
        source.write_text(HARNESS)
        subprocess.run([str(ROOT.parent/'windows-tools/ziglang/zig.exe'),'cc','-std=c11','-O0',
            '-UNDEBUG','-Wall','-Wextra','-Werror','-I',str(HERE),str(source),'-o',str(exe)],
            cwd=ROOT, env=env, check=True)
        for i,(label,variant,rows,epoch,index,tip) in enumerate(cases):
            alternate = cases[1-i][-1]
            r = rows[index]
            data = [[epoch,r['serial'],*alternate]] + [[s['serial'],s['hp'],s['published'],s['now'],
                    *s['host'],*s['guest']] for s in rows]
            text = ''.join(' '.join(map(str,row))+'\n' for row in data)
            out = subprocess.run([str(exe)], text=True, input=text, check=True, stdout=subprocess.PIPE)
            serial, observed, air, contacts, landings = map(int,out.stdout.split())
            assert serial == r['serial'] and contacts == landings == 1
            reports.append(dict(capture=label, variant=variant, serial=serial, target=tip,
                modeled_guest=rows[index-1]['host'], eligible_contacts=contacts, air=air, landings=landings,
                recorded_guest=r['guest'], guest_skew_ms=r['guest_skew_ms'],
                guest_horizontal=round(math.dist(r['guest'][::2],tip[::2]),3),
                recorded_guest_eligible=bool(observed), rejected_alternate=alternate))
    return dict(scope='Recorded owner draw positions, serials and publication clocks with nearest guest '
        'draws. The eligible case models a follower holding the last high owner position. Matching '
        'identity, travel action, path corroboration and owner status agreement are assumed. Only '
        'policy decisions are tested. No game writes occur.',
        policy=_sha(HERE/'touchdown.h'), arrivals=_sha(HERE/'arrivals.h'), test=_sha(Path(__file__)),
        negative_tests=['swapped_destination','missing_previous_high','missing_second_high'], flights=reports)


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2, allow_nan=False))
