/* Willow guest marker/draw frames and QPC times. Owner zero ticks, receipt
   clocks, verified native reads and identities are reconstructed controls,
   since Willow did not log the explicit zero bit. No runtime dependencies. */
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include "birch_end.h"
#define REQUIRE(x) do {if(!(x)){fprintf(stderr,"failure at %d: %s\n",__LINE__,#x);exit(1);}} while(0)

int main(void){
    BirchReading a={
        .actor=101,.info=102,.id=0,.epoch=1975438520,.serial=40111,.marker=11749,
        .receipt=767,.local_hp=1,.owner_hp=1,.marker_hp=1,.newest=1,
        .now=1976784.050891,.published=1976784.048438,.marked=1976784.015,
        .received=1976784.010,.frame=48193,.chart=true,.unique=true,.matched=true
    };
    BirchReading v=a;
    v.now=1976784.083079;v.published=1976784.082;v.marked=1976784.0827;
    v.frame=48194;v.serial=40112;v.marker=11750;
    v.owner_hp=v.marker_hp=0;v.hidden=true;v.explicit_zero=true;
    v.hit=(BirchDelivered){101,102,0,a.epoch,768,1,1,1976784.050};
    BirchEnd s={0};
    REQUIRE(!birch_end_step(&s,v)); /* no preceding live actor */
    REQUIRE(!birch_end_step(&s,a));
    unsigned controls=0;
#define DENY(change) do {BirchReading p=v;BirchEnd q=s;change; \
    REQUIRE(!(birch_end_step(&q,p)&BIRCH_GAUGE));++controls;}while(0)
    DENY(p.actor++);DENY(p.info++);DENY(p.id++);DENY(p.epoch++);
    DENY(p.epoch=0);DENY(p.unique=false);DENY(p.matched=false);
    DENY(p.local_hp=2);DENY(p.owner_hp=1);DENY(p.marker_hp=1);
    DENY(p.explicit_zero=false);DENY(p.chart=false);DENY(p.hidden=false);
    DENY(p.frame=a.frame);DENY(p.serial=a.serial);DENY(p.marker=a.marker);
    DENY(p.receipt=770);DENY(p.receipt=768;p.newest=2);
    DENY(p.hit.seq=766);DENY(p.hit.amount=0);DENY(p.hit.amount=2);
    DENY(p.hit.tone=3);DENY(p.hit.actor++);DENY(p.hit.info++);
    DENY(p.hit.id++);DENY(p.hit.epoch++);DENY(p.hit.at-=.3);
    DENY(p.hit.at=p.marked+.0001);DENY(p.hit.at=p.now+.002);
    DENY(p.published=p.now+.001);DENY(p.marked=p.now+.001);DENY(p.received=p.now+.001);
    DENY(p.received-=.4);DENY(p.marked-=.2);DENY(p.published-=.12);
    DENY(p.now+=.4);DENY(q.prior.local_hp=7);
#undef DENY
    BirchEnd q=s;
    BirchReading t=v;t.local_hp=0;t.chart=false;
    REQUIRE(birch_end_step(&q,t)==BIRCH_NATIVE && !q.prior.actor);
    q=s;t=v;t.receipt=768;t.received=t.now-.002;
    REQUIRE(birch_end_step(&q,t)==(BIRCH_WAIT|BIRCH_GAUGE));
    REQUIRE(birch_end_step(&s,v)==(BIRCH_WAIT|BIRCH_GAUGE));
    REQUIRE(!birch_end_step(&s,v)); /* repeat frame never grants another pass */
    v.frame=48195;v.now=1976784.115390;
    REQUIRE(birch_end_step(&s,v)==(BIRCH_WAIT|BIRCH_GAUGE));
    q=s;t=v;t.frame++;t.now=1976784.210;t.published=t.now-.010;
    t.marked=t.now-.005;t.serial++;t.marker++;
    REQUIRE(!(birch_end_step(&q,t)&BIRCH_GAUGE)); /* expired despite fresh zero */
    q=s;t=v;t.frame++;t.owner_hp=1;t.now+=.01;
    REQUIRE(birch_end_step(&q,t)==BIRCH_LOST && !q.prior.actor);
    v.frame=48196;v.now+=.034;v.local_hp=0;v.chart=false;
    REQUIRE(birch_end_step(&s,v)==BIRCH_NATIVE && !s.prior.actor);
    a.owner_hp=a.local_hp=a.marker_hp=7;
    REQUIRE(!birch_end_step(&s,a));
    v.local_hp=7;v.chart=true;
    REQUIRE(birch_end_step(&s,v)==BIRCH_WAIT);
    printf("PASS: %u vetoes, two protected one-HP frames, rebound, expiry and native convergence\n",controls);
    return 0;
}
