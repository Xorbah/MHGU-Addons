#include <stdio.h>
#include <assert.h>
#include "alder_hp.h"
#include "alder_hp_fixture.h"

static unsigned negative_count;
static void rejection_tests(AlderHP start,AlderCheck sample){
#define DENY(change) do {AlderHP s=start;AlderCheck c=sample; change; \
    assert(!alder_hp_step(&s,&c));++negative_count;} while(0)
    DENY(c.guest=false);
    DENY(c.room=false);
    DENY(c.quest=false);
    DENY(c.stable=false);
    DENY(c.alive=false);
    DENY(c.ground=false);
    DENY(c.bound=false);
    DENY(c.receipt=false);
    DENY(c.party=false);
    DENY(c.matched=false);
    DENY(c.owner.actor++);
    DENY(c.owner.info++);
    DENY(c.owner.id++);
    DENY(c.owner.epoch++);
    DENY(c.owner.seq++);
    DENY(c.owner.total++);
    DENY(c.owner.time+=1);
    DENY(c.owner.hp=0);
    DENY(c.before=0);
    DENY(c.after=0);
    DENY(c.after=c.before-1);
    DENY(c.after=c.before+33);
    DENY(c.previous_hp++);
    DENY(c.previous_serial--);
    DENY(c.marker_hp++);
    DENY(c.marker_age=.21);
    DENY(c.receipt_age=.4);
    DENY(c.marker_age=-1.);
    DENY(c.now+=.1);
    DENY(c.native[2]+=90);
    DENY(c.start[0]-=32);
    DENY(c.status[1]=NAN);
    DENY(c.prior[1]+=80);
    DENY(c.marker[1]+=70);
    DENY(c.owner.pos[2]=0);
    DENY(alder_hp_clear(&s));
    DENY(s.used=0);
    DENY(s.last.serial=c.owner.serial);
    DENY(s.last.time-=.2);
    DENY(for(unsigned i=0;i<s.used;i++)s.trail[i].time-=5.);
    DENY(for(unsigned i=0;i<s.used;i++)s.trail[i].total++);
    DENY(for(unsigned i=0;i<s.used;i++)s.trail[i].pos[0]+=100.f);
#undef DENY
}

int main(void){
    AlderHP s={0};
    unsigned grants=0,events=0;
    for(unsigned i=0;i<sizeof rows/sizeof rows[0];i++){
        Row r=rows[i];
        if(!r.event){assert(!alder_hp_step(&s,&r.c));continue;}
        ++events;
        AlderHP old=s;
        unsigned result=alder_hp_step(&s,&r.c);
        if(result){
            ++grants;
            assert(result==r.c.before && result==r.c.owner.hp && result<r.c.after);
            assert(!alder_hp_step(&s,&r.c));
            rejection_tests(old,r.c);
        }
        printf("frame %u pre %u post %u simulated_grant %u\n",r.frame,r.c.before,r.c.after,result);
        alder_hp_clear(&s);
    }
    printf("%u events, %u conditional grants, %u negative checks\n",events,grants,negative_count);
    fflush(stdout);
    assert(events==17 && grants>0 && negative_count==grants*42);
    return 0;
}
